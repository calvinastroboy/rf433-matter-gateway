// The gateway's switch list: learning 433 remotes, storing them, and exposing each one as a
// Matter wireless button under the bridge. Every function here is safe to call from any task.
#pragma once

#include <cstddef>
#include <cstdint>

#include <esp_matter.h>

namespace gateway {

constexpr int MAX_SWITCHES = 16;
constexpr size_t NAME_SIZE = 33; // 32 bytes of UTF-8 + terminator (the Matter node label limit)

struct SwitchInfo {
    bool used;
    uint8_t protocol;
    uint16_t endpoint;
    uint64_t code;
    char name[NAME_SIZE];
};

enum class Level : uint8_t { Idle, Progress, Success, Warning, Error };

struct LearnInfo {
    bool active;
    Level level;
    uint32_t remaining_ms;
    char message[200];
};

struct Activity {
    int last_slot;              // -1 if no learned switch was pressed since boot
    int64_t last_press_age_ms;
    uint32_t press_count;
    char unknown[40];           // most recent signal that matches no switch, "" if none
    int64_t unknown_age_ms;
    int unknown_frames;
};

// Loads the stored switches and creates the bridge endpoint. Call before esp_matter::start().
bool init(esp_matter::node_t *node);

// Call once esp_matter::start() has succeeded: restores the stored switches as Matter buttons.
void set_started();

// Receives 433 frames forever; run it in its own task.
void run();

void snapshot(SwitchInfo switches[MAX_SWITCHES], LearnInfo *learn, Activity *activity);

// Starts learning a new switch that will be stored under `name`. Returns false with a reason in
// `error` when it cannot start (list full, empty name).
bool start_learn(const char *name, const char **error);
void cancel_learn();

bool rename_switch(int slot, const char *name);
bool remove_switch(int slot);
// Sends the same Matter events a real press would.
bool test_press(int slot);

} // namespace gateway
