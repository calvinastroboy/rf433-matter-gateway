# 韌體

RF433 Matter 閘道的韌體，以 ESP-IDF 與 [esp-matter](https://github.com/espressif/esp-matter) 寫成，目標晶片是 ESP32-C3（4 MB flash）。

目前尚無已驗證的預編譯 Release；請使用下方鎖定版本在備用測試板自行編譯。

## 架構

| 檔案 | 功能 |
|---|---|
| `main/app_main.cpp` | 啟動流程、Matter 節點、Wi-Fi 功率、BOOT 鍵恢復出廠設定 |
| `main/cc1101.cpp` | CC1101 驅動：433.92 MHz ASK/OOK 接收，解調後的資料從 GDO 腳輸出 |
| `main/rf_rx.cpp` | 433 解碼：把資料腳的脈衝解成（協定、碼） |
| `main/gateway.cpp` | 開關清單：學習、儲存，並把每個開關建成 Matter 橋接按鈕 |
| `main/web.cpp`、`main/index.html` | 管理網頁與 HTTP API |
| `partitions.csv` | 分割表：兩個 OTA 區，各 1.875 MB |
| `sdkconfig.defaults` | 專案設定 |

Matter 裝置結構：一個 Aggregator（橋接器）端點，底下每個開關是一個 Bridged Node 加 Generic Switch（只宣告 momentary switch，所以平台只會提供單按）。

## 編譯環境

- ESP-IDF **v5.5.x**（作者使用 5.5.6）
- esp-matter **1.6.1**（鎖定），由 ESP-IDF 元件管理器自動下載，不需要另外安裝
- 鎖定的相依版本記錄在 `dependencies.lock`

先依[官方文件](https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/get-started/)安裝 ESP-IDF 並啟用環境。

## 編譯與燒錄

```
cd firmware
idf.py set-target esp32c3
idf.py build
idf.py -p <序列埠> flash monitor
```

- 第一次編譯會下載並編譯整個 Matter 協定堆疊，需要比較久的時間。
- **Windows 路徑長度**：Matter 的原始碼路徑很深，專案放在太深的資料夾會編譯失敗。請把倉庫放在很短的路徑下（例如 `C:\r\`），並把編譯輸出也指到短路徑：`idf.py -B C:\b build`。
- 序列輸出走 ESP32-C3 內建的 USB（USB Serial/JTAG）。開機記錄裡會印出配對碼和管理網頁的網址。

## 產生發佈用的檔案

> 樣機驗收和第三方授權分發查核完成前，不應發布預編譯韌體。見 [發布驗收清單](../docs/release-checklist.md)。

編譯完成後，輸出目錄裡的 `rf433_matter_gateway.bin` 就是網頁更新用的檔案。要產生可從位址 `0x0` 一次燒錄的完整映像：

```
cd build
esptool --chip esp32c3 merge_bin -o rf433-matter-gateway-full.bin --flash_mode dio --flash_freq 80m --flash_size 4MB 0x0 bootloader/bootloader.bin 0x8000 partition_table/partition-table.bin 0x1d000 ota_data_initial.bin 0x20000 rf433_matter_gateway.bin
```

## 想修改的地方

- **腳位**：`main/cc1101.h` 與 `main/rf_rx.h`。
- **Wi-Fi 發射功率**：`main/app_main.cpp` 的 `WIFI_MAX_TX_POWER`。預設降到 8.5 dBm，因為 C3 SuperMini 在全功率下連線不穩定。
- **開關數量上限**：`main/gateway.h` 的 `MAX_SWITCHES`，同時要調整 `sdkconfig.defaults` 的 `CONFIG_ESP_MATTER_MAX_DYNAMIC_ENDPOINT_COUNT`。
- **433 協定**：`main/rf_rx.cpp` 的 `PROTOCOLS` 表。
- **版本號**：`CMakeLists.txt` 的 `PROJECT_VER`。

## Matter 憑證

韌體使用 esp-matter 預設的測試憑證與測試用 Vendor ID，沒有經過 CSA 認證，只適合個人使用與開發。要做成產品販售，需要自己的 Vendor ID、裝置憑證與 Matter 認證。
