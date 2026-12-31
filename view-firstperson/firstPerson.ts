// The camera behind a soldier's eyes, with the finished arms and rifle in front of it.
import {
  Euler, Group as Node3, PointLight, Quaternion, Vector3, type PerspectiveCamera, type SkinnedMesh,
} from 'three/webgpu';
import { EYE_HEIGHT, type Unit, type World } from '../sim/index.ts';
import type { Pose } from '../view-overseer/camera.ts';
import { loadCharacter } from '../characters/load.ts';
import { frame, mix } from '../characters/animate.ts';
import { loadRifle } from '../weapons/rifle.ts';
import { muzzleFlash } from '../effects/combat.ts';
import type { TimeOfDay } from '../effects/lighting.ts';

export function firstPersonPose(position: { x: number; z: number }, yaw: number, pitch: number, aiming = false): Pose {
  return {
    position: new Vector3(position.x, EYE_HEIGHT, position.z),
    quaternion: new Quaternion().setFromEuler(new Euler(pitch, yaw, 0, 'YXZ')),
    fov: aiming ? 46 : 62,
    near: 0.03,
  };
}

export async function createViewModel(camera: PerspectiveCamera, time: TimeOfDay) {
  const arms = await loadCharacter('arms');
  const rifle = await loadRifle();
  const { hip, fire } = arms.poses;
  const body = new Node3(), view = new Node3(), root = new Node3();
  body.add(arms.group, rifle.group);
  view.add(body);
  view.rotation.y = Math.PI;
  root.add(view);
  camera.add(root);
  const flash = muzzleFlash(new Vector3(0, 0.018, 0.045), new Vector3(0, 0, 1), 0.4, 2, 0);
  rifle.muzzle.add(flash);
  // always lit at some strength (zero when unused), so nothing is rebuilt when it fires
  const light = new PointLight(0xffb468, 0, 7, 2);
  light.position.set(0.1, -0.05, -1);
  const fill = new PointLight(time === 'day' ? 0xdfe6f2 : 0x8fa4d0, 0, 1.8, 2);
  fill.position.set(0.45, 0.25, 0.05);
  camera.add(light, fill);
  root.traverse((o) => {
    (o as SkinnedMesh).frustumCulled = false;
  });

  const posed = frame();
  const q = new Quaternion(), to = new Vector3();
  let kick = 0, lastShot = 0, raise = 0, bob = 0, reload = 0, sights = 0, blow = 1, struck = -1;
  const sightNode = rifle.group.getObjectByName('sight')!;
  const sightAt = new Vector3();
  let last: { x: number; z: number } | null = null;
  return {
    /** Where the gun ends, in the world. */
    muzzle(into: Vector3) {
      return rifle.muzzle.getWorldPosition(into);
    },
    update(world: World, unit: Unit | undefined, dt: number, aiming = false) {
      root.visible = !!unit;
      if (!unit) {
        light.intensity = fill.intensity = 0;
        last = null;
        return;
      }
      fill.intensity = time === 'day' ? 0.9 : 0.5;
      const shot = world.events.findLast((e) => e.type === 'shot' && e.by === unit.id);
      if (shot && shot.tick !== lastShot) { lastShot = shot.tick; kick = 1; flash.rotation.z = Math.random() * 6.3; }
      kick = Math.max(0, kick - dt * 9);
      flash.visible = !!shot && world.tick - shot.tick <= 1;
      light.intensity = flash.visible ? 5 : 0;
      // to the shoulder while firing, and for a moment after
      raise += ((aiming || (shot && world.tick - shot.tick < 24) ? 1 : 0) - raise) * Math.min(1, dt * 14);
      sights += ((aiming && !unit.reloadTicks ? 1 : 0) - sights) * Math.min(1, dt * 12);
      const hit = world.events.findLast((e) => e.type === 'melee' && e.by === unit.id);
      if (hit && hit.tick !== struck) { struck = hit.tick; blow = 0; }
      blow = Math.min(1, blow + dt * 3);
      reload += ((unit.reloadTicks > 0 ? 1 : 0) - reload) * Math.min(1, dt * 8);
      const walked = last ? Math.hypot(unit.x - last.x, unit.z - last.z) : 0;
      last = { x: unit.x, z: unit.z };
      bob += walked * 3.6;
      const sway = Math.min(1, walked / Math.max(dt, 1e-3) / 3);

      arms.apply(mix(posed, hip, fire, raise));
      rifle.group.position.set(...hip.rifle.position).lerp(to.set(...fire.rifle.position), raise);
      rifle.group.quaternion.set(...hip.rifle.quaternion).slerp(q.set(...fire.rifle.quaternion), raise);
      const eye = to.set(...hip.eye!).lerp(new Vector3(...fire.eye!), raise);
      body.position.copy(eye).negate();
      const jab = Math.sin(blow * Math.PI);
      const loose = 1 - sights * 0.85;
      root.position.set(
        Math.cos(bob / 2) * 0.008 * sway * loose - jab * 0.08,
        -Math.abs(Math.sin(bob / 2)) * 0.012 * sway * loose - reload * 0.04 + jab * 0.03,
        kick * 0.035 - jab * 0.28,
      );
      root.rotation.set(kick * 0.028 * loose - reload * 0.16, reload * 0.12 + jab * 0.5, reload * 0.45);
      if (sights > 0.001) {
        // bring the sight onto the middle of the screen
        root.updateWorldMatrix(true, true);
        camera.worldToLocal(sightNode.getWorldPosition(sightAt));
        root.position.x -= sightAt.x * sights;
        root.position.y -= sightAt.y * sights;
      }
    },
  };
}
