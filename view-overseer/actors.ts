// The finished soldiers and dead, one for each in the simulation. They only read it.
import {
  BufferAttribute, BufferGeometry, Frustum, Group, Matrix4, MeshStandardMaterial, Object3D, SkinnedMesh, Sphere,
  Vector3, type PerspectiveCamera,
} from 'three/webgpu';
import { MeshoptSimplifier } from 'three/addons/libs/meshopt_simplifier.module.js';
import { loadCharacter, type Character } from '../characters/load.ts';
import { bake, fewerStrands } from '../characters/crowd.ts';
import { collapse, flinch, frame, lunge, mix, recoil, soldierWalk, zombieWalk } from '../characters/animate.ts';
import { loadRifle, type Rifle } from '../weapons/rifle.ts';
import { muzzleFlash } from '../effects/combat.ts';
import type { Unit, World, Zombie } from '../sim/index.ts';

const ZOMBIES = ['zombie', 'zombie_b', 'zombie_c', 'zombie_d', 'zombie_e', 'zombie_f', 'zombie_g', 'zombie_h'];
const CLOTHES = [0xffffff, 0xb9c2d0, 0xd2c3ab, 0x9aa394, 0xc8a9a0];
/** Triangles aimed for at each distance. The files hold 80 to 210 thousand. */
const LEVELS = {
  soldier: [{ within: 7, triangles: 60000 }, { within: 20, triangles: 20000 }, { within: Infinity, triangles: 7000 }],
  zombie: [{ within: 7, triangles: 36000 }, { within: 18, triangles: 11000 }, { within: Infinity, triangles: 3500 }],
};
/** Parts too small to be seen beyond the closest level. */
const SMALL = /teeth|tongue|lashes|cornea|brows/;

interface Surface { mesh: SkinnedMesh; levels: BufferGeometry[] }
interface Actor {
  character: Character;
  root: Group;
  surfaces: Surface[];
  level: number;
  floor: number;
  pose: ReturnType<typeof frame>;
  phase: number;
  pace: number;          // smoothed metres per second
  x: number; z: number; yaw: number;
  health: number;
  hurt: number;          // 0..1, fading
  dead: number;          // seconds since death, -1 alive
  seed: number;
  fresh: boolean;
}
interface Soldier extends Actor { rifle: Rifle; flash: Group; aim: number; kick: number; shot: number }

const simplified = new Map<BufferGeometry, BufferGeometry[]>();

/** The same skin and bones with fewer triangles: only the index changes, so it moves exactly as before. */
function levelsOf(meshes: SkinnedMesh[], levels: { triangles: number }[]): Surface[] {
  const total = meshes.reduce((n, m) => n + m.geometry.index!.count / 3, 0);
  return meshes.map((mesh) => {
    const g = mesh.geometry;
    const name = (mesh.material as MeshStandardMaterial).name;
    let made = simplified.get(g);
    if (!made) {
      simplified.set(g, (made = levels.map(({ triangles }, level) => {
        if (/hair_strands/.test(name)) return fewerStrands(g, 2 + level * 3);
        const keep = Math.min(1, triangles / total);
        const index = Uint32Array.from(g.index!.array);
        const [out] = MeshoptSimplifier.simplify(index, g.attributes.position.array as Float32Array, g.attributes.position.itemSize,
          Math.floor((index.length * keep) / 3) * 3, level === 2 ? 0.06 : level === 1 ? 0.02 : 0.006);
        const lighter = new BufferGeometry();
        for (const a in g.attributes) lighter.setAttribute(a, g.attributes[a]);
        lighter.setIndex(new BufferAttribute(out, 1));
        return lighter;
      })));
    }
    return { mesh, levels: made };
  });
}

const tints = new Map<string, MeshStandardMaterial>();
const floors = new Map<string, number>();

async function actor(name: string, pose: string, kind: keyof typeof LEVELS, seed: number): Promise<Actor> {
  const character = await loadCharacter(name);
  character.setPose(pose);
  if (!floors.has(name)) floors.set(name, bake(character).floor);
  const meshes: SkinnedMesh[] = [];
  character.group.traverse((o) => { if ((o as SkinnedMesh).isSkinnedMesh) meshes.push(o as SkinnedMesh); });
  if (kind === 'zombie') {
    const tint = CLOTHES[seed % CLOTHES.length];
    for (const m of meshes) {
      const material = m.material as MeshStandardMaterial;
      if (!/clothes/.test(material.name)) continue;
      const key = `${material.uuid}:${tint}`;
      if (!tints.has(key)) {
        const copy = material.clone();
        copy.color.multiply(copy.color.clone().set(tint));
        tints.set(key, copy);
      }
      m.material = tints.get(key)!;
    }
  }
  const root = new Group();
  root.rotation.order = 'YXZ';
  root.add(character.group);
  return {
    character, root, surfaces: levelsOf(meshes, LEVELS[kind]), level: -1, floor: floors.get(name)!, pose: frame(),
    phase: (seed * 2.39) % 6.28, pace: 0, x: 0, z: 0, yaw: 0, health: 0, hurt: 0, dead: -1, seed, fresh: true,
  };
}

function setLevel(a: Actor, level: number) {
  if (a.level === level) return;
  a.level = level;
  for (const s of a.surfaces) {
    s.mesh.geometry = s.levels[level];
    s.mesh.visible = level === 0 || !SMALL.test((s.mesh.material as MeshStandardMaterial).name);
  }
}

export async function createActors(world: World) {
  await MeshoptSimplifier.ready;
  const group = new Group();
  const soldiers = new Map<number, Soldier>();
  const zombies = new Map<number, Actor>();

  const rifleSource = await loadRifle();
  for (const [i, u] of world.units.entries()) {
    const a = await actor(i % 2 ? 'soldier_b' : 'soldier', 'ready', 'soldier', u.id);
    const clone = rifleSource.group.clone();
    const rifle: Rifle = {
      group: clone,
      muzzle: clone.getObjectByName('muzzle') ?? new Object3D(),
      eject: clone.getObjectByName('eject') ?? new Object3D(),
      place(pose) { clone.position.set(...pose.rifle.position); clone.quaternion.set(...pose.rifle.quaternion); },
    };
    a.character.group.add(clone);
    const flash = muzzleFlash(new Vector3(0, 0.01, 0.04), new Vector3(0, 0, 1), 0.32, 2 + (i % 3), 0);
    flash.visible = false;
    rifle.muzzle.add(flash);
    group.add(a.root);
    soldiers.set(u.id, Object.assign(a, { rifle, flash, aim: 0, kick: 0, shot: -1 }));
  }
  for (const z of world.zombies) {
    const a = await actor(ZOMBIES[(z.id * 5) % ZOMBIES.length], 'lurch', 'zombie', z.id);
    a.root.scale.setScalar(0.93 + ((z.id * 37) % 13) / 100);
    group.add(a.root);
    zombies.set(z.id, a);
  }

  const frustum = new Frustum();
  const view = new Matrix4();
  const sphere = new Sphere(new Vector3(), 1.8);

  /** Follow the sim: position, facing, pace, and how far through dying. Returns false when nothing moved. */
  const follow = (a: Actor, e: Unit | Zombie, dt: number): boolean => {
    if (a.fresh) Object.assign(a, { x: e.x, z: e.z, yaw: e.yaw, health: e.health, dead: e.alive ? -1 : 1.19, fresh: false, hurt: 0, pace: 0, level: -1 });
    const ease = Math.min(1, dt * 22);
    const px = a.x, pz = a.z;
    a.x += (e.x - a.x) * ease;
    a.z += (e.z - a.z) * ease;
    const moved = Math.hypot(a.x - px, a.z - pz);
    if (dt > 0) a.pace += (moved / dt - a.pace) * Math.min(1, dt * 10);
    let d = e.yaw - a.yaw;
    d = Math.atan2(Math.sin(d), Math.cos(d));
    a.yaw += d * Math.min(1, dt * 12);
    if (e.health < a.health) a.hurt = 1;
    a.health = e.health;
    a.hurt = Math.max(0, a.hurt - dt * 4);
    if (!e.alive) {
      if (a.dead > 1.2) return false;   // lies still from here on
      a.dead = Math.max(0, a.dead) + dt;
    } else a.dead = -1;
    return true;
  };

  /** Where the body is: upright, or tipping over onto the road. */
  const stand = (a: Actor, scale: number) => {
    const t = a.dead < 0 ? 0 : Math.min(1, a.dead / 0.75);
    const tip = t * t * (a.seed % 3 === 0 ? 1 : -1);
    const onWalk = Math.abs(a.x) > 5.1 && Math.abs(a.z) > 5.1 && Math.abs(a.x - 55) > 5.1;
    a.root.position.set(a.x, (onWalk ? 0.13 : 0) - a.floor * scale * (1 - t * t) + 0.13 * t * t, a.z);
    a.root.rotation.set(tip * Math.PI / 2, a.yaw + Math.PI, 0);
    return t;
  };

  const place = (a: Actor, camera: PerspectiveCamera, kind: keyof typeof LEVELS) => {
    sphere.center.set(a.x, 1, a.z);
    const far = camera.position.distanceTo(sphere.center);
    // shadows from just off screen still matter close by
    a.root.visible = far < 8 || frustum.intersectsSphere(sphere);
    setLevel(a, LEVELS[kind].findIndex((l) => far * (camera.fov / 70) < l.within));
  };

  return {
    group,
    reset() {
      for (const a of [...soldiers.values(), ...zombies.values()]) a.fresh = true;
    },
    position: (id: number) => soldiers.get(id)!,
    muzzle(id: number, into: Vector3): Vector3 {
      return soldiers.get(id)!.rifle.muzzle.getWorldPosition(into);
    },
    update(w: World, camera: PerspectiveCamera, dt: number, hidden: number | null) {
      camera.updateMatrixWorld();
      frustum.setFromProjectionMatrix(view.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse), camera.coordinateSystem);

      for (const u of w.units) {
        const a = soldiers.get(u.id)!;
        const moving = follow(a, u, dt);
        const shot = w.events.findLast((e) => e.type === 'shot' && e.by === u.id);
        if (shot && shot.tick !== a.shot) { a.shot = shot.tick; a.kick = 1; a.flash.rotation.z = Math.random() * 6.3; }
        a.kick = Math.max(0, a.kick - dt * 8);
        a.flash.visible = u.alive && !!shot && w.tick - shot.tick <= 1;
        const aiming = u.alive && (u.targetId !== null || u.driver === 'player' || (shot && w.tick - shot.tick < 30));
        a.aim += ((aiming ? 1 : 0) - a.aim) * Math.min(1, dt * 7);
        stand(a, 1);
        place(a, camera, 'soldier');
        if (u.id === hidden) a.root.visible = false;
        // the fallen are posed even off screen, or they freeze halfway down
        if (!moving || (!a.root.visible && u.alive)) continue;
        const { ready, aim } = a.character.poses;
        const f = mix(a.pose, ready, aim, a.aim);
        if (u.alive) {
          const amount = Math.min(1, a.pace / 3);
          a.phase += (a.pace * dt * Math.PI) / 0.75;
          soldierWalk(f, a.phase, amount);
          recoil(f, a.kick);
          if (a.hurt) flinch(f, a.hurt * 0.6, a.seed % 2 ? 1 : -1);
        } else collapse(f, Math.min(1, a.dead / 0.75), a.seed);
        a.character.apply(f);
        const from = ready.rifle, to = aim.rifle;
        a.rifle.group.position.set(...from.position).lerp(sphere.center.set(...to.position), a.aim);
        a.rifle.group.position.z -= a.kick * 0.025;
        a.rifle.group.quaternion.set(...from.quaternion).slerp(a.rifle.group.quaternion.clone().set(...to.quaternion), a.aim);
      }

      for (const z of w.zombies) {
        const a = zombies.get(z.id)!;
        const moving = follow(a, z, dt);
        stand(a, a.root.scale.y);
        place(a, camera, 'zombie');
        if (!moving || (!a.root.visible && z.alive)) continue;
        const { lurch, reach } = a.character.poses;
        // arms come up as they close in
        const near = z.alive && z.attackCooldown > 0 ? 1 : z.alive && z.awake ? 0.25 + 0.2 * Math.sin(z.id) : 0;
        const f = mix(a.pose, lurch, reach, near);
        if (z.alive) {
          const amount = Math.min(1, a.pace / 2.2);
          a.phase += dt * (z.awake ? 1 + a.pace * 2.6 : 0.7) * (0.85 + (z.id % 7) * 0.05);
          zombieWalk(f, a.phase, amount, (z.id * 0.618) % 1);
          // a bite starts when the cooldown is set to its full 33 steps
          if (z.attackCooldown > 18) lunge(f, (33 - z.attackCooldown) / 15);
          if (a.hurt) flinch(f, a.hurt, z.id % 2 ? 1 : -1);
        } else collapse(f, Math.min(1, a.dead / 0.75), a.seed);
        a.character.apply(f);
      }
    },
  };
}

