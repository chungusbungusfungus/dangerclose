// What a soldier does when nobody is driving, and what every zombie does.
import { applyDamage, fire, startReload, WEAPONS } from './combat.ts';
import { clearBetween, direction, dist, pushOutOfBoxes, random, raycast, yawTo, EYE_HEIGHT, UNIT_RADIUS, ZOMBIE_RADIUS } from './geom.ts';
import { distanceField, downhill, findPath, walkableLine, type Grid } from './nav.ts';
import { DT, TICKS_PER_SECOND } from './time.ts';
import type { Unit, World, Zombie } from './types.ts';

const SPEED = { move: 3.2, attack: 2.2, hold: 3, fallback: 4.2 } as const;
const BITE_DAMAGE = 9;
const BITE_DELAY = Math.round(1.1 * TICKS_PER_SECOND);

export function walk(w: World, p: { x: number; z: number }, tx: number, tz: number, speed: number, radius: number): void {
  const d = dist(p.x, p.z, tx, tz);
  if (d < 1e-4) return;
  const step = Math.min(d, speed * DT);
  p.x += ((tx - p.x) / d) * step;
  p.z += ((tz - p.z) / d) * step;
  pushOutOfBoxes(w, p, radius);
}

/** A squadmate close enough to this line of fire that a stray round could hit them. */
function friendNearLine(w: World, u: Unit, yaw: number): boolean {
  const [dx, , dz] = direction(yaw, 0);
  const spread = WEAPONS[u.role].aiSpread;
  return w.units.some((f) => {
    if (f === u || !f.alive) return false;
    const along = (f.x - u.x) * dx + (f.z - u.z) * dz;
    const across = Math.abs((f.x - u.x) * dz - (f.z - u.z) * dx);
    return along > 0 && along < 60 && across < UNIT_RADIUS + 0.1 + spread * along;
  });
}

function chooseTarget(w: World, u: Unit, range: number): { z: Zombie; pitch: number; yaw: number } | null {
  const near = w.zombies
    .filter((z) => z.alive)
    .map((z) => ({ z, d: dist(u.x, u.z, z.x, z.z) }))
    .filter((c) => c.d < range)
    // Stick with the current target unless something is clearly closer.
    .sort((a, b) => (a.d - (a.z.id === u.targetId ? 3 : 0)) - (b.d - (b.z.id === u.targetId ? 3 : 0)) || a.z.id - b.z.id);
  for (const { z, d } of near) {
    const yaw = yawTo(z.x - u.x, z.z - u.z);
    const pitch = Math.atan2(1.35 - EYE_HEIGHT, d);
    if (friendNearLine(w, u, yaw)) continue;
    const r = raycast(w, [u.x, EYE_HEIGHT, u.z], direction(yaw, pitch), range + 1, u.id);
    // Holds fire when a wall or a friend is in the way.
    if (r.hit.kind === 'zombie') return { z, pitch, yaw };
  }
  return null;
}

export function soldierAI(w: World, grid: Grid, u: Unit): void {
  const group = w.groups.find((g) => g.id === u.groupId)!;
  const kind = group.order.kind;
  if (u.resume) {
    u.resume = false;
    // Taken a long way from the order: hold here instead of trekking back through the horde.
    if (dist(u.x, u.z, u.slot.x, u.slot.z) > 30) u.slot = { x: u.x, z: u.z, yaw: u.yaw, coverId: null };
    u.path = findPath(grid, u, u.slot);
  }
  const arrived = dist(u.x, u.z, u.slot.x, u.slot.z) < 0.15;
  const range = arrived ? 19 : kind === 'attack' ? 26 : kind === 'fallback' ? 3 : 14;
  const target = chooseTarget(w, u, range);
  const holdToShoot = !!target && kind === 'attack' && !arrived;

  if (!arrived && !holdToShoot) {
    if (!u.path.length) u.path = findPath(grid, u, u.slot);
    while (u.path.length > 1 && walkableLine(grid, u.x, u.z, u.path[1].x, u.path[1].z)) u.path.shift();
    const next = u.path[0];
    walk(w, u, next.x, next.z, SPEED[kind], UNIT_RADIUS);
    if (dist(u.x, u.z, next.x, next.z) < 0.2) u.path.shift();
    if (!target) { u.yaw = yawTo(next.x - u.x, next.z - u.z); u.pitch = 0; }
  }

  if (target) {
    if (u.targetId !== target.z.id) { u.targetId = target.z.id; u.aimTicks = 8 + Math.floor(random(w) * 8); }
    u.yaw = target.yaw;
    u.pitch = target.pitch;
    if (u.aimTicks > 0) u.aimTicks--;
    else fire(w, u);
    if (u.mag === 0) startReload(u);
  } else {
    u.targetId = null;
    if (arrived) { u.yaw = u.slot.yaw; u.pitch = 0; }
    if (u.mag <= 8) startReload(u);
  }
}

const fields = new WeakMap<World, Float32Array>();

export function zombiesAI(w: World, grid: Grid): void {
  const living = w.units.filter((u) => u.alive);
  if (!living.length) return;
  let field = fields.get(w);
  if (!field || w.tick % 10 === 0) fields.set(w, (field = distanceField(grid, living)));

  for (const z of w.zombies) {
    if (!z.alive) continue;
    if (z.attackCooldown > 0) z.attackCooldown--;
    let prey = living[0];
    let pd = Infinity;
    for (const u of living) {
      const d = dist(z.x, z.z, u.x, u.z);
      if (d < pd && u.alive) { pd = d; prey = u; }
    }
    if (!z.awake && (w.tick >= z.wakeTick || pd < 12)) z.awake = true;
    if (!z.awake) continue;
    // Low cover keeps them off you, but they can still claw across it.
    const reach = clearBetween(w, z.x, z.z, prey.x, prey.z, 0.9) ? 1.15 : 1.75;
    if (pd < reach && clearBetween(w, z.x, z.z, prey.x, prey.z, 1.2)) {
      z.yaw = yawTo(prey.x - z.x, prey.z - z.z);
      if (z.attackCooldown === 0 && prey.alive) {
        z.attackCooldown = BITE_DELAY;
        w.events.push({ tick: w.tick, type: 'bite', id: prey.id, by: z.id });
        applyDamage(w, prey.id, BITE_DAMAGE, z.id);
      }
      continue;
    }
    const goal = pd < 8 && walkableLine(grid, z.x, z.z, prey.x, prey.z) ? prey : downhill(grid, field, z.x, z.z);
    if (!goal) continue;
    z.yaw = yawTo(goal.x - z.x, goal.z - z.z);
    walk(w, z, goal.x, goal.z, z.speed, ZOMBIE_RADIUS);
  }
}

/** Bodies do not stand inside each other. A driven soldier is not shoved around. */
export function separate(w: World): void {
  const bodies = [
    ...w.units.filter((u) => u.alive).map((u) => ({ p: u, fixed: u.driver === 'player' ? 1 : 0, weight: 0.25 })),
    ...w.zombies.filter((z) => z.alive).map((z) => ({ p: z, fixed: 0, weight: 1 })),
  ];
  for (let i = 0; i < bodies.length; i++) {
    for (let j = i + 1; j < bodies.length; j++) {
      const a = bodies[i], b = bodies[j];
      const dx = b.p.x - a.p.x, dz = b.p.z - a.p.z;
      const d2 = dx * dx + dz * dz;
      if (d2 >= 0.49 || d2 < 1e-8) continue;
      const d = Math.sqrt(d2);
      const push = (0.7 - d) * 0.5;
      const wa = a.fixed ? 0 : a.weight, wb = b.fixed ? 0 : b.weight;
      if (!wa && !wb) continue;
      const ux = (dx / d) * push * 2, uz = (dz / d) * push * 2;
      a.p.x -= ux * (wa / (wa + wb)); a.p.z -= uz * (wa / (wa + wb));
      b.p.x += ux * (wb / (wa + wb)); b.p.z += uz * (wb / (wa + wb));
    }
  }
  for (const b of bodies) pushOutOfBoxes(w, b.p, UNIT_RADIUS);
}
