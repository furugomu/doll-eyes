# doll-eyes

ドールアイを作って眺めるためのリポジトリ。目を飾るお顔と、着せ替えられる目が入っている。

![森の目](renders/forest/portrait.png)

- `docs/` — ブラウザで回して眺めるページ。静的ファイルだけで動く(`python3 -m http.server -d docs`)。
- `renders/` — Blender(Cycles)で撮った静止画。目ごとのものは `renders/<目の名前>/`。
- `models/doll_head.glb` — ほかの3Dソフトで開ける形のお顔。
- `src/` — お顔を作るコード。手で彫ったデータはなく、すべてここから生成される。

## 目の一覧

| 名前 | |
|---|---|
| 聖夜 `holynight` | 真夜中の藍から雪明かりへ。雪の結晶、三日月と星、雪の丘の村と教会 |
| 柊 `bells` | 葡萄酒の赤から薔薇色へ。リボンで結んだ鐘、柊の葉と実、杖の飴 |
| 聖樹 `tree` | 樅の深緑から蝋燭の金へ。飾りつけた木、吊るした玉飾り、贈り物 |
| 森 `forest` | 苔の緑から、瞳のまわりの蜂蜜色へ。枝のような筋に木漏れ日の淡い斑が落ち、ガラスの中に金の粒が浮かぶ |
| 灰青 `plain` | お顔を合わせるために作った無地の目 |

クリスマスの三種は、線画を虹彩ではなくガラスの中の層に描いてあるので、見る角度で地色とずれる。ラメは角度によって別の粒が光る。

<img src="renders/holynight/eye.png" width="32%"> <img src="renders/bells/eye.png" width="32%"> <img src="renders/tree/eye.png" width="32%">

増やすときは `src/irises.py` に関数を足して `EYES` に登録し、`docs/index.html` の `KINDS` に名前を加える。`python src/irises.py docs/eyes` で画像が書き出される。

## 作り方

お顔は陰関数の場として数式で彫り、格子 0.3mm で三角メッシュにしている。外部の人体モデルは使っていない。

| ファイル | 役目 |
|---|---|
| `src/spec.py` | 寸法。眼球の位置、まぶた・二重・唇の曲線 |
| `src/sculpt.py` | 彫刻。頭、鼻、唇、まぶた、耳、首 |
| `src/faceup.py` | 化粧。正面から投影する1枚の絵 |
| `src/parts.py` | 睫毛、目、台座の形 |
| `src/irises.py` | 虹彩の色と凹凸。目の登録もここ |
| `src/xmas.py` | クリスマスの三種と、線画の道具 |
| `src/scene.py` `render.py` | 材質と照明、撮影 |
| `src/bake.py` `pack.py` `pack.mjs` | 光を焼き込み、ページ用に圧縮 |
| `src/silhouette.py` `compare.py` | 横顔の線の実測と、修正前後の比較画像 |
| `src/preview.py` | 粘土色の早見。形を直すときはこれだけでよい |

全部作り直すには `pip install -r requirements.txt && npm install && ./build.sh`。Python 3.13 が要る。

形だけ確かめるとき:

```sh
python src/sculpt.py 0.3 /tmp/head.npz && python src/preview.py /tmp/head.npz /tmp/p.png 560 FQSE
```

口元の前後の位置は `src/spec.py` の `MOUTH_SETBACK` で決めている。面を奥行きの方向にだけずらすので、正面から見た唇の形と化粧は変わらない。口元を1mm下げたときの比較が `renders/compare/` にある。

![口元の修正前後](renders/compare/profile.png)

唇は `src/sculpt.py` の `pillow` が断面の丸みを、`src/spec.py` の `LIP_TOP` `LIP_BOTTOM` `MOUTH_LINE` が正面の輪郭を決めている。厚みを増やした分だけ土台を下げ、いちばん前の位置は変えずに膨らませた。

![唇の丸みの修正前後](renders/compare/lips.png)

## 目の規格

この寸法を守れば、どの目もお顔に合う。単位は mm。

| | |
|---|---|
| 原点 | 眼球の中心。+z が視線、+y が上 |
| 眼球 | 直径 19(半径 9.5) |
| 虹彩 | 直径 11.8、縁の奥行き z = 6.5 |
| 角膜の頂点 | z = 10.25(屈折率 1.45) |
| 眼窩の位置 | (±15.0, 0, 20.3) |
| まぶたの開口 | 幅 16.9 × 高さ 約 9.7 |

ページでは眼球が受ける光も `docs/eyelight.png` に焼いてあり、まぶたの影は目を替えてもそのまま落ちる。
