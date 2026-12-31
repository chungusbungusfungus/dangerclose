// The gray-box district: two four-way intersections, one for Group A (x 0) and one for Group B (x 55).
import type { Box, CoverPoint } from './types.ts';

export const BOUNDS = { minX: -48, maxX: 103, minZ: -52, maxZ: 52 };
export const STREET_HALF = 8;
export const B_X = 55;

/** The demo's one block: how far each street runs from the junction before a wall closes it. */
export const DEMO_END = 44;

export function buildLevel(demo = false): { boxes: Box[]; cover: CoverPoint[] } {
  const boxes: Box[] = [];
  const cover: CoverPoint[] = [];
  let id = 1000;
  const add = (kind: Box['kind'], minX: number, maxX: number, minZ: number, maxZ: number, height: number) => {
    boxes.push({ id, kind, minX, maxX, minZ, maxZ, height });
    return id++;
  };

  // Low cover with the side you stand on. Yaw is the way you face over it: 0 north, +90 west, -90 east.
  const north = 0, west = Math.PI / 2, east = -Math.PI / 2;
  const wall = (kind: Box['kind'], cx: number, cz: number, length: number, yaw: number) => {
    const alongX = yaw === north;
    const hw = alongX ? length / 2 : 0.35;
    const hd = alongX ? 0.35 : length / 2;
    const boxId = add(kind, cx - hw, cx + hw, cz - hd, cz + hd, 1.1);
    const places = Math.max(1, Math.floor(length / 1.6));
    for (let i = 0; i < places; i++) {
      const s = (i - (places - 1) / 2) * 1.6;
      cover.push({
        boxId, yaw,
        x: cx + (alongX ? s : yaw === west ? 0.8 : -0.8),
        z: cz + (alongX ? 0.8 : s),
      });
    }
  };

  if (demo) {
    const E = DEMO_END, far = E + 12;
    // the four corner blocks, then a wall across the end of each street
    for (const [x0, x1] of [[-far, -STREET_HALF], [STREET_HALF, far]]) {
      add('building', x0, x1, -far, -STREET_HALF, 10);
      add('building', x0, x1, STREET_HALF, far, 5);
    }
    add('building', -STREET_HALF, STREET_HALF, -far, -E, 10);
    add('building', -STREET_HALF, STREET_HALF, E, far, 5);
    add('building', -far, -E, -STREET_HALF, STREET_HALF, 10);
    add('building', E, far, -STREET_HALF, STREET_HALF, 10);
    wall('sandbag', -3.4, -3, 3.6, north);
    wall('sandbag', 3.4, -3, 3.6, north);
    wall('sandbag', -5.5, 1.6, 3.6, west);
    wall('sandbag', 5.5, 1.6, 3.6, east);
    wall('barrier', 0, 14, 4, north);
    add('car', -21, -16.4, -3, -1, 1.5);
    add('car', 2, 4, -24, -19.4, 1.5);
    add('car', 19, 23.6, 2.5, 4.5, 1.5);
    add('car', -4.5, -2.5, 25, 29.6, 1.5);
    return { boxes, cover };
  }

  // Blocks. The southern ones are low so the high camera can see into the street.
  for (const [x0, x1] of [[BOUNDS.minX, -STREET_HALF], [STREET_HALF, B_X - STREET_HALF], [B_X + STREET_HALF, BOUNDS.maxX]]) {
    add('building', x0, x1, BOUNDS.minZ, -STREET_HALF, 10);
    add('building', x0, x1, STREET_HALF, BOUNDS.maxZ, 5);
  }

  wall('sandbag', -3.4, -3, 3.6, north);
  wall('sandbag', 3.4, -3, 3.6, north);
  wall('sandbag', -5.5, 1.6, 3.6, west);
  wall('sandbag', B_X - 3.4, -3, 3.6, north);
  wall('sandbag', B_X + 3.4, -3, 3.6, north);
  wall('sandbag', B_X + 5.5, 1.6, 3.6, east);
  wall('barrier', 27, -2.5, 4, east);
  wall('barrier', 0, 14, 4, north);

  add('car', -21, -16.4, -3, -1, 1.5);
  add('car', 2, 4, -24, -19.4, 1.5);
  add('car', 36, 40.6, 2.5, 4.5, 1.5);
  add('car', B_X - 5, B_X - 3, -23, -18.4, 1.5);
  add('car', 76, 80.6, -5, -3, 1.5);

  return { boxes, cover };
}
