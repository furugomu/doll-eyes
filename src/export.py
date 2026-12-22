"""他のソフトで開ける素直な GLB を書き出す。1単位=1mm を 1m=1000mm に直す。
    python src/export.py head.npz faceup.png out.glb """
import sys, os, bpy, scene
npz, up, out = sys.argv[1:4]
scene.reset(1); scene.head(npz, up); scene.eyes("forest")
root = bpy.data.objects.new("DollHead", None); bpy.context.scene.collection.objects.link(root)
for o in bpy.data.objects:
    if o.parent is None and o is not root: o.parent = root
root.scale = (.001,) * 3
# glTF が読める形に: 頂点色の掛け算と透過の仕掛けを外す
for m in bpy.data.materials:
    if not m.use_nodes: continue
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; nt.links.new(b.outputs[0], nt.nodes["Material Output"].inputs[0])
    s = b.inputs["Base Color"]
    if s.is_linked and s.links[0].from_node.type == "MIX":
        mx = s.links[0].from_node; a = mx.inputs[6]
        if a.is_linked: nt.links.new(a.links[0].from_socket, s)
        else: s.default_value = a.default_value; nt.links.remove(s.links[0])
bpy.ops.export_scene.gltf(filepath=os.path.abspath(out), export_format="GLB", export_image_format="JPEG", export_vertex_color="NONE")
print(out, os.path.getsize(out) / 1e6, "MB")
