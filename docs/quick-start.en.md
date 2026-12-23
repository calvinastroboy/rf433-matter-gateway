# Quick start (English)

**Hardware.** Use the BOM and rev A1 Gerber ZIP in hardware/. Assemble an ESP32-C3 SuperMini (4 MB) and EBYTE E07-M1101D-SMA (433 MHz / 26 MHz crystal / 2×4 pins / SMA). Use the tall 2×4 J3 socket and v1.3 enclosure STL. All components mount on the front; ignore the rear J3 silkscreen on rev A. Check 3V3-to-GND for shorts, and verify the radio module VCC and GND pin continuity against the board before applying power. Similar-looking radio modules may have different pinouts. See [assembly photos and pinout](assembly.md).

**Firmware.** No verified downloadable binary yet. Build with ESP-IDF 5.5.6 and the checked-in dependency lock (esp-matter 1.6.1) following [firmware instructions](../firmware/README.md). Use a spare C3 test board. Flash erasure removes settings. See [flashing guide](flashing.md).

**Commission.** With Bluetooth and 2.4 GHz Wi-Fi available on your phone, use the Matter controller's Add Accessory flow and the public development code in [usage.md](usage.md). This is an uncertified test device. Find hostname rf433-gateway in the router or USB serial log. Open the local admin UI and set a strong unique password. Do not expose the interface to the Internet.

**Learn a button.** Enter a name and start learning; press the same fixed-code remote button twice (repeat if prompted). Test, rename or remove it in the admin page. Each learned button is a momentary action in the Matter controller; configure a button-pressed automation. No transmission, long press or double press.

**Reset/recovery.** A factory reset erases Wi-Fi, all learned buttons, Matter controllers and admin password; remove stale devices from the controllers. For details see [usage](usage.md), [compatibility](compatibility.md) and [security](../SECURITY.md).
