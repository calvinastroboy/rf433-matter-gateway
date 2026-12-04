# 授權 / Licences

本專案的不同部分使用不同授權。

| 部分 | 路徑 | 授權 | 全文 |
|---|---|---|---|
| 韌體 Firmware | `firmware/` | Apache License 2.0 | [LICENSE](LICENSE) |
| PCB 設計 Hardware | `hardware/` | CERN Open Hardware Licence Version 2 - Permissive (CERN-OHL-P-2.0) | [hardware/LICENSE.txt](hardware/LICENSE.txt) |
| 外殼與文件 Enclosure and docs | `enclosure/`、`docs/`、各 README | Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0) | <https://creativecommons.org/licenses/by-sa/4.0/legalcode> |

## 第三方元件 Third-party components

- 韌體編譯時會透過 ESP-IDF 元件管理器下載 [esp-matter](https://github.com/espressif/esp-matter)（Apache-2.0）及其相依元件，這些元件不包含在本倉庫內。
- 433 MHz 解碼使用與 [rc-switch](https://github.com/sui77/rc-switch) 相同的協定時序表與判斷方法。
- 預編譯韌體內含 ESP-IDF（Apache-2.0）與 connectedhomeip（Apache-2.0）的程式碼。
