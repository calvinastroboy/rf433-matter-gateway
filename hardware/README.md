# 硬體：RF433-C3 rev A 轉接板

ESP32-C3 SuperMini 與 CC1101 433 MHz 模組之間的轉接板。板上沒有射頻走線，只是 2.54 mm 排座之間的數位連線加兩顆去耦電容。

## 規格

- 2 層 FR4，厚 1.6 mm，**29.0 × 25.0 mm**，無安裝孔。
- 全部是插件（THT）零件，手焊即可。
- 設計規則：線寬 0.3 mm、間距 0.2 mm、via 0.6/0.3 mm，一般製板廠的標準製程都能做。
- 雙面 GND 鋪銅；ESP32 天線下方雙面留淨空區。
- 所有零件實際都裝在正面，見下方「J3 的安裝面」。
- CC1101 的電源來自 SuperMini 的 3V3，旁邊有 C1 10 µF 與 C2 100 nF。
- ERC 0 錯誤 0 警告；DRC 0 違規、0 未連接（見 `erc.rpt`、`drc.rpt`）。

## 檔案

| 檔案 | 說明 |
|---|---|
| `kicad/` | KiCad 9 專案（原理圖與 PCB） |
| `rf433-c3_revA_gerber.zip` | 可直接上傳製板廠的 Gerber 與鑽孔檔 |
| `gerber/` | 上面 zip 的內容（銅層、阻焊、絲印、板框、鑽孔） |
| `BOM.csv` | 零件清單 |
| `pin_mapping.csv` | 腳位對照表 |
| `scripts/` | 當初生成原理圖與 PCB 的腳本，僅供參考（見下） |

## 腳位

| 訊號 | CC1101 腳 | 座位 | C3 SuperMini | 備註 |
|---|---|---|---|---|
| GND | 1 | J2-2 | GND | |
| VCC 3V3 | 2 | J2-3 | 3V3 | |
| GDO0 | 3 | J1-3 | GPIO7 | 已接線，韌體 v1.0.1 未使用 |
| CSN | 4 | J2-8 | GPIO0 | |
| SCK | 5 | J2-4 | GPIO4 | |
| MOSI | 6 | J2-5 | GPIO3 | |
| MISO | 7 | J2-7 | GPIO1 | |
| GDO2 | 8 | J1-6 | GPIO10 | 接收資料 |

C3 避開了 GPIO2/8/9（strapping 與 LED）和 GPIO18/19（USB）。

## J3 的安裝面

KiCad 檔把 CC1101 的 2×4 座（J3）放在**背面**（B.Cu），背面絲印也標了 `<- CC1101 ANT`。但作者實際組裝並驗證可用的裝法，是把 J3 和其他零件一樣裝在**正面**，CC1101 模組架在 SuperMini 上方，SMA 朝向印有 `433` 的板邊。

通孔座裝在哪一面都插得進去，但模組從另一面插入時腳位順序會顛倒。作者使用的藍色 SMA 版 CC1101 模組要裝在正面才正確。設計檔暫時沒有修改，請依 [../docs/assembly.md](../docs/assembly.md) 組裝，並在上電前用電錶確認模組的 VCC 與 GND。

## 下單前請確認

- **CC1101 模組的腳位排列**：2×4 的 CC1101 模組有不只一種腳位排列，訊號定義見上表。不同模組可能需要裝在不同的面，上電前務必用電錶確認。
- **SuperMini 的尺寸**：兩排間距 15.24 mm。不同廠的板子在 pin 1 到 USB 端的距離上可能略有差異。
- **S3 SuperMini**：腳位表有對應欄位，但 S3 沒有實測過，韌體也只支援 C3。

## 關於 scripts/

這塊板子的原理圖和 PCB 是用 Python 腳本配合 KiCad 的 `pcbnew` 模組與 Freerouting 自動佈線產生的。腳本裡的路徑是 Linux 環境的寫法（`/usr/share/kicad`、`/tmp`），而且需要自行準備 Freerouting 的 jar 檔，搬到本倉庫後沒有重新跑過。要修改設計，直接用 KiCad 開 `kicad/` 裡的專案比較實際。
