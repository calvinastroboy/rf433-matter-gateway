# 授權 / Licences

本專案的不同部分使用不同授權。

| 部分 | 路徑 | 授權 | 全文 |
|---|---|---|---|
| 韌體 Firmware（RF 解碼器除外） | `firmware/` | Apache License 2.0 | [LICENSE](LICENSE) |
| RF 解碼器 / RF decoder | `firmware/main/rf_rx.cpp`, `rf_rx.h` | LGPL-2.1-or-later | [LGPL 2.1](LICENSES/LGPL-2.1-or-later.txt) |
| PCB 設計 Hardware | `hardware/` | CERN Open Hardware Licence Version 2 - Permissive (CERN-OHL-P-2.0) | [hardware/LICENSE.txt](hardware/LICENSE.txt) |
| 外殼與文件 Enclosure and docs | `enclosure/`、`docs/`、各 README | Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0) | <https://creativecommons.org/licenses/by-sa/4.0/legalcode> |

## 第三方元件 Third-party components

- 韌體編譯時會透過 ESP-IDF 元件管理器下載 [esp-matter](https://github.com/espressif/esp-matter)（Apache-2.0）及其相依元件，這些元件不包含在本倉庫內。
- 433 MHz 解碼參考 [rc-switch](https://github.com/sui77/rc-switch/blob/master/RCSwitch.cpp) 時序表與接收方法；原作者 Suat Özgür（© 2011）與 rc-switch 貢獻者，原授權 LGPL-2.1-or-later。保留原授權，解碼器明確標為 LGPL-2.1-or-later，其他自有韌體仍為 Apache-2.0。
- ESP-IDF、connectedhomeip 與其他鎖定依賴會編入映像。發布預編譯韌體前需完成各相依元件原授權／告知、對應原始碼與 LGPL 靜態連結所需重連結材料查核；目前尚未發布二進位檔。
