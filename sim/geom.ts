import type { Box, Hit, World } from './types.ts';

export const UNIT_RADIUS = 0.35;
export const ZOMBIE_RADIUS = 0.35;
export const EYE_HEIGHT = 1.62;
export const BODY_HEIGHT = 1.8;
export const HEAD_FROM = 1.48;

export function random(w: World): number {
  // mulberry32, with the state kept in the world.
  w.rng = (w.rng + 0x6d2b79f5) | 0;
  let t = w.rng;
  t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}

export const dist = (ax: number, az: number, bx: number, bz: number) => Math.hypot(ax - bx, az - bz);
export const yawTo = (dx: number, dz: number) => Math.atan2(-dx, -dz);

export function direction(yaw: number, pitch: number): [number, number, number] {
  const c = Math.cos(pitch);
  return [-Math.sin(yaw) * c, Math.sin(pitch), -Math.cos(yaw) * c];
}

function rayBox(o: number[], d: number[], b: Box): number {
  let near = 0;
  let far = Infinity;
  const min = [b.minX, 0, b.minZ];
  const max = [b.maxX, b.height, b.maxZ];
  for (let a = 0; a < 3; a++) {
    if (Math.abs(d[a]) < 1e-9) {
      if (o[a] < min[a] || o[a] > max[a]) return Infinity;
      continue;
    }
    let t0 = (min[a] - o[a]) / d[a];
    let t1 = (max[a] - o[a]) / d[a];
    if (t0 > t1) [t0, t1] = [t1, t0];
    near = Math.max(near, t0);
    far = Math.min(far, t1);
    if (near > far) return Infinity;
  }
  return near;
}

/** How far a ray goes before a box, up to `max`. `pad` thickens the boxes. */
export function boxDistance(w: World, origin: number[], dir: number[], max: number, pad = 0): number {
  let t = max;
  for (const b of w.boxes) {
    const tb = rayBox(origin, dir, pad
      ? { ...b, minX: b.minX - pad, maxX: b.maxX + pad, minZ: b.minZ - pad, maxZ: b.maxZ + pad, height: b.height + pad } : b);
    if (tb < t) t = tb;
  }
  return t;
}

/** Distance along the ray to an upright body, or Infinity. */
function rayBody(o: number[], d: number[], x: number, z: number, radius: number): number {
  const ox = o[0] - x;
  const oz = o[2] - z;
  const a = d[0] * d[0] + d[2] * d[2];
  if (a < 1e-9) return Infinity;
  const b = 2 * (ox * d[0] + oz * d[2]);
  const c = ox * ox + oz * oz - radius * radius;
  const disc = b * b - 4 * a * c;
  if (disc < 0) return Infinity;
  const t = (-b - Math.sqrt(disc)) / (2 * a);
  if (t < 0) return Infinity;
  const y = o[1] + d[1] * t;
  return y >= 0 && y <= BODY_HEIGHT ? t : Infinity;
}

export interface RayResult { t: number; point: [number, number, number]; hit: Hit }

/** The one line-of-fire test. AI sight, AI shots and player shots all come through here. */
export function raycast(
  w: World, origin: [number, number, number], dir: [number, number, number], maxT: number, ignoreUnit: number,
): RayResult {
  let t = maxT;
  let hit: Hit = { kind: 'none' };
  if (dir[1] < -1e-6) {
    const g = -origin[1] / dir[1];
    if (g < t) { t = g; hit = { kind: 'ground' }; }
  }
  for (const b of w.boxes) {
    const tb = rayBox(origin, dir, b);
    if (tb < t) { t = tb; hit = { kind: 'box', id: b.id }; }
  }
  for (const z of w.zombies) {
    if (!z.alive) continue;
    const tz = rayBody(origin, dir, z.x, z.z, ZOMBIE_RADIUS);
    if (tz < t) { t = tz; hit = { kind: 'zombie', id: z.id }; }
  }
  for (const u of w.units) {
    if (!u.alive || u.id === ignoreUnit) continue;
    const tu = rayBody(origin, dir, u.x, u.z, UNIT_RADIUS);
    if (tu < t) { t = tu; hit = { kind: 'unit', id: u.id }; }
  }
  return { t, point: [origin[0] + dir[0] * t, origin[1] + dir[1] * t, origin[2] + dir[2] * t], hit };
}

/** True if no solid box stands between two ground points at the given height. */
export function clearBetween(w: World, ax: number, az: number, bx: number, bz: number, y: number): boolean {
  const len = dist(ax, az, bx, bz);
  if (len < 1e-6) return true;
  const o = [ax, y, az];
  const d = [(bx - ax) / len, 0, (bz - az) / len];
  return w.boxes.every((b) => rayBox(o, d, b) > len);
}

export function pushOutOfBoxes(w: World, p: { x: number; z: number }, radius: number): void {
  for (const b of w.boxes) {
    const minX = b.minX - radius, maxX = b.maxX + radius, minZ = b.minZ - radius, maxZ = b.maxZ + radius;
    if (p.x <= minX || p.x >= maxX || p.z <= minZ || p.z >= maxZ) continue;
    const moves = [p.x - minX, maxX - p.x, p.z - minZ, maxZ - p.z];
    const m = Math.min(...moves);
    if (m === moves[0]) p.x = minX;
    else if (m === moves[1]) p.x = maxX;
    else if (m === moves[2]) p.z = minZ;
    else p.z = maxZ;
  }
}
