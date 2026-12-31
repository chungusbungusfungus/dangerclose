// The one battle. Cameras and HUDs read this; only applyCommand and step change it.
import { separate, soldierAI, treat, walk, zombiesAI, MEDIC_SUPPLIES } from './ai.ts';
import { fire, melee, startReload, tickWeapon, WEAPONS } from './combat.ts';
import { dist, random, UNIT_RADIUS } from './geom.ts';
import { BOUNDS, B_X, buildLevel, DEMO_END } from './level.ts';
import { buildGrid, findPath, walkablePoint, type Grid } from './nav.ts';
import { TICKS_PER_SECOND } from './time.ts';
import type { Command, Group, OrderKind, Role, Slot, Unit, Waves, World, Zombie } from './types.ts';

const grids = new WeakMap<World, Grid>();
function gridFor(w: World): Grid {
  let g = grids.get(w);
  if (!g) grids.set(w, (g = buildGrid(w.boxes)));
  return g;
}

export interface Scenario {
  zombies?: number;   // default 50
  demo?: boolean;     // one closed block, one squad, waves without end
}

export function createWorld(seed: number, scenario: Scenario = {}): World {
  const { boxes, cover } = buildLevel(scenario.demo);
  const w: World = {
    seed, rng: seed | 0, tick: 0, boxes, cover, groups: [], units: [], zombies: [], controlledId: null, events: [], scent: [],
  };
  // Unit and zombie IDs share one damage path, so they must never overlap however big the horde.
  // Waves go on for ever, so the demo's soldiers are numbered far out of their reach.
  let unitId = scenario.demo ? 1_000_001 : 10001;
  const squad = (id: number, name: string, x: number, members: [Role, string][]) => {
    w.groups.push({ id, name, order: { kind: 'hold', x, z: 0 }, overrun: false, lastAlertTick: -100000 });
    for (const [role, unitName] of members) {
      w.units.push({
        id: unitId++, groupId: id, role, name: unitName, x, z: 2, yaw: 0, pitch: 0, health: 100, alive: true,
        mag: WEAPONS[role].mag, reserve: WEAPONS[role].reserve, reloadTicks: 0, cooldown: 0, kills: 0,
        supplies: role === 'medic' ? MEDIC_SUPPLIES : 0,
        driver: 'ai', input: null, resume: false, slot: { x, z: 2, yaw: 0, coverId: null }, path: [], targetId: null, aimTicks: 0,
      });
    }
  };
  if (scenario.demo) {
    squad(1, 'Alpha', 0, [['sergeant', 'Hale'], ['rifleman', 'Ortiz'], ['rifleman', 'Baker']]);
    const places: [number, number, number][] = [[0, 3.5, 0], [-4.7, 1.6, Math.PI / 2], [4.7, 1.6, -Math.PI / 2]];
    w.units.forEach((u, i) => {
      const [x, z, yaw] = places[i];
      Object.assign(u, { x, z, yaw, slot: { x, z, yaw, coverId: null } });
    });
    w.demo = { wave: 0, toSpawn: 0, nextTick: 3 * TICKS_PER_SECOND, nextId: 1 };
    return w;
  }
  squad(1, 'Alpha', 0, [['sergeant', 'Hale'], ['rifleman', 'Ortiz'], ['rifleman', 'Baker'], ['gunner', 'Nowak'], ['medic', 'Reed']]);
  squad(2, 'Bravo', B_X, [['sergeant', 'Imani'], ['rifleman', 'Park'], ['gunner', 'Vale'], ['rifleman', 'Cole']]);
  for (const g of w.groups) {
    assignSlots(w, g, g.order.x, 0);
    for (const u of w.units) if (u.groupId === g.id) Object.assign(u, { x: u.slot.x, z: u.slot.z, yaw: u.slot.yaw, path: [] });
  }
  spawnZombies(w, scenario.zombies ?? 50);
  return w;
}

/** Zombie IDs run from 1. The first 34 start on Alpha's streets, the rest on Bravo's. */
function spawnZombies(w: World, count: number): void {
  // [how many, x from, x to, z from, z to, first wake (s), last wake (s)]
  const waves = [
    [8, -6, 6, -40, -28, 0, 14],
    [16, -6, 6, -38, -26, 48, 50],
    [10, -36, -24, -6, 6, 49, 51],
    [9, B_X - 6, B_X + 6, -36, -26, 22, 23],
    [7, 80, 92, -6, 6, 21, 22],
  ];
  let id = 1;
  for (let round = 0; id <= count; round++) {
    for (const [n, x0, x1, z0, z1, t0, t1] of waves) {
      for (let i = 0; i < n && id <= count; i++) {
        const p = walkablePoint(gridFor(w), x0 + random(w) * (x1 - x0), z0 + random(w) * (z1 - z0));
        const z: Zombie = {
          id: id++, x: p.x, z: p.z, yaw: 0, health: 135, alive: true,
          speed: 2.8 + random(w) * 1.6,
          wakeTick: Math.round((t0 + random(w) * (t1 - t0) + round * 60) * TICKS_PER_SECOND),
          awake: false, attackCooldown: 0,
        };
        w.zombies.push(z);
      }
    }
  }
}

const MAX_ALIVE = 40;
const MAX_BODIES = 48;
const HEAL_AFTER = 5 * TICKS_PER_SECOND;

/** The demo: waves from the four street ends, fresh ammunition each wave, and slow healing out of a fight. */
function runWaves(w: World, d: Waves): void {
  let alive = 0;
  const bodies: Zombie[] = [];
  for (const z of w.zombies) if (z.alive) alive++; else bodies.push(z);
  if (bodies.length > MAX_BODIES) {
    const gone = new Set(bodies.sort((a, b) => a.diedTick! - b.diedTick!).slice(0, bodies.length - MAX_BODIES));
    w.zombies = w.zombies.filter((z) => !gone.has(z));
  }

  for (const u of w.units) {
    if (u.alive && u.health < 100 && w.tick % 2 === 0 && w.tick - (u.hurtTick ?? 0) > HEAL_AFTER) u.health++;
  }

  if (!d.toSpawn && !alive) {
    // cleared: a short breather, then the next one
    if (d.nextTick < w.tick) d.nextTick = w.tick + 6 * TICKS_PER_SECOND;
    if (d.nextTick > w.tick) return;
    d.wave++;
    d.toSpawn = 8 + 4 * d.wave;
    for (const u of w.units) {
      if (!u.alive) continue;
      u.mag = WEAPONS[u.role].mag;
      u.reserve = WEAPONS[u.role].reserve;
      u.reloadTicks = 0;
    }
  }
  if (!d.toSpawn || w.tick < d.nextTick || alive >= MAX_ALIVE) return;
  d.nextTick = w.tick + Math.max(6, 24 - d.wave * 2);
  d.toSpawn--;
  const end = Math.floor(random(w) * 4);
  const out = DEMO_END - 2 - random(w) * 3, across = (random(w) - 0.5) * 11;
  const p = walkablePoint(gridFor(w),
    end < 2 ? across : end === 2 ? -out : out, end === 0 ? -out : end === 1 ? out : across);
  const runner = random(w) < Math.min(0.3, 0.04 * d.wave);
  w.zombies.push({
    id: d.nextId++, x: p.x, z: p.z, yaw: Math.atan2(p.x, p.z), health: 135, alive: true,
    speed: runner ? 2.5 + random(w) * 0.7 : 0.9 + random(w) * 0.4,
    wakeTick: w.tick, awake: true, attackCooldown: 0,
  });
}

/** Give each living member a place near the point, behind low cover where there is some. */
function assignSlots(w: World, group: Group, x: number, z: number): void {
  const grid = gridFor(w);
  const members = w.units.filter((u) => u.groupId === group.id && u.alive);
  const spots = w.cover
    .filter((c) => dist(c.x, c.z, x, z) < 8)
    .sort((a, b) => dist(a.x, a.z, x, z) - dist(b.x, b.z, x, z));
  const faceYaw = spots[0]?.yaw ?? 0;
  members.forEach((u, i) => {
    let slot: Slot;
    const c = spots[i];
    if (c) slot = { x: c.x, z: c.z, yaw: c.yaw, coverId: c.boxId };
    else {
      const k = i - spots.length;
      const p = walkablePoint(grid, x + ((k % 3) - 1) * 1.8, z + Math.floor(k / 3) * 1.8 + 1);
      slot = { x: p.x, z: p.z, yaw: faceYaw, coverId: null };
    }
    u.slot = slot;
    u.path = findPath(grid, u, slot);
  });
}

function order(w: World, groupId: number, kind: OrderKind, x: number, z: number): void {
  const group = w.groups.find((g) => g.id === groupId);
  if (!group) return;
  if (kind === 'hold') {
    group.order = { kind, x, z };
    for (const u of w.units) {
      if (u.groupId !== groupId || !u.alive) continue;
      // Settle into cover if it is a step away, otherwise stay put.
      // Two soldiers told to share one spot would shove each other forever.
      const c = w.cover.find((p) => dist(p.x, p.z, u.x, u.z) < 1.5 && !w.units.some(
        (o) => o !== u && o.alive && o.groupId === groupId && dist(o.slot.x, o.slot.z, p.x, p.z) < 0.7));
      u.slot = c ? { x: c.x, z: c.z, yaw: c.yaw, coverId: c.boxId } : { x: u.x, z: u.z, yaw: u.yaw, coverId: null };
      u.path = [];
    }
    return;
  }
  const p = walkablePoint(gridFor(w), x, z);
  group.order = { kind, x: p.x, z: p.z };
  assignSlots(w, group, p.x, p.z);
}

export function applyCommand(w: World, cmd: Command): void {
  const driven = w.units.find((u) => u.id === w.controlledId);
  const handBack = () => {
    if (!driven) return;
    driven.driver = 'ai';
    driven.input = null;
    driven.resume = true;
    w.controlledId = null;
  };
  switch (cmd.type) {
    case 'order':
      order(w, cmd.groupId, cmd.kind, cmd.x, cmd.z);
      break;
    case 'takeControl': {
      const u = w.units.find((m) => m.id === cmd.unitId);
      if (!u || !u.alive || u === driven) return;
      handBack();
      u.driver = 'player';
      u.input = null;
      w.controlledId = u.id;
      break;
    }
    case 'release':
      handBack();
      break;
    case 'input':
      if (driven) {
        driven.input = { ...cmd.input };
        driven.yaw = cmd.input.yaw;
        driven.pitch = cmd.input.pitch;
      }
      break;
    case 'reload':
      if (driven) startReload(driven);
      break;
    case 'melee':
      if (driven) melee(w, driven);
      break;
  }
}

function drive(w: World, u: Unit): void {
  const i = u.input;
  if (!i) return;
  const len = Math.hypot(i.moveX, i.moveZ);
  if (len > 0) {
    // a soldier in kit: a brisk walk, and a jog with Shift
    const speed = i.aim ? 1.2 : i.run ? 3.6 : 1.9;
    walk(w, u, u.x + i.moveX / len, u.z + i.moveZ / len, speed, UNIT_RADIUS);
    u.x = Math.min(BOUNDS.maxX, Math.max(BOUNDS.minX, u.x));
    u.z = Math.min(BOUNDS.maxZ, Math.max(BOUNDS.minZ, u.z));
  }
  if (i.fire) fire(w, u);
}

/** A radio call is only made when a group really is in trouble, and not again for a while. */
function watchForOverrun(w: World): void {
  for (const g of w.groups) {
    const members = w.units.filter((u) => u.groupId === g.id && u.alive);
    if (!members.length) { g.overrun = false; continue; }
    const close = w.zombies.filter((z) => z.alive && members.some((u) => dist(u.x, u.z, z.x, z.z) < 12)).length;
    const bad = close >= Math.max(5, members.length + 1);
    if (bad && !g.overrun && w.tick - g.lastAlertTick > 25 * TICKS_PER_SECOND) {
      g.overrun = true;
      g.lastAlertTick = w.tick;
      w.events.push({ tick: w.tick, type: 'overrun', groupId: g.id });
    } else if (close < 4) g.overrun = false;
  }
}

export function step(w: World): void {
  w.tick++;
  const grid = gridFor(w);
  for (const u of w.units) {
    if (!u.alive) continue;
    tickWeapon(u);
    if (u.meleeTicks) u.meleeTicks--;
    const x = u.x, z = u.z;
    if (u.driver === 'player') drive(w, u);
    else soldierAI(w, grid, u);
    // Same rule whoever is driving: a medic standing still and not shooting patches people up.
    if (u.role === 'medic' && u.x === x && u.z === z && u.cooldown === 0) treat(w, u);
  }
  zombiesAI(w, grid);
  separate(w);
  if (w.demo) runWaves(w, w.demo);
  else if (w.tick % 15 === 0) watchForOverrun(w);
  const keep = w.tick - 2 * TICKS_PER_SECOND;
  if (w.events.length && w.events[0].tick < keep) w.events = w.events.filter((e) => e.tick >= keep);
}
