# Compatibility / 相容性

| Device / platform | Evidence |
|---|---|
| ESP32-C3 SuperMini (4 MB) + EBYTE E07-M1101D-SMA | Author-reported working hardware |
| EV1527 battery-free switches | Author-reported tested |
| PT2262 and other supported fixed-code protocols | Decoder support; individual models not verified |
| Apple Home + TerncyButtonManager, Homey | Author-reported tested; detailed versions and logs not recorded |
| Home Assistant Matter, Google Home, Alexa, SmartThings | Not independently verified |
| ESP32-S3, rolling codes, transmit, double/long press | Not supported by current firmware |

Up to 16 learned momentary buttons. Receive-only; no actuator control. Shared developer credentials; platform policy may change. Not for security-critical use. rev A was assembled by the author; rev A1 silkscreen correction is documented in hardware/README.md. No new hardware test is claimed.
