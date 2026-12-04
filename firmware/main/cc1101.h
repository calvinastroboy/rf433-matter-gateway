// Minimal CC1101 driver: 433.92 MHz ASK/OOK receive, demodulated data on the GDO pins.
#pragma once

#include <cstdint>

namespace cc1101 {

// Board wiring (RF433-C3 rev A carrier board, ESP32-C3 SuperMini).
constexpr int PIN_CLK = 4;
constexpr int PIN_MISO = 1;
constexpr int PIN_MOSI = 3;
constexpr int PIN_CS = 0;

// Resets and configures the chip, then puts it in receive mode. Returns false if no chip answers.
bool init();

// True once init() found and configured the chip.
bool ok();

// PARTNUM << 8 | VERSION as read from the chip (0x0014 on a genuine CC1101).
uint16_t chip_id();

// Current received signal strength in dBm.
int rssi_dbm();

} // namespace cc1101
