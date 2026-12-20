# wiip アイコン一式（仮称）

Loop（macOS）のアイコンは参照していない独自デザイン。モチーフは「8分割の円環 + 中心の右上矢印、右上の1セグメントだけ点灯」。

| ファイル | 内容 |
|---|---|
| `<name>.png` | 1024x1024、タイル外は透過（12テーマ） |
| `tray-black.png` / `tray-white.png` | トレイ用単色 256x256（テンプレート画像向け） |
| `ico/<name>.ico` | 16/20/24/32/48/64/128/256 を格納（トレイ用も同様） |
| `src/<name>.svg` | 元データ（`*.small.svg` は 48px 以下用の簡略版） |

テーマ名: sky, black, white, pastel, silver, neon, dusk, citrus, ember, terminal, lavender, gold

## 補足
- 画像生成モデルではなく、SVGをコードで描いて `rsvg-convert` で書き出している。生成プロンプトの仕様（8分割・右上点灯・透過・文字なし）に合わせた。
- 48px 以下の ICO は簡略版（セグメントの隙間を広げ、線を太く、光彩・装飾を省略）から作っているので 16px でも崩れにくい。
- 再生成: リポジトリ直下で `python3 tools/gen_icons.py`（要 `rsvg-convert`、Pillow 不要）。
