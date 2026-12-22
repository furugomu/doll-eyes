#!/bin/sh
# すべてを作り直す。4コアで10分ほど(ほとんどは光の焼き込み)。
#   pip install -r requirements.txt && npm install && ./build.sh
set -e
cd "$(dirname "$0")"
W=build; mkdir -p $W docs renders models
python src/sculpt.py 0.3 $W/head.npz
python src/faceup.py $W/faceup.png
python src/bake.py $W/head.npz $W/bake.npz 48
python src/pack.py $W/head.npz $W/bake.npz $W/faceup.png $W/raw docs
python src/irises.py docs/eyes
node src/pack.mjs $W/raw docs/doll.glb
python src/render.py $W/head.npz $W/faceup.png renders 1000 48 portrait,front,quarter,side,eye plain
python src/render.py $W/head.npz $W/faceup.png renders/forest 1000 48 portrait,eye forest
for e in holynight bells tree; do python src/render.py $W/head.npz $W/faceup.png renders/$e 1000 32 portrait,eye $e; done
python src/sculpt.py 0.4 $W/head04.npz
python src/export.py $W/head04.npz $W/faceup.png models/doll_head.glb
