// The finished soldiers and dead, one for each in the simulation. They only read it.
import {
  BufferAttribute, BufferGeometry, Frustum, Group, Matrix4, MeshStandardMaterial, Object3D, SkinnedMesh, Sphere,
  Quaternion, Vector3, type PerspectiveCamera,
} from 'three/webgpu';
import { simplify, simplifierReady } from '../buildings/simplify.ts';
import { loadCharacter, type Character } from '../characters/load.ts';
import { bake, fewerStrands } from '../characters/crowd.ts';
import { flinch, frame, lunge, mix, recoil, sidestep, turn, type Frame } from '../characters/animate.ts';
import { LEGS, loadClips, play, type Clip } from '../characters/clips.ts';
import { reloadHands } from '../characters/reload.ts';
import { reloadProgress } from '../view-firstperson/firstPerson.ts';
import { startFall, type Fall } from '../characters/fall.ts';
import { quality } from '../effects/quality.ts';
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

interface Surface { mesh: SkinnedMesh; levels: BufferGeometry[]; casts: boolean }
interface Actor {
  character: Character;
  root: Group;
  surfaces: Surface[];
  level: number;
  floor: number;
  pose: ReturnType<typeof frame>;
  phase: number;         // seconds into the walk
  pace: number;          // smoothed metres per second
  heading: number;       // way of travel, in the same terms as root.rotation.y
  spare: Frame;          // scratch for mixing poses
  fall: Fall | null;     // the ragdoll, once dead
  x: number; z: number; yaw: number;
  health: number;
  hurt: number;          // 0..1, fading
  dead: number;          // seconds since death, -1 alive
  seed: number;
  fresh: boolean;
  near?: boolean;        // throwing a shadow just now
}
interface Soldier extends Actor { rifle: Rifle; flash: Group; aim: number; kick: number; shot: number; ahead: number; side: number; step: number; blow: number; struck: number }
interface Body extends Actor { model: number; id: number | null }

/** Bodies ready to stand in for the dead: a few more than the demo can ever have up and down at once. */
const DEMO_POOL = 88;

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
        const keep = Math.min(1, (triangles * quality.people) / total);
        const index = Uint32Array.from(g.index!.array);
        const out = simplify(index, g.attributes.position.array as Float32Array,
          Math.floor((index.length * keep) / 3) * 3, level === 2 ? 0.06 : level === 1 ? 0.02 : 0.006);
        const lighter = new BufferGeometry();
        for (const a in g.attributes) lighter.setAttribute(a, g.attributes[a]);
        lighter.setIndex(new BufferAttribute(out, 1));
        return lighter;
      })));
    }
    return { mesh, levels: made, casts: mesh.castShadow };
  });
}

const tints = new Map<string, MeshStandardMaterial>();
const floors = new Map<string, number>();

async function actor(name: string, pose: string, kind: keyof typeof LEVELS, seed: number): Promise<Actor> {
  const character = await loadCharacter(name);
  character.setPose(pose);
  // on low the dead throw no shadow: each one is drawn again for every shadow it casts
  if (kind === 'zombie' && !quality.peopleShadows) character.group.traverse((o) => { o.castShadow = false; });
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
    phase: (seed * 2.39) % 6.28, pace: 0, heading: 0, spare: frame(), fall: null, x: 0, z: 0, yaw: 0, health: 0, hurt: 0, dead: -1, seed, fresh: true,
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

const UPPER_SPINE = ['Spine', 'Spine1', 'Spine2', 'Neck', 'Head'].map((n) => `mixamorig${n}`);
const UPPER = [...UPPER_SPINE, ...['Left', 'Right'].flatMap((side) => [
  'Shoulder', 'Arm', 'ForeArm', 'Hand',
  ...['Index', 'Middle', 'Pinky', 'Ring', 'Thumb'].flatMap((f) => [1, 2, 3].map((k) => `Hand${f}${k}`)),
].map((n) => `mixamorig${side}${n}`))];
const ARMS = UPPER.filter((n) => !UPPER_SPINE.includes(n));
const LEG_NAMES = LEGS.map((n) => n.slice('mixamorig'.length));
const UP = new Vector3(0, 1, 0), ACROSS = new Vector3(1, 0, 0);
/** Where a soldier's upper body pivots to look up and down. */
const CHEST = 1.25;

export async function createActors(world: World) {
  await simplifierReady;
  const clips = await loadClips();
  const group = new Group();
  const soldiers = new Map<number, Soldier>();
  const pool: Body[] = [];
  const taken = new Map<number, Body>();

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
    const flash = muzzleFlash(new Vector3(0, 0.01, 0.04), new Vector3(0, 0, 1), 0.2, 2 + (i % 3), 0);
    flash.visible = false;
    rifle.muzzle.add(flash);
    group.add(a.root);
    soldiers.set(u.id, Object.assign(a, { rifle, flash, aim: 0, kick: 0, shot: -1, ahead: 1, side: 0, step: 0, blow: 1, struck: -1 }));
  }
  const size = world.demo ? DEMO_POOL : world.zombies.length;
  for (let i = 0; i < size; i++) {
    // let the page breathe, so loading does not freeze it
    if (i % 4 === 0) await new Promise((r) => setTimeout(r, 0));
    const model = ((i + 1) * 5) % ZOMBIES.length;
    const a = await actor(ZOMBIES[model], 'lurch', 'zombie', i + 1);
    a.root.visible = false;
    group.add(a.root);
    pool.push(Object.assign(a, { model, id: null }));
  }

  /** The body standing in for one zombie, taking a spare one the first time it is seen. */
  const bodyFor = (z: Zombie): Body | undefined => {
    let a = taken.get(z.id);
    if (a) return a;
    const model = (z.id * 5) % ZOMBIES.length;
    a = pool.find((b) => b.id === null && b.model === model) ?? pool.find((b) => b.id === null);
    if (!a) return;
    Object.assign(a, { id: z.id, seed: z.id, phase: (z.id * 0.618) % 3, fresh: true });
    a.root.scale.setScalar(0.93 + ((z.id * 37) % 13) / 100);
    taken.set(z.id, a);
    return a;
  };
  const release = (a: Body) => {
    taken.delete(a.id!);
    a.id = null;
    a.root.visible = a.root.matrixWorldAutoUpdate = false;
  };

  const frustum = new Frustum();
  const view = new Matrix4();
  const sphere = new Sphere(new Vector3(), 1.8);
  const spare = new Vector3();
  const tilt = new Quaternion(), aimed = new Quaternion();
  const living = new Set<number>();

  /** Follow the sim: position, facing, pace, and how far through dying. Returns false when nothing moved. */
  const follow = (a: Actor, e: Unit | Zombie, dt: number): boolean => {
    if (a.fresh) Object.assign(a, { x: e.x, z: e.z, yaw: e.yaw, health: e.health, dead: e.alive ? -1 : 0, fresh: false, hurt: 0, pace: 0, level: -1, fall: null });
    if (!e.alive && a.fall) {
      a.dead += dt;
      return true;
    }
    const ease = Math.min(1, dt * 22);
    const px = a.x, pz = a.z;
    a.x += (e.x - a.x) * ease;
    a.z += (e.z - a.z) * ease;
    const moved = Math.hypot(a.x - px, a.z - pz);
    if (dt > 0) a.pace += (moved / dt - a.pace) * Math.min(1, dt * 10);
    if (moved > 1e-4) a.heading = Math.atan2(a.x - px, a.z - pz);
    let d = e.yaw - a.yaw;
    d = Math.atan2(Math.sin(d), Math.cos(d));
    a.yaw += d * Math.min(1, dt * 12);
    if (e.health < a.health) a.hurt = 1;
    a.health = e.health;
    a.hurt = Math.max(0, a.hurt - dt * 4);
    if (!e.alive) a.dead = Math.max(0, a.dead) + dt;
    else {
      a.dead = -1;
      a.fall = null;
    }
    return true;
  };

  const groundAt = (x: number, z: number) =>
    Math.abs(x) > 5.1 && Math.abs(z) > 5.1 && Math.abs(x - 55) > 5.1 ? 0.13 : 0;

  /** Where the body stands. */
  const stand = (a: Actor, scale: number, floor: number) => {
    a.root.position.set(a.x, groundAt(a.x, a.z) - floor * scale, a.z);
    a.root.rotation.set(0, a.yaw + Math.PI, 0);
  };

  const place = (a: Actor, camera: PerspectiveCamera, kind: keyof typeof LEVELS) => {
    sphere.center.set(a.x, 1, a.z);
    const far = camera.position.distanceTo(sphere.center);
    // shadows from just off screen still matter close by
    a.root.visible = far < 8 || frustum.intersectsSphere(sphere);
    a.root.matrixWorldAutoUpdate = a.root.visible;
    // the dead further off throw no shadow: each would be drawn again for every cascade
    if (kind === 'zombie' && quality.peopleShadows && a.near !== far < 12) {
      a.near = far < 12;
      for (const s of a.surfaces) s.mesh.castShadow = a.near && s.casts;
    }
    setLevel(a, LEVELS[kind].findIndex((l) => far * (camera.fov / 70) < l.within));
  };

  /** Which way the blow that killed came from: the round that hit, else the nearest thing that bites. */
  const struckBy = (w: World, id: number, x: number, z: number): [number, number, number, number] => {
    const shot = w.events.findLast((e) => e.type === 'shot' && e.hit.kind !== 'none' && 'id' in e.hit && e.hit.id === id);
    let from: { x: number; z: number } | undefined;
    let height = 1.2, force = 2.6;
    if (shot?.type === 'shot' && w.tick - shot.tick < 6) {
      from = { x: shot.from[0], z: shot.from[2] };
      height = shot.to[1];
    } else {
      const blow = w.events.findLast((e) => e.type === 'melee' && w.tick - e.tick < 6);
      if (blow?.type === 'melee') {
        from = w.units.find((u) => u.id === blow.by);
        force = 3.4;
      } else {
        from = w.zombies.find((o) => o.alive && Math.hypot(o.x - x, o.z - z) < 1.8);
        force = 1.4;
      }
    }
    const dx = from ? x - from.x : 0, dz = from ? z - from.z : 0;
    const d = Math.hypot(dx, dz) || 1;
    return [dx / d, dz / d, height, force];
  };

  /** A ragdoll from whatever was last drawn alive, thrown the way it was hit. */
  const die = (w: World, a: Actor, id: number) => {
    const [dx, dz, height, force] = struckBy(w, id, a.x, a.z);
    const r = (n: number) => Math.abs(Math.sin(a.seed * 12.9898 + n * 78.233) * 43758.5453) % 1;
    const feet = groundAt(a.x, a.z);
    const moving = [Math.sin(a.heading) * a.pace * 0.6, Math.cos(a.heading) * a.pace * 0.6];
    // the legs give way to one side, so the dead do not stand balanced
    const slip = (r(1) - 0.5) * 1.6;
    let n = 2;
    a.fall = startFall(a.character, a.root, a.pose, (joint, at) => {
      const near = Math.max(0, 1 - Math.abs(at[1] - feet - height) / 0.9);
      const push = force * (0.25 + near);
      const knee = joint === 'lKnee' || joint === 'rKnee';
      const loose = () => (r(n++) - 0.5) * 0.7;
      return [
        moving[0] + dx * push + (knee ? Math.sin(a.yaw + Math.PI) * 1.2 + dz * slip : loose()),
        knee ? -0.6 : loose() * 0.5,
        moving[1] + dz * push + (knee ? Math.cos(a.yaw + Math.PI) * 1.2 - dx * slip : loose()),
      ];
    }, groundAt, w.boxes);
  };

  /** Carry on a fall; the body's place follows where it has landed. */
  const lie = (w: World, a: Actor, id: number, dt: number) => {
    if (!a.fall) {
      die(w, a, id);
      // a soldier's rifle goes down in the hand that held it
      const rifle = (a as Soldier).rifle;
      if (rifle) a.character.group.getObjectByName('mixamorigRightHand')!.attach(rifle.group);
    }
    if (!a.fall!.step(dt)) return;
    [a.x, , a.z] = a.fall!.at();
  };

  const soldier = (w: World, u: Unit, a: Soldier, camera: PerspectiveCamera, dt: number, hidden: number | null) => {
    const moving = follow(a, u, dt);
    if (u.alive && a.rifle.group.parent !== a.character.group) a.character.group.add(a.rifle.group);
    const shot = w.events.findLast((e) => e.type === 'shot' && e.by === u.id);
    if (shot && shot.tick !== a.shot) { a.shot = shot.tick; a.kick = 1; a.flash.rotation.z = Math.random() * 6.3; }
    const blow = w.events.findLast((e) => e.type === 'melee' && e.by === u.id);
    if (blow && blow.tick !== a.struck) { a.struck = blow.tick; a.blow = 0; }
    a.kick = Math.max(0, a.kick - dt * 8);
    a.blow = Math.min(1, a.blow + dt * 3);
    a.flash.visible = u.alive && !!shot && w.tick - shot.tick <= 1 && !(u.driver === 'player' && a.aim > 0.5);
    const aiming = u.alive && (u.targetId !== null || u.driver === 'player' || (shot && w.tick - shot.tick < 30));
    a.aim += ((aiming ? 1 : 0) - a.aim) * Math.min(1, dt * 7);
    // a little under the floor standing, so bent knees in the stride do not leave the boots floating
    if (!a.fall) stand(a, 1, a.floor);
    place(a, camera, 'soldier');
    if (u.id === hidden) a.root.visible = false;
    // the fallen are posed even off screen, or they freeze halfway down
    if (!u.alive) return lie(w, a, u.id, dt);
    if (!moving || !a.root.visible) return;
    const { ready, aim } = a.character.poses;
    const f = mix(a.pose, ready, aim, a.aim);

    // Legs. Running forward uses the recorded run; walking uses the march; backing off runs the march the
    // other way; and going sideways is a side step, never a twist of the hips, which looked like a lunge.
    const amount = Math.min(1, a.pace / 0.8);
    let way = a.heading - (a.yaw + Math.PI);
    way = Math.atan2(Math.sin(way), Math.cos(way));
    // eased as a direction, so a change of course does not snap the legs
    const ease = Math.min(1, dt * 8);
    a.ahead += (Math.cos(way) - a.ahead) * ease;
    a.side += (Math.sin(way) - a.side) * ease;
    const forward = Math.abs(a.ahead), sideways = Math.min(1, Math.abs(a.side) * 1.2);
    const running = a.pace > 2.2 && a.ahead > 0.8;
    const clip = running ? clips.run : clips.march;
    const rate = Math.min(2, (a.pace / clip.speed) * (running ? 1 : 0.8));
    a.phase += dt * rate * (a.ahead < -0.2 ? -1 : 1);
    a.step += dt * Math.min(2.6, a.pace) * Math.PI * 2;
    const [x, , z] = f.root;
    play(f, clip, a.phase, amount * forward * (a.ahead < 0 ? 0.7 : 1), LEGS);
    f.root[0] = x;
    f.root[2] = z;
    if (running) turn(f, LEG_NAMES, UP, Math.max(-0.5, Math.min(0.5, Math.atan2(a.side, a.ahead))) * amount);
    sidestep(f, a.step, amount * sideways, Math.sign(a.side));

    const pitch = u.pitch * a.aim;
    turn(f, UPPER.map((n) => n.slice('mixamorig'.length)), ACROSS, -pitch);
    if (a.blow < 1) lunge(f, a.blow);
    recoil(f, a.kick);
    if (a.hurt) flinch(f, a.hurt * 0.6, a.seed % 2 ? 1 : -1);
    a.character.apply(f);

    const from = ready.rifle, to = aim.rifle;
    const gun = a.rifle.group;
    gun.position.set(...from.position).lerp(spare.set(...to.position), a.aim);
    gun.position.z += Math.sin(a.blow * Math.PI) * 0.3 - a.kick * 0.025;
    gun.position.y -= CHEST;
    tilt.setFromAxisAngle(ACROSS, -pitch);
    gun.position.applyQuaternion(tilt);
    gun.position.y += CHEST;
    gun.quaternion.set(...from.quaternion).slerp(aimed.set(...to.quaternion), a.aim).premultiply(tilt);
    // elbow down and out to the soldier's own left
    reloadHands(a.character.group, gun, reloadProgress(u), spare.set(0.5, -1, 0).applyQuaternion(a.root.quaternion));
  };

  const zombie = (w: World, z: Zombie, a: Body, camera: PerspectiveCamera, dt: number) => {
    const moving = follow(a, z, dt);
    // the recordings stand on the floor already
    if (!a.fall) stand(a, a.root.scale.y, 0);
    place(a, camera, 'zombie');
    if (!z.alive) return lie(w, a, z.id, dt);
    if (!moving || !a.root.visible) return;
    const { lurch, reach } = a.character.poses;
    // arms come up as they close in
    const near = z.attackCooldown > 0 ? 1 : 0.2 + 0.2 * Math.sin(z.id);
    const hunched = mix(a.spare, lurch, reach, near);
    const f = mix(a.pose, lurch, reach, near);
    // most drag themselves along; the quick ones run
    const gait: Clip = z.speed > 2 ? clips.run : clips.shamble;
    const amount = Math.min(1, a.pace / 0.5);
    // each one a little out of step with the next
    a.phase += dt * (amount > 0.5 ? Math.min(1.6, a.pace / gait.speed) * (0.9 + (z.id % 5) * 0.05) : 1);
    f.root[0] = f.root[1] = f.root[2] = 0;
    play(f, clips.zidle, a.phase, 1);
    play(f, gait, a.phase, amount);
    // keep the dead man's hunch and hands over the living recording
    for (const [names, weight] of // the recording already slumps and hangs; the arms only come up to grab
    [[UPPER_SPINE, z.speed > 2 ? 0.5 : 0.15], [ARMS, z.speed > 2 ? 0.7 : z.attackCooldown > 0 || z.id % 3 === 0 ? 0.8 : 0.1]] as const) {
      for (const name of names) {
        const to = hunched.bones[name], q = f.bones[name];
        if (!to || !q) continue;
        tilt.set(...q).slerp(aimed.set(...to), weight);
        q[0] = tilt.x; q[1] = tilt.y; q[2] = tilt.z; q[3] = tilt.w;
      }
    }
    // a bite starts when the cooldown is set to its full 33 steps
    if (z.attackCooldown > 18) lunge(f, (33 - z.attackCooldown) / 15);
    if (z.stun) flinch(f, Math.min(1, z.stun / 12) * 1.6, z.id % 2 ? 1 : -1);
    else if (a.hurt) flinch(f, a.hurt, z.id % 2 ? 1 : -1);
    a.character.apply(f);
  };

  return {
    group,
    /** Every body on show at one detail level, so the graphics chip gets all of it before the fight; null
     *  puts them away again. */
    warm(level: number | null) {
      let i = 0;
      for (const a of [...soldiers.values(), ...pool]) {
        a.root.visible = a.root.matrixWorldAutoUpdate = level !== null;
        setLevel(a, level ?? 0);
        a.root.position.set(((i % 11) - 5) * 0.8, 0, -Math.floor(i / 11) * 0.8);
        i++;
        if (level === null) a.fresh = true;
      }
      for (const a of soldiers.values()) a.flash.visible = level !== null;
    },
    reset() {
      for (const a of soldiers.values()) a.fresh = true;
      for (const a of [...taken.values()]) release(a);
    },
    position: (id: number) => soldiers.get(id)!,
    muzzle(id: number, into: Vector3): Vector3 {
      return soldiers.get(id)!.rifle.muzzle.getWorldPosition(into);
    },
    update(w: World, camera: PerspectiveCamera, dt: number, hidden: number | null) {
      camera.updateMatrixWorld();
      frustum.setFromProjectionMatrix(view.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse), camera.coordinateSystem);

      for (const u of w.units) soldier(w, u, soldiers.get(u.id)!, camera, dt, hidden);
      // bodies the sim has cleared away give up their place first
      living.clear();
      for (const z of w.zombies) living.add(z.id);
      for (const a of [...taken.values()]) if (!living.has(a.id!)) release(a);
      for (const z of w.zombies) {
        const a = bodyFor(z);
        if (a) zombie(w, z, a, camera, dt);
      }
    },
  };
}
