"""撮影。 python src/render.py head.npz faceup.png 出力フォルダ 幅 標本数 視点,視点... [目の名前]"""
import sys, os
import scene
npz, up, out, w, spp, names = sys.argv[1:7]
scene.reset(int(spp)); scene.head(npz, up); scene.eyes(sys.argv[7] if len(sys.argv) > 7 else "forest"); scene.lights()
os.makedirs(out, exist_ok=True)
for n in names.split(","): scene.shoot(n, os.path.join(out, n + ".png"), int(w))
