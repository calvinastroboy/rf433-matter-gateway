# 外殼 v1.3

給 RF433-C3 rev A 用的兩件式外殼：底座加上蓋，靠摩擦唇邊與 5 個小凸點扣合，不需要螺絲。

![爆炸圖](previews/02_iso_exploded.png)

## 規格

- 外部尺寸：37.5 × 31.6 × 28.6 mm
- 壁厚 2.8 mm
- 開孔：USB-C（正面）、SMA 天線（側面，孔徑 7.6 mm）
- 扣合：上蓋裙邊 1.6 mm 套在底座舌片 1.0 mm 外，單邊間隙 0.2 mm，咬合深度 3.0 mm

## 檔案

| 檔案 | 說明 |
|---|---|
| `stl/rf433_revA_v1_3_base.stl` | 底座，直接列印 |
| `stl/rf433_revA_v1_3_lid.stl` | 上蓋，直接列印 |
| `step/` | 底座、上蓋、組合件的 STEP，可用 CAD 修改 |
| `source/` | 用 build123d 生成模型的 Python 腳本與尺寸資料 |
| `previews/` | 渲染預覽圖 |

## 列印參數

作者實際使用的設定（Bambu Studio 的 0.20 mm Standard，0.4 mm 噴嘴）：

| 項目 | 設定 |
|---|---|
| 層高 | 0.2 mm |
| 牆數 | 2 |
| 填充 | 15% |
| 支撐 | 不需要 |
| 材料 | PLA 或 PETG |

擺放方向：

- **底座**：正放，底面貼熱床。
- **上蓋**：倒放，頂面貼熱床。

## 已知問題

- **按不到 BOOT 鍵**：裝進外殼後無法按到 SuperMini 上的 BOOT 鍵，所以「長按 BOOT 10 秒恢復出廠設定」要先打開外殼才能用。
- 扣合鬆緊會隨印表機與材料變化。太緊可以稍微打磨舌片，太鬆可以在 `source/` 的腳本裡調整間隙後重新生成。

## 重新生成模型

需要 Python 與 [build123d](https://github.com/gumyr/build123d)：

```
pip install build123d
python source/build_enclosure_revA_v1_3.py
```

輸出會寫到 `source/out/`。腳本搬到本倉庫時改過輸出路徑，改完後沒有重新執行驗證過。`render_previews_revA_v1_3.py` 用到 Linux 的字型路徑，在其他系統上可能需要調整。
