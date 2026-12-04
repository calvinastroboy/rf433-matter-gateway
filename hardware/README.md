# 硬體：RF433-C3 rev A 轉接板

ESP32-C3 SuperMini 與 CC1101 433 MHz 模組之間的轉接板。板上沒有射頻走線，只是 2.54 mm 排座之間的數位連線加兩顆去耦電容。

![PCB 正面](images/pcb_3d_top.png)

## 規格

- 2 層 FR4，厚 1.6 mm，**29.0 × 25.0 mm**，無安裝孔。
- 全部是插件（THT）零件，手焊即可，所有零件都裝在正面。
- 設計規則：線寬 0.3 mm、間距 0.2 mm、via 0.6/0.3 mm，一般製板廠的標準製程都能做。
- 雙面 GND 鋪銅；ESP32 天線下方雙面留淨空區。
- CC1101 的電源來自 SuperMini 的 3V3，旁邊有 C1 10 µF 與 C2 100 nF。

## 檔案

| 檔案 | 說明 |
|---|---|
| `rf433-c3_revA1_gerber.zip` | **建議使用。** 可直接上傳製板廠的 Gerber 與鑽孔檔（rev A1） |
| `gerber_revA1/` | 上面 zip 的內容（銅層、阻焊、絲印、板框、鑽孔） |
| `rf433-c3_revA_gerber.zip`、`gerber/` | 作者實際打樣的原始版本（rev A），差異見下方 |
| `kicad/` | KiCad 9 專案（原理圖與 PCB） |
| `schematic.pdf` | 原理圖 |
| `images/` | 原理圖、PCB 正反面與 3D 渲染圖 |
| `BOM.csv` | 零件清單 |
| `pin_mapping.csv` | 腳位對照表 |
| `erc.rpt`、`drc.rpt` | KiCad 9.0.2 的檢查報告 |
| `LICENSE.txt` | CERN-OHL-P v2 授權全文 |
| `scripts/` | 當初生成原理圖與 PCB 的腳本，僅供參考（見下） |

## rev A 與 rev A1

兩個版本的**銅層、阻焊、板框、鑽孔完全相同**，只有絲印不同：

- **rev A**：作者實際打樣並驗證可用的版本。J3（CC1101 的座）的外框和 `<- CC1101 ANT` 字樣印在**背面**，與實際安裝面不符。
- **rev A1**：把 J3 的外框和天線方向標示 `CC1101 ANT ->` 改印在**正面**，和實際組裝一致。

新下單建議用 rev A1。用 rev A 做的板子同樣可以使用，組裝時忽略背面的絲印即可。

## 原理圖與 PCB

![原理圖](images/schematic.png)

| 正面 | 背面 |
|---|---|
| ![PCB 正面](images/pcb_top.png) | ![PCB 背面](images/pcb_bottom.png) |

## 檢查結果

以 KiCad 9.0.2 檢查 rev A1：

- **ERC**：0 錯誤、0 警告。
- **DRC**：0 未連線，原理圖與 PCB 一致。有 1 個錯誤與 1 個警告，都不影響製板：
  - C1 與 J3 的 courtyard（零件預留範圍）重疊 0.44 mm。實際組裝時兩者裝得上，見[組裝照片](../docs/images/assembled_powered.jpg)。
  - J3 的封裝與元件庫的原始封裝不一致，這是把它改到正面時造成的。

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

**所有零件都裝在正面，包括 CC1101 的 2×4 座（J3）。** CC1101 模組架在 SuperMini 上方，SMA 朝向印有 `433` 的板邊。

從正面看，J3 的 8 個孔就是標準排針的編號順序：靠 USB 那排是 1、2，往下依序是 3、4、5、6、7、8，奇數腳靠板邊。

這塊板子最初的設計檔把 J3 標在背面，實際組裝驗證後確認應該裝在正面（KiCad 的母座封裝編號本身是鏡像的，翻到背面後又鏡像一次，兩次抵消）。rev A1 已把標示更正，走線沒有變動。

## 下單前請確認

- **CC1101 模組的腳位排列**：2×4 的 CC1101 模組有不只一種腳位排列，訊號定義見上表。腳位定義不同的模組不能直接使用，上電前務必用電錶確認。
- **SuperMini 的尺寸**：兩排間距 15.24 mm。不同廠的板子在 pin 1 到 USB 端的距離上可能略有差異。
- **S3 SuperMini**：腳位表有對應欄位，但 S3 沒有實測過，韌體也只支援 C3。

## 關於 scripts/

`gen_pcb.py` 仍然是把 J3 放在背面的原始版本（rev A），沒有跟著 rev A1 更正。

這塊板子的原理圖和 PCB 是用 Python 腳本配合 KiCad 的 `pcbnew` 模組與 Freerouting 自動佈線產生的。腳本裡的路徑是 Linux 環境的寫法（`/usr/share/kicad`、`/tmp`），而且需要自行準備 Freerouting 的 jar 檔，搬到本倉庫後沒有重新跑過。要修改設計，直接用 KiCad 開 `kicad/` 裡的專案比較實際。
