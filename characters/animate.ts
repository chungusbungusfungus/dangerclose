// Motion for the rigged people, worked out each frame on top of their built poses: walking, limping,
// lunging, flinching and falling. A bone's pose is a turn in the character's own space (faces +Z, up +Y),
// so swinging a leg means turning it and everything below it the same way.
import { Quaternion, Vector3 } from 'three/webgpu';
import type { PoseData } from './load.ts';

type Q = [number, number, number, number];
export type Bones = Record<string, Q>;
export interface Frame { root: [number, number, number]; bones: Bones }

const X = new Vector3(1, 0, 0), Y = new Vector3(0, 1, 0), Z = new Vector3(0, 0, 1);
const a = new Quaternion(), b = new Quaternion();
const P = 'mixamorig';
const fingers = (side: string) => ['Index', 'Middle', 'Pinky', 'Ring', 'Thumb'].flatMap((f) => [1, 2, 3].map((k) => `${side}Hand${f}${k}`));
const arm = (side: string) => [`${side}Arm`, `${side}ForeArm`, `${side}Hand`, ...fingers(side)];
const head = ['Neck', 'Head'];
const upper = ['Spine', 'Spine1', 'Spine2', 'LeftShoulder', 'RightShoulder', ...head, ...arm('Left'), ...arm('Right')];
const leg = (side: string) => [`${side}UpLeg`, `${side}Leg`, `${side}Foot`, `${side}ToeBase`];

export function frame(): Frame {
  return { root: [0, 0, 0], bones: {} };
}

/** Copy of `from`, or a mix of `from` and `to`, into `out`. */
export function mix(out: Frame, from: PoseData, to: PoseData, t: number): Frame {
  for (let i = 0; i < 3; i++) out.root[i] = from.root[i] + (to.root[i] - from.root[i]) * t;
  for (const name in from.bones) {
    a.set(...from.bones[name]);
    if (t > 0 && to.bones[name]) a.slerp(b.set(...to.bones[name]), t);
    const q = (out.bones[name] ??= [0, 0, 0, 1]);
    q[0] = a.x; q[1] = a.y; q[2] = a.z; q[3] = a.w;
  }
  return out;
}

export function turn(f: Frame, names: string[], axis: Vector3, angle: number) {
  if (!angle) return;
  b.setFromAxisAngle(axis, angle);
  for (const name of names) {
    const q = (f.bones[P + name] ??= [0, 0, 0, 1]);
    a.set(...q).premultiply(b);
    q[0] = a.x; q[1] = a.y; q[2] = a.z; q[3] = a.w;
  }
}

/** `phase` in radians, one full turn per two steps. `amount` 0 (standing) to 1 (full stride). */
export function soldierWalk(f: Frame, phase: number, amount: number) {
  for (const [side, offset] of [['Left', 0], ['Right', Math.PI]] as const) {
    const s = Math.sin(phase + offset), c = Math.cos(phase + offset);
    turn(f, leg(side), X, -s * 0.5 * amount);
    // the knee folds while the leg swings forward
    turn(f, leg(side).slice(1), X, Math.max(0, c) * 0.85 * amount);
    turn(f, leg(side).slice(2), X, -Math.max(0, c) * 0.3 * amount);
  }
  f.root[1] += (Math.abs(Math.cos(phase)) - 0.6) * 0.05 * amount;
  turn(f, upper, X, 0.08 * amount);
  turn(f, upper, Y, Math.sin(phase) * 0.05 * amount);
}

/** Uneven on purpose: one leg drags, the body rolls over it and the head hangs. */
export function zombieWalk(f: Frame, phase: number, amount: number, limp: number) {
  const bad = limp > 0.5 ? 'Left' : 'Right';
  for (const [side, offset] of [['Left', 0], ['Right', Math.PI]] as const) {
    const s = Math.sin(phase + offset), c = Math.cos(phase + offset);
    const k = side === bad ? 0.35 : 1;
    turn(f, leg(side), X, -s * 0.48 * amount * k);
    turn(f, leg(side).slice(1), X, Math.max(0, c) * 0.9 * amount * k);
  }
  const sway = Math.sin(phase);
  turn(f, upper, Z, sway * 0.09 * amount + (limp - 0.5) * 0.12);
  turn(f, upper, X, (0.12 + 0.05 * Math.cos(phase * 2)) * amount);
  turn(f, head, Z, Math.sin(phase * 0.5 + limp * 9) * 0.25);
  turn(f, arm('Left'), X, Math.sin(phase + 1) * 0.16);
  turn(f, arm('Right'), X, Math.sin(phase + 3.6) * 0.2);
  f.root[1] += (Math.abs(Math.cos(phase)) - 0.7) * 0.05 * amount;
}

/** `t` 0 to 1: a bite or a blow. */
export function lunge(f: Frame, t: number) {
  const s = Math.sin(t * Math.PI);
  turn(f, upper, X, s * 0.35);
  turn(f, [...arm('Left'), ...arm('Right')], X, -s * 0.45);
}

export function flinch(f: Frame, t: number, side: number) {
  turn(f, upper, X, -t * 0.3);
  turn(f, upper, Y, t * side * 0.35);
}

/** A kick of the rifle, seen on the shoulders. */
export function recoil(f: Frame, t: number) {
  turn(f, upper, X, -t * 0.03);
}

/** Limbs going loose as someone drops. `t` 0 to 1, `seed` picks how they land. */
export function collapse(f: Frame, t: number, seed: number) {
  const r = (n: number) => (Math.abs(Math.sin(seed * 12.9898 + n * 78.233) * 43758.5453) % 1);
  // let go of the standing pose, or reaching arms end up pointing at the sky
  for (const name in f.bones) {
    a.set(...f.bones[name]).slerp(b.identity(), t * 0.92);
    const q = f.bones[name];
    q[0] = a.x; q[1] = a.y; q[2] = a.z; q[3] = a.w;
  }
  turn(f, arm('Left'), Z, t * (r(1) * 1.9 - 0.5));
  turn(f, arm('Right'), Z, t * (0.5 - r(2) * 1.9));
  turn(f, leg('Left'), Z, t * r(3) * 0.35);
  turn(f, leg('Right'), Z, -t * r(4) * 0.35);
  // knees give first, then lie nearly straight
  const buckle = Math.sin(t * Math.PI) * 0.9 + t * r(5) * 0.3;
  turn(f, leg('Left').slice(1), X, buckle);
  turn(f, leg('Right').slice(1), X, buckle * r(6));
  turn(f, head, Y, t * (r(7) * 1.4 - 0.7));
}
