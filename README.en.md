# RF433 Matter Gateway

[繁體中文](README.md)

A small gateway that turns cheap 433 MHz wireless switches and remotes into Matter buttons. The hardware is an ESP32-C3 SuperMini plus a CC1101 module. The PCB, 3D-printed enclosure, firmware and flashing instructions are provided as source files.

![Assembled gateway](docs/images/assembled_powered.jpg)

![Enclosure](enclosure/previews/01_iso_assembled.png)

**Status: experimental source-only DIY beta. No verified firmware release yet.** Not a certified or security-critical product. See [English quick start](docs/quick-start.en.md), [compatibility](docs/compatibility.md), [security policy](SECURITY.md), and [release checklist](docs/release-checklist.md).

## What it does

- Receives 433.92 MHz fixed-code remotes (EV1527, PT2262 and other rc-switch compatible protocols).
- Each learned button appears in Matter as a wireless button under one bridge device, up to 16 buttons.
- Connects over Wi-Fi. Commissioning uses Bluetooth from your phone app, so there is no separate Wi-Fi setup.
- Built-in admin web page: learn, rename, test and remove switches, view the pairing code, upload firmware updates.

## Current limitations

- **Receive only**: it cannot control 433 MHz sockets or lights.
- **Single press only**: no double press or long press.
- **No rolling codes**: garage door and car remotes cannot be learned.
- **Not Matter certified**: it uses the public test credentials, so your app will warn about an uncertified accessory. Every device has the same pairing code; see the [usage guide](docs/usage.md).
- **Tested switches**: battery-free (self-powered) wireless switches using EV1527 encoding. Other fixed-code 433 MHz switches and remotes should work but have not been verified one by one.
- **Tested platforms**: Apple Home (with the [TerncyButtonManager](docs/usage.md#apple-家庭) app, public TestFlight beta) and Homey. Other Matter controllers should work but have not been verified one by one.
- **ESP32-C3 only**: the PCB has pin assignments for the S3 SuperMini, but the firmware targets the C3.

## Layout

| Folder | Contents |
|---|---|
| [hardware/](hardware/) | KiCad 9 project, Gerbers, BOM, pin mapping |
| [enclosure/](enclosure/) | Enclosure v1.3 STL and STEP files, generator scripts, print settings |
| [firmware/](firmware/) | Firmware source (ESP-IDF + esp-matter) |
| [docs/](docs/) | Assembly, flashing and usage guides (Traditional Chinese) |

## Quick start

1. Buy the parts in [hardware/BOM.csv](hardware/BOM.csv) and order the PCB with [hardware/rf433-c3_revA1_gerber.zip](hardware/rf433-c3_revA1_gerber.zip).
2. Print the enclosure: [enclosure/README.md](enclosure/README.md).
3. Assemble: [docs/assembly.md](docs/assembly.md).
4. Build from source following [firmware instructions](firmware/README.md) and flash a spare board. Verified binaries will appear in [Releases](https://github.com/calvinastroboy/rf433-matter-gateway/releases); none are currently published.
5. Commission it in your Matter app with the manual pairing code `3497-011-2332`, then open `http://<device ip>/` to set an admin password and learn your switches. See [docs/usage.md](docs/usage.md).

## Safety and regulations

- The device only receives on 433 MHz. Wi-Fi and Bluetooth come from the ESP32-C3 module; use a module that is legal where you live.
- This is a hobby project with no safety or radio certification. Use it at your own risk.
- The admin page is plain HTTP. Use it on a trusted local network only.

## Licences

- Firmware: Apache-2.0, except RF decoder (LGPL-2.1-or-later)
- PCB: CERN-OHL-P v2
- Enclosure and documentation: CC BY-SA 4.0

See [LICENSES.md](LICENSES.md).
