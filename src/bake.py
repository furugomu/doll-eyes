"""拡散光(肌の透けを含む)を頂点に、眼球が受ける光を小さな画像に焼く。

    python src/bake.py head.npz out.npz [標本数]
"""
import sys, time, numpy as np, bpy
import scene, parts, spec as S
npz, out = sys.argv[1:3]; spp = int(sys.argv[3]) if len(sys.argv) > 3 else 128
sc = scene.reset(spp); head = scene.head(npz); scene.lights(); ey = scene.eyes()
sc.view_settings.view_transform = "Raw"
sc.cycles.use_adaptive_sampling = False
sc.render.bake.target = "VERTEX_COLORS"; sc.render.bake.margin = 0

def bake(ob):
    t = time.time(); me = ob.data
    a = me.color_attributes.new("bake", "FLOAT_COLOR", "POINT"); me.color_attributes.active_color = a
    bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type="COMBINED", target="VERTEX_COLORS")
    c = np.empty(len(me.vertices) * 4, "f4"); me.color_attributes["bake"].data.foreach_get("color", c)
    print(ob.name, len(me.vertices), f"{time.time()-t:.1f}s", c.reshape(-1, 4)[:, :3].mean(0)); return c.reshape(-1, 4)[:, :3]

for m in bpy.data.materials:
    if m.name in ("Face", "Back"): m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0
for o in list(bpy.data.objects):
    if ".Cornea" in o.name or ".Iris" in o.name or ".Dust" in o.name: bpy.data.objects.remove(o)      # 眼球は白い球として光を測る
white, b = scene.principled("White", **{"Base Color": (.8, .8, .8), "Roughness": 1.0, "Specular IOR Level": 0.0})
N = 128; g = np.linspace(-1, 1, N) * S.EYE_R; gx, gy = np.meshgrid(g, g)
rr = np.hypot(gx, gy); k = np.minimum(1, S.EYE_R * .995 / np.maximum(rr, 1e-6)); X, Y = gx * k, gy * k
v = np.c_[X.ravel(), Y.ravel(), np.sqrt(np.maximum(S.EYE_R**2 - X**2 - Y**2, 0)).ravel()]
i = np.arange(N * N).reshape(N, N); a, bb, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
tri = np.r_[np.c_[a, bb, c], np.c_[a, c, d]]
res = {}
for o in [o for o in bpy.data.objects if ".Sclera" in o.name]: o.hide_render = True
for sx, nm in ((1, "eyeL"), (-1, "eyeR")):
    o = scene.mesh(nm, v + [sx * S.EYE_X, S.EYE_Y, S.EYE_Z], tri, n=v / S.EYE_R, mats=[white]); res[nm] = None
for nm in res: res[nm] = bake(bpy.data.objects[nm]).reshape(N, N, 3) / .8
for nm in ("eyeL", "eyeR"): bpy.data.objects[nm].hide_render = True
for o in [o for o in bpy.data.objects if ".Sclera" in o.name]: o.hide_render = False
res["head"] = bake(head)
np.savez(out, **res)
