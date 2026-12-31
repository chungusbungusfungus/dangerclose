// PLAN.md section 7, tests 1 to 6, driven through the same calls the keyboard and mouse make.
import { describe, expect, it } from 'vitest';
import { Game } from '../app/game.ts';
import { dist, direction, raycast, EYE_HEIGHT, type World } from '../sim/index.ts';
import { aim, alive, press, run } from './helpers.ts';

/** Everything except who is holding the controls. */
const battle = (w: World) => JSON.stringify({
  ...w,
  controlledId: undefined,
  units: w.units.map((u) => ({ ...u, driver: undefined, input: undefined, resume: undefined })),
});

describe('both views are one battle', () => {
  it('1: zombie #17 killed in first person is dead from above, in the same spot', () => {
    const g = new Game(1);
    press(g, 'KeyF');
    const z = g.world.zombies.find((e) => e.id === 17)!;
    g.setFiring(true);
    for (let i = 0; i < 30 * 40 && z.alive; i++) {
      aim(g, z.x, 1.55, z.z);
      g.tick();
    }
    g.setFiring(false);
    expect(z.alive).toBe(false);
    expect(g.controlled!.kills).toBeGreaterThan(0);
    const spot = { x: z.x, z: z.z };
    press(g, 'KeyF');
    expect(g.mode).toBe('overseer');
    run(g, 5);
    const seen = g.world.zombies.find((e) => e.id === 17)!;
    expect(seen.alive).toBe(false);
    expect({ x: seen.x, z: seen.z }).toEqual(spot);
  });

  it('2: fire 12 rounds, leave, come back: still down by 12', () => {
    const g = new Game(2, { zombies: 0 });
    press(g, 'Tab');             // first rifleman after the sergeant
    press(g, 'KeyF');
    const u = g.controlled!;
    expect(u.role).toBe('rifleman');
    aim(g, u.x, EYE_HEIGHT, u.z - 30);
    g.setFiring(true);
    while (30 - u.mag < 12) g.tick();
    g.setFiring(false);
    g.tick();
    press(g, 'KeyF');
    run(g, 10);
    press(g, 'KeyF');
    expect(g.controlled!.id).toBe(u.id);
    expect(u.mag).toBe(30 - 12);
    expect(u.reserve).toBe(180);
  });

  it('3: 100 switches in a fight move, heal, reload and remove nobody', () => {
    const g = new Game(3);
    run(g, 20);
    const keys = ['KeyF', 'Tab', 'Digit2', 'Tab', 'KeyF', 'Digit1', 'KeyF', 'Digit2', 'KeyF', 'Tab'];
    let switches = 0;
    let shots = 0;
    for (let i = 0; switches < 100; i++) {
      const before = battle(g.world);
      const who = g.world.controlledId;
      press(g, keys[i % keys.length]);
      expect(battle(g.world)).toBe(before);
      if (g.world.controlledId !== who) switches++;
      expect(g.world.units.filter((u) => u.driver === 'player').map((u) => u.id))
        .toEqual(g.world.controlledId === null ? [] : [g.world.controlledId]);
      run(g, 0.4);
      shots += g.world.events.filter((e) => e.type === 'shot').length;
      expect(i).toBeLessThan(1000);
    }
    expect(shots).toBeGreaterThan(0);
    expect(g.world.units).toHaveLength(9);
    expect(g.world.zombies).toHaveLength(50);
  }, 60_000);

  it('4: Bravo ordered to move arrives while you fight as Alpha', () => {
    const g = new Game(4);
    press(g, 'Digit2');
    g.order('move', 30, 0);
    press(g, 'Digit1');
    press(g, 'KeyF');
    expect(g.controlled!.groupId).toBe(1);
    run(g, 14);
    const bravo = alive(g.members(2));
    expect(bravo.length).toBeGreaterThan(0);
    for (const u of bravo) expect(dist(u.x, u.z, 30, 0)).toBeLessThan(6);
  });

  it('5: die in first person: dead from above and the group is one short', () => {
    const g = new Game(5);
    press(g, 'KeyF');
    const u = g.controlled!;
    const size = alive(g.members(1)).length;
    // Walk into the horde without shooting: always head for the nearest zombie.
    g.keyDown('KeyW');
    for (let i = 0; i < 30 * 70 && g.mode === 'first'; i++) {
      const next = alive(g.world.zombies).sort((p, q) => dist(u.x, u.z, p.x, p.z) - dist(u.x, u.z, q.x, q.z))[0];
      if (next) aim(g, next.x, EYE_HEIGHT, next.z);
      g.tick();
    }
    expect(u.alive).toBe(false);
    expect(g.mode).toBe('overseer');
    expect(g.world.controlledId).toBeNull();
    expect(g.deathNotice?.name).toBe(u.name);
    expect(alive(g.members(1)).length).toBeLessThanOrEqual(size - 1);
    press(g, 'KeyF');
    expect(g.controlled!.id).not.toBe(u.id);
  });

  it('6: cover taken from above is in front of you and stops the same shots', () => {
    const g = new Game(6, { zombies: 0 });
    // Step Alpha off the line, then order them back onto the north sandbags from above.
    g.order('move', 0, 14);
    run(g, 10);
    g.order('move', -3.4, -2.2);
    run(g, 12);
    press(g, 'KeyF');
    const u = g.controlled!;
    expect(u.slot.coverId).not.toBeNull();
    expect(dist(u.x, u.z, u.slot.x, u.slot.z)).toBeLessThan(0.3);
    const bag = g.world.boxes.find((b) => b.id === u.slot.coverId)!;
    expect(bag.kind).toBe('sandbag');

    // In front of you: looking straight ahead and down, the first thing is that sandbag, close.
    const down = raycast(g.world, [u.x, EYE_HEIGHT, u.z], direction(g.look.yaw, -0.9), 50, u.id);
    expect(down.hit).toEqual({ kind: 'box', id: bag.id });
    expect(down.t).toBeLessThan(2);

    // It stops your shot.
    aim(g, u.x, 0.3, u.z - 1.6);
    g.setFiring(true);
    g.tick();
    g.setFiring(false);
    const mine = g.world.events.filter((e) => e.type === 'shot' && e.by === u.id).at(-1)!;
    expect(mine.type === 'shot' && mine.hit).toEqual({ kind: 'box', id: bag.id });

    // And it stops the same line coming the other way, at your legs.
    const from: [number, number, number] = [u.x, 0.8, u.z - 6];
    expect(raycast(g.world, from, [0, 0, 1], 20, -1).hit).toEqual({ kind: 'box', id: bag.id });
    // Over the top you are exposed, and you can shoot out.
    expect(raycast(g.world, [u.x, 1.4, u.z - 6], [0, 0, 1], 20, -1).hit).toEqual({ kind: 'unit', id: u.id });
  });
});
