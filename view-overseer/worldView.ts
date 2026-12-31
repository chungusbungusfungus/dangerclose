// The scene both cameras look at. It only reads the simulation: finished people and a finished street for
// whatever is there, plus the passing things (tracers, hits, blood, fire and smoke).
import {
  Group, Mesh, MeshBasicMaterial, PointLight, Quaternion, RingGeometry, Scene, Sprite, Vector3, type PerspectiveCamera,
  type WebGPURenderer,
} from 'three/webgpu';
import { createLevel } from '../buildings/level.ts';
import { createLighting, type TimeOfDay } from '../effects/lighting.ts';
import { streetLights } from '../effects/streetlights.ts';
import { fire, smoke, tracer } from '../effects/combat.ts';
import { bloodPool } from '../effects/contact.ts';
import { createActors } from './actors.ts';
import { BOUNDS, B_X, DEMO_END, type World } from '../sim/index.ts';

const MAX_TRACERS = 40;
const MAX_PUFFS = 20;
const UP = new Vector3(0, 1, 0);

export interface Selection { group: number; unit: number | null; hidden: number | null; overseer: boolean }

export async function createWorldView(renderer: WebGPURenderer, initial: World, time: TimeOfDay) {
  let world = initial;
  const scene = new Scene();
  const lighting = await createLighting(scene, renderer, time, {
    sunDirection: time === 'day' ? new Vector3(-0.45, 0.62, 0.5) : new Vector3(-0.5, 0.55, 0.45),
  });
  const level = await createLevel(world.boxes, time, !!world.demo);
  scene.add(level.group);
  if (time === 'night') scene.add(streetLights(level.lamps.filter((_, i) => i % 4 < 2), 1));
  const actors = await createActors(world);
  scene.add(actors.group);

  // burning at the far ends of the streets, outside the play area (the demo's is behind its north wall)
  const burning = world.demo ? [[-1.5, 2.2, 11]] : [[-1.5, 2.2, 11], [B_X + 2, 1.6, 23]];
  const burnZ = world.demo ? -DEMO_END - 9 : BOUNDS.minZ + 1;
  for (const [x, size, seed] of burning) {
    scene.add(fire(new Vector3(x, 0, burnZ), size, 80, seed));
    scene.add(smoke(new Vector3(x, 1.5, burnZ - 1), { count: 50, spread: new Vector3(3, 16, 3), size: 2.4, glow: 0xff7a2a, opacity: 0.7, grow: 1.6, colour: 0x57504a, seed }));
  }

  const ringGeometry = new RingGeometry(0.55, 0.68, 32).rotateX(-Math.PI / 2);
  const ringColor = new MeshBasicMaterial({ color: 0x6fe08a, transparent: true, opacity: 0.85 });
  const pickedColor = new MeshBasicMaterial({ color: 0xffd45a });
  const rings = new Map(world.units.map((u) => {
    const ring = new Mesh(ringGeometry, ringColor);
    scene.add(ring);
    return [u.id, ring];
  }));
  const marker = new Mesh(new RingGeometry(0.9, 1.15, 32).rotateX(-Math.PI / 2), new MeshBasicMaterial({ color: 0xffd45a }));
  scene.add(marker);

  // one streak a metre long, stretched and turned for each shot
  const streak = tracer(new Vector3(), new Vector3(0, 1, 0), 0.01);
  const tracers = Array.from({ length: MAX_TRACERS }, () => {
    const m = streak.clone();
    m.visible = false;
    scene.add(m);
    return m;
  });
  // puffs: dark red off flesh, pale off walls and road
  const puffPool = (colour: number, opacity: number) => Array.from({ length: MAX_PUFFS }, (_, i) => {
    const g = smoke(new Vector3(), { count: 3, spread: new Vector3(0.12, 0.15, 0.12), size: 0.22, colour, opacity, grow: 0.6, seed: 60 + (i % 4) });
    g.visible = false;
    scene.add(g);
    return { g, age: 1 };
  });
  const blood = puffPool(0x3a0604, 0.85), dust = puffPool(0x9a8e7c, 0.6);
  let nextBlood = 0, nextDust = 0;
  const puff = (pool: typeof blood, i: number, at: [number, number, number]) => {
    const p = pool[i % pool.length];
    p.age = 0;
    p.g.position.set(...at);
    p.g.visible = true;
  };
  // gunfire light. The lights are always there and only brighten, so no shader is ever rebuilt mid-fight.
  const flashes = Array.from({ length: 4 }, () => {
    const l = new PointLight(0xffb468, 0, 9, 2);
    scene.add(l);
    return l;
  });
  const pools = new Group();
  scene.add(pools);

  let seen = new WeakSet<object>();
  const bled = new Set<number>();
  const live: { m: (typeof tracers)[number]; from: Vector3; way: Vector3; length: number; age: number }[] = [];
  const q = new Quaternion();
  const sync = () => {
    for (const z of world.zombies) if (!z.alive) bled.add(z.id);
    for (const e of world.events) seen.add(e);
  };
  sync();

  /** Show one of everything that only appears in a fight, for the first compile; null hides it again. */
  const warm = (level: number | null) => {
    actors.warm(level);
    const on = level !== null;
    for (const m of tracers) { m.visible = on; m.position.set(0, 1, 0); }
    for (const p of [...blood, ...dust]) { p.g.visible = on; p.g.position.set(0, 1, 0); }
    pools.clear();
    if (on) pools.add(bloodPool(new Vector3(0, 0.006, 2), 0.5));
  };

  return {
    scene,
    warm,
    lighting,
    cutaway: level.cutaway,
    /** Smoothed position of a soldier, which the first-person camera rides on. */
    unitPosition: (id: number) => {
      const a = actors.position(id);
      return { x: a.x, z: a.z };
    },
    reset(next: World) {
      world = next;
      actors.reset();
      seen = new WeakSet();
      bled.clear();
      pools.clear();
      sync();
    },
    /** `muzzle` is where the player's own gun ends, for rounds fired from first person. */
    update(dt: number, selection: Selection, camera: PerspectiveCamera, muzzle: Vector3 | null) {
      actors.update(world, camera, dt, selection.hidden);
      for (const u of world.units) {
        const ring = rings.get(u.id)!;
        const at = actors.position(u.id);
        ring.visible = selection.overseer && u.alive && u.groupId === selection.group;
        ring.position.set(at.x, 0.16, at.z);
        ring.material = u.id === selection.unit ? pickedColor : ringColor;
        ring.scale.setScalar(u.id === selection.unit ? 1.25 : 1);
      }
      const group = world.groups.find((g) => g.id === selection.group)!;
      marker.visible = selection.overseer && group.order.kind !== 'hold';
      marker.position.set(group.order.x, 0.17, group.order.z);

      for (const z of world.zombies) {
        if (z.alive || bled.has(z.id)) continue;
        bled.add(z.id);
        pools.add(bloodPool(new Vector3(z.x, 0.006, z.z), 0.4 + (z.id % 5) * 0.07));
        // the oldest stains go as the bodies do
        if (pools.children.length > 60) pools.remove(pools.children[0]);
      }

      for (const e of world.events) {
        if (seen.has(e)) continue;
        seen.add(e);
        if (e.type === 'melee' && e.hit) puff(blood, nextBlood++, e.to);
        if (e.type !== 'shot') continue;
        const own = muzzle && e.by === selection.hidden;
        const from = own ? muzzle.clone() : actors.muzzle(e.by, new Vector3());
        const to = new Vector3(...e.to);
        const way = to.clone().sub(from);
        const length = way.length();
        const m = tracers.find((t) => !t.visible);
        if (m && length > 2) {
          m.visible = true;
          m.quaternion.copy(q.setFromUnitVectors(UP, way.normalize()));
          live.push({ m, from, way, length, age: 0 });
        }
        if (!own) {
          const l = flashes.reduce((a, b) => (a.intensity <= b.intensity ? a : b));
          l.position.copy(from);
          l.intensity = 6;
        }
        if (e.hit.kind === 'zombie' || e.hit.kind === 'unit') puff(blood, nextBlood++, e.to);
        else if (e.hit.kind !== 'none') puff(dust, nextDust++, e.to);
      }
      for (let i = live.length - 1; i >= 0; i--) {
        const t = live[i];
        t.age += dt;
        const head = Math.min(t.length, 2 + t.age * 260);
        const tail = Math.min(5, head);
        t.m.position.copy(t.from).addScaledVector(t.way, head - tail / 2);
        t.m.scale.set(1, tail, 1);
        if (t.age * 260 > t.length) { t.m.visible = false; live.splice(i, 1); }
      }
      for (const l of flashes) l.intensity = Math.max(0, l.intensity - dt * 90);
      for (const p of [...blood, ...dust]) {
        if (!p.g.visible) continue;
        p.age += dt;
        p.g.visible = p.age < 0.28;
        const grow = 1 + p.age * 3;
        for (const s of p.g.children as Sprite[]) s.scale.setScalar(0.22 * grow);
      }
    },
  };
}
