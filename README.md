# RF433 Matter 閘道

[English](README.en.md)

把便宜的 433 MHz 無線開關／遙控器變成 Matter 按鈕的小閘道。硬體是 ESP32-C3 SuperMini 加 CC1101 模組，PCB、3D 列印外殼、韌體和燒錄方法均提供原始資料。

![組裝完成的成品](docs/images/assembled_powered.jpg)

![外殼組合圖](enclosure/previews/01_iso_assembled.png)

**狀態：DIY Beta 原始碼，尚無已驗證的韌體 Release。** 未認證，不是安全設備。詳見 [相容性](docs/compatibility.md)、[安全政策](SECURITY.md) 與 [驗收清單](docs/release-checklist.md)。

## 它能做什麼

- 接收 433.92 MHz 固定碼遙控訊號（EV1527、PT2262 等 rc-switch 相容協定）。
- 每個學到的按鍵在 Matter 裡是一個「無線按鈕」，掛在同一個橋接裝置底下，最多 16 個。
- 透過 Wi-Fi 連線，用手機 App 以藍牙完成 Matter 配對，不需要另外設定 Wi-Fi。
- 內建網頁管理介面：學習、改名、測試、刪除開關，查看配對碼，上傳更新韌體。

## 目前的限制

- **只接收，不發射**：不能用它去控制 433 插座或燈。
- **只有單按**：每個按鍵只回報「按下」，沒有雙擊和長按。
- **不支援滾動碼**：車庫門、汽車鑰匙這類遙控器學不起來。
- **未經 Matter 認證**：使用公開的測試憑證，配對時 App 會顯示「未認證的配件」，需要手動確認。每台裝置的配對碼都相同，見[使用說明](docs/usage.md)。
- **已測試的開關**：EV1527 編碼的免電池（自發電）無線開關。其他固定碼的 433 MHz 開關與遙控器理論上可用，但作者尚未逐一驗證。
- **已測試的平台**：Apple 家庭（搭配 [TerncyButtonManager](docs/usage.md#apple-家庭)）與 Homey。其他 Matter 平台理論上可用，但作者尚未逐一驗證。
- **只支援 ESP32-C3**：PCB 預留了 S3 SuperMini 的腳位，但韌體目前只針對 C3。

## 目錄

| 目錄 | 內容 |
|---|---|
| [hardware/](hardware/) | KiCad 9 專案、Gerber、BOM、腳位表 |
| [enclosure/](enclosure/) | 外殼 v1.3 的 STL、STEP、生成腳本與列印參數 |
| [firmware/](firmware/) | 韌體原始碼（ESP-IDF + esp-matter） |
| [docs/](docs/) | 組裝、燒錄、使用說明 |

## 快速開始

1. **備料與製板**：依 [hardware/BOM.csv](hardware/BOM.csv) 買零件，把 [hardware/rf433-c3_revA1_gerber.zip](hardware/rf433-c3_revA1_gerber.zip) 上傳到製板廠。細節見 [hardware/README.md](hardware/README.md)。
2. **列印外殼**：見 [enclosure/README.md](enclosure/README.md)。
3. **組裝**：見 [docs/assembly.md](docs/assembly.md)。
4. **燒錄韌體**：目前先依 [firmware/README.md](firmware/README.md) 自行編譯測試。已驗證的 full.bin 與 ota.bin 將於 [Releases](https://github.com/calvinastroboy/rf433-matter-gateway/releases) 提供。
5. **配對與加入開關**：見 [docs/usage.md](docs/usage.md)。

## 法規與安全

- 本裝置只接收 433 MHz，不發射。Wi-Fi 與藍牙由 ESP32-C3 模組提供，請使用符合當地法規的模組。
- 這是業餘專案，沒有經過任何安規或無線電認證，請自行承擔使用風險。
- 管理網頁使用未加密的 HTTP，請只在信任的區域網路內使用。

## 授權

- 韌體：Apache-2.0；RF 解碼器 LGPL-2.1-or-later
- PCB：CERN-OHL-P v2
- 外殼與文件：CC BY-SA 4.0

詳見 [LICENSES.md](LICENSES.md)。
