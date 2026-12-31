// The finished street, built from the simulation's own boxes: every wall, sandbag, barrier and car you see
// is where the sim says it is. Only things outside the play area (the street ends) are pure set dressing.
import {
  BoxGeometry, ClippingGroup, Group, InstancedMesh, Mesh, MeshStandardNodeMaterial, Object3D, Plane, PlaneGeometry,
  Vector3,
} from 'three/webgpu';
import { loadBuilding, sandbagWall, type BuildingName } from './index.ts';
import { debris, lampPost, litter, paving, poles, road } from './street.ts';
import { loadProp } from './props.ts';
import { mergeStatic } from './merge.ts';
import { tex } from './materials.ts';
import type { TimeOfDay } from '../effects/lighting.ts';
import { BOUNDS, B_X, DEMO_END, STREET_HALF, type Box } from '../sim/index.ts';

const WIDTH: Record<BuildingName, number> = { corner_drug: 9, corner_tap: 9, row_diner: 8, row_hardware: 10, row_flats: 9, row_loft: 11 };
const ROWS: BuildingName[] = ['row_diner', 'row_flats', 'row_hardware', 'row_loft'];
const TINTS = [undefined, 0xd9c4ae, undefined, 0xc0ac9c, 0xd8c0a8, 0x9a8c84];
const KERB = 5.1;
const WALK_Y = 0.13;

export interface Level {
  group: Group;
  lamps: Vector3[];
  /** The southern blocks are cut off at the sim's height so the high camera can see into the street. */
  cutaway(on: boolean, wires?: boolean): void;
}

export async function createLevel(boxes: Box[], time: TimeOfDay, demo = false): Promise<Level> {
  // the north-south streets: the battle has two junctions, the demo one
  const junctions = demo ? [0] : [0, B_X];
  const group = new Group();
  const north = new Group(), south = new Group(), ground = new Group();
  let picked = 0;
  const put = async (into: Group, name: BuildingName, x: number, z: number, turn: number, width = WIDTH[name]) => {
    const b = await loadBuilding(name, time, TINTS[picked++ % TINTS.length]);
    b.position.set(x, WALK_Y, z);
    b.rotation.y = turn;
    b.scale.x = width / WIDTH[name];
    into.add(b);
  };

  /** Lay fronts along a wall from `from` to `to` (metres along it), stretched to fill it exactly. */
  const run = async (into: Group, from: number, to: number, first: number, place: (name: BuildingName, at: number, width: number) => Promise<void>) => {
    const names: BuildingName[] = [];
    let total = 0;
    while (total < to - from - 4) {
      const n = ROWS[(first + names.length) % ROWS.length];
      names.push(n);
      total += WIDTH[n];
    }
    let at = from;
    for (const n of names) {
      const w = (WIDTH[n] * (to - from)) / total;
      await place(n, at, w);
      at += w;
    }
  };

  const tar = new MeshStandardNodeMaterial({ roughness: 0.95 });
  tar.map = await tex('tar.jpg', true, [8, 8]);
  tar.color.set(0x8a8a8a);
  const caps: Mesh[] = [];

  let k = 0;
  const roof = (into: Group, x: number, z: number, width: number, depth: number, y: number) => {
    const m = new Mesh(new PlaneGeometry(width, depth), tar);
    m.rotation.x = -Math.PI / 2;
    m.position.set(x, y, z);
    into.add(m);
    return m;
  };
  if (demo) await demoBlock();
  async function demoBlock() {
    const E = DEMO_END, W = STREET_HALF, C = 9, deep = 12.4;
    const front = (into: Group, faceZ: number, turn: number) => (name: BuildingName, at: number, width: number) =>
      put(into, name, turn ? at + width : at, faceZ, turn, width);
    const side = (into: Group, faceX: number, turn: number) => (name: BuildingName, at: number, width: number) =>
      put(into, name, faceX, turn > 0 ? at + width : at, turn, width);
    // the two streets running east-west: a corner building at the junction, then a row to the end wall
    for (const [into, faceZ, turn, west, east] of [
      [north, -W, 0, 'corner_drug', 'corner_tap'], [south, W, Math.PI, 'corner_tap', 'corner_drug'],
    ] as const) {
      const lay = front(into, faceZ, turn);
      await lay(west, -W - C, C);
      await lay(east, W, C);
      await run(into, -E, -W - C, 0, lay);
      await run(into, W + C, E, 2, lay);
    }
    // the two running north-south, past the corner buildings
    for (const [faceX, turn] of [[-W, Math.PI / 2], [W, -Math.PI / 2]]) {
      await run(north, -E, -W - deep, faceX < 0 ? 1 : 3, side(north, faceX, turn));
      await run(south, W + deep, E, faceX < 0 ? 2 : 0, side(south, faceX, turn));
    }
    // the four dead ends
    await run(north, -W, W, 1, front(north, -E, 0));
    await run(south, -W, W, 3, front(south, E, Math.PI));
    await run(north, -W, W, 0, side(north, -E, Math.PI / 2));
    await run(north, -W, W, 2, side(north, E, -Math.PI / 2));
    // roofs over the middles, seen only from above, and lids on the cut-off southern ones
    for (const b of boxes.filter((b) => b.kind === 'building')) {
      const isSouth = b.minZ >= W;
      const wide = b.maxX - b.minX, long = b.maxZ - b.minZ, x = b.minX + wide / 2, z = b.minZ + long / 2;
      if (wide > 20 && long > 20) roof(isSouth ? south : north, x, z, wide - 13, long - 13, isSouth ? 4.9 : 8.5);
      if (isSouth) caps.push(roof(new Group(), x, z, wide, long, b.height + 0.18));
    }
  }

  for (const box of demo ? [] : boxes.filter((b) => b.kind === 'building')) {
    const isSouth = box.minZ >= STREET_HALF;
    const into = isSouth ? south : north;
    const faceZ = isSouth ? box.minZ : box.maxZ;
    // which sides of this block look onto a north-south street
    const westOpen = box.minX > BOUNDS.minX + 1, eastOpen = box.maxX < BOUNDS.maxX - 1;
    // along the cross street, with a corner building at each street end
    const C = 9;
    let from = box.minX, to = box.maxX;
    // a front faces +Z in its own space: turned half round on the south side, so `x` then runs west
    const cross = (name: BuildingName, at: number, width: number) =>
      put(into, name, isSouth ? at + width : at, faceZ, isSouth ? Math.PI : 0, width);
    // each corner model has one finished side, which has to be the one on the street end
    if (westOpen) { await cross(isSouth ? 'corner_drug' : 'corner_tap', from, C); from += C; }
    if (eastOpen) { to -= C; await cross(isSouth ? 'corner_tap' : 'corner_drug', to, C); }
    await run(into, from, to, k, cross);
    // down the sides
    const depth = 12.4;
    const z0 = isSouth ? box.minZ + depth : box.minZ, z1 = isSouth ? box.maxZ : box.maxZ - depth;
    for (const [open, faceX, turn] of [[westOpen, box.minX, -Math.PI / 2], [eastOpen, box.maxX, Math.PI / 2]] as const) {
      if (!open) continue;
      await run(into, z0, z1, k + 2, (name, at, width) => put(into, name, faceX, turn > 0 ? at + width : at, turn, width));
    }
    // the middle of the block, seen only from above
    const w = box.maxX - box.minX - 13, d = box.maxZ - box.minZ - 13;
    const fill = new Mesh(new PlaneGeometry(w, d), tar);
    fill.rotation.x = -Math.PI / 2;
    fill.position.set((box.minX + box.maxX) / 2, isSouth ? 4.9 : 8.5, (box.minZ + box.maxZ) / 2);
    into.add(fill);
    if (isSouth) {
      // lid on the cut-off block
      const cap = new Mesh(new PlaneGeometry(box.maxX - box.minX, box.maxZ - box.minZ), tar);
      cap.rotation.x = -Math.PI / 2;
      cap.position.set((box.minX + box.maxX) / 2, box.height + 0.18, (box.minZ + box.maxZ) / 2);
      caps.push(cap);
    }
    k++;
  }

  if (!demo) {
    // the ends of the streets, just outside the play area, so no camera sees the world stop
    for (const cx of [0, B_X]) {
      await put(north, 'row_hardware', cx - 9.5, BOUNDS.minZ - 4, 0);
      await put(north, 'row_loft', cx + 0.6, BOUNDS.minZ - 4, 0);
      await put(south, 'row_diner', cx - 1, BOUNDS.maxZ + 4, Math.PI);
      await put(south, 'row_flats', cx + 8, BOUNDS.maxZ + 4, Math.PI);
    }
    for (const [x, turn] of [[BOUNDS.minX - 3, Math.PI / 2], [BOUNDS.maxX + 3, -Math.PI / 2]]) {
      await put(north, 'row_flats', x, turn > 0 ? 0 : -9, turn);
      await put(north, 'row_diner', x, turn > 0 ? 8.5 : 0, turn);
    }
  }

  // road, pavements and kerbs
  ground.add(await road(0, time === 'night' ? 0.7 : 0.4, demo ? undefined : B_X));
  const walk = await paving();
  const stone = new MeshStandardNodeMaterial({ color: 0x8a8a8c, roughness: 0.85 });
  stone.map = await tex('ph/rough_concrete_diff.jpg', true, [1, 1]);
  const kerbs: [number, number, boolean][] = [];
  const edges = demo ? [-DEMO_END - 16, 0, DEMO_END + 16] : [BOUNDS.minX - 12, 0, B_X, BOUNDS.maxX + 12];
  for (let i = 0; i < edges.length - 1; i++) {
    const x0 = edges[i] + (i === 0 ? 0 : KERB), x1 = edges[i + 1] - (i === edges.length - 2 ? 0 : KERB);
    for (const s of [-1, 1]) {
      const depth = 60 - KERB;
      const g = new BoxGeometry(x1 - x0, WALK_Y, depth);
      const pos = g.attributes.position, uv = g.attributes.uv;
      for (let v = 0; v < pos.count; v++) uv.setXY(v, pos.getX(v), pos.getZ(v));
      const slab = new Mesh(g, walk);
      slab.position.set((x0 + x1) / 2, WALK_Y / 2, s * (KERB + depth / 2));
      slab.receiveShadow = true;
      ground.add(slab);
      for (let x = x0 + 0.5; x < x1; x++) kerbs.push([x, s * KERB, true]);
      for (let z = KERB + 0.5; z < 58; z++) {
        if (i > 0) kerbs.push([x0, s * z, false]);
        if (i < edges.length - 2) kerbs.push([x1, s * z, false]);
      }
    }
  }
  const curb = new InstancedMesh(new BoxGeometry(0.19, 0.16, 0.98), stone, kerbs.length);
  const o = new Object3D();
  kerbs.forEach(([x, z, along], i) => {
    o.position.set(x, 0.072, z);
    o.rotation.y = along ? Math.PI / 2 : 0;
    o.updateMatrix();
    curb.setMatrixAt(i, o.matrix);
  });
  curb.receiveShadow = curb.castShadow = true;
  curb.computeBoundingSphere();
  ground.add(curb);

  const lamps: Vector3[] = [];
  // poles and wires: from above they are only lines across the picture
  const overhead = new Group();
  for (const cx of junctions) {
    const dressing = new Group();
    await litter(dressing, 0);
    await debris(dressing, 0);
    const wires = poles();
    wires.position.x = cx;
    overhead.add(wires);
    dressing.position.x = cx;
    ground.add(dressing);
    for (const [x, z, turn] of [[-5.6, -9.6, 0], [5.6, -23, Math.PI], [-5.6, -38, 0], [5.6, 9.6, Math.PI]]) {
      const lamp = lampPost(time === 'night');
      lamp.group.position.set(cx + x, WALK_Y, z);
      lamp.group.rotation.y = turn;
      ground.add(lamp.group);
      lamps.push(lamp.head.clone().applyAxisAngle(new Vector3(0, 1, 0), turn).add(lamp.group.position));
    }
    for (const [x, z] of [[1.9, 2.2], [-2.6, -14], [2.1, 12.5]]) ground.add(await loadProp('water_manhole_cover', cx + x, 0.004, z));
  }

  // cover and cars, one for each box in the sim
  for (const b of boxes) {
    const w = b.maxX - b.minX, d = b.maxZ - b.minZ, cx = b.minX + w / 2, cz = b.minZ + d / 2;
    const alongX = w > d, long = Math.max(w, d), short = Math.min(w, d);
    const end = (s: number) => new Vector3(cx + (alongX ? (s * long) / 2 : 0), 0, cz + (alongX ? 0 : (s * long) / 2));
    if (b.kind === 'sandbag') ground.add(await sandbagWall(end(-1), end(1), 9, b.id));
    else if (b.kind === 'car') {
      const car = await loadProp('covered_car', cx, 0, cz, alongX ? Math.PI / 2 : 0);
      car.scale.set(short / 1.8, b.height / 1.5, long / 4.4);
      ground.add(car);
    } else if (b.kind === 'barrier') {
      const n = Math.round(long / 1.4);
      for (let i = 0; i < n; i++) {
        const s = (i + 0.5) / n - 0.5;
        const piece = await loadProp('concrete_road_barrier', cx + (alongX ? s * long : 0), 0, cz + (alongX ? 0 : s * long), alongX ? 0 : Math.PI / 2);
        piece.scale.set(long / n / 1.6, b.height / 0.8, short / 0.6);
        ground.add(piece);
      }
    }
  }

  const height = boxes.find((b) => b.kind === 'building' && b.minZ >= STREET_HALF)!.height + 0.2;
  // Always clipping, only higher or lower, so switching views never rebuilds a shader.
  const plane = new Plane(new Vector3(0, -1, 0), height);
  const clip = new ClippingGroup();
  clip.clippingPlanes = [plane];
  clip.clipShadows = true;
  clip.add(mergeStatic(south));
  const lids = new Group();
  lids.add(...caps);
  group.add(mergeStatic(ground), mergeStatic(north), clip, lids, mergeStatic(overhead));
  return {
    group,
    lamps,
    cutaway(on, wires = !on) {
      plane.constant = on ? height : 1000;
      lids.visible = on;
      overhead.visible = wires;
    },
  };
}
