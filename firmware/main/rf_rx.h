// SPDX-License-Identifier: LGPL-2.1-or-later
// Interface for the receiver; see rf_rx.cpp and repository LICENSES.md.
// 433 MHz remote decoder: turns the CC1101's demodulated data pin into (protocol, code) frames.
#pragma once

#include <cstdint>

#include <freertos/FreeRTOS.h>

namespace rf_rx {

constexpr int PIN_DATA = 10;

struct Frame {
    uint8_t protocol; // 1-based index into the protocol table (1 = EV1527 / PT2262)
    uint8_t bits;
    uint64_t code;
};

// Starts listening on the data pin.
void start();

// Waits up to `ticks` for the next decoded frame. Returns false on timeout.
bool receive(Frame *frame, TickType_t ticks);

// Edges seen on the data pin since boot (diagnostic: shows the receiver is alive).
uint32_t edge_count();

} // namespace rf_rx
