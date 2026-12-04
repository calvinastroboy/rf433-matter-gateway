#include "gateway.h"

#include <cinttypes>
#include <cstdio>
#include <cstring>

#include <esp_log.h>
#include <esp_random.h>
#include <esp_timer.h>
#include <nvs.h>

#include "rf_rx.h"

using namespace esp_matter;
using namespace esp_matter::endpoint;
using namespace chip::app::Clusters;

namespace gateway {

static const char *TAG = "gateway";

constexpr int64_t PRESS_GAP_MS = 300;       // frames of one code closer than this are one press
constexpr int64_t LEARN_TIMEOUT_MS = 30000;
constexpr int SIMILAR_BITS = 2;             // codes differing by this many bits or fewer are "similar"
constexpr uint64_t MIN_CODE = 0x100;        // anything smaller is almost always noise
constexpr uint32_t STORE_VERSION = 1;
// Bumped whenever the Matter features of a button change. Controllers read a device's features
// once, when it first appears, so existing switches then move to fresh endpoints.
constexpr uint8_t ENDPOINT_PROFILE = 2;

struct Stored {
    uint8_t used;
    uint8_t protocol;
    uint16_t endpoint;
    uint64_t code;
    char name[NAME_SIZE];
    char uid[21];
};

struct StoreBlob {
    uint32_t version;
    Stored switches[MAX_SWITCHES];
};

struct Press {
    bool active;
    uint8_t protocol;
    uint64_t code;
    int64_t last;
    int frames;
};

static node_t *s_node = nullptr;
static endpoint_t *s_aggregator = nullptr;
static bool s_started = false;
static StoreBlob s_store = {};
static Press s_press = {};

static bool s_learning = false;
static int64_t s_learn_start = 0;
static char s_learn_name[NAME_SIZE] = "";
static Level s_learn_level = Level::Idle;
static char s_learn_message[200] = "";
static uint8_t s_cand_protocol = 0;
static uint64_t s_cand_code = 0;
static int s_cand_hits = 0;
static int s_cand_need = 2;
static int s_cand_similar = -1;

static int s_last_slot = -1;
static int64_t s_last_press_at = 0;
static uint32_t s_press_count = 0;
static char s_unknown[40] = "";
static int64_t s_unknown_at = 0;
static int s_unknown_frames = 0;

static int64_t now_ms() { return esp_timer_get_time() / 1000; }

// Takes the Matter stack lock once the stack is running. It also guards all state in this file.
class Guard {
public:
    Guard() : lock_(s_started ? portMAX_DELAY : 0) {}

private:
    lock::ScopedChipStackLock lock_;
};

// ---------- storage ----------

static void save()
{
    nvs_handle_t h;
    if (nvs_open("rf433", NVS_READWRITE, &h) != ESP_OK) {
        ESP_LOGE(TAG, "Could not open storage");
        return;
    }
    esp_err_t err = nvs_set_blob(h, "switches", &s_store, sizeof(s_store));
    if (err == ESP_OK) {
        err = nvs_commit(h);
    }
    nvs_close(h);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Could not save the switch list: %s", esp_err_to_name(err));
    }
}

static void load()
{
    nvs_handle_t h;
    size_t size = sizeof(s_store);
    bool loaded = false;
    if (nvs_open("rf433", NVS_READONLY, &h) == ESP_OK) {
        loaded = nvs_get_blob(h, "switches", &s_store, &size) == ESP_OK && size == sizeof(s_store) &&
                 s_store.version == STORE_VERSION;
        nvs_close(h);
    }
    if (!loaded) {
        memset(&s_store, 0, sizeof(s_store));
        s_store.version = STORE_VERSION;
    }
}

// ---------- helpers ----------

static void format_code(char *out, size_t size, uint8_t protocol, uint64_t code)
{
    snprintf(out, size, "P%u 0x%" PRIX64, (unsigned)protocol, code);
}

static int find_switch(uint8_t protocol, uint64_t code)
{
    for (int i = 0; i < MAX_SWITCHES; i++) {
        const Stored &s = s_store.switches[i];
        if (s.used && s.protocol == protocol && s.code == code) {
            return i;
        }
    }
    return -1;
}

static int find_similar(uint64_t code, int *bits)
{
    for (int i = 0; i < MAX_SWITCHES; i++) {
        const Stored &s = s_store.switches[i];
        if (!s.used) {
            continue;
        }
        int d = __builtin_popcountll(s.code ^ code);
        if (d > 0 && d <= SIMILAR_BITS) {
            *bits = d;
            return i;
        }
    }
    return -1;
}

// EV1527: the upper bits identify the remote, the low 4 bits the key.
static int find_same_remote(uint8_t protocol, uint64_t code)
{
    for (int i = 0; i < MAX_SWITCHES; i++) {
        const Stored &s = s_store.switches[i];
        if (s.used && s.protocol == protocol && s.code != code && (s.code >> 4) == (code >> 4)) {
            return i;
        }
    }
    return -1;
}

static int free_slot()
{
    for (int i = 0; i < MAX_SWITCHES; i++) {
        if (!s_store.switches[i].used) {
            return i;
        }
    }
    return -1;
}

// Copies a name, cutting it at a UTF-8 character boundary if it is too long.
static void copy_name(char *out, const char *name)
{
    size_t len = strlen(name);
    if (len >= NAME_SIZE) {
        len = NAME_SIZE - 1;
        while (len > 0 && ((unsigned char)name[len] & 0xC0) == 0x80) {
            len--;
        }
    }
    memcpy(out, name, len);
    out[len] = 0;
}

static void set_learn(Level level, const char *message)
{
    s_learn_level = level;
    strlcpy(s_learn_message, message, sizeof(s_learn_message));
    ESP_LOGI(TAG, "learn: %s", message);
}

// ---------- Matter ----------

static bool make_endpoint(Stored &s, bool resume)
{
    const uint8_t flags = ENDPOINT_FLAG_DESTROYABLE | ENDPOINT_FLAG_BRIDGE;
    bridged_node::config_t bridged;
    strlcpy(bridged.bridged_device_basic_information.unique_id, s.uid,
            sizeof(bridged.bridged_device_basic_information.unique_id));

    endpoint_t *ep = nullptr;
    if (resume) {
        ep = bridged_node::resume(s_node, &bridged, flags, s.endpoint, nullptr);
        if (!ep) {
            ESP_LOGW(TAG, "Could not restore endpoint %u for \"%s\", creating a new one", s.endpoint, s.name);
        }
    }
    if (!ep) {
        ep = bridged_node::create(s_node, &bridged, flags, nullptr);
    }
    if (!ep) {
        ESP_LOGE(TAG, "Could not create a Matter endpoint for \"%s\"", s.name);
        return false;
    }

    // Declare exactly what the gateway delivers: a momentary button that reports "pressed".
    // No release, long-press or multi-press features, so controllers offer only a single press.
    generic_switch::config_t sw;
    sw.switch_cluster.feature_flags = cluster::switch_cluster::feature::momentary_switch::get_id();
    cluster_t *info = cluster::get(ep, BridgedDeviceBasicInformation::Id);
    if (generic_switch::add(ep, &sw) != ESP_OK || !info ||
        !cluster::bridged_device_basic_information::attribute::create_node_label(info, s.name, strlen(s.name)) ||
        set_parent_endpoint(ep, s_aggregator) != ESP_OK || (s_started && endpoint::enable(ep) != ESP_OK)) {
        ESP_LOGE(TAG, "Could not set up the Matter endpoint for \"%s\"", s.name);
        endpoint::destroy(s_node, ep);
        return false;
    }
    s.endpoint = endpoint::get_id(ep);
    return true;
}

static void send_press(const Stored &s)
{
    cluster::switch_cluster::event::send_initial_press(s.endpoint, 1);
}

// ---------- learning ----------

static void learn_press(uint8_t protocol, uint64_t code)
{
    char text[32], msg[200];
    format_code(text, sizeof(text), protocol, code);

    int dup = find_switch(protocol, code);
    if (dup >= 0) {
        s_learning = false;
        snprintf(msg, sizeof(msg), "這個按鍵已經加入過了（「%s」，%s），沒有重複加入。", s_store.switches[dup].name, text);
        set_learn(Level::Error, msg);
        return;
    }

    if (s_cand_hits == 0 || s_cand_code != code || s_cand_protocol != protocol) {
        bool mismatch = s_cand_hits > 0;
        s_cand_code = code;
        s_cand_protocol = protocol;
        s_cand_hits = 1;
        int bits = 0;
        s_cand_similar = find_similar(code, &bits);
        s_cand_need = s_cand_similar >= 0 ? 3 : 2;
        if (s_cand_similar >= 0) {
            snprintf(msg, sizeof(msg), "%s收到 %s，和「%s」只差 %d 個位元。請再按兩次同一個鍵確認。",
                     mismatch ? "和上一次的訊號不同，以這次為準。" : "", text, s_store.switches[s_cand_similar].name, bits);
            set_learn(Level::Warning, msg);
        } else {
            snprintf(msg, sizeof(msg), "%s收到 %s，請再按一次同一個鍵確認。",
                     mismatch ? "和上一次的訊號不同，以這次為準。" : "", text);
            set_learn(Level::Progress, msg);
        }
        s_learn_start = now_ms(); // each accepted press restarts the 30 s window
        return;
    }

    s_cand_hits++;
    if (s_cand_hits < s_cand_need) {
        snprintf(msg, sizeof(msg), "請再按 %d 次確認（訊號和「%s」相近）。", s_cand_need - s_cand_hits,
                 s_store.switches[s_cand_similar].name);
        set_learn(Level::Warning, msg);
        s_learn_start = now_ms();
        return;
    }

    s_learning = false;
    int slot = free_slot();
    if (slot < 0) {
        set_learn(Level::Error, "開關數量已達上限，沒有加入。");
        return;
    }
    int same_remote = find_same_remote(protocol, code);
    Stored &s = s_store.switches[slot];
    memset(&s, 0, sizeof(s));
    s.protocol = protocol;
    s.code = code;
    strlcpy(s.name, s_learn_name, sizeof(s.name));
    snprintf(s.uid, sizeof(s.uid), "rf433-%08" PRIx32 "%04x", esp_random(), (unsigned)(esp_random() & 0xFFFF));
    if (!make_endpoint(s, false)) {
        set_learn(Level::Error, "訊號已辨識，但建立 Matter 按鈕失敗，沒有加入。請重新啟動網關後再試。");
        return;
    }
    s.used = 1;
    save();

    int n = snprintf(msg, sizeof(msg), "已加入「%s」（%s）。", s.name, text);
    if (same_remote >= 0 && n < (int)sizeof(msg)) {
        n += snprintf(msg + n, sizeof(msg) - n, "它和「%s」是同一個遙控器的不同按鍵。", s_store.switches[same_remote].name);
    }
    if (s_cand_similar >= 0 && n < (int)sizeof(msg)) {
        snprintf(msg + n, sizeof(msg) - n, "注意：訊號和「%s」相近。", s_store.switches[s_cand_similar].name);
    }
    set_learn(Level::Success, msg);
}

// ---------- receiving ----------

static void end_press()
{
    if (!s_press.active) {
        return;
    }
    s_press.active = false;
    if (s_learning) {
        learn_press(s_press.protocol, s_press.code);
    } else if (find_switch(s_press.protocol, s_press.code) < 0) {
        format_code(s_unknown, sizeof(s_unknown), s_press.protocol, s_press.code);
        s_unknown_at = now_ms();
        s_unknown_frames = s_press.frames;
    }
}

static void on_frame(const rf_rx::Frame &f)
{
    if (f.code < MIN_CODE) {
        return;
    }
    int64_t now = now_ms();
    if (s_press.active && s_press.code == f.code && s_press.protocol == f.protocol && now - s_press.last < PRESS_GAP_MS) {
        s_press.last = now;
        s_press.frames++;
        return;
    }
    end_press();
    s_press = {true, f.protocol, f.code, now, 1};

    if (s_learning) {
        return;
    }
    int slot = find_switch(f.protocol, f.code);
    if (slot >= 0) {
        send_press(s_store.switches[slot]);
        s_last_slot = slot;
        s_last_press_at = now;
        s_press_count++;
        ESP_LOGI(TAG, "Press: \"%s\" (endpoint %u)", s_store.switches[slot].name, s_store.switches[slot].endpoint);
    }
}

static void tick()
{
    int64_t now = now_ms();
    if (s_press.active && now - s_press.last >= PRESS_GAP_MS) {
        end_press();
    }
    if (s_learning && now - s_learn_start > LEARN_TIMEOUT_MS) {
        s_learning = false;
        set_learn(Level::Error, "30 秒內沒有收到完整的確認，沒有加入。請重新開始。");
    }
}

// ---------- public ----------

bool init(node_t *node)
{
    s_node = node;
    load();

    aggregator::config_t config;
    s_aggregator = aggregator::create(node, &config, ENDPOINT_FLAG_NONE, nullptr);
    if (!s_aggregator) {
        ESP_LOGE(TAG, "Could not create the bridge endpoint");
        return false;
    }

    return true;
}

// Stored switches can only get their old endpoint IDs back once the Matter stack is running,
// because the stack loads its record of used endpoint IDs when it starts.
void set_started()
{
    s_started = true;
    Guard guard;

    uint8_t profile = 0;
    nvs_handle_t h;
    if (nvs_open("rf433", NVS_READWRITE, &h) == ESP_OK) {
        nvs_get_u8(h, "profile", &profile);
        if (profile != ENDPOINT_PROFILE) {
            nvs_set_u8(h, "profile", ENDPOINT_PROFILE);
            nvs_commit(h);
        }
        nvs_close(h);
    }
    bool keep_endpoints = profile == ENDPOINT_PROFILE;
    if (!keep_endpoints) {
        ESP_LOGW(TAG, "Button features changed: existing switches get new Matter endpoints");
    }

    int count = 0;
    bool changed = false;
    for (Stored &s : s_store.switches) {
        if (!s.used) {
            continue;
        }
        uint16_t before = s.endpoint;
        if (make_endpoint(s, keep_endpoints)) {
            count++;
            changed |= s.endpoint != before;
        }
    }
    if (changed) {
        save();
    }
    ESP_LOGI(TAG, "Bridge ready with %d switches", count);
}

void run()
{
    rf_rx::Frame frame;
    while (true) {
        bool got = rf_rx::receive(&frame, pdMS_TO_TICKS(50));
        Guard guard;
        if (got) {
            on_frame(frame);
        }
        tick();
    }
}

void snapshot(SwitchInfo switches[MAX_SWITCHES], LearnInfo *learn, Activity *activity)
{
    Guard guard;
    int64_t now = now_ms();
    for (int i = 0; i < MAX_SWITCHES; i++) {
        const Stored &s = s_store.switches[i];
        switches[i].used = s.used;
        switches[i].protocol = s.protocol;
        switches[i].endpoint = s.endpoint;
        switches[i].code = s.code;
        strlcpy(switches[i].name, s.name, NAME_SIZE);
    }
    learn->active = s_learning;
    learn->level = s_learn_level;
    learn->remaining_ms = s_learning ? (uint32_t)(LEARN_TIMEOUT_MS - (now - s_learn_start)) : 0;
    strlcpy(learn->message, s_learn_message, sizeof(learn->message));

    activity->last_slot = s_last_slot;
    activity->last_press_age_ms = now - s_last_press_at;
    activity->press_count = s_press_count;
    strlcpy(activity->unknown, s_unknown, sizeof(activity->unknown));
    activity->unknown_age_ms = now - s_unknown_at;
    activity->unknown_frames = s_unknown_frames;
}

bool start_learn(const char *name, const char **error)
{
    Guard guard;
    if (!name || !name[0]) {
        *error = "請先輸入開關名稱。";
        return false;
    }
    if (free_slot() < 0) {
        *error = "開關數量已達上限（16 個）。";
        return false;
    }
    copy_name(s_learn_name, name);
    s_learning = true;
    s_learn_start = now_ms();
    s_cand_hits = 0;
    s_press.active = false;
    set_learn(Level::Progress, "學習中：請在 30 秒內按兩下要加入的 433 開關。");
    return true;
}

void cancel_learn()
{
    Guard guard;
    if (s_learning) {
        s_learning = false;
        set_learn(Level::Idle, "已取消學習。");
    }
}

bool rename_switch(int slot, const char *name)
{
    Guard guard;
    if (slot < 0 || slot >= MAX_SWITCHES || !s_store.switches[slot].used || !name || !name[0]) {
        return false;
    }
    Stored &s = s_store.switches[slot];
    copy_name(s.name, name);
    save();
    esp_matter_attr_val_t value = esp_matter_char_str(s.name, strlen(s.name));
    attribute::update(s.endpoint, BridgedDeviceBasicInformation::Id,
                      BridgedDeviceBasicInformation::Attributes::NodeLabel::Id, &value);
    return true;
}

bool remove_switch(int slot)
{
    Guard guard;
    if (slot < 0 || slot >= MAX_SWITCHES || !s_store.switches[slot].used) {
        return false;
    }
    Stored &s = s_store.switches[slot];
    endpoint_t *ep = endpoint::get(s_node, s.endpoint);
    if (ep) {
        endpoint::destroy(s_node, ep);
    }
    ESP_LOGI(TAG, "Removed \"%s\"", s.name);
    memset(&s, 0, sizeof(s));
    if (s_last_slot == slot) {
        s_last_slot = -1;
    }
    save();
    return true;
}

bool test_press(int slot)
{
    Guard guard;
    if (slot < 0 || slot >= MAX_SWITCHES || !s_store.switches[slot].used) {
        return false;
    }
    send_press(s_store.switches[slot]);
    s_last_slot = slot;
    s_last_press_at = now_ms();
    s_press_count++;
    return true;
}

} // namespace gateway
