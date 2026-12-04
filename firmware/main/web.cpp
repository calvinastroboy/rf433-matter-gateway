#include "web.h"

#include <cinttypes>
#include <cstdio>
#include <cstring>

#include <cJSON.h>
#include <esp_app_desc.h>
#include <esp_http_server.h>
#include <esp_log.h>
#include <esp_netif.h>
#include <esp_ota_ops.h>
#include <esp_random.h>
#include <esp_system.h>
#include <esp_timer.h>
#include <esp_wifi.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <mbedtls/sha256.h>
#include <nvs.h>

#include <esp_matter.h>
#include <app/server/CommissioningWindowManager.h>
#include <app/server/Server.h>
#include <setup_payload/OnboardingCodesUtil.h>

#include "cc1101.h"
#include "gateway.h"
#include "rf_rx.h"

namespace web {

static const char *TAG = "web";

extern const char index_html_start[] asm("_binary_index_html_start");
extern const char index_html_end[] asm("_binary_index_html_end");

constexpr size_t MAX_BODY = 512;
constexpr size_t MIN_PASSWORD = 6;

// ---------- admin password ----------

struct PasswordRecord {
    uint8_t salt[16];
    uint8_t hash[32];
};

static bool s_has_password = false;
static PasswordRecord s_password = {};
static char s_token[33] = ""; // session token, empty until a password is set

static void new_token();

static void hash_password(const uint8_t salt[16], const char *password, uint8_t out[32])
{
    mbedtls_sha256_context ctx;
    mbedtls_sha256_init(&ctx);
    mbedtls_sha256_starts(&ctx, 0);
    mbedtls_sha256_update(&ctx, salt, 16);
    mbedtls_sha256_update(&ctx, (const uint8_t *)password, strlen(password));
    mbedtls_sha256_finish(&ctx, out);
    mbedtls_sha256_free(&ctx);
}

static void load_password()
{
    nvs_handle_t h;
    size_t size = sizeof(s_password);
    if (nvs_open("rf433", NVS_READONLY, &h) == ESP_OK) {
        s_has_password = nvs_get_blob(h, "admin", &s_password, &size) == ESP_OK && size == sizeof(s_password);
        nvs_close(h);
    }
    if (s_has_password) {
        new_token();
    }
}

static bool store_password(const char *password)
{
    PasswordRecord record;
    esp_fill_random(record.salt, sizeof(record.salt));
    hash_password(record.salt, password, record.hash);
    nvs_handle_t h;
    if (nvs_open("rf433", NVS_READWRITE, &h) != ESP_OK) {
        return false;
    }
    bool ok = nvs_set_blob(h, "admin", &record, sizeof(record)) == ESP_OK && nvs_commit(h) == ESP_OK;
    nvs_close(h);
    if (ok) {
        s_password = record;
        s_has_password = true;
    }
    return ok;
}

static bool check_password(const char *password)
{
    if (!s_has_password) {
        return false;
    }
    uint8_t hash[32];
    hash_password(s_password.salt, password, hash);
    uint8_t diff = 0;
    for (int i = 0; i < 32; i++) {
        diff |= hash[i] ^ s_password.hash[i];
    }
    return diff == 0;
}

// The session token is derived from the stored password record, so a browser stays logged in
// across restarts and every browser is logged out when the password changes.
static void new_token()
{
    static const char purpose[] = "rf433-session";
    uint8_t digest[32];
    mbedtls_sha256_context ctx;
    mbedtls_sha256_init(&ctx);
    mbedtls_sha256_starts(&ctx, 0);
    mbedtls_sha256_update(&ctx, (const uint8_t *)&s_password, sizeof(s_password));
    mbedtls_sha256_update(&ctx, (const uint8_t *)purpose, sizeof(purpose));
    mbedtls_sha256_finish(&ctx, digest);
    mbedtls_sha256_free(&ctx);
    for (int i = 0; i < 16; i++) {
        snprintf(s_token + 2 * i, 3, "%02x", digest[i]);
    }
}

static bool authorized(httpd_req_t *req)
{
    char token[40];
    if (s_token[0] == 0 || httpd_req_get_hdr_value_str(req, "X-Auth", token, sizeof(token)) != ESP_OK) {
        return false;
    }
    return strcmp(token, s_token) == 0;
}

// ---------- request / response helpers ----------

static esp_err_t send_json(httpd_req_t *req, cJSON *json, const char *status = "200 OK")
{
    char *text = cJSON_PrintUnformatted(json);
    cJSON_Delete(json);
    httpd_resp_set_status(req, status);
    httpd_resp_set_type(req, "application/json");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    esp_err_t err = httpd_resp_sendstr(req, text ? text : "{}");
    cJSON_free(text);
    return err;
}

static esp_err_t send_result(httpd_req_t *req, bool ok, const char *error = nullptr, const char *status = nullptr)
{
    cJSON *json = cJSON_CreateObject();
    cJSON_AddBoolToObject(json, "ok", ok);
    if (error) {
        cJSON_AddStringToObject(json, "error", error);
    }
    return send_json(req, json, status ? status : (ok ? "200 OK" : "400 Bad Request"));
}

static esp_err_t deny(httpd_req_t *req) { return send_result(req, false, "請先登入。", "401 Unauthorized"); }

// Reads a small JSON body. Returns nullptr (after answering the request) if it is missing or invalid.
static cJSON *read_json(httpd_req_t *req)
{
    char body[MAX_BODY + 1];
    if (req->content_len == 0 || req->content_len > MAX_BODY) {
        send_result(req, false, "請求內容無效。");
        return nullptr;
    }
    size_t got = 0;
    while (got < req->content_len) {
        int n = httpd_req_recv(req, body + got, req->content_len - got);
        if (n <= 0) {
            send_result(req, false, "請求內容無效。");
            return nullptr;
        }
        got += n;
    }
    body[got] = 0;
    cJSON *json = cJSON_Parse(body);
    if (!json) {
        send_result(req, false, "請求內容無效。");
    }
    return json;
}

static const char *json_string(cJSON *json, const char *key)
{
    cJSON *item = cJSON_GetObjectItem(json, key);
    return cJSON_IsString(item) ? item->valuestring : "";
}

static int json_int(cJSON *json, const char *key, int fallback)
{
    cJSON *item = cJSON_GetObjectItem(json, key);
    return cJSON_IsNumber(item) ? item->valueint : fallback;
}

// ---------- handlers ----------

static esp_err_t handle_index(httpd_req_t *req)
{
    httpd_resp_set_type(req, "text/html; charset=utf-8");
    httpd_resp_set_hdr(req, "Cache-Control", "no-cache");
    return httpd_resp_send(req, index_html_start, index_html_end - index_html_start - 1);
}

static esp_err_t handle_info(httpd_req_t *req)
{
    cJSON *json = cJSON_CreateObject();
    cJSON_AddBoolToObject(json, "setup", !s_has_password);
    cJSON_AddBoolToObject(json, "authorized", authorized(req));
    cJSON_AddStringToObject(json, "version", esp_app_get_description()->version);
    return send_json(req, json);
}

// First visit: choose the admin password. Only possible while none is set.
static esp_err_t handle_setup(httpd_req_t *req)
{
    cJSON *body = read_json(req);
    if (!body) {
        return ESP_OK;
    }
    const char *password = json_string(body, "password");
    esp_err_t err;
    if (s_has_password) {
        err = send_result(req, false, "管理密碼已經設定過了。");
    } else if (strlen(password) < MIN_PASSWORD || strlen(password) > 64) {
        err = send_result(req, false, "密碼長度需為 6 到 64 個字元。");
    } else if (!store_password(password)) {
        err = send_result(req, false, "密碼儲存失敗。", "500 Internal Server Error");
    } else {
        new_token();
        cJSON *json = cJSON_CreateObject();
        cJSON_AddBoolToObject(json, "ok", true);
        cJSON_AddStringToObject(json, "token", s_token);
        err = send_json(req, json);
    }
    cJSON_Delete(body);
    return err;
}

static esp_err_t handle_login(httpd_req_t *req)
{
    cJSON *body = read_json(req);
    if (!body) {
        return ESP_OK;
    }
    esp_err_t err;
    if (check_password(json_string(body, "password"))) {
        cJSON *json = cJSON_CreateObject();
        cJSON_AddBoolToObject(json, "ok", true);
        cJSON_AddStringToObject(json, "token", s_token);
        err = send_json(req, json);
    } else {
        vTaskDelay(pdMS_TO_TICKS(1000)); // slow down guessing
        err = send_result(req, false, "密碼不正確。", "401 Unauthorized");
    }
    cJSON_Delete(body);
    return err;
}

static esp_err_t handle_password(httpd_req_t *req)
{
    if (!authorized(req)) {
        return deny(req);
    }
    cJSON *body = read_json(req);
    if (!body) {
        return ESP_OK;
    }
    const char *next = json_string(body, "new");
    esp_err_t err;
    if (!check_password(json_string(body, "old"))) {
        err = send_result(req, false, "目前的密碼不正確。");
    } else if (strlen(next) < MIN_PASSWORD || strlen(next) > 64) {
        err = send_result(req, false, "新密碼長度需為 6 到 64 個字元。");
    } else if (!store_password(next)) {
        err = send_result(req, false, "密碼儲存失敗。", "500 Internal Server Error");
    } else {
        new_token(); // the token follows the password, so other browsers have to log in again
        cJSON *json = cJSON_CreateObject();
        cJSON_AddBoolToObject(json, "ok", true);
        cJSON_AddStringToObject(json, "token", s_token);
        err = send_json(req, json);
    }
    cJSON_Delete(body);
    return err;
}

static esp_err_t handle_state(httpd_req_t *req)
{
    if (!authorized(req)) {
        return deny(req);
    }
    static gateway::SwitchInfo switches[gateway::MAX_SWITCHES];
    gateway::LearnInfo learn;
    gateway::Activity activity;
    gateway::snapshot(switches, &learn, &activity);

    cJSON *json = cJSON_CreateObject();
    cJSON *list = cJSON_AddArrayToObject(json, "switches");
    for (int i = 0; i < gateway::MAX_SWITCHES; i++) {
        if (!switches[i].used) {
            continue;
        }
        char code[32];
        snprintf(code, sizeof(code), "P%u 0x%" PRIX64, (unsigned)switches[i].protocol, switches[i].code);
        cJSON *item = cJSON_CreateObject();
        cJSON_AddNumberToObject(item, "id", i);
        cJSON_AddStringToObject(item, "name", switches[i].name);
        cJSON_AddStringToObject(item, "code", code);
        cJSON_AddNumberToObject(item, "endpoint", switches[i].endpoint);
        cJSON_AddItemToArray(list, item);
    }
    cJSON_AddNumberToObject(json, "max", gateway::MAX_SWITCHES);

    cJSON *l = cJSON_AddObjectToObject(json, "learn");
    cJSON_AddBoolToObject(l, "active", learn.active);
    cJSON_AddNumberToObject(l, "level", (int)learn.level);
    cJSON_AddNumberToObject(l, "remaining", learn.remaining_ms / 1000);
    cJSON_AddStringToObject(l, "message", learn.message);

    cJSON *a = cJSON_AddObjectToObject(json, "activity");
    cJSON_AddNumberToObject(a, "last", activity.last_slot);
    cJSON_AddNumberToObject(a, "last_age", (double)(activity.last_press_age_ms / 1000));
    cJSON_AddNumberToObject(a, "presses", activity.press_count);
    cJSON_AddStringToObject(a, "unknown", activity.unknown);
    cJSON_AddNumberToObject(a, "unknown_age", (double)(activity.unknown_age_ms / 1000));
    cJSON_AddNumberToObject(a, "unknown_frames", activity.unknown_frames);

    cJSON *m = cJSON_AddObjectToObject(json, "matter");
    {
        esp_matter::lock::ScopedChipStackLock lock(portMAX_DELAY);
        char buffer[128];
        chip::MutableCharSpan manual(buffer);
        chip::RendezvousInformationFlags flags(chip::RendezvousInformationFlag::kBLE);
        if (GetManualPairingCode(manual, flags) == CHIP_NO_ERROR) {
            cJSON_AddStringToObject(m, "manual", buffer);
        }
        chip::MutableCharSpan qr(buffer);
        if (GetQRCode(qr, flags) == CHIP_NO_ERROR) {
            cJSON_AddStringToObject(m, "qr", buffer);
        }
        chip::Server &server = chip::Server::GetInstance();
        cJSON_AddNumberToObject(m, "controllers", server.GetFabricTable().FabricCount());
        cJSON_AddBoolToObject(m, "window", server.GetCommissioningWindowManager().IsCommissioningWindowOpen());
    }

    cJSON *s = cJSON_AddObjectToObject(json, "system");
    cJSON_AddStringToObject(s, "version", esp_app_get_description()->version);
    cJSON_AddNumberToObject(s, "uptime", (double)(esp_timer_get_time() / 1000000));
    cJSON_AddNumberToObject(s, "reset_reason", esp_reset_reason());
    cJSON_AddNumberToObject(s, "heap", esp_get_free_heap_size());
    cJSON_AddNumberToObject(s, "heap_min", esp_get_minimum_free_heap_size());
    cJSON_AddBoolToObject(s, "radio", cc1101::ok());
    cJSON_AddNumberToObject(s, "radio_rssi", cc1101::rssi_dbm());
    cJSON_AddNumberToObject(s, "radio_edges", rf_rx::edge_count());
    wifi_ap_record_t ap;
    if (esp_wifi_sta_get_ap_info(&ap) == ESP_OK) {
        cJSON_AddStringToObject(s, "wifi", (const char *)ap.ssid);
        cJSON_AddNumberToObject(s, "wifi_rssi", ap.rssi);
    }
    return send_json(req, json);
}

static esp_err_t handle_learn(httpd_req_t *req)
{
    if (!authorized(req)) {
        return deny(req);
    }
    cJSON *body = read_json(req);
    if (!body) {
        return ESP_OK;
    }
    const char *error = nullptr;
    bool ok = gateway::start_learn(json_string(body, "name"), &error);
    cJSON_Delete(body);
    return send_result(req, ok, error);
}

static esp_err_t handle_learn_cancel(httpd_req_t *req)
{
    if (!authorized(req)) {
        return deny(req);
    }
    gateway::cancel_learn();
    return send_result(req, true);
}

static esp_err_t handle_switch(httpd_req_t *req)
{
    if (!authorized(req)) {
        return deny(req);
    }
    cJSON *body = read_json(req);
    if (!body) {
        return ESP_OK;
    }
    int id = json_int(body, "id", -1);
    const char *action = json_string(body, "action");
    bool ok = false;
    if (strcmp(action, "rename") == 0) {
        ok = gateway::rename_switch(id, json_string(body, "name"));
    } else if (strcmp(action, "remove") == 0) {
        ok = gateway::remove_switch(id);
    } else if (strcmp(action, "test") == 0) {
        ok = gateway::test_press(id);
    }
    cJSON_Delete(body);
    return send_result(req, ok, ok ? nullptr : "操作失敗，請重新整理頁面後再試。");
}

// Reopens Matter pairing with the setup code for 15 minutes, to add another controller over the network.
static esp_err_t handle_pairing(httpd_req_t *req)
{
    if (!authorized(req)) {
        return deny(req);
    }
    esp_matter::lock::ScopedChipStackLock lock(portMAX_DELAY);
    auto &manager = chip::Server::GetInstance().GetCommissioningWindowManager();
    if (manager.IsCommissioningWindowOpen()) {
        return send_result(req, true);
    }
    CHIP_ERROR err = manager.OpenBasicCommissioningWindow(chip::System::Clock::Seconds32(900));
    return send_result(req, err == CHIP_NO_ERROR, err == CHIP_NO_ERROR ? nullptr : "無法開啟配對模式。");
}

static void restart_task(void *)
{
    vTaskDelay(pdMS_TO_TICKS(800));
    esp_restart();
}

static void factory_reset_task(void *)
{
    vTaskDelay(pdMS_TO_TICKS(800));
    esp_matter::factory_reset();
    vTaskDelete(nullptr);
}

static esp_err_t handle_restart(httpd_req_t *req)
{
    if (!authorized(req)) {
        return deny(req);
    }
    xTaskCreate(restart_task, "restart", 2048, nullptr, 5, nullptr);
    return send_result(req, true);
}

// Erases everything: Matter pairings, Wi-Fi, the switch list and the admin password.
static esp_err_t handle_factory_reset(httpd_req_t *req)
{
    if (!authorized(req)) {
        return deny(req);
    }
    xTaskCreate(factory_reset_task, "factory", 4096, nullptr, 5, nullptr);
    return send_result(req, true);
}

// Firmware update: the request body is the raw .bin file.
static esp_err_t handle_update(httpd_req_t *req)
{
    if (!authorized(req)) {
        return deny(req);
    }
    const esp_partition_t *target = esp_ota_get_next_update_partition(nullptr);
    if (!target || req->content_len == 0 || req->content_len > target->size) {
        return send_result(req, false, "韌體檔案大小不正確。");
    }
    esp_ota_handle_t ota = 0;
    if (esp_ota_begin(target, OTA_WITH_SEQUENTIAL_WRITES, &ota) != ESP_OK) {
        return send_result(req, false, "無法開始更新。", "500 Internal Server Error");
    }
    static char chunk[2048];
    size_t remaining = req->content_len;
    bool failed = false;
    while (remaining > 0 && !failed) {
        int n = httpd_req_recv(req, chunk, remaining < sizeof(chunk) ? remaining : sizeof(chunk));
        if (n == HTTPD_SOCK_ERR_TIMEOUT) {
            continue;
        }
        if (n <= 0 || esp_ota_write(ota, chunk, n) != ESP_OK) {
            failed = true;
            break;
        }
        remaining -= n;
    }
    if (failed) {
        esp_ota_abort(ota);
        return send_result(req, false, "上傳中斷或寫入失敗，韌體沒有變更。");
    }
    if (esp_ota_end(ota) != ESP_OK) {
        return send_result(req, false, "這不是有效的韌體檔案，韌體沒有變更。");
    }
    if (esp_ota_set_boot_partition(target) != ESP_OK) {
        return send_result(req, false, "無法切換到新韌體。", "500 Internal Server Error");
    }
    ESP_LOGI(TAG, "Firmware updated, restarting");
    xTaskCreate(restart_task, "restart", 2048, nullptr, 5, nullptr);
    return send_result(req, true);
}

static void add(httpd_handle_t server, const char *uri, httpd_method_t method, esp_err_t (*handler)(httpd_req_t *))
{
    httpd_uri_t route = {};
    route.uri = uri;
    route.method = method;
    route.handler = handler;
    httpd_register_uri_handler(server, &route);
}

void start()
{
    load_password();

    httpd_config_t config = HTTPD_DEFAULT_CONFIG();
    config.stack_size = 8192;
    config.max_uri_handlers = 16;
    config.max_open_sockets = 4;
    config.lru_purge_enable = true;
    httpd_handle_t server = nullptr;
    if (httpd_start(&server, &config) != ESP_OK) {
        ESP_LOGE(TAG, "Could not start the web server");
        return;
    }
    add(server, "/", HTTP_GET, handle_index);
    add(server, "/api/info", HTTP_GET, handle_info);
    add(server, "/api/setup", HTTP_POST, handle_setup);
    add(server, "/api/login", HTTP_POST, handle_login);
    add(server, "/api/password", HTTP_POST, handle_password);
    add(server, "/api/state", HTTP_GET, handle_state);
    add(server, "/api/learn", HTTP_POST, handle_learn);
    add(server, "/api/learn/cancel", HTTP_POST, handle_learn_cancel);
    add(server, "/api/switch", HTTP_POST, handle_switch);
    add(server, "/api/pairing", HTTP_POST, handle_pairing);
    add(server, "/api/restart", HTTP_POST, handle_restart);
    add(server, "/api/factory-reset", HTTP_POST, handle_factory_reset);
    add(server, "/api/update", HTTP_POST, handle_update);
    ESP_LOGI(TAG, "Web admin page started on port 80");
}

} // namespace web
