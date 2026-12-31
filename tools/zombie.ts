// Adds Quaternius's zombie clips to public/assets/motion.json, turned onto our rig.
// Usage: npx tsx tools/zombie.ts <UAL2_Standard.glb>. Source and terms in ASSETS.md.
import { readFileSync, writeFileSync } from 'node:fs';
import { Quaternion, Vector3 } from 'three';

const CLIPS = { shamble: 'Zombie_Walk_Fwd_Loop', zidle: 'Zombie_Idle_Loop', scratch: 'Zombie_Scratch' };
const FPS = 30;

interface Node { name: string; translation?: number[]; rotation?: number[]; scale?: number[]; children?: number[] }
function read(path: string) {
  const glb = readFileSync(path);
  const length = glb.readUInt32LE(12);
  const json = JSON.parse(glb.subarray(20, 20 + length).toString());
  const bin = glb.subarray(28 + length);
  const floats = (i: number): Float32Array => {
    const a = json.accessors[i], v = json.bufferViews[a.bufferView];
    if (a.componentType !== 5126 || v.byteStride) throw new Error('expected packed floats');
    const n = a.count * ({ SCALAR: 1, VEC3: 3, VEC4: 4 } as Record<string, number>)[a.type];
    const at = (v.byteOffset ?? 0) + (a.byteOffset ?? 0);
    return new Float32Array(bin.buffer.slice(bin.byteOffset + at, bin.byteOffset + at + n * 4));
  };
  return { json, floats, nodes: json.nodes as Node[] };
}
type Pose = Map<number, { p: Vector3; q: Quaternion }>;
/** World place of every node, with `local` overriding its rest transform. */
function place(json: { scenes: { nodes: number[] }[] }, nodes: Node[], local: (i: number) => { t?: number[]; r?: number[] } = () => ({})): Pose {
  const out: Pose = new Map();
  const visit = (i: number, p: Vector3, q: Quaternion, s: number) => {
    const n = nodes[i], o = local(i);
    const pos = new Vector3().fromArray(o.t ?? n.translation ?? [0, 0, 0]).multiplyScalar(s).applyQuaternion(q).add(p);
    const rot = q.clone().multiply(new Quaternion().fromArray(o.r ?? n.rotation ?? [0, 0, 0, 1]));
    out.set(i, { p: pos, q: rot });
    for (const c of n.children ?? []) visit(c, pos, rot, s * (n.scale?.[0] ?? 1));
  };
  for (const r of json.scenes[0].nodes) visit(r, new Vector3(), new Quaternion(), 1);
  return out;
}

const ours = read('public/assets/characters/soldier.glb');
const oursRest = place(ours.json, ours.nodes);
const rest = new Map<string, Vector3>();
ours.nodes.forEach((n, i) => { if (n.name?.startsWith('mixamorig')) rest.set(n.name.replace(/^mixamorig:?/, ''), oursRest.get(i)!.p); });

const src = read(process.argv[2]);
const srcRest = place(src.json, src.nodes);
const node = (name: string) => {
  const i = src.nodes.findIndex((n) => n.name === name);
  if (i < 0) throw new Error(`no node ${name}`);
  return i;
};
/** Our bone, their bone, and our child and theirs that give the bone's direction. */
const MAP: [string, string, string?, string?][] = [
  ['Hips', 'pelvis'], ['Spine', 'spine_01'], ['Spine1', 'spine_02'], ['Spine2', 'spine_03'], ['Neck', 'neck_01'], ['Head', 'Head'],
  ...([['Left', 'l'], ['Right', 'r']] as const).flatMap(([s, t]): [string, string, string?, string?][] => [
    [`${s}Shoulder`, `clavicle_${t}`], [`${s}Arm`, `upperarm_${t}`, `${s}ForeArm`, `lowerarm_${t}`],
    [`${s}ForeArm`, `lowerarm_${t}`, `${s}Hand`, `hand_${t}`], [`${s}Hand`, `hand_${t}`],
    [`${s}UpLeg`, `thigh_${t}`, `${s}Leg`, `calf_${t}`], [`${s}Leg`, `calf_${t}`, `${s}Foot`, `foot_${t}`],
    [`${s}Foot`, `foot_${t}`, `${s}ToeBase`, `ball_${t}`], [`${s}ToeBase`, `ball_${t}`],
  ]),
];
// the two rigs rest their limbs differently: turn ours onto theirs first
const fix = new Map<string, Quaternion>();
for (const [a, b, ac, bc] of MAP) {
  if (!ac) continue;
  const mine = rest.get(ac)!.clone().sub(rest.get(a)!).normalize();
  const theirs = srcRest.get(node(bc!))!.p.clone().sub(srcRest.get(node(b))!.p).normalize();
  fix.set(a, new Quaternion().setFromUnitVectors(mine, theirs));
}
const scale = rest.get('Hips')!.y / srcRest.get(node('pelvis'))!.p.y;
const round = (v: number) => Math.round(v * 10000) / 10000;

function convert(name: string) {
  const anim = src.json.animations.find((a: { name: string }) => a.name === name);
  const tracks = anim.channels.map((c: { sampler: number; target: { node: number; path: string } }) => {
    const s = anim.samplers[c.sampler];
    return { node: c.target.node, path: c.target.path, at: src.floats(s.input), v: src.floats(s.output) };
  });
  const length = Math.max(...tracks.map((t: { at: Float32Array }) => t.at.at(-1)!));
  const frames = Math.round(length * FPS);
  const poses = Array.from({ length: frames }, (_, f) => {
    const time = f / FPS;
    const local = new Map<number, { t?: number[]; r?: number[] }>();
    for (const tr of tracks) {
      if (tr.path === 'scale') continue;
      let j = tr.at.findIndex((x: number) => x >= time);
      if (j < 0) j = tr.at.length - 1;
      const i = Math.max(0, j - 1);
      const k = j === i ? 0 : (time - tr.at[i]) / (tr.at[j] - tr.at[i]);
      const o = local.get(tr.node) ?? {};
      if (tr.path === 'rotation') o.r = new Quaternion().fromArray(tr.v, i * 4).slerp(new Quaternion().fromArray(tr.v, j * 4), k).toArray();
      else o.t = new Vector3().fromArray(tr.v, i * 3).lerp(new Vector3().fromArray(tr.v, j * 3), k).toArray();
      local.set(tr.node, o);
    }
    return place(src.json, src.nodes, (i) => local.get(i) ?? {});
  });
  const bones = Object.fromEntries(MAP.map(([a, b]) => {
    const i = node(b), base = srcRest.get(i)!.q.clone().invert();
    return [a, poses.flatMap((p) => p.get(i)!.q.clone().multiply(base).multiply(fix.get(a) ?? new Quaternion()).toArray().map(round))];
  }));
  const hips = poses.map((p) => p.get(node('pelvis'))!.p.clone().sub(srcRest.get(node('pelvis'))!.p).multiplyScalar(scale));
  const mean = hips.reduce((s, h) => s.add(h), new Vector3()).divideScalar(frames);
  // walked on the spot: its speed is how fast the planted foot slides back
  let slid = 0, time = 0;
  const feet = ['foot_l', 'foot_r'].map(node);
  for (let f = 1; f < frames; f++) {
    const low = feet[0 + Number(poses[f].get(feet[1])!.p.y < poses[f].get(feet[0])!.p.y)];
    const back = (poses[f - 1].get(low)!.p.z - poses[f].get(low)!.p.z) * scale;
    if (back > 0) { slid += back; time += 1 / FPS; }
  }
  const speed = name.includes('Walk') ? round(slid / time) : 0;
  console.log(name, `${frames} frames`, `${speed} m/s`);
  return { fps: FPS, frames, speed, hips: hips.flatMap((h) => [h.x - mean.x, h.y, h.z - mean.z].map(round)), bones };
}

const all = JSON.parse(readFileSync('public/assets/motion.json', 'utf8'));
for (const [ourName, theirs] of Object.entries(CLIPS)) all[ourName] = convert(theirs);
writeFileSync('public/assets/motion.json', JSON.stringify(all));
