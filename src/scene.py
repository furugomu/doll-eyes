"""Blender の中でお顔を組み立てる共通部分。"""
import math, os
import numpy as np, bpy
from mathutils import Vector
import spec as S, parts, irises
from faceup import SKIN, to_lin, X0, X1, Y0, Y1

B = lambda a: np.c_[a[:, 0], -a[:, 2], a[:, 1]]          # y上・z正面 -> Blender の z上

def mesh(name, v, t, uv=None, n=None, mats=(), local=False):
    v = np.asarray(v, float); me = bpy.data.meshes.new(name)
    me.vertices.add(len(v)); me.vertices.foreach_set("co", B(v).ravel())
    t = np.asarray(t, np.int32); me.loops.add(t.size); me.loops.foreach_set("vertex_index", t.ravel())
    me.polygons.add(len(t)); me.polygons.foreach_set("loop_start", np.arange(0, t.size, 3))
    me.update(calc_edges=True); me.polygons.foreach_set("use_smooth", np.ones(len(t), bool))
    if uv is not None:
        l = me.uv_layers.new(name="UVMap"); l.data.foreach_set("uv", np.asarray(uv, "f4")[t.ravel()].ravel())
    if n is not None: me.normals_split_custom_set_from_vertices(B(np.asarray(n, float)).tolist())
    for m in mats: me.materials.append(m)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); return ob

def principled(name, **kw):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    for k, val in kw.items():
        b.inputs[k].default_value = (*val, 1) if isinstance(val, (tuple, list, np.ndarray)) and len(val) == 3 and "Color" in k else val
    return m, b

def image(name, arr=None, path=None):
    if path: im = bpy.data.images.load(os.path.abspath(path))
    else:
        h, w = arr.shape[:2]; im = bpy.data.images.new(name, w, h)
        im.pixels.foreach_set(np.dstack([arr, np.ones((h, w))])[::-1].astype("f4").ravel())
    im.pack(); return im

def tex(m, b, im):
    n = m.node_tree.nodes.new("ShaderNodeTexImage"); n.image = im; n.extension = "EXTEND"
    m.node_tree.links.new(n.outputs["Color"], b.inputs["Base Color"]); return n

GLEAM = {"holynight": .35, "bells": .35, "tree": .35}      # 線画がまぶたの影に沈まないように足す光
GAIN = {"forest": 1.5, "holynight": 1.5, "bells": 1.5, "tree": 1.5}      # Cycles ではガラス越しの集光が計算されず暗く沈むので、濃い色の目は補って鑑賞室の見えに合わせる

def caustic(n):
    """ドームが主光を集めて、光源と反対の側の虹彩を明るくする分。ページの陰影(index.html)と同じ式。"""
    y, x = np.mgrid[1:-1:n*1j, -1:1:n*1j]; r = np.hypot(x, y); s = np.clip((x * .62 - y * .78) / np.maximum(r, .05), 0, 1)
    return 1.12 + .75 * s ** 2 * np.exp(-((r - .72) / .24) ** 2)

def eyes(kind="plain", gaze=(0, 0)):
    ms, _ = principled("Sclera", **{"Base Color": to_lin((.93, .915, .90)), "Roughness": .12})
    mi, bi = principled("Iris", **{"Roughness": .6, "Specular IOR Level": .2}); 
    col, hgt, dust = irises.EYES[kind](1536); col = .85 * col + .15 * col.mean(-1, keepdims=True); tex(mi, bi, image("iris", np.clip(col * caustic(1536)[..., None] * GAIN.get(kind, 1), 0, 1)))
    nt = mi.node_tree; ht = nt.nodes.new("ShaderNodeTexImage"); ht.image = image("iris-h", np.repeat(hgt[..., None], 3, 2)); ht.image.colorspace_settings.name = "Non-Color"
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .28; bp.inputs["Distance"].default_value = .35
    nt.links.new(ht.outputs["Color"], bp.inputs["Height"]); nt.links.new(bp.outputs[0], bi.inputs["Normal"])
    md, bd = principled("Dust", **{"Roughness": .4, "Specular IOR Level": 0.0})
    if dust is not None:
        dn = md.node_tree.nodes.new("ShaderNodeTexImage"); dn.image = image("over-a", np.repeat(dust[..., 3:], 3, 2)); dn.image.colorspace_settings.name = "Non-Color"
        md.node_tree.links.new(dn.outputs["Color"], bd.inputs["Alpha"]); tc = tex(md, bd, image("over", dust[..., :3]))
        md.node_tree.links.new(tc.outputs["Color"], bd.inputs["Emission Color"]); bd.inputs["Emission Strength"].default_value = GLEAM.get(kind, 0)
    mc, bc = principled("Cornea", **{"Base Color": (1., 1., 1.), "Roughness": 0.0, "IOR": 1.45, "Transmission Weight": 1.0})
    nt = mc.node_tree; mix = nt.nodes.new("ShaderNodeMixShader"); tr = nt.nodes.new("ShaderNodeBsdfTransparent"); lp = nt.nodes.new("ShaderNodeLightPath")
    nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs[0]); nt.links.new(bc.outputs[0], mix.inputs[1]); nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs[0])
    out = []
    for sx, nm in ((1, "Eye.L"), (-1, "Eye.R")):                     # 左右はドール自身から見て
        e = bpy.data.objects.new(nm, None); bpy.context.scene.collection.objects.link(e)
        e.location = (sx * S.EYE_X, -S.EYE_Z, S.EYE_Y); e.rotation_euler = (math.radians(gaze[1]), 0, math.radians(gaze[0]))
        for (k, (v, t, uv)), m in zip(parts.eye().items(), (ms, mi, md, mc)):
            if k == "Dust" and dust is None: continue
            o = mesh(f"{nm}.{k}", v, t, uv, mats=[m]); o.parent = e
        if kind in GLEAM:
            v, t, c = parts.glitter(); mg, bg = principled("Glitter", **{"Base Color": (0., 0., 0.), "Emission Strength": 1.0}); o = mesh(f"{nm}.Glitter", v, t, mats=[mg]); o.parent = e
            o.data.color_attributes.new("c", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.c_[c, np.ones(len(c))].astype("f4").ravel())
            at = mg.node_tree.nodes.new("ShaderNodeAttribute"); at.attribute_name = "c"; mg.node_tree.links.new(at.outputs["Color"], bg.inputs["Emission Color"])
        out.append(e)
    return out

def head(npz, faceup=None):
    d = np.load(npz); v, t, n = d["v"], d["t"], d["n"]
    uv = np.c_[(v[:, 0] - X0) / (X1 - X0), (v[:, 1] - Y0) / (Y1 - Y0)]
    skin = to_lin(SKIN)
    kw = {"Base Color": skin, "Roughness": .46, "Subsurface Weight": .7, "Subsurface Scale": 1.0, "Specular IOR Level": .42}
    mf, bf = principled("Face", **kw); mb, bb = principled("Back", **kw)
    for b in (bf, bb): b.inputs["Subsurface Radius"].default_value = (1.0, .50, .34)
    if faceup: tex(mf, bf, image("faceup", path=faceup))
    ob = mesh("Head", v, t, uv, n, [mf, mb])
    # 耳たぶと首すじの血色は頂点色で(正面投影の化粧が届かないため)
    q = np.abs(v[:, 0]); ear = np.clip((q - 28.5) / 2.5, 0, 1) * np.exp(-((v[:, 1] + 6) / 9) ** 2 - ((v[:, 2] + 6) / 9) ** 2)
    tint = 1 - ear[:, None] * np.array([.02, .24, .24])
    ob.data.color_attributes.new("tint", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.c_[tint, np.ones(len(v))].astype("f4").ravel())
    for m, b in ((mf, bf), (mb, bb)):
        nt = m.node_tree; at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "tint"
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1
        src = b.inputs["Base Color"]
        if src.is_linked: nt.links.new(src.links[0].from_socket, mx.inputs[6])
        else: mx.inputs[6].default_value = src.default_value
        nt.links.new(at.outputs["Color"], mx.inputs[7]); nt.links.new(mx.outputs[2], src)
    ob.data.polygons.foreach_set("material_index", (v[t, 2].mean(1) < 2).astype(np.int32))
    ml, _ = principled("Lash", **{"Base Color": to_lin((.16, .10, .085)), "Roughness": .45})
    mesh("Lashes", *parts.lashes(v), mats=[ml])
    ms, _ = principled("Stand", **{"Base Color": to_lin((.36, .28, .28)), "Roughness": .3})
    mesh("Stand", *parts.stand(), mats=[ms])
    return ob

def aim(o, tgt): o.rotation_euler = (Vector(tgt) - o.location).to_track_quat("-Z", "Y").to_euler()

def lights():
    def area(loc, size, power, col=(1, 1, 1), tgt=(0, -15, 0)):
        l = bpy.data.lights.new("softbox", "AREA"); l.shape = "RECTANGLE"; l.size, l.size_y = size; l.energy = power; l.color = col
        o = bpy.data.objects.new("softbox", l); o.location = loc; bpy.context.scene.collection.objects.link(o); aim(o, tgt)
    area((-150, -230, 170), (110, 140), 8.6e5, (1, .965, .93))     # 主光: 左上の窓
    area((230, -150, 30), (120, 220), 1.0e5, (.96, .97, 1))        # 起こし
    area((90, 190, 170), (100, 120), 3.6e5, (1, .93, .88))         # 髪側の縁取り
    w = bpy.data.worlds.new("w"); bpy.context.scene.world = w; w.use_nodes = True
    b = w.node_tree.nodes["Background"]; b.inputs[0].default_value = (.50, .43, .42, 1); b.inputs[1].default_value = .42

def reset(samples):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.samples = samples; sc.cycles.use_denoising = True
    sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = .03; sc.cycles.sample_clamp_direct = 6; sc.cycles.sample_clamp_indirect = 2
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; return sc

VIEWS = {   # 方位, 仰角, 距離, 注視点(x, z), 縦横比
    "front": (0, 1, 360, (0, -3), 1.25), "quarter": (33, 4, 370, (0, -3), 1.25), "side": (88, 0, 390, (0, -3), 1.25),
    "eyes": (0, 1, 175, (0, 1.5), .5), "portrait": (17, 2, 235, (1, -8), 1.25), "eye": (22, 3, 78, (15, 1), .8),
    # 形の前後比較用。どれも同じ距離から
    "cmp-front": (0, 0, 280, (0, -5), 1.1), "cmp-45": (45, 0, 280, (0, -5), 1.1), "cmp-side": (90, 0, 280, (0, -5), 1.1), "cmp-lips": (0, 0, 95, (0, -20), 1.1), "cmp-lips45": (45, 0, 95, (0, -20), 1.1), "cmp-mouth": (90, 0, 95, (0, -20), 1.1)}

def shoot(name, out, width):
    sc = bpy.context.scene; az, el, dist, (tx, tz), asp = VIEWS[name]
    cam = bpy.data.objects.get("cam") or bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    if cam.name not in sc.collection.objects: sc.collection.objects.link(cam)
    sc.camera = cam; cam.data.lens = 100; cam.data.clip_end = 5000; cam.data.sensor_fit = "HORIZONTAL"
    a, e = math.radians(az), math.radians(el); tgt = Vector((tx, -30 if name in ("cmp-mouth", "cmp-lips45") else -12 if az < 60 else 0, tz))
    cam.location = tgt + dist * Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))); aim(cam, tgt)
    sc.render.resolution_x, sc.render.resolution_y = width, int(width * asp)
    sc.render.filepath = os.path.abspath(out); bpy.ops.render.render(write_still=True)
