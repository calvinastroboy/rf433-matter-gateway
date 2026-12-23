# 燒錄韌體

> 目前為 DIY Beta 原始碼版本，無已驗證的預編譯 Release。請先依 [firmware/README.md](../firmware/README.md) 在備用板自行編譯；以下檔名為後續發布格式，並非現有下載檔。

## 需要準備

- 組裝好的閘道，或至少一塊 ESP32-C3 SuperMini
- 可以傳輸資料的 USB-C 線（只能充電的線不行）
- 從 Releases 下載的韌體檔

Releases 裡有兩個檔案：

| 檔案 | 用途 |
|---|---|
| `rf433-matter-gateway-vX.Y.Z-full.bin` | 第一次燒錄用，從位址 `0x0` 寫入 |
| `rf433-matter-gateway-vX.Y.Z-ota.bin` | 已經在運作的閘道，從管理網頁更新用 |

## 方法一：用瀏覽器燒錄（不用裝軟體）

需要電腦版的 Chrome 或 Edge。

1. 用 USB 線把板子接上電腦。
2. 開啟樂鑫的網頁燒錄工具：<https://espressif.github.io/esptool-js/>
3. 按 **Connect**，在跳出的視窗選擇板子的序列埠（名稱通常含有「USB JTAG/serial」）。
4. 第一次燒錄，或想清掉舊設定時，先按 **Erase Flash**。
5. 在 Flash Address 填 `0x0`，選擇 `...-full.bin`，按 **Program**。
6. 完成後拔掉 USB 再插回去，讓板子重新開機。

## 方法二：用 esptool

需要先安裝 Python，然後安裝 esptool：

```
pip install esptool
```

清除並燒錄（把 `COM5` 換成你的序列埠；macOS／Linux 上是 `/dev/tty.usbmodem...` 或 `/dev/ttyACM0`）：

```
esptool --chip esp32c3 -p COM5 erase_flash
```

```
esptool --chip esp32c3 -p COM5 write_flash 0x0 rf433-matter-gateway-vX.Y.Z-full.bin
```

## 連不上的時候

- **找不到序列埠**：換一條 USB 線，確認是資料線。Windows 10 以上不需要另外裝驅動。
- **連線逾時**：手動進入下載模式。按住板子上的 **BOOT** 鍵不放，按一下 **RESET** 鍵，再放開 BOOT，然後重新燒錄。裝在外殼裡按不到按鍵，要先取出來。
- **燒完沒反應**：重新插拔 USB。仍然不行就先 `erase_flash` 再燒一次。

## 之後的更新

閘道連上網路後，不需要再接 USB：

1. 開啟管理網頁 `http://<閘道的 IP>/` 並登入。
2. 在「系統」區塊選擇 `...-ota.bin`，按「更新韌體」。
3. 上傳完成後閘道會自動重新啟動。更新不會清掉配對和開關。

注意：網頁更新要用 `ota.bin`，不要上傳 `full.bin`。

## 確認燒錄成功

用任何序列埠監看工具（115200 baud）可以看到開機記錄，裡面會印出配對碼。也可以直接進行下一步：依[使用說明](usage.md)在手機 App 裡加入裝置，能搜尋到就代表韌體正常運作。
