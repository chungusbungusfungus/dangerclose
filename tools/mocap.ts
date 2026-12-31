// Turns CMU motion-capture recordings (BVH) into looping clips for our rig: public/assets/motion.json.
// Usage: npx tsx tools/mocap.ts <cmu-mocap/data>. Source and terms in ASSETS.md.
import { readFileSync, writeFileSync } from 'node:fs';
import { Quaternion, Vector3 } from 'three';

const data = process.argv[2];
const CLIPS: Record<string, { file: string; min: number; max: number }> = {
  walk: { file: '035/35_01', min: 0.8, max: 1.4 },
  run: { file: '009/09_01', min: 0.55, max: 0.9 },
  march: { file: '020/20_08', min: 0.9, max: 2.6 },
  march2: { file: '021/21_08', min: 0.9, max: 2.6 },
  limp: { file: '077/77_19', min: 0.9, max: 2.6 },
  wounded: { file: '139/139_19', min: 0.9, max: 2.6 },
  drunk: { file: '137/137_16', min: 1.2, max: 3 },
  idle: { file: '140/140_06', min: 2.5, max: 4 },
};
const FPS = 30;

// ---- our rig's rest pose, read from a character file
const glb = readFileSync('public/assets/characters/soldier.glb');
const json = JSON.parse(glb.subarray(20, 20 + glb.readUInt32LE(12)).toString());
const rest = new Map<string, Vector3>();
const parentOf = new Map<string, string | null>();
function visit(i: number, p: Vector3, q: Quaternion, s: number, parent: string | null) {
  const n = json.nodes[i];
  const pos = new Vector3(...((n.translation ?? [0, 0, 0]) as [number, number, number])).multiplyScalar(s).applyQuaternion(q).add(p);
  const rot = q.clone().multiply(new Quaternion(...((n.rotation ?? [0, 0, 0, 1]) as [number, number, number, number])));
  const name = (n.name ?? '').replace(/^mixamorig:?/, '');
  const bone = (n.name ?? '').startsWith('mixamorig');
  if (bone) { rest.set(name, pos); parentOf.set(name, parent); }
  for (const c of n.children ?? []) visit(c, pos, rot, s * (n.scale?.[0] ?? 1), bone ? name : parent);
}
for (const r of json.scenes[json.scene ?? 0].nodes) visit(r, new Vector3(), new Quaternion(), 1, null);

/** Our bone, the recorded joint that drives it, and the child that gives its direction (where that matters). */
const MAP: [string, string, string?][] = [
  ['Hips', 'Hips'], ['Spine', 'LowerBack'], ['Spine1', 'Spine'], ['Spine2', 'Spine1'], ['Neck', 'Neck1'], ['Head', 'Head'],
  ...['Left', 'Right'].flatMap((s): [string, string, string?][] => [
    [`${s}Shoulder`, `${s}Shoulder`], [`${s}Arm`, `${s}Arm`, `${s}ForeArm`], [`${s}ForeArm`, `${s}ForeArm`, `${s}Hand`],
    [`${s}Hand`, `${s}Hand`], [`${s}UpLeg`, `${s}UpLeg`, `${s}Leg`], [`${s}Leg`, `${s}Leg`, `${s}Foot`],
    [`${s}Foot`, `${s}Foot`, `${s}ToeBase`], [`${s}ToeBase`, `${s}ToeBase`],
  ]),
];

interface Joint { name: string; parent: number; offset: Vector3; channels: string[] }
function parse(path: string) {
  const t = readFileSync(path, 'utf8').split(/\s+/).filter(Boolean);
  const joints: Joint[] = [];
  const stack: number[] = [];
  let i = 0, open = -1;
  for (; t[i] !== 'MOTION'; i++) {
    if (t[i] === 'ROOT' || t[i] === 'JOINT') { open = joints.push({ name: t[++i], parent: stack.at(-1) ?? -1, offset: new Vector3(), channels: [] }) - 1; }
    else if (t[i] === 'End') { open = -2; i++; }
    else if (t[i] === '{') stack.push(open);
    else if (t[i] === '}') stack.pop();
    else if (t[i] === 'OFFSET') { if (stack.at(-1)! >= 0) joints[stack.at(-1)!].offset.set(+t[i + 1], +t[i + 2], +t[i + 3]); i += 3; }
    else if (t[i] === 'CHANNELS') { const n = +t[++i]; joints[stack.at(-1)!].channels = t.slice(i + 1, i + 1 + n); i += n; }
  }
  const frames = +t[i + 2], dt = +t[i + 5];
  const values = t.slice(i + 6).map(Number);
  return { joints, frames, dt, values };
}

const AXIS: Record<string, Vector3> = { X: new Vector3(1, 0, 0), Y: new Vector3(0, 1, 0), Z: new Vector3(0, 0, 1) };

function convert(name: string) {
  const c = CLIPS[name];
  const b = parse(`${data}/${c.file}.bvh`);
  const byName = new Map(b.joints.map((j, i) => [j.name, i]));
  const width = b.joints.reduce((n, j) => n + j.channels.length, 0);
  const step = Math.round(1 / FPS / b.dt);
  const restPos: Vector3[] = [];
  for (const j of b.joints) restPos.push(j.parent < 0 ? new Vector3() : restPos[j.parent].clone().add(j.offset));
  const floorRef = Math.min(...restPos.map((p) => p.y));
  const scale = rest.get('Hips')!.y / -floorRef;
  const fix = new Map<string, Quaternion>();
  for (const [ours, theirs, child] of MAP) {
    if (!child) continue;
    const a = rest.get(child)!.clone().sub(rest.get(ours)!).normalize();
    const d = restPos[byName.get(child)!].clone().sub(restPos[byName.get(theirs)!]).normalize();
    fix.set(ours, new Quaternion().setFromUnitVectors(a, d));
  }
  type F = { hips: Vector3; q: Map<string, Quaternion> };
  const frames: F[] = [];
  for (let f = 1; f < b.frames; f += step) {
    let at = f * width;
    const world: Quaternion[] = [];
    let hips = new Vector3();
    b.joints.forEach((j, i) => {
      const q = new Quaternion();
      for (const ch of j.channels) {
        const v = b.values[at++];
        if (ch.endsWith('rotation')) q.multiply(new Quaternion().setFromAxisAngle(AXIS[ch[0]], (v * Math.PI) / 180));
        else if (i === 0) hips.setComponent('XYZ'.indexOf(ch[0]), v);
      }
      world.push(j.parent < 0 ? q : world[j.parent].clone().multiply(q));
    });
    frames.push({ hips: hips.multiplyScalar(scale), q: new Map(MAP.map(([ours, theirs]) => [ours, world[byName.get(theirs)!].clone().multiply(fix.get(ours) ?? new Quaternion())])) });
  }

  // the most nearly repeating stretch
  const KEYS = ['LeftUpLeg', 'RightUpLeg', 'LeftLeg', 'RightLeg', 'Spine1', 'LeftArm', 'RightArm'];
  const apart = (a: F, z: F) => KEYS.reduce((s, k) => s + a.q.get(k)!.angleTo(z.q.get(k)!), 0);
  let best = { s: 6, n: 0, d: Infinity };
  for (let n = Math.round(c.min * FPS); n <= Math.round(c.max * FPS); n++) {
    for (let s = 6; s + n + 1 < frames.length; s++) {
      const d = apart(frames[s], frames[s + n]) + apart(frames[s + 1], frames[s + n + 1]);
      if (d < best.d) best = { s, n, d };
    }
  }
  if (!best.n) throw new Error(`${name}: no loop in ${frames.length} frames`);
  const loop = frames.slice(best.s, best.s + best.n);
  const travel = frames[best.s + best.n].hips.clone().sub(loop[0].hips).setY(0);
  const moving = travel.length() > 0.25;
  const forward = moving ? travel.clone().normalize() : new Vector3(0, 0, 1).applyQuaternion(loop[0].q.get('Hips')!).setY(0).normalize();
  const unturn = new Quaternion().setFromUnitVectors(forward, new Vector3(0, 0, 1));
  const origin = loop[0].hips.clone();
  const mean = new Vector3();
  const out = loop.map((f, i) => {
    const hips = f.hips.clone().sub(origin).addScaledVector(travel, -i / best.n).setY(0).applyQuaternion(unturn);
    mean.add(hips);
    const q = new Map([...f.q].map(([k, v]) => [k, unturn.clone().multiply(v)]));
    // fade the tail into what came just before the start, so the loop has no seam
    const blend = i - (best.n - 6);
    if (blend >= 0) {
      const before = frames[best.s - (6 - blend)];
      for (const [k, v] of q) v.slerp(unturn.clone().multiply(before.q.get(k)!), (blend + 1) / 7);
    }
    return { hips, y: f.hips.y, q };
  });
  mean.divideScalar(best.n);
  // stand it on the ground: the lowest foot over the whole loop sits where the rest foot does
  const at = (f: (typeof out)[number], bone: string): Vector3 => {
    const p = parentOf.get(bone)!;
    if (!p) return new Vector3(0, f.y, 0);
    const d = f.q.get(p) ?? new Quaternion();
    return at(f, p).add(rest.get(bone)!.clone().sub(rest.get(p)!).applyQuaternion(d));
  };
  const FEET = ['LeftToeBase', 'RightToeBase', 'LeftFoot', 'RightFoot'];
  const lift = Math.max(...FEET.map((k) => rest.get(k)!.y - Math.min(...out.map((f) => at(f, k).y))).filter((_, i) => i < 2));
  const round = (v: number) => Math.round(v * 10000) / 10000;
  const clip = {
    fps: FPS, frames: best.n, speed: moving ? round(travel.length() / (best.n / FPS)) : 0,
    hips: out.flatMap((f) => [f.hips.x - mean.x, f.y + lift - rest.get('Hips')!.y, f.hips.z - mean.z].map(round)),
    bones: Object.fromEntries(MAP.map(([k]) => [k, out.flatMap((f) => f.q.get(k)!.toArray().map(round))])),
  };
  console.log(name, `${best.n} frames`, `${clip.speed} m/s`, `seam ${best.d.toFixed(2)}`);
  return clip;
}

writeFileSync('public/assets/motion.json', JSON.stringify(Object.fromEntries(Object.keys(CLIPS).map((k) => [k, convert(k)]))));
