// The VK-7 carbine (fictional). Loads the model and places it by a character pose.
import { Group, Mesh, MeshStandardMaterial, Object3D } from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import type { PoseData } from '../characters/load.ts';

export interface Rifle {
  group: Group;
  muzzle: Object3D;
  eject: Object3D;
  /** Put the rifle where the pose's hands expect it (same parent space as the character). */
  place(pose: PoseData): void;
}

const loader = new GLTFLoader();

export async function loadRifle(): Promise<Rifle> {
  const gltf = await loader.loadAsync('./assets/weapons/vk7.glb');
  const group = new Group();
  group.add(gltf.scene);
  gltf.scene.traverse((o) => {
    const m = o as Mesh;
    if (!m.isMesh) return;
    m.castShadow = m.receiveShadow = true;
    const mat = m.material as MeshStandardMaterial;
    if (mat.name === 'optic_glass') { mat.transparent = true; mat.opacity = 0.16; mat.depthWrite = false; m.castShadow = false; }
    for (const map of [mat.map, mat.normalMap, mat.roughnessMap]) if (map) map.anisotropy = 8;
  });
  const find = (n: string) => gltf.scene.getObjectByName(n) ?? new Object3D();
  return {
    group,
    muzzle: find('muzzle'),
    eject: find('eject'),
    place(pose) {
      group.position.set(...pose.rifle.position);
      group.quaternion.set(...pose.rifle.quaternion);
    },
  };
}
