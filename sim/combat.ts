// Weapons and the single damage path. Everyone's bullets and bites end up in applyDamage.
import { direction, raycast, random, EYE_HEIGHT, HEAD_FROM } from './geom.ts';
import { TICKS_PER_SECOND } from './time.ts';
import type { Role, Unit, World } from './types.ts';

export interface Weapon {
  name: string; mag: number; reserve: number; damage: number; headDamage: number;
  reloadTicks: number; playerDelay: number; aiDelay: number; playerSpread: number; aiSpread: number;
}

const rifle: Weapon = {
  name: 'Rifle', mag: 30, reserve: 180, damage: 34, headDamage: 150,
  reloadTicks: Math.round(2.2 * TICKS_PER_SECOND), playerDelay: 3, aiDelay: 30, playerSpread: 0.004, aiSpread: 0.04,
};
export const WEAPONS: Record<Role, Weapon> = {
  sergeant: rifle,
  rifleman: rifle,
  medic: rifle,
  gunner: { ...rifle, name: 'Machine gun', mag: 100, reserve: 300, reloadTicks: 5 * TICKS_PER_SECOND, playerDelay: 2, aiDelay: 11, playerSpread: 0.015, aiSpread: 0.06 },
};

export function applyDamage(w: World, targetId: number, amount: number, byId: number): void {
  const zombie = w.zombies.find((z) => z.id === targetId);
  const target = zombie ?? w.units.find((u) => u.id === targetId);
  if (!target || !target.alive) return;
  target.health = Math.max(0, target.health - amount);
  if (zombie) zombie.awake = true;
  else (target as Unit).hurtTick = w.tick;
  if (target.health > 0) return;
  target.alive = false;
  w.events.push({ tick: w.tick, type: 'death', id: targetId });
  if (zombie) {
    zombie.diedTick = w.tick;
    const shooter = w.units.find((u) => u.id === byId);
    if (shooter) shooter.kills++;
  } else if (w.controlledId === targetId) {
    w.controlledId = null;
    const dead = target as Unit;
    dead.driver = 'ai';
    dead.input = null;
  }
}

const MELEE_REACH = 2;
const MELEE_DAMAGE = 70;

/** A blow with the rifle butt: everything close in front is hit and knocked back. */
export function melee(w: World, u: Unit): void {
  if (u.meleeTicks) return;
  u.meleeTicks = Math.round(0.8 * TICKS_PER_SECOND);
  const [dx, , dz] = direction(u.yaw, 0);
  let hit = false;
  for (const z of w.zombies) {
    if (!z.alive) continue;
    const x = z.x - u.x, y = z.z - u.z, d = Math.hypot(x, y);
    if (d > MELEE_REACH || (x * dx + y * dz) < d * 0.6) continue;
    hit = true;
    z.stun = Math.round(0.6 * TICKS_PER_SECOND);
    z.x += dx * 0.5;
    z.z += dz * 0.5;
    applyDamage(w, z.id, MELEE_DAMAGE, u.id);
  }
  w.events.push({ tick: w.tick, type: 'melee', by: u.id, hit, to: [u.x + dx * 1.1, 1.45, u.z + dz * 1.1] });
}

export function startReload(u: Unit): void {
  const gun = WEAPONS[u.role];
  if (u.reloadTicks > 0 || u.mag >= gun.mag || u.reserve <= 0) return;
  u.reloadTicks = gun.reloadTicks;
}

export function tickWeapon(u: Unit): void {
  if (u.cooldown > 0) u.cooldown--;
  if (u.reloadTicks > 0 && --u.reloadTicks === 0) {
    const take = Math.min(WEAPONS[u.role].mag - u.mag, u.reserve);
    u.mag += take;
    u.reserve -= take;
  }
}

export function fire(w: World, u: Unit): void {
  const gun = WEAPONS[u.role];
  if (u.cooldown > 0 || u.reloadTicks > 0) return;
  if (u.mag <= 0) { startReload(u); return; }
  const player = u.driver === 'player';
  const spread = player ? gun.playerSpread : gun.aiSpread;
  u.mag--;
  u.cooldown = player ? gun.playerDelay : gun.aiDelay;
  const yaw = u.yaw + (random(w) - 0.5) * 2 * spread;
  const pitch = u.pitch + (random(w) - 0.5) * 2 * spread;
  const from: [number, number, number] = [u.x, EYE_HEIGHT, u.z];
  const r = raycast(w, from, direction(yaw, pitch), 120, u.id);
  w.events.push({ tick: w.tick, type: 'shot', by: u.id, from, to: r.point, hit: r.hit });
  if (r.hit.kind === 'zombie' || r.hit.kind === 'unit') {
    applyDamage(w, r.hit.id, r.point[1] >= HEAD_FROM ? gun.headDamage : gun.damage, u.id);
  }
}
