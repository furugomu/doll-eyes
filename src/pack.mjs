// 素の配列 -> 圧縮した GLB(閲覧ページ専用。光を _BAKE に含む)
//   node src/pack.mjs 作業フォルダ docs/doll.glb
import fs from 'node:fs'; import path from 'node:path';
import { Document, NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { meshopt } from '@gltf-transform/functions';
import { MeshoptEncoder } from 'meshoptimizer';
const [dir, out] = process.argv.slice(2);
const man = JSON.parse(fs.readFileSync(path.join(dir, 'manifest.json')));
const doc = new Document(), buf = doc.createBuffer(), scene = doc.createScene();
const T = { float32: Float32Array, uint16: Uint16Array, uint32: Uint32Array }, K = { 2: 'VEC2', 3: 'VEC3', 4: 'VEC4' };
for (const [name, at] of Object.entries(man)) {
  const p = doc.createPrimitive().setMaterial(doc.createMaterial(name));
  for (const [k, [f, ty]] of Object.entries(at)) {
    const b = fs.readFileSync(path.join(dir, f)), arr = new T[ty](b.buffer.slice(b.byteOffset, b.byteOffset + b.length));
    const a = doc.createAccessor().setBuffer(buf).setArray(arr);
    if (k === 'index') p.setIndices(a.setType('SCALAR'));
    else p.setAttribute(k, a.setType(K[at[k][2]]).setNormalized(ty === 'uint16'));
  }
  scene.addChild(doc.createNode(name).setMesh(doc.createMesh(name).addPrimitive(p)));
}
await MeshoptEncoder.ready;
await doc.transform(meshopt({ encoder: MeshoptEncoder, level: 'high', quantizePosition: 16, quantizeNormal: 10, quantizeTexcoord: 14 }));
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder });
await io.write(out, doc); console.log(out, (fs.statSync(out).size / 1e6).toFixed(2) + ' MB');
