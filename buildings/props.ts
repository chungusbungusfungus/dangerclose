// Photo-scanned street props from Poly Haven (CC0, see ASSETS.md).
import { Group, Mesh } from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

export type PropName =
  | 'covered_car' | 'fire_hydrant' | 'concrete_road_barrier' | 'trashbag'
  | 'metal_trash_can' | 'old_military_crate' | 'utility_box_01' | 'barrel_03';

const loader = new GLTFLoader();
const models = new Map<PropName, ReturnType<GLTFLoader['loadAsync']>>();

export async function loadProp(name: PropName, x: number, y: number, z: number, turn = 0): Promise<Group> {
  if (!models.has(name)) models.set(name, loader.loadAsync(`./assets/props/${name}.glb`));
  const gltf = await models.get(name)!;
  const g = gltf.scene.clone();
  g.position.set(x, y, z);
  g.rotation.y = turn;
  g.traverse((o) => {
    const m = o as Mesh;
    if (m.isMesh) m.castShadow = m.receiveShadow = true;
  });
  return g;
}

/** Cars under tarps, bins, rubbish and supply crates around State and Fifth. */
export async function dressStreet(): Promise<Group> {
  const K = 0.13; // pavement height
  const list: [PropName, number, number, number, number?][] = [
    ['covered_car', -3.9, 0, -13.5, 0.04], ['covered_car', 3.8, 0, -24, Math.PI - 0.06], ['covered_car', -13, 0, 3.7, Math.PI / 2 + 0.05],
    ['fire_hydrant', -5.5, K, -7.4, 0.5], ['fire_hydrant', 5.55, K, -16, -1.2],
    ['metal_trash_can', -7.55, K, -10.4, 0.7], ['metal_trash_can', 7.5, K, -9.2, -0.9], ['metal_trash_can', -7.5, K, -24.5, 2.2],
    ['trashbag', -7.35, K, -11.3, 1.1], ['trashbag', -7.55, K, -12.0, 2.9], ['trashbag', 7.45, K, -10.1, 0.2], ['trashbag', -6.95, K, -10.9, 4.2],
    ['trashbag', -9.9, K, -7.6, 0.4], ['trashbag', -10.6, K, -7.55, 2.0],
    ['utility_box_01', -7.7, K, -17.5, Math.PI / 2], ['utility_box_01', 7.7, K, -13, -Math.PI / 2],
    ['concrete_road_barrier', -3.6, 0, -6.1, 0.12], ['concrete_road_barrier', 4.1, 0, -6.4, -0.2],
    ['old_military_crate', -4.3, 0, 8.3, 0.4], ['old_military_crate', 3.9, 0, 8.6, -0.7],
    ['barrel_03', 6.0, K, 6.0, 0.3],
  ];
  const g = new Group();
  for (const [name, x, y, z, turn] of list) g.add(await loadProp(name, x, y, z, turn));
  return g;
}
