// One test per bug found by review, each written to fail without its fix.
import { describe, expect, it } from 'vitest';
import { Game } from '../app/game.ts';
import { applyCommand, createWorld, dist, step, yawTo } from '../sim/index.ts';
import { alive, press, run } from './helpers.ts';

describe('regressions', () => {
  it('unit and zombie IDs never collide, so a bitten soldier is the one hurt, with a big horde', () => {
    const w = createWorld(1, { zombies: 600 });
    const ids = [...w.units, ...w.zombies].map((e) => e.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it('a click shorter than one sim step still fires', () => {
    const g = new Game(1, { zombies: 0 });
    press(g, 'KeyF');
    g.setFiring(true);
    g.setFiring(false);
    g.tick();
    expect(g.controlled!.mag).toBe(29);
    run(g, 1);
    expect(g.controlled!.mag).toBe(29);
  });

  it('dying drops held keys and hands the body back to nobody', () => {
    const g = new Game(1);
    press(g, 'KeyF');
    const u = g.controlled!;
    g.keyDown('KeyW');
    g.setFiring(true);
    u.health = 1;
    const z = g.world.zombies[0];
    Object.assign(z, { x: u.x, z: u.z - 0.8, awake: true });
    g.tick();
    expect(u.alive).toBe(false);
    expect(u.driver).toBe('ai');
    expect(g.keys.size).toBe(0);
  });

  it('answering a call from a group that has since been wiped out changes nothing', () => {
    const g = new Game(1);
    press(g, 'KeyF');
    for (const u of g.members(2)) u.alive = false;
    g.alert = { groupId: 2, tick: 0 };
    press(g, 'KeyT');
    expect(g.selectedGroup).toBe(1);
    expect(g.controlled!.groupId).toBe(1);
  });

  it('you arrive facing a zombie you can see, without anyone moving', () => {
    const g = new Game(1);
    g.world.units[0].yaw = Math.PI;   // back turned
    press(g, 'KeyF');
    const u = g.controlled!;
    const off = Math.min(...alive(g.world.zombies).map((z) => {
      const a = yawTo(z.x - u.x, z.z - u.z) - g.look.yaw;
      return Math.abs(Math.atan2(Math.sin(a), Math.cos(a)));
    }));
    expect(off).toBeLessThan(0.01);
    expect(u.yaw).toBe(Math.PI);
  });

  it('a medic heals a hurt squadmate, out of a limited supply', () => {
    const g = new Game(1, { zombies: 0 });
    const medic = g.members(1).find((u) => u.role === 'medic')!;
    const hurt = g.members(1)[0];
    hurt.health = 20;
    run(g, 15);
    expect(hurt.health).toBe(100);
    expect(medic.supplies).toBe(220);
  });

  it('a badly hurt soldier gives ground instead of standing to be eaten', () => {
    const g = new Game(1, { zombies: 1 });
    const u = g.members(1)[0];
    for (const other of g.world.units) if (other !== u) other.alive = false;
    u.health = 30;
    u.reloadTicks = 90;
    const z = g.world.zombies[0];
    Object.assign(z, { x: u.x, z: u.z - 2, awake: true, speed: 0 });
    const before = dist(u.x, u.z, z.x, z.z);
    run(g, 0.5);
    expect(dist(u.x, u.z, z.x, z.z)).toBeGreaterThan(before + 0.5);
  });

  it('a hold order never sends two soldiers to the same spot', () => {
    const g = new Game(1, { zombies: 0 });
    const [a, b] = g.members(1);
    Object.assign(b, { x: a.x + 0.3, z: a.z });
    g.order('hold', 0, 0);
    expect(dist(a.slot.x, a.slot.z, b.slot.x, b.slot.z)).toBeGreaterThan(0.2);
  });

  it('a world saved mid-battle and reloaded plays out exactly the same', () => {
    const w = createWorld(7);
    for (let i = 0; i < 30 * 20 + 7; i++) step(w);   // not on a multiple of the sense interval
    const loaded = JSON.parse(JSON.stringify(w));
    for (let i = 0; i < 300; i++) { step(w); step(loaded); }
    applyCommand(loaded, { type: 'release' });
    expect(JSON.stringify(loaded)).toBe(JSON.stringify(w));
  });

  it('a badly placed group is lost, the same group left in cover is not', () => {
    const survivors = (place: boolean) => {
      const g = new Game(1);
      if (place) g.order('move', 0, -30);
      for (let i = 0; i < 30 * 120; i++) g.tick();
      return alive(g.members(1)).length;
    };
    expect(survivors(false)).toBeGreaterThan(2);
    expect(survivors(true)).toBe(0);
  }, 60_000);
});
