// 1 m walking grid: A* for soldiers, one shared distance field for the zombies.
import { BOUNDS } from './level.ts';
import { UNIT_RADIUS } from './geom.ts';
import type { Box, Point } from './types.ts';

const W = BOUNDS.maxX - BOUNDS.minX;
const H = BOUNDS.maxZ - BOUNDS.minZ;
const STEPS = [[1, 0, 1], [-1, 0, 1], [0, 1, 1], [0, -1, 1], [1, 1, 1.414], [1, -1, 1.414], [-1, 1, 1.414], [-1, -1, 1.414]];

export interface Grid { blocked: Uint8Array }

const cellX = (x: number) => Math.min(W - 1, Math.max(0, Math.floor(x - BOUNDS.minX)));
const cellZ = (z: number) => Math.min(H - 1, Math.max(0, Math.floor(z - BOUNDS.minZ)));
const cellOf = (x: number, z: number) => cellZ(z) * W + cellX(x);
const centre = (c: number): Point => ({ x: BOUNDS.minX + (c % W) + 0.5, z: BOUNDS.minZ + Math.floor(c / W) + 0.5 });

export function buildGrid(boxes: Box[]): Grid {
  const blocked = new Uint8Array(W * H);
  const r = UNIT_RADIUS + 0.05;
  for (let c = 0; c < W * H; c++) {
    const p = centre(c);
    if (boxes.some((b) => p.x > b.minX - r && p.x < b.maxX + r && p.z > b.minZ - r && p.z < b.maxZ + r)) blocked[c] = 1;
  }
  return { blocked };
}

function nearestOpen(g: Grid, c: number): number {
  if (!g.blocked[c]) return c;
  for (let r = 1; r < 30; r++) {
    for (let dz = -r; dz <= r; dz++) {
      for (let dx = -r; dx <= r; dx++) {
        const x = (c % W) + dx, z = Math.floor(c / W) + dz;
        if (x >= 0 && x < W && z >= 0 && z < H && !g.blocked[z * W + x]) return z * W + x;
      }
    }
  }
  return c;
}

/** Nearest place a body can stand to the given point. */
export function walkablePoint(g: Grid, x: number, z: number): Point {
  const c = cellOf(x, z);
  if (!g.blocked[c] && x > BOUNDS.minX && x < BOUNDS.maxX && z > BOUNDS.minZ && z < BOUNDS.maxZ) return { x, z };
  return centre(nearestOpen(g, c));
}

export function walkableLine(g: Grid, ax: number, az: number, bx: number, bz: number): boolean {
  const n = Math.ceil(Math.hypot(bx - ax, bz - az) / 0.25);
  for (let i = 1; i < n; i++) {
    if (g.blocked[cellOf(ax + ((bx - ax) * i) / n, az + ((bz - az) * i) / n)]) return false;
  }
  return true;
}

function neighbours(g: Grid, c: number, visit: (n: number, cost: number) => void): void {
  const x = c % W, z = (c / W) | 0;
  for (const [dx, dz, cost] of STEPS) {
    const nx = x + dx, nz = z + dz;
    if (nx < 0 || nx >= W || nz < 0 || nz >= H || g.blocked[nz * W + nx]) continue;
    if (dx && dz && (g.blocked[z * W + nx] || g.blocked[nz * W + x])) continue;
    visit(nz * W + nx, cost);
  }
}

class Heap {
  private items: [number, number][] = [];
  get size() { return this.items.length; }
  push(key: number, value: number) {
    const a = this.items;
    let i = a.push([key, value]) - 1;
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (a[p][0] <= a[i][0]) break;
      [a[p], a[i]] = [a[i], a[p]];
      i = p;
    }
  }
  pop(): [number, number] {
    const a = this.items;
    const top = a[0];
    const last = a.pop()!;
    if (a.length) {
      a[0] = last;
      for (let i = 0; ; ) {
        let m = i;
        for (const k of [2 * i + 1, 2 * i + 2]) if (k < a.length && a[k][0] < a[m][0]) m = k;
        if (m === i) break;
        [a[m], a[i]] = [a[i], a[m]];
        i = m;
      }
    }
    return top;
  }
}

/** Distance to the closest of the sources, from every cell. */
export function distanceField(g: Grid, sources: Point[]): Float32Array {
  const d = new Float32Array(W * H).fill(Infinity);
  const heap = new Heap();
  for (const s of sources) {
    const c = nearestOpen(g, cellOf(s.x, s.z));
    d[c] = 0;
    heap.push(0, c);
  }
  while (heap.size) {
    const [k, c] = heap.pop();
    if (k > d[c] + 1e-3) continue;
    neighbours(g, c, (n, cost) => {
      const nd = d[c] + cost;
      if (nd < d[n]) { d[n] = nd; heap.push(nd, n); }
    });
  }
  return d;
}

/** The next cell centre on the way down the field. */
export function downhill(g: Grid, field: Float32Array, x: number, z: number): Point | null {
  const c = nearestOpen(g, cellOf(x, z));
  let best = c, bd = field[c];
  neighbours(g, c, (n) => { if (field[n] < bd) { bd = field[n]; best = n; } });
  return Number.isFinite(bd) ? centre(best) : null;
}

export function findPath(g: Grid, from: Point, to: Point): Point[] {
  if (walkableLine(g, from.x, from.z, to.x, to.z)) return [{ ...to }];
  const start = nearestOpen(g, cellOf(from.x, from.z));
  const goal = nearestOpen(g, cellOf(to.x, to.z));
  const cost = new Float32Array(W * H).fill(Infinity);
  const prev = new Int32Array(W * H).fill(-1);
  const h = (c: number) => Math.hypot((c % W) - (goal % W), Math.floor(c / W) - Math.floor(goal / W));
  const heap = new Heap();
  cost[start] = 0;
  heap.push(h(start), start);
  while (heap.size) {
    const [, c] = heap.pop();
    if (c === goal) break;
    neighbours(g, c, (n, step) => {
      const nc = cost[c] + step;
      if (nc < cost[n]) { cost[n] = nc; prev[n] = c; heap.push(nc + h(n), n); }
    });
  }
  const path: Point[] = [{ ...to }];
  for (let c = prev[goal]; c >= 0 && c !== start; c = prev[c]) path.unshift(centre(c));
  return path;
}
