// Look check 2 (first-person rifle, idle and firing) and look check 5 (the view of mockup 5).
import { Group, PerspectiveCamera, PointLight, Scene, Vector3 } from 'three/webgpu';
import { createLighting, type TimeOfDay } from '../../effects/lighting.ts';
import { createPost } from '../../effects/post.ts';
import { streetLights } from '../../effects/streetlights.ts';
import { casings, fire, muzzleFlash, smoke, tracer } from '../../effects/combat.ts';
import { createDistrict } from '../../buildings/district.ts';
import { sandbagWall } from '../../buildings/index.ts';
import { loadCharacter } from '../../characters/load.ts';
import { loadRifle } from '../../weapons/rifle.ts';
import { contactShadows, type Contact } from '../../effects/contact.ts';
import { bake } from '../../characters/crowd.ts';
import { horde } from './horde.ts';
import type { LookShot } from '../types.ts';

/** The player's arms and rifle, turned to look down -Z from `eye`. */
async function viewModel(eye: Vector3, pose: 'hip' | 'fire') {
  const arms = await loadCharacter('arms');
  const posed = arms.setPose(pose);
  const rifle = await loadRifle();
  rifle.place(posed);
  const body = new Group();
  body.add(arms.group, rifle.group);
  body.position.set(-posed.eye![0], -posed.eye![1], -posed.eye![2]);
  const view = new Group();
  view.add(body);
  view.rotation.y = Math.PI;
  view.position.copy(eye);
  view.updateMatrixWorld(true);
  return { view, rifle };
}

async function shooting(scene: Scene, rifle: Awaited<ReturnType<typeof loadRifle>>) {
  const muzzle = rifle.muzzle.getWorldPosition(new Vector3());
  const aim = new Vector3(0, 0, 1).transformDirection(rifle.group.matrixWorld);
  // a little proud of the brake, or the barrel end hides the white heart of it from the man behind
  scene.add(muzzleFlash(muzzle.clone().addScaledVector(aim, 0.045).add(new Vector3(0, 0.018, 0)), aim, 0.4, 2, 2.4));
  // the round before this one, already on its way
  scene.add(tracer(muzzle.clone().addScaledVector(aim, 3), muzzle.clone().addScaledVector(aim, 16), 0.012));
  const port = rifle.eject.getWorldPosition(new Vector3());
  scene.add(await casings(port, new Vector3(1, 0.25, 0.15).normalize(), 3));
  scene.add(smoke(muzzle.clone().add(new Vector3(0.02, 0.02, -0.08)), { count: 7, spread: new Vector3(0.12, 0.12, 0.2), size: 0.11, colour: 0x8a8580, opacity: 0.22, grow: 1 }));
}

export function rifleShot(id: string, title: string, time: TimeOfDay, firing: boolean): LookShot {
  return {
    id, title,
    async build(renderer, width, height) {
      const scene = new Scene();
      const eye = new Vector3(0.3, 1.66, 8.6);
      await createLighting(scene, renderer, time, { focus: eye, radius: 5, sunDirection: new Vector3(-0.5, 0.65, 0.45) });
      const district = await createDistrict(time);
      scene.add(district.group);
      if (time === 'night') scene.add(streetLights(district.lamps, 1));
      scene.add(await sandbagWall(new Vector3(-4.5, 0, 6.6), new Vector3(4.8, 0, 6.6), 7, 21));
      const { view, rifle } = await viewModel(eye, firing ? 'fire' : 'hip');
      scene.add(view);
      // a soft fill that travels with the player's own hands, so they never drop to a silhouette
      const fill = new PointLight(time === 'day' ? 0xdfe6f2 : 0x8fa4d0, time === 'day' ? 0.9 : 0.5, 1.8, 2);
      fill.position.copy(eye).add(new Vector3(0.45, 0.25, 0.05));
      scene.add(fill);
      const camera = new PerspectiveCamera(58, width / height, 0.02, 1000);
      camera.position.copy(eye);
      camera.lookAt(eye.x, eye.y - 0.12, eye.z - 1);
      if (time === 'night') {
        const warm = new PointLight(0xffb27a, 2, 8, 2);
        warm.position.copy(eye).add(new Vector3(-1.6, 0.2, -1.2));
        scene.add(warm);
      }
      if (firing) await shooting(scene, rifle);
      return { scene, camera, render: createPost(renderer, scene, camera) };
    },
  };
}

export function mockupFiveShot(id: string, title: string, time: TimeOfDay): LookShot {
  return {
    id, title,
    async build(renderer, width, height) {
      const scene = new Scene();
      const eye = new Vector3(0.15, 1.72, 10.4);
      await createLighting(scene, renderer, time, { focus: new Vector3(0, 0, 4), radius: 14, sunDirection: time === 'day' ? new Vector3(-0.45, 0.6, 0.55) : new Vector3(-0.5, 0.55, 0.45) });
      const district = await createDistrict(time);
      scene.add(district.group);
      if (time === 'night') scene.add(streetLights(district.lamps, 1));
      // the sandbag line, with a gap to fire through
      scene.add(await sandbagWall(new Vector3(-6.2, 0, 7.0), new Vector3(-0.55, 0, 6.6), 7, 31));
      scene.add(await sandbagWall(new Vector3(0.75, 0, 6.6), new Vector3(6.2, 0, 7.1), 7, 33));

      // two squadmates on the line
      const mates: [number, number, number][] = [[-1.9, 7.55, Math.PI + 0.1], [2.35, 8.0, Math.PI - 0.16]];
      for (const [i, [x, z, turn]] of mates.entries()) {
        const mate = await loadCharacter(i ? 'soldier_b' : 'soldier');
        const posed = mate.setPose('aim');
        // where the boots are, and how far the lowest sole is off the road, before the body is moved
        const { feet, floor } = bake(mate);
        const rifle = await loadRifle();
        rifle.place(posed);
        mate.group.add(rifle.group);
        mate.group.position.set(x, -floor, z);
        mate.group.rotation.y = turn;
        mate.group.scale.setScalar(i ? 0.975 : 1);
        scene.add(mate.group);
        mate.group.updateMatrixWorld(true);
        const under: Contact[] = [{ x, z, width: 1.0, length: 0.9, strength: 0.45 }];
        for (const foot of feet) {
          const p = foot.at.clone().applyMatrix4(mate.group.matrixWorld);
          under.push({ x: p.x, z: p.z, width: 0.24, length: 0.42, yaw: turn + foot.yaw, strength: Math.max(0, 0.9 - foot.lift * 3) });
        }
        scene.add(contactShadows(under));
        const muzzle = rifle.muzzle.getWorldPosition(new Vector3());
        const forward = new Vector3(0, 0, 1).transformDirection(mate.group.matrixWorld);
        scene.add(muzzleFlash(muzzle, forward, 0.34, 3 + i, 4));
        scene.add(tracer(muzzle.clone().addScaledVector(forward, 1.6), muzzle.clone().addScaledVector(forward, 9)));
      }

      // the dead coming up the street
      scene.add(await horde(eye));

      // cool moonlight fill so the faces of the dead still read against the fire
      if (time === 'night') {
        // one over the near crossing, two down the street so the far figures keep a lit edge and a face
        for (const [x, y, z, power] of [[-1.5, 3.4, 3.5, 48], [2.8, 4.2, -5, 75], [-3.2, 4.5, -14, 95]]) {
          const fill = new PointLight(0x9fb4e8, power, 18, 2);
          fill.position.set(x, y, z);
          scene.add(fill);
        }
      }

      // the strike down the street
      scene.add(fire(new Vector3(1.4, 0, -31), 3.4, 260, 11));
      scene.add(fire(new Vector3(-3.0, 0, -27), 1.5, 60, 17));
      scene.add(fire(new Vector3(4.4, 0, -20), 0.9, 30, 23));
      scene.add(smoke(new Vector3(1.4, 1.5, -32), { count: 150, spread: new Vector3(3.5, 17, 3.5), size: 2.6, glow: 0xff7a2a, opacity: 0.78, grow: 1.6, colour: time === 'day' ? 0x57504a : 0x453a36 }));
      scene.add(smoke(new Vector3(0, 0.6, -25), { count: 26, spread: new Vector3(9, 0.8, 4), size: 2.4, opacity: 0.22, colour: 0x6a5a4c, grow: 0.2, seed: 41 }));
      scene.add(smoke(new Vector3(-6.5, 0.4, 3), { count: 14, spread: new Vector3(1.5, 3.5, 1.5), size: 0.9, opacity: 0.2, seed: 43 }));

      const { view, rifle } = await viewModel(eye, 'fire');
      scene.add(view);
      await shooting(scene, rifle);

      const camera = new PerspectiveCamera(58, width / height, 0.02, 1000);
      camera.position.copy(eye);
      camera.lookAt(eye.x - 0.05, eye.y - 0.06, eye.z - 1);
      return { scene, camera, render: createPost(renderer, scene, camera, { bloom: time === 'night' ? 0.35 : 0.15 }) };
    },
  };
}
