import { readFileSync, writeFileSync } from 'node:fs';
import { MeshoptSimplifier as M } from '../../node_modules/three/examples/jsm/libs/meshopt_simplifier.module.js';
await M.ready;
const dir = process.argv[2];
const SIZE = { 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 };
const N = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
const names = ['soldier', 'soldier_b', 'zombie', 'zombie_b', 'zombie_c', 'zombie_d', 'zombie_e', 'zombie_f', 'zombie_g', 'zombie_h'];
for (const name of names) {
  const file = `${dir}/${name}.glb`, d = readFileSync(file);
  const n = d.readUInt32LE(12), j = JSON.parse(d.subarray(20, 20 + n)), bin = d.subarray(28 + n);
  // an accessor's elements, tightly packed
  const read = (i) => {
    const a = j.accessors[i], v = j.bufferViews[a.bufferView], el = SIZE[a.componentType] * N[a.type];
    if (a.sparse) throw new Error('sparse');
    const stride = v.byteStride ?? el, at = (v.byteOffset ?? 0) + (a.byteOffset ?? 0), out = Buffer.alloc(el * a.count);
    for (let k = 0; k < a.count; k++) bin.copy(out, k * el, at + k * stride, at + k * stride + el);
    return { out, el };
  };
  const prims = j.meshes.flatMap((m) => m.primitives);
  const total = prims.reduce((s, p) => s + j.accessors[p.indices].count / 3, 0);
  const target = name.startsWith('soldier') ? 60000 : 36000;
  const made = new Map();   // accessor -> new bytes
  let after = 0;
  for (const p of prims) {
    if (p.targets) throw new Error('morph targets');
    const ia = j.accessors[p.indices], raw = read(p.indices).out;
    let index = Uint32Array.from({ length: ia.count }, (_, k) => ia.componentType === 5125 ? raw.readUInt32LE(k * 4) : ia.componentType === 5123 ? raw.readUInt16LE(k * 2) : raw[k]);
    const pos = read(p.attributes.POSITION).out;
    const positions = new Float32Array(pos.buffer.slice(pos.byteOffset, pos.byteOffset + pos.length));
    const keep = Math.min(1, target / total);
    if (keep < 1 && !/hair_strands/.test(j.materials[p.material].name)) {
      [index] = M.simplify(index, positions, 3, Math.floor((index.length * keep) / 3) * 3, 0.006);
      index = Uint32Array.from(index);
    }
    after += index.length / 3;
    // drop the vertices nothing points at any more
    const remap = new Map(); const order = [];
    const small = Uint32Array.from(index, (v) => { let w = remap.get(v); if (w === undefined) { remap.set(v, (w = order.length)); order.push(v); } return w; });
    for (const a of Object.values(p.attributes)) {
      const { out, el } = read(a), next = Buffer.alloc(el * order.length);
      order.forEach((v, k) => out.copy(next, k * el, v * el, v * el + el));
      made.set(a, { bytes: next, count: order.length });
      const acc = j.accessors[a];
      if (acc.min) {
        const c = N[acc.type], f = new Float32Array(next.buffer.slice(next.byteOffset, next.byteOffset + next.length));
        acc.min = Array.from({ length: c }, (_, q) => order.reduce((m, _v, k) => Math.min(m, f[k * c + q]), Infinity));
        acc.max = Array.from({ length: c }, (_, q) => order.reduce((m, _v, k) => Math.max(m, f[k * c + q]), -Infinity));
      }
    }
    ia.componentType = 5125; delete ia.min; delete ia.max;
    made.set(p.indices, { bytes: Buffer.from(small.buffer), count: small.length });
  }
  const chunks = []; let off = 0; const views = [];
  const add = (bytes, extra = {}) => {
    views.push({ buffer: 0, byteOffset: off, byteLength: bytes.length, ...extra });
    const pad = (4 - (bytes.length % 4)) % 4;
    chunks.push(bytes, Buffer.alloc(pad)); off += bytes.length + pad;
    return views.length - 1;
  };
  const moved = new Map();
  const whole = (i) => { if (!moved.has(i)) { const v = j.bufferViews[i]; const { buffer, byteOffset, byteLength, ...extra } = v; moved.set(i, add(bin.subarray(byteOffset ?? 0, (byteOffset ?? 0) + byteLength), extra)); } return moved.get(i); };
  j.accessors.forEach((a, i) => {
    const m = made.get(i);
    if (m) { a.bufferView = add(m.bytes); a.count = m.count; delete a.byteOffset; }
    else if (a.bufferView !== undefined) a.bufferView = whole(a.bufferView);
  });
  for (const im of j.images ?? []) if (im.bufferView !== undefined) im.bufferView = whole(im.bufferView);
  j.bufferViews = views; j.buffers = [{ byteLength: off }];
  let js = Buffer.from(JSON.stringify(j)); js = Buffer.concat([js, Buffer.alloc((4 - (js.length % 4)) % 4, 32)]);
  const head = Buffer.alloc(20); head.write('glTF', 0); head.writeUInt32LE(2, 4); head.writeUInt32LE(28 + js.length + off, 8); head.writeUInt32LE(js.length, 12); head.write('JSON', 16);
  const bh = Buffer.alloc(8); bh.writeUInt32LE(off, 0); bh.write('BIN\0', 4);
  writeFileSync(file, Buffer.concat([head, js, bh, ...chunks]));
  console.log(name, total, '->', after, (d.length >> 20), '->', (off >> 20), 'MB');
}
