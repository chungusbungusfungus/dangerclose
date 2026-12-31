// The one-block demo: waves, healing, the melee blow, and aiming from over the shoulder.
import { describe, expect, it } from 'vitest';
import { Game } from '../app/game.ts';
import { aimFromCamera, shoulderCamera } from '../app/aim.ts';
import { applyCommand, createWorld, step, TICKS_PER_SECOND, DEMO_END } from '../sim/index.ts';

const seconds = (w: ReturnType<typeof createWorld>, n: number) => { for (let i = 0; i < n * TICKS_PER_SECOND; i++) step(w); };

describe('demo', () => {
  it('sends waves that stay inside the block and keeps the body count down', () => {
    const w = createWorld(3, { demo: true });
    let most = 0;
    for (let s = 0; s < 240; s++) {
      for (const u of w.units) u.health = 100;   // keep the squad alive to see many waves
      seconds(w, 1);
      most = Math.max(most, w.zombies.filter((z) => z.alive).length);
      expect(w.zombies.filter((z) => !z.alive).length).toBeLessThanOrEqual(48);
      for (const z of w.zombies) expect(Math.max(Math.abs(z.x), Math.abs(z.z))).toBeLessThan(DEMO_END + 0.5);
    }
    expect(w.demo!.wave).toBeGreaterThanOrEqual(3);
    expect(most).toBeLessThanOrEqual(40);
  }, 120000);

  it('starts held on the sergeant, pauses, and ends when the soldier you are dies', () => {
    const g = new Game(1, { demo: true });
    expect(g.controlled?.role).toBe('sergeant');
    expect(g.advance(1)).toBe(0);
    g.play();
    expect(g.advance(0.2)).toBeGreaterThan(0);
    g.keyDown('KeyP');
    expect(g.advance(1)).toBe(0);
    g.play();
    g.controlled!.health = 0.5;
    const me = g.controlled!;
    g.world.zombies.push({ id: 1, x: me.x, z: me.z - 0.8, yaw: 0, health: 135, alive: true, speed: 1, wakeTick: 0, awake: true, attackCooldown: 0 });
    g.world.demo!.toSpawn = 0;
    for (let i = 0; i < 30 && !g.over; i++) g.tick();
    expect(g.over?.name).toBe('Hale');
  });

  it('heals a soldier who has not been hit for five seconds', () => {
    const w = createWorld(1, { demo: true });
    w.demo!.nextTick = 1e9;
    w.demo!.toSpawn = 1;
    w.units[0].health = 40;
    seconds(w, 8);
    expect(w.units[0].health).toBeGreaterThan(80);
  });

  it('strikes and knocks back what is in front only', () => {
    const w = createWorld(1, { demo: true });
    const [me] = w.units;
    const dead = (id: number, z: number) => ({ id, x: me.x, z, yaw: 0, health: 135, alive: true, speed: 1, wakeTick: 0, awake: true, attackCooldown: 0 });
    w.zombies.push(dead(1, me.z - 1.2), dead(2, me.z + 1.2));
    applyCommand(w, { type: 'takeControl', unitId: me.id });
    applyCommand(w, { type: 'melee' });
    expect(w.zombies.map((z) => z.health)).toEqual([65, 135]);
    expect(w.zombies[0].z).toBeLessThan(me.z - 1.2);
  });

  it('aims from the eyes at what the shoulder camera has in its crosshair', () => {
    const w = createWorld(1, { demo: true });
    const [me] = w.units;
    w.zombies.push({ id: 1, x: me.x, z: me.z - 12, yaw: 0, health: 135, alive: true, speed: 0, wakeTick: 0, awake: true, attackCooldown: 0 });
    const cam = shoulderCamera(w, me, 0, 0, false);
    expect(cam[2]).toBeGreaterThan(me.z + 1);
    // turn the camera so the zombie is in the middle of its picture
    const yaw = Math.atan2(cam[0] - me.x, cam[2] - (me.z - 12));
    const aim = aimFromCamera(w, me, cam, yaw, -0.02);
    expect(Math.abs(aim.yaw)).toBeLessThan(0.02);
  });
});
