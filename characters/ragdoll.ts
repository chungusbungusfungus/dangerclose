// A small Verlet ragdoll: fifteen points tied by sticks, falling on the ground and the sim's boxes.
// Plain numbers only, so it can be tested without a renderer. World space, y up.
import type { Box } from '../sim/types.ts';

export const JOINTS = [
  'pelvis', 'lHip', 'rHip', 'neck', 'lShoulder', 'rShoulder', 'head',
  'lElbow', 'rElbow', 'lHand', 'rHand', 'lKnee', 'rKnee', 'lFoot', 'rFoot',
] as const;
export type Joint = (typeof JOINTS)[number];
export type Point3 = [number, number, number];

const RADIUS: Record<Joint, number> = {
  pelvis: 0.12, lHip: 0.1, rHip: 0.1, neck: 0.11, lShoulder: 0.1, rShoulder: 0.1, head: 0.12,
  lElbow: 0.06, rElbow: 0.06, lHand: 0.05, rHand: 0.05, lKnee: 0.08, rKnee: 0.08, lFoot: 0.07, rFoot: 0.07,
};
// [a, b, stiffness]: the trunk holds its shape, limbs hang from it
const STICKS: [Joint, Joint, number][] = [
  ['pelvis', 'lHip', 1], ['pelvis', 'rHip', 1], ['lHip', 'rHip', 1],
  ['neck', 'lShoulder', 1], ['neck', 'rShoulder', 1], ['lShoulder', 'rShoulder', 1],
  ['pelvis', 'neck', 0.6], ['lHip', 'lShoulder', 0.5], ['rHip', 'rShoulder', 0.5], ['lHip', 'rShoulder', 0.35], ['rHip', 'lShoulder', 0.35],
  ['pelvis', 'lShoulder', 0.4], ['pelvis', 'rShoulder', 0.4],
  ['neck', 'head', 1],
  ['lShoulder', 'lElbow', 1], ['lElbow', 'lHand', 1], ['rShoulder', 'rElbow', 1], ['rElbow', 'rHand', 1],
  ['lHip', 'lKnee', 1], ['lKnee', 'lFoot', 1], ['rHip', 'rKnee', 1], ['rKnee', 'rFoot', 1],
];
// joints that must not fold flat: kept at least this share of their first distance apart
const APART: [Joint, Joint, number][] = [
  ['lHip', 'lFoot', 0.45], ['rHip', 'rFoot', 0.45], ['lShoulder', 'lHand', 0.35], ['rShoulder', 'rHand', 0.35],
  ['pelvis', 'head', 0.82], ['lKnee', 'rKnee', 0.6], ['lFoot', 'rFoot', 0.6],
];
const AT = Object.fromEntries(JOINTS.map((j, i) => [j, i])) as Record<Joint, number>;
const STEP = 1 / 60;
/** Seconds after which a body is left where it lies. */
export const SETTLE = 3;

export interface Ragdoll {
  p: Float64Array; old: Float64Array; rest: number[]; apart: number[];
  boxes: Box[]; ground: (x: number, z: number) => number;
  age: number; spare: number;
}

export function createRagdoll(
  at: Record<Joint, Point3>, velocity: (joint: Joint, at: Point3) => Point3,
  ground: (x: number, z: number) => number, boxes: Box[],
): Ragdoll {
  const p = new Float64Array(JOINTS.length * 3), old = new Float64Array(JOINTS.length * 3);
  JOINTS.forEach((j, i) => {
    const v = velocity(j, at[j]);
    for (let k = 0; k < 3; k++) {
      p[i * 3 + k] = at[j][k];
      old[i * 3 + k] = at[j][k] - v[k] * STEP;
    }
  });
  const between = (a: Joint, b: Joint) => Math.hypot(at[a][0] - at[b][0], at[a][1] - at[b][1], at[a][2] - at[b][2]);
  const [x, , z] = at.pelvis;
  return {
    p, old, age: 0, spare: 0, ground,
    rest: STICKS.map(([a, b]) => between(a, b)),
    apart: APART.map(([a, b, share]) => between(a, b) * share),
    boxes: boxes.filter((b) => x > b.minX - 3 && x < b.maxX + 3 && z > b.minZ - 3 && z < b.maxZ + 3),
  };
}

export function point(r: Ragdoll, j: Joint): Point3 {
  const i = AT[j] * 3;
  return [r.p[i], r.p[i + 1], r.p[i + 2]];
}

function stick(p: Float64Array, a: number, b: number, length: number, stiff: number, onlyPush = false) {
  const dx = p[b] - p[a], dy = p[b + 1] - p[a + 1], dz = p[b + 2] - p[a + 2];
  const d = Math.hypot(dx, dy, dz) || 1e-6;
  if (onlyPush && d >= length) return;
  const s = ((d - length) / d) * 0.5 * stiff;
  p[a] += dx * s; p[a + 1] += dy * s; p[a + 2] += dz * s;
  p[b] -= dx * s; p[b + 1] -= dy * s; p[b + 2] -= dz * s;
}

/** Knees only bend one way: push one that has gone backwards out to the front of the hip-foot line. */
function knee(p: Float64Array, hip: number, k: number, foot: number) {
  const l = AT.lHip * 3, rr = AT.rHip * 3, pe = AT.pelvis * 3, n = AT.neck * 3;
  const ax = p[l] - p[rr], ay = p[l + 1] - p[rr + 1], az = p[l + 2] - p[rr + 2];     // across, to the body's left
  const ux = p[n] - p[pe], uy = p[n + 1] - p[pe + 1], uz = p[n + 2] - p[pe + 2];     // up the spine
  const fx = ay * uz - az * uy, fy = az * ux - ax * uz, fz = ax * uy - ay * ux;      // forward
  const len = Math.hypot(fx, fy, fz) || 1e-6;
  const off = ((p[k] - (p[hip] + p[foot]) / 2) * fx + (p[k + 1] - (p[hip + 1] + p[foot + 1]) / 2) * fy
    + (p[k + 2] - (p[hip + 2] + p[foot + 2]) / 2) * fz) / len;
  if (off >= 0) return;
  const s = (-off * 0.3) / len;
  p[k] += fx * s; p[k + 1] += fy * s; p[k + 2] += fz * s;
}

function collide(r: Ragdoll, j: number) {
  const { p, old } = r;
  const i = j * 3, radius = RADIUS[JOINTS[j]];
  const floor = r.ground(p[i], p[i + 2]) + radius;
  if (p[i + 1] < floor) {
    p[i + 1] = floor;
    // drag along the road
    old[i] += (p[i] - old[i]) * 0.35;
    old[i + 2] += (p[i + 2] - old[i + 2]) * 0.35;
  }
  for (const b of r.boxes) {
    const x0 = b.minX - radius, x1 = b.maxX + radius, z0 = b.minZ - radius, z1 = b.maxZ + radius, top = b.height + radius;
    const x = p[i], y = p[i + 1], z = p[i + 2];
    if (x <= x0 || x >= x1 || z <= z0 || z >= z1 || y >= top) continue;
    // out by the nearest face, the top included
    const out = [x - x0, x1 - x, z - z0, z1 - z, top - y];
    const side = out.indexOf(Math.min(...out));
    if (side === 4) {
      p[i + 1] = top;
      old[i] += (p[i] - old[i]) * 0.35;
      old[i + 2] += (p[i + 2] - old[i + 2]) * 0.35;
    } else {
      const k = side < 2 ? i : i + 2;
      p[k] = old[k] = [x0, x1, z0, z1][side];
    }
  }
}

function substep(r: Ragdoll) {
  const { p, old } = r;
  for (let i = 0; i < p.length; i++) {
    const v = (p[i] - old[i]) * 0.99;
    old[i] = p[i];
    p[i] += v - (i % 3 === 1 ? 9.8 * STEP * STEP : 0);
  }
  for (let pass = 0; pass < 6; pass++) {
    STICKS.forEach(([a, b, stiff], n) => stick(p, AT[a] * 3, AT[b] * 3, r.rest[n], stiff));
    APART.forEach(([a, b], n) => stick(p, AT[a] * 3, AT[b] * 3, r.apart[n], 0.5, true));
    knee(p, AT.lHip * 3, AT.lKnee * 3, AT.lFoot * 3);
    knee(p, AT.rHip * 3, AT.rKnee * 3, AT.rFoot * 3);
    for (let j = 0; j < JOINTS.length; j++) collide(r, j);
  }
}

/** Run the fall on by `dt` seconds. False once it has settled and need not be looked at again. */
export function stepRagdoll(r: Ragdoll, dt: number): boolean {
  if (r.age >= SETTLE) return false;
  r.spare += Math.min(dt, 0.2);
  while (r.spare >= STEP && r.age < SETTLE) {
    substep(r);
    r.spare -= STEP;
    r.age += STEP;
  }
  return true;
}
