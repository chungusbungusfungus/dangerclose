import { describe, expect, it } from 'vitest';
import { Game } from '../app/game.ts';
import { applyCommand, createWorld, step } from '../sim/index.ts';
import { alive, press, run } from './helpers.ts';

describe('the fight', () => {
  it('both AI groups survive it alone, and it is a real fight', () => {
    const results = [];
    for (let seed = 1; seed <= 10; seed++) {
      const g = new Game(seed);
      let alerts = 0;
      let friendly = 0;
      for (let i = 0; i < 30 * 180; i++) {
        g.tick();
        alerts += g.world.events.filter((e) => e.type === 'overrun' && e.tick === g.world.tick).length;
        friendly += g.world.events.filter((e) => e.type === 'shot' && e.hit.kind === 'unit' && e.tick === g.world.tick).length;
      }
      const health = g.world.units.reduce((s, u) => s + u.health, 0);
      results.push({ seed, a: alive(g.members(1)).length, b: alive(g.members(2)).length, zombies: alive(g.world.zombies).length, health, alerts, friendly });
    }
    console.table(results);
    for (const r of results) {
      expect(r.a, `seed ${r.seed}`).toBeGreaterThan(0);
      expect(r.b, `seed ${r.seed}`).toBeGreaterThan(0);
      expect(r.friendly, `seed ${r.seed}: AI shot a squadmate`).toBe(0);
    }
    expect(results.some((r) => r.health < 900)).toBe(true);
    expect(results.some((r) => r.alerts > 0)).toBe(true);
  }, 120_000);

  it('the radio call takes you to the group in one key', () => {
    let found = false;
    for (let seed = 1; seed <= 10 && !found; seed++) {
      const g = new Game(seed);
      press(g, 'KeyF');
      // Stand idle as Alpha until Bravo calls.
      for (let i = 0; i < 30 * 90 && g.mode === 'first' && g.alert?.groupId !== 2; i++) g.tick();
      if (g.mode !== 'first' || g.alert?.groupId !== 2) continue;
      found = true;
      press(g, 'KeyJ');
      expect(g.controlled!.groupId).toBe(2);
      expect(g.alert).toBeNull();
    }
    expect(found).toBe(true);
  }, 60_000);

  it('pause stops the battle, slow slows it, orders still go in', () => {
    const g = new Game(1);
    press(g, 'Space');
    g.order('move', 0, 14);
    expect(g.advance(1)).toBe(0);
    expect(g.world.groups[0].order.kind).toBe('move');
    press(g, 'Space');
    g.keyDown('Space', true); g.keyUp('Space');
    let slow = 0;
    for (let i = 0; i < 60; i++) slow += g.advance(1 / 60);
    expect(slow).toBeGreaterThanOrEqual(6);
    expect(slow).toBeLessThanOrEqual(8);
  });

  it('same seed and same recorded commands give the same battle', () => {
    const g = new Game(9);
    run(g, 3);
    g.order('attack', 0, -15);
    run(g, 5);
    press(g, 'KeyF');
    g.keyDown('KeyA');
    g.setFiring(true);
    run(g, 3);
    g.keyUp('KeyA');
    press(g, 'Digit2');
    run(g, 4);
    press(g, 'KeyF');
    run(g, 5);
    const replay = createWorld(9);
    let next = 0;
    while (replay.tick < g.world.tick) {
      while (next < g.log.length && g.log[next].tick === replay.tick) applyCommand(replay, g.log[next++].cmd);
      step(replay);
    }
    expect(JSON.stringify(replay)).toBe(JSON.stringify(g.world));
  });
});
