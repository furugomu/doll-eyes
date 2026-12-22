"""粘土色での早見。 python src/preview.py in.npz out.png [w] """
import sys, math, numpy as np, bpy
from mathutils import Vector
import spec as S
src, out = sys.argv[1:3]; W = int(sys.argv[3]) if len(sys.argv) > 3 else 420
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
d = np.load(src); v, t, n = d["v"], d["t"], d["n"]
B = lambda a: np.c_[a[:, 0], -a[:, 2], a[:, 1]]      # y上 -> Blender z上
me = bpy.data.meshes.new("face"); me.from_pydata(B(v).tolist(), [], t.tolist())
me.polygons.foreach_set("use_smooth", [True] * len(t)); me.normals_split_custom_set_from_vertices(B(n).tolist())
def mat(name, col, rough):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    return m
ob = bpy.data.objects.new("face", me); sc.collection.objects.link(ob); me.materials.append(mat("clay", (.72, .56, .49), .5))
em, im = mat("eye", (.75, .75, .75), .15), mat("iris", (.05, .07, .1), .1)
for s in (-1, 1):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=48, radius=S.EYE_R, location=(s * S.EYE_X, -S.EYE_Z, S.EYE_Y), rotation=(math.pi/2, 0, 0))
    e = bpy.context.object; bpy.ops.object.shade_smooth(); e.data.materials.append(em); e.data.materials.append(im)
    for p in e.data.polygons:
        if p.center.z > S.EYE_R * math.cos(math.asin(5.9 / S.EYE_R)): p.material_index = 1
def area(loc, size, power):
    l = bpy.data.lights.new("a", "AREA"); l.size = size; l.energy = power
    o = bpy.data.objects.new("a", l); o.location = loc; sc.collection.objects.link(o)
    o.rotation_euler = (Vector((0, -10, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
area((-120, -170, 150), 90, 4e5); area((180, -120, 20), 150, 1.2e5)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.3, .33, .38, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .9
cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co; cam.lens = 85; cam.clip_end = 5000
sc.render.engine = "CYCLES"; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.view_settings.view_transform = "Standard"
sc.render.resolution_x = W; sc.render.resolution_y = int(W * 1.25)
VIEWS = dict((v[0], v) for v in [("f", 0, 0, 330, 2, 0), ("q", 38, 4, 330, 2, 0), ("s", 90, 0, 330, 2, 0), ("z", 8, 4, 95, 1, 15), ("m", 25, 2, 95, -20, 0), ("E", 62, 3, 110, -3, 22), ("B", 25, -28, 110, -30, 0), ("F", 0, 0, 210, -7, 0), ("M", 0, 0, 90, -20, 0), ("Q", 35, 3, 210, -7, 0), ("S", 90, 0, 150, -14, 0), ("P", 90, 0, 95, -22, 0), ("O", 45, 0, 150, -18, 0)])
views = [VIEWS[k] for k in (sys.argv[4] if len(sys.argv) > 4 else "fqszm")]
import tempfile, os; from PIL import Image
ims = []
for nme, az, el, dist, ty, tx in views:
    a, e = math.radians(az), math.radians(el); tgt = Vector((tx, -8 if az < 60 else (-22 if nme in 'SP' else 0), ty))
    co.location = tgt + dist * Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
    p = os.path.join(tempfile.gettempdir(), f"pv_{nme}.png"); sc.render.filepath = p; bpy.ops.render.render(write_still=True); ims.append(Image.open(p).convert("RGB"))
s = Image.new("RGB", (W * len(ims), ims[0].height))
for i, m in enumerate(ims): s.paste(m, (i * W, 0))
s.save(out)
