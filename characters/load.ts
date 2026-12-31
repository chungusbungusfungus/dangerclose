// Loads a built character and applies a named pose to its rig.
import { Group, Mesh, MeshStandardMaterial, Object3D, Quaternion, SkinnedMesh, Vector3 } from 'three/webgpu';
import { GLTFLoader, type GLTF } from 'three/addons/loaders/GLTFLoader.js';
import { clone as cloneSkinned } from 'three/addons/utils/SkeletonUtils.js';
import { dress } from './materials.ts';

export interface PoseData {
  root: [number, number, number];
  /** World-space rotation on top of the rest pose, per bone. */
  bones: Record<string, [number, number, number, number]>;
  rifle: { position: [number, number, number]; quaternion: [number, number, number, number] };
  /** First-person arms only: where the camera goes. */
  eye?: [number, number, number];
}

export interface Character {
  group: Group;
  poses: Record<string, PoseData>;
  setPose(name: string): PoseData;
}

const loader = new GLTFLoader();
// Each file is loaded once; every soldier or zombie after that shares its meshes and textures.
const cache = new Map<string, Promise<GLTF>>();

export async function loadCharacter(name: string): Promise<Character> {
  if (!cache.has(name)) cache.set(name, loader.loadAsync(`./assets/characters/${name}.glb`));
  const [source, poses] = await Promise.all([
    cache.get(name)!,
    fetch(`./assets/characters/${name}.poses.json`).then((r) => r.json() as Promise<Record<string, PoseData>>),
  ]);
  const gltf = { scene: cloneSkinned(source.scene) as Group };
  const group = new Group();
  group.add(gltf.scene);
  gltf.scene.updateMatrixWorld(true);

  const bones: Object3D[] = [];
  const rest = new Map<Object3D, { q: Quaternion; p: Vector3 }>();
  gltf.scene.traverse((o) => {
    if ((o as { isBone?: boolean }).isBone) {
      bones.push(o); // traverse order: parents come first
      rest.set(o, { q: o.getWorldQuaternion(new Quaternion()), p: o.position.clone() });
    }
    const mesh = o as SkinnedMesh;
    if (mesh.isMesh) {
      mesh.castShadow = mesh.receiveShadow = true;
      mesh.frustumCulled = false;
      const mat = (mesh as Mesh).material as MeshStandardMaterial;
      if (mat.transparent) { mat.depthWrite = false; mesh.castShadow = false; mesh.renderOrder = 2; }
      // too small or too deep inside the head to shadow anything: not worth drawing again for every cascade
      if (/_eye$|cornea|teeth|tongue|brows|lashes/.test(mat.name)) mesh.castShadow = false;
      if (/hair/.test(mat.name)) { mat.alphaTest = 0.4; mat.alphaToCoverage = true; }
      if (/brows|lashes/.test(mat.name)) mat.alphaTest = 0.02;
      for (const map of [mat.map, mat.normalMap, mat.roughnessMap]) if (map) map.anisotropy = 8;
      dress(mesh);
    }
  });

  return {
    group,
    poses,
    setPose(poseName) {
      const pose = poses[poseName];
      if (!pose) throw new Error(`${name} has no pose "${poseName}"`);
      const world = new Map<Object3D, Quaternion>();
      gltf.scene.position.set(0, 0, 0);
      for (const bone of bones) {
        const r = rest.get(bone)!;
        const delta = pose.bones[bone.name];
        const q = delta ? new Quaternion(...delta).multiply(r.q) : r.q.clone();
        world.set(bone, q);
        const parent = bone.parent!;
        const parentQ = world.get(parent) ?? parent.getWorldQuaternion(new Quaternion());
        bone.quaternion.copy(parentQ).invert().multiply(q);
        bone.position.copy(r.p);
      }
      gltf.scene.position.set(...pose.root);
      gltf.scene.updateMatrixWorld(true);
      return pose;
    },
  };
}
