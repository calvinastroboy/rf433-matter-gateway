// SPDX-License-Identifier: LGPL-2.1-or-later
// Receiver adapted from rc-switch protocol timing and receive method.
// Upstream copyright (c) 2011 Suat Özgür and rc-switch contributors.
// https://github.com/sui77/rc-switch/blob/master/RCSwitch.cpp
// Adapted for ESP-IDF GPIO interrupts, FreeRTOS queues, fixed-code receive (2026-12-04).
// See repository LICENSES.md and LICENSES/LGPL-2.1-or-later.txt.

#include "rf_rx.h"

#include <driver/gpio.h>
#include <esp_attr.h>
#include <esp_timer.h>
#include <freertos/queue.h>
#include <freertos/task.h>

namespace rf_rx {

// Pulse lengths are multiples of a base pulse. A frame is: sync (high, low), then one
// (high, low) pair per bit. Same table and method as the rc-switch library.
struct Pulse {
    uint8_t high;
    uint8_t low;
};
struct Protocol {
    Pulse sync;
    Pulse zero;
    Pulse one;
};
static const Protocol PROTOCOLS[] = {
    {{1, 31}, {1, 3}, {3, 1}},  // 1: EV1527, PT2262
    {{1, 10}, {1, 2}, {2, 1}},  // 2
    {{30, 71}, {4, 11}, {9, 6}}, // 3
    {{1, 6}, {1, 3}, {3, 1}},   // 4
    {{6, 14}, {1, 2}, {2, 1}},  // 5
};
constexpr int PROTOCOL_COUNT = sizeof(PROTOCOLS) / sizeof(PROTOCOLS[0]);

constexpr int MAX_CHANGES = 67;          // sync + 32 bits
constexpr uint32_t SEPARATION_US = 4300; // a gap longer than this separates two frames
constexpr uint32_t SYNC_MATCH_US = 200;  // two gaps this close in length are the same remote repeating
constexpr int TOLERANCE_PERCENT = 60;
constexpr int MIN_BITS = 12;

static QueueHandle_t s_queue = nullptr;
static DRAM_ATTR uint32_t s_timings[MAX_CHANGES];
static DRAM_ATTR int s_change_count = 0;
static DRAM_ATTR int s_repeat_count = 0;
static DRAM_ATTR int64_t s_last_time = 0;
static DRAM_ATTR uint32_t s_edges = 0;

static inline uint32_t IRAM_ATTR diff(uint32_t a, uint32_t b) { return a > b ? a - b : b - a; }

static bool IRAM_ATTR decode(int index, int change_count, Frame *out)
{
    const Protocol &p = PROTOCOLS[index];
    uint32_t sync_pulses = p.sync.low > p.sync.high ? p.sync.low : p.sync.high;
    uint32_t delay = s_timings[0] / sync_pulses;
    uint32_t tolerance = delay * TOLERANCE_PERCENT / 100;
    uint64_t code = 0;
    int bits = 0;
    for (int i = 1; i < change_count - 1; i += 2) {
        code <<= 1;
        if (diff(s_timings[i], delay * p.zero.high) < tolerance && diff(s_timings[i + 1], delay * p.zero.low) < tolerance) {
            // zero
        } else if (diff(s_timings[i], delay * p.one.high) < tolerance &&
                   diff(s_timings[i + 1], delay * p.one.low) < tolerance) {
            code |= 1;
        } else {
            return false;
        }
        bits++;
    }
    if (bits < MIN_BITS) {
        return false;
    }
    out->protocol = (uint8_t)(index + 1);
    out->bits = (uint8_t)bits;
    out->code = code;
    return true;
}

static void IRAM_ATTR on_edge(void *)
{
    int64_t now = esp_timer_get_time();
    uint32_t duration = (uint32_t)(now - s_last_time);
    s_edges++;

    if (duration > SEPARATION_US) {
        // A long gap: the end of one frame. Two frames in a row with the same gap length
        // mean a remote is repeating its code, so the buffered frame is worth decoding.
        if (diff(duration, s_timings[0]) < SYNC_MATCH_US) {
            s_repeat_count++;
            if (s_repeat_count == 2) {
                Frame frame;
                for (int i = 0; i < PROTOCOL_COUNT; i++) {
                    if (decode(i, s_change_count, &frame)) {
                        BaseType_t woken = pdFALSE;
                        xQueueSendFromISR(s_queue, &frame, &woken);
                        if (woken) {
                            portYIELD_FROM_ISR();
                        }
                        break;
                    }
                }
                s_repeat_count = 0;
            }
        }
        s_change_count = 0;
    }
    if (s_change_count >= MAX_CHANGES) {
        s_change_count = 0;
        s_repeat_count = 0;
    }
    s_timings[s_change_count++] = duration;
    s_last_time = now;
}

void start()
{
    s_queue = xQueueCreate(16, sizeof(Frame));

    gpio_config_t io = {};
    io.pin_bit_mask = 1ULL << PIN_DATA;
    io.mode = GPIO_MODE_INPUT;
    io.intr_type = GPIO_INTR_ANYEDGE;
    gpio_config(&io);
    gpio_install_isr_service(0);
    gpio_isr_handler_add((gpio_num_t)PIN_DATA, on_edge, nullptr);
}

bool receive(Frame *frame, TickType_t ticks)
{
    if (!s_queue) { // receiver not started (no radio found)
        vTaskDelay(ticks);
        return false;
    }
    return xQueueReceive(s_queue, frame, ticks) == pdTRUE;
}

uint32_t edge_count() { return s_edges; }

} // namespace rf_rx
