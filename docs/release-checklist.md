# Release checklist / 發布驗收

- [x] KiCad, schematic, BOM, rev A/rev A1 Gerber and pin mapping; enclosure STL, STEP and source; assembly photos.
- [ ] Fresh checkout: run enclosure generator/verification using recorded dependency versions; compare dimensions and fit. Review rev A1 physical assembly and DRC exceptions (not a clean DRC pass).
- [ ] Scan all git history, archive contents and image/CAD/PDF metadata for private data and credentials; do not distribute device-specific credentials.
- [ ] Clean ESP-IDF 5.5.6 / locked esp-matter 1.6.1 build; record commit, log, partition/image checks and SHA-256 for initial-flash and OTA images.
- [ ] Complete dependency attribution/license obligations, including corresponding source and LGPL relink materials for static binaries. No prebuilt binary release before this review.
- [ ] On a spare ESP32-C3: first flash, boot, CC1101 detection, first admin setup, learn real EV1527 switches, duplicate rejection, test all 16 endpoints.
- [ ] Apple Home and Homey: record app/controller/version, real button event and automation, reboot persistence, Wi-Fi recovery, second controller, rename/delete, factory reset.
- [ ] OTA on the spare board: confirm preserved configuration, failure recovery and endpoint migration. No claims of compatibility without test.
- [ ] Publish only verified assets; label developer credentials, plain HTTP, fixed-code and lack of certification. If source-only beta, explicitly state binary release is pending.

Historical evidence is in hardware/README.md and docs/compatibility.md. Unchecked items are intentionally not claimed complete.
