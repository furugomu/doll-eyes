# doll-eyes

ドールアイを作って眺めるためのリポジトリ。いまは目を飾るお顔がひとつと、仮の目がひとつある。

![お顔](renders/portrait.png)

- `docs/` — ブラウザで回して眺めるページ。静的ファイルだけで動く(`python3 -m http.server -d docs`)。
- `renders/` — Blender(Cycles)で撮った静止画。
- `models/doll_head.glb` — ほかの3Dソフトで開ける形のお顔。
- `src/` — お顔を作るコード。手で彫ったデータはなく、すべてここから生成される。

## 作り方

お顔は陰関数の場として数式で彫り、格子 0.3mm で三角メッシュにしている。外部の人体モデルは使っていない。

| ファイル | 役目 |
|---|---|
| `src/spec.py` | 寸法。眼球の位置、まぶた・二重・唇の曲線 |
| `src/sculpt.py` | 彫刻。頭、鼻、唇、まぶた、耳、首 |
| `src/faceup.py` | 化粧。正面から投影する1枚の絵 |
| `src/parts.py` | 睫毛、目、台座 |
| `src/scene.py` `render.py` | 材質と照明、撮影 |
| `src/bake.py` `pack.py` `pack.mjs` | 光を焼き込み、ページ用に圧縮 |
| `src/preview.py` | 粘土色の早見。形を直すときはこれだけでよい |

全部作り直すには `pip install -r requirements.txt && npm install && ./build.sh`。Python 3.13 が要る。

形だけ確かめるとき:

```sh
python src/sculpt.py 0.3 /tmp/head.npz && python src/preview.py /tmp/head.npz /tmp/p.png 560 FQSE
```

## 目の規格

この寸法を守れば、どの目もお顔に合う。単位は mm。

| | |
|---|---|
| 原点 | 眼球の中心。+z が視線、+y が上 |
| 眼球 | 直径 19(半径 9.5) |
| 虹彩 | 直径 11.8、縁の奥行き z = 6.5 |
| 角膜の頂点 | z = 10.25 |
| 眼窩の位置 | (±15.0, 0, 20.3) |
| まぶたの開口 | 幅 16.9 × 高さ 約 9.7 |

ページでは眼球が受ける光も `docs/eyelight.png` に焼いてあり、まぶたの影は目を替えてもそのまま落ちる。
