// Bakes posed, static copies of our rigged people (and the rifle in their hands) for the street scene.
// Poses are the old game's own: <name>.poses.json and motion.json. A bone's pose is a turn in the
// character's space on top of its rest orientation (see characters/load.ts).
// Run from the repo root: node unreal/Tools/pose.mjs
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';

const OUT = 'unreal/Saved/Street/posed';
const CHARS = 'public/assets/characters';
mkdirSync(OUT, { recursive: true });

const readGlb = (file) => {
  const d = readFileSync(file);
  const n = d.readUInt32LE(12);
  return { json: JSON.parse(d.subarray(20, 20 + n)), bin: d.subarray(28 + n) };
};
const writeGlb = (file, json, bin) => {
  let text = Buffer.from(JSON.stringify(json));
  text = Buffer.concat([text, Buffer.alloc((4 - (text.length % 4)) % 4, 0x20)]);
  bin = Buffer.concat([bin, Buffer.alloc((4 - (bin.length % 4)) % 4)]);
  const head = Buffer.alloc(20);
  head.write('glTF'); head.writeUInt32LE(2, 4); head.writeUInt32LE(28 + text.length + bin.length, 8);
  head.writeUInt32LE(text.length, 12); head.write('JSON', 16);
  const mid = Buffer.alloc(8);
  mid.writeUInt32LE(bin.length); mid.write('BIN\0', 4);
  writeFileSync(file, Buffer.concat([head, text, mid, bin]));
};

// quaternions [x,y,z,w] and column-major 4x4 matrices
const mul = (a, b) => [
  a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
  a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
  a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
  a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
const conj = (q) => [-q[0], -q[1], -q[2], q[3]];
const rotate = (q, v) => mul(mul(q, [...v, 0]), conj(q)).slice(0, 3);
const compose = (p, q) => {
  const [x, y, z, w] = q;
  return [1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w), 0,
    2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w), 0,
    2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y), 0, p[0], p[1], p[2], 1];
};
const times = (a, b) => {
  const m = new Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) m[c * 4 + r] = [0, 1, 2, 3].reduce((s, k) => s + a[k * 4 + r] * b[c * 4 + k], 0);
  return m;
};

const SIZE = { 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 };
const N = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
const read = ({ json, bin }, index) => {
  const a = json.accessors[index], v = json.bufferViews[a.bufferView];
  const size = SIZE[a.componentType], n = N[a.type], stride = v.byteStride ?? size * n;
  const at = (v.byteOffset ?? 0) + (a.byteOffset ?? 0);
  const get = { 5121: (o) => bin.readUInt8(o), 5123: (o) => bin.readUInt16LE(o), 5125: (o) => bin.readUInt32LE(o), 5126: (o) => bin.readFloatLE(o) }[a.componentType];
  const norm = a.normalized ? (a.componentType === 5121 ? 255 : 65535) : 1;
  return Array.from({ length: a.count }, (_, i) => Array.from({ length: n }, (_, k) => get(at + i * stride + k * size) / norm));
};

function bake(name, pose, out) {
  const glb = readGlb(`${CHARS}/${name}.glb`);
  const { json } = glb;
  const parent = new Map();
  json.nodes.forEach((n, i) => (n.children ?? []).forEach((c) => parent.set(c, i)));
  const skin = json.skins[0];
  const joints = new Set(skin.joints);

  // world transform of every node, at rest and posed
  const world = (posed) => {
    const done = new Map();
    const of = (i) => {
      if (done.has(i)) return done.get(i);
      const n = json.nodes[i];
      if (n.matrix || (n.scale && n.scale.some((s) => Math.abs(s - 1) > 1e-4))) throw new Error(`${name}: scaled node ${n.name}`);
      const up = parent.has(i) ? of(parent.get(i)) : { p: posed ? [...pose.root] : [0, 0, 0], q: [0, 0, 0, 1], rest: [0, 0, 0, 1] };
      const offset = rotate(up.q, n.translation ?? [0, 0, 0]);
      const rest = mul(up.rest, n.rotation ?? [0, 0, 0, 1]);
      let q = mul(up.q, n.rotation ?? [0, 0, 0, 1]);
      // the game's poses name bones without the colon (three.js drops it when loading)
      if (posed && joints.has(i)) q = mul(pose.bones[n.name.replace(':', '')] ?? [0, 0, 0, 1], rest);
      const result = { p: up.p.map((v, k) => v + offset[k]), q, rest };
      done.set(i, result);
      return result;
    };
    return of;
  };
  const known = skin.joints.map((j) => json.nodes[j].name.replace(':', ''));
  const used = Object.keys(pose.bones).filter((b) => known.includes(b)).length;
  if (used < 15) throw new Error(`${name}: only ${used} posed bones match the skeleton`);
  const posed = world(true);
  const inverse = read(glb, skin.inverseBindMatrices);
  const matrices = skin.joints.map((j, k) => times(compose(posed(j).p, posed(j).q), inverse[k]));

  const chunks = [glb.bin];
  let length = glb.bin.length;
  const append = (rows) => {
    const pad = (4 - (length % 4)) % 4;
    const b = Buffer.alloc(pad + rows.length * 12);
    rows.forEach((r, i) => r.forEach((v, k) => b.writeFloatLE(v, pad + i * 12 + k * 4)));
    chunks.push(b);
    json.bufferViews.push({ buffer: 0, byteOffset: length + pad, byteLength: rows.length * 12 });
    length += b.length;
    const accessor = { bufferView: json.bufferViews.length - 1, componentType: 5126, count: rows.length, type: 'VEC3' };
    accessor.min = [0, 1, 2].map((k) => rows.reduce((m, r) => Math.min(m, r[k]), Infinity));
    accessor.max = [0, 1, 2].map((k) => rows.reduce((m, r) => Math.max(m, r[k]), -Infinity));
    return json.accessors.push(accessor) - 1;
  };

  let floor = Infinity;
  const made = [];
  for (const node of json.nodes) {
    if (node.mesh === undefined) continue;
    for (const p of json.meshes[node.mesh].primitives) {
      const a = p.attributes;
      const position = read(glb, a.POSITION), normal = read(glb, a.NORMAL);
      const joint = read(glb, a.JOINTS_0), weight = read(glb, a.WEIGHTS_0);
      const blend = position.map((_, i) => {
        const m = new Array(16).fill(0);
        for (let k = 0; k < 4; k++) if (weight[i][k]) matrices[joint[i][k]].forEach((v, e) => { m[e] += v * weight[i][k]; });
        return m;
      });
      const apply = (v, m, w) => [0, 1, 2].map((r) => m[r] * v[0] + m[4 + r] * v[1] + m[8 + r] * v[2] + m[12 + r] * w);
      const moved = position.map((v, i) => apply(v, blend[i], 1));
      const turned = normal.map((v, i) => { const t = apply(v, blend[i], 0); const l = Math.hypot(...t) || 1; return t.map((x) => x / l); });
      for (const v of moved) floor = Math.min(floor, v[1]);
      made.push({ a, moved, turned });
      delete a.JOINTS_0; delete a.WEIGHTS_0; delete a.TANGENT;
    }
  }
  for (const { a, moved, turned } of made) {
    a.POSITION = append(moved);
    a.NORMAL = append(turned);
  }
  json.nodes = json.nodes.filter((n) => n.mesh !== undefined).map((n) => ({ name: `${out}_${n.name}`, mesh: n.mesh }));
  json.scenes = [{ nodes: json.nodes.map((_, i) => i) }];
  json.scene = 0;
  delete json.skins; delete json.animations;
  json.buffers = [{ byteLength: length }];
  writeGlb(`${OUT}/${out}.glb`, json, Buffer.concat(chunks));
  return floor;
}

const poses = (name) => JSON.parse(readFileSync(`${CHARS}/${name}.poses.json`));
const motion = JSON.parse(readFileSync('public/assets/motion.json'));
const captured = (clip, frame) => {
  const c = motion[clip], i = frame % c.frames, bones = {};
  for (const [short, v] of Object.entries(c.bones)) bones[`mixamorig${short}`] = v.slice(i * 4, i * 4 + 4);
  return { root: c.hips.slice(i * 3, i * 3 + 3), bones };
};

function rifle(pose, out) {
  const { json, bin } = readGlb('public/assets/weapons/vk7.glb');
  const top = json.scenes[json.scene ?? 0].nodes;
  json.nodes.push({ name: out, children: top, translation: pose.rifle.position, rotation: pose.rifle.quaternion });
  json.scenes = [{ nodes: [json.nodes.length - 1] }];
  json.scene = 0;
  writeGlb(`${OUT}/${out}.glb`, json, bin);
}

const report = {};
const soldiers = { soldier_aim: ['soldier', 'aim'], soldier_ready: ['soldier_b', 'ready'] };
for (const [out, [name, which]] of Object.entries(soldiers)) {
  const pose = poses(name)[which];
  report[out] = bake(name, pose, out);
  rifle(pose, `${out}_rifle`);
}
const zombies = {
  z_reach: ['zombie', poses('zombie').reach], z_lurch: ['zombie_b', poses('zombie_b').lurch],
  z_reach2: ['zombie_d', poses('zombie_d').reach], z_lurch2: ['zombie_c', poses('zombie_c').lurch],
  z_shamble: ['zombie_e', captured('shamble', 10)], z_limp: ['zombie_f', captured('limp', 7)],
  z_drunk: ['zombie_g', captured('drunk', 15)], z_wounded: ['zombie_h', captured('wounded', 20)],
};
for (const [out, [name, pose]] of Object.entries(zombies)) report[out] = bake(name, pose, out);
console.log('lowest point of each, metres:', Object.fromEntries(Object.entries(report).map(([k, v]) => [k, +v.toFixed(3)])));
