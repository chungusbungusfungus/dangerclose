// Look check 4: a building corner from the street at 5 m.
import { PerspectiveCamera, PointLight, Scene, Vector3 } from 'three/webgpu';
import { createLighting, type TimeOfDay } from '../../effects/lighting.ts';
import { createPost } from '../../effects/post.ts';
import { createDistrict } from '../../buildings/district.ts';
import { sandbagWall } from '../../buildings/index.ts';
import { streetLights } from '../../effects/streetlights.ts';
import type { LookShot } from '../types.ts';

export function cornerShot(id: string, title: string, time: TimeOfDay): LookShot {
  return {
    id, title,
    async build(renderer, width, height) {
      const scene = new Scene();
      await createLighting(scene, renderer, time, { focus: new Vector3(-8, 3, -10), radius: 17, sunDirection: new Vector3(0.62, 0.6, 0.5) });
      const district = await createDistrict(time);
      scene.add(district.group);
      scene.add(await sandbagWall(new Vector3(-7.7, 0.13, -5.6), new Vector3(-5.9, 0.13, -6.4), 5, 4));
      if (time === 'night') {
        scene.add(streetLights(district.lamps, 2));
        const shop = new PointLight(0xffc078, 6, 9, 2);
        shop.position.set(-12, 2.2, -7.0);
        scene.add(shop);
      }
      const camera = new PerspectiveCamera(60, width / height, 0.1, 1000);
      camera.position.set(-3.9, 1.7, -3.9);
      camera.lookAt(-9.2, 2.6, -8.9);
      return { scene, camera, render: createPost(renderer, scene, camera) };
    },
  };
}
