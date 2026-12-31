// Look checks 1 and 3: the soldier at 1.5 m and the zombie at 2 m, standing in the street.
import { PerspectiveCamera, PointLight, Scene, Vector3 } from 'three/webgpu';
import { createLighting, type TimeOfDay } from '../../effects/lighting.ts';
import { createPost } from '../../effects/post.ts';
import { streetLights } from '../../effects/streetlights.ts';
import { fire, smoke } from '../../effects/combat.ts';
import { createDistrict } from '../../buildings/district.ts';
import { sandbagWall } from '../../buildings/index.ts';
import { loadCharacter } from '../../characters/load.ts';
import { loadRifle } from '../../weapons/rifle.ts';
import type { LookShot } from '../types.ts';

export function soldierShot(id: string, title: string, time: TimeOfDay, pose = 'ready'): LookShot {
  return {
    id, title,
    async build(renderer, width, height) {
      const scene = new Scene();
      const spot = new Vector3(-1.4, 0, 7);
      await createLighting(scene, renderer, time, { focus: spot.clone().setY(1), radius: 4,
        // by day the sun comes down the cross street, clear of the fronts behind the camera, onto the face
        sunDirection: time === 'day' ? new Vector3(-0.78, 0.62, 0.0) : new Vector3(0.22, 0.66, 0.72) });
      const district = await createDistrict(time);
      scene.add(district.group);
      const soldier = await loadCharacter('soldier');
      const posed = soldier.setPose(pose);
      const rifle = await loadRifle();
      rifle.place(posed);
      soldier.group.add(rifle.group);
      soldier.group.position.copy(spot);
      scene.add(soldier.group);
      scene.add(await sandbagWall(new Vector3(-4.6, 0, 3.6), new Vector3(1.4, 0, 3.4), 7, 12));
      // a soft bounce from the camera side, as off the pavement and the shopfront behind it
      const bounce = new PointLight(time === 'day' ? 0xfff0e0 : 0xa9bce6, time === 'day' ? 2.4 : 2.8, 5, 2);
      bounce.position.copy(spot).add(new Vector3(-0.5, 1.5, 1.3));
      scene.add(bounce);
      // camera 1.5 m from the face
      const face = spot.clone().add(new Vector3(0, 1.64, 0.02));
      const camera = new PerspectiveCamera(38, width / height, 0.05, 1000);
      camera.position.copy(face).add(new Vector3(0.56, 0.02, 1.39));
      camera.lookAt(face.x + 0.02, face.y - 0.21, face.z);
      if (time === 'night') {
        scene.add(streetLights(district.lamps, 1));
        // fire somewhere off to one side, moonlight on the other
        const warm = new PointLight(0xffa868, 5, 8, 2);
        warm.position.copy(spot).add(new Vector3(1.6, 1.3, 0.8));
        warm.castShadow = true;
        scene.add(warm);
        scene.add(fire(new Vector3(3.6, 0, -16), 1.3, 40));
      }
      return { scene, camera, render: createPost(renderer, scene, camera) };
    },
  };
}

export function zombieShot(id: string, title: string, time: TimeOfDay, pose = 'lurch'): LookShot {
  return {
    id, title,
    async build(renderer, width, height) {
      const scene = new Scene();
      const spot = new Vector3(0.6, 0, 1.5);
      await createLighting(scene, renderer, time, { focus: spot.clone().setY(1), radius: 4, sunDirection: new Vector3(0.25, 0.68, 0.68) });
      const district = await createDistrict(time);
      scene.add(district.group);
      const z = await loadCharacter('zombie');
      z.setPose(pose);
      z.group.position.copy(spot);
      z.group.rotation.y = 0.36; // turned to meet the camera, so the face is what you judge
      scene.add(z.group);
      const camera = new PerspectiveCamera(46, width / height, 0.05, 1000);
      camera.position.copy(spot).add(new Vector3(0.45, 1.55, 1.95));
      camera.lookAt(spot.x, 1.08, spot.z + 0.1);
      if (time === 'night') {
        scene.add(streetLights(district.lamps, 1));
        const warm = new PointLight(0xff9040, 14, 9, 2);
        warm.position.copy(spot).add(new Vector3(-1.8, 1.9, 0.9));
        warm.castShadow = true;
        scene.add(warm);
        scene.add(fire(new Vector3(-3.2, 0, -14), 1.5, 60));
        scene.add(smoke(new Vector3(-3.2, 1, -14.5), { count: 30, spread: new Vector3(1.5, 7, 1.5), glow: 0xff7a30, opacity: 0.45 }));
      }
      return { scene, camera, render: createPost(renderer, scene, camera) };
    },
  };
}

