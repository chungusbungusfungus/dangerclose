// The modular building kit, placed by name.
import { BufferAttribute, Color, Group, InstancedMesh, Mesh, Object3D, Vector3, type BufferGeometry } from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptSimplifier } from 'three/addons/libs/meshopt_simplifier.module.js';
import { buildingMaterials, burlapMaterial } from './materials.ts';
import { quality } from '../effects/quality.ts';
import type { TimeOfDay } from '../effects/lighting.ts';

export type BuildingName = 'corner_drug' | 'corner_tap' | 'row_diner' | 'row_hardware' | 'row_flats' | 'row_loft';

const loader = new GLTFLoader();
const thinned = new WeakSet<BufferGeometry>();

/** Fewer triangles on the same vertices, moving no surface further than the tier allows. Once per shape. */
function thin(geometry: BufferGeometry) {
  if (thinned.has(geometry) || !geometry.index || quality.buildingShare >= 1) return;
  thinned.add(geometry);
  const index = Uint32Array.from(geometry.index.array);
  if (index.length < 300) return;
  const position = geometry.attributes.position;
  const xyz = new Float32Array(position.count * 3);
  for (let i = 0; i < position.count; i++) xyz.set([position.getX(i), position.getY(i), position.getZ(i)], i * 3);
  const [out] = MeshoptSimplifier.simplify(
    index, xyz, 3, Math.floor((index.length * quality.buildingShare) / 3) * 3, quality.buildingError,
    // @ts-expect-error: the flags argument is missing from the types
    ['ErrorAbsolute']);
  geometry.setIndex(new BufferAttribute(out, 1));
}
const models = new Map<string, ReturnType<GLTFLoader['loadAsync']>>();
const sets = new Map<string, ReturnType<typeof buildingMaterials>>();

/**
 * A building in its own space: front faces +Z, left end at x = 0, it extends back toward -Z.
 */
export async function loadBuilding(name: BuildingName, time: TimeOfDay, brickTint?: number): Promise<Group> {
  if (!models.has(name)) models.set(name, loader.loadAsync(`./assets/buildings/${name}.glb`));
  const set = (tint?: number) => {
    const key = `${time}:${tint}`;
    if (!sets.has(key)) sets.set(key, buildingMaterials(time, tint));
    return sets.get(key)!;
  };
  // only the brick takes the tint: every other surface is shared by all buildings, so they can be drawn together
  const [gltf, plain, tinted] = await Promise.all([models.get(name)!, set(), set(brickTint), MeshoptSimplifier.ready]);
  gltf.scene.traverse((o) => {
    const m = o as Mesh;
    if (!m.isMesh) return;
    m.userData.surface ??= (m.material as { name: string }).name;
    thin(m.geometry);
  });
  const scene = gltf.scene.clone();
  scene.traverse((o) => {
    const m = o as Mesh;
    if (!m.isMesh) return;
    const key = m.userData.surface as string;
    const material = (key.startsWith('brick') ? tinted : plain)[key];
    if (!material) throw new Error(`building ${name}: no material "${key}"`);
    m.material = material;
    const see = /^(glass|streaks|grime|graffiti|ghostsign|scorch)/.test(key);
    m.castShadow = !see && !key.startsWith('room');
    m.receiveShadow = !see;
    if (see) m.renderOrder = key.startsWith('glass') ? 2 : 1;
  });
  return scene;
}

/** Deterministic pseudo-random numbers, so a street looks the same every run. */
export function random(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

/** A sandbag wall from a to b on the ground, laid in staggered courses. */
export async function sandbagWall(a: Vector3, b: Vector3, courses = 6, seed = 1): Promise<Group> {
  const [gltf, material] = await Promise.all([loader.loadAsync('./assets/buildings/sandbags.glb'), burlapMaterial()]);
  const shapes: BufferGeometry[] = [];
  await MeshoptSimplifier.ready;
  // some 10,000 triangles a sack is far more than the weave needs: a few hundred sacks are drawn once per pass
  gltf.scene.traverse((o) => {
    if (!(o as Mesh).isMesh) return;
    const g = (o as Mesh).geometry;
    const index = Uint32Array.from(g.index!.array);
    const [out] = MeshoptSimplifier.simplify(index, g.attributes.position.array as Float32Array, 3, Math.floor((index.length * quality.sackShare) / 3) * 3, 0.04);
    g.setIndex(new BufferAttribute(out, 1));
    shapes.push(g);
  });
  const rnd = random(seed);
  const along = b.clone().sub(a);
  const length = along.length();
  along.normalize();
  const yaw = -Math.atan2(along.z, along.x);
  const across = new Vector3(-along.z, 0, along.x);
  const BAG = 0.485, H = 0.112;
  const lists: Object3D[][] = shapes.map(() => []);
  for (let c = 0; c < courses; c++) {
    // two rows deep low down, one on top
    const headers = c % 3 === 1 && c < courses - 1; // every third course laid across, to tie the wall
    const rows = headers || c >= courses - 2 ? [0] : [-0.13, 0.13];
    const step = headers ? 0.3 : BAG;
    for (const row of rows) {
      const count = Math.floor((length - (c % 2) * BAG * 0.5) / step);
      for (let i = 0; i < count; i++) {
        if (c === courses - 1 && rnd() < 0.08) continue;
        const o = new Object3D();
        const d = (i + 0.5) * step + (c % 2) * BAG * 0.5 + (rnd() - 0.5) * 0.07;
        o.position.copy(a).addScaledVector(along, d).addScaledVector(across, row + (rnd() - 0.5) * 0.06);
        o.position.y += 0.052 + c * H + (rnd() - 0.5) * 0.012;
        o.rotation.set((rnd() - 0.5) * 0.18, yaw + (headers ? Math.PI / 2 : 0) + (rnd() - 0.5) * 0.3 + (rnd() < 0.5 ? Math.PI : 0), (rnd() - 0.5) * 0.12, 'YXZ');
        o.scale.set(0.93 + rnd() * 0.12, 0.9 + rnd() * 0.2, 0.94 + rnd() * 0.12);
        o.updateMatrix();
        lists[Math.floor(rnd() * shapes.length)].push(o);
      }
    }
  }
  for (let i = 0; i < length / 1.6; i++) {
    const o = new Object3D();
    o.position.copy(a).addScaledVector(along, rnd() * length).addScaledVector(across, (rnd() < 0.5 ? -1 : 1) * (0.42 + rnd() * 0.3));
    o.position.y += 0.05;
    o.rotation.set((rnd() - 0.5) * 0.2, rnd() * 6.3, (rnd() - 0.5) * 0.2);
    o.scale.set(1, 0.75, 1);
    o.updateMatrix();
    lists[Math.floor(rnd() * shapes.length)].push(o);
  }
  const group = new Group();
  lists.forEach((list, k) => {
    const mesh = new InstancedMesh(shapes[k], material, list.length);
    // no two sacks the same cloth: faded tan, grey-green, damp brown
    const shades = [0xffffff, 0xe4e0cc, 0xd0ccb4, 0xf0e4d0, 0xbcb29c, 0xdcd8c4];
    const tint = new Color();
    list.forEach((o, i) => {
      mesh.setMatrixAt(i, o.matrix);
      mesh.setColorAt(i, tint.set(shades[Math.floor(rnd() * shades.length)]));
    });
    mesh.castShadow = mesh.receiveShadow = true;
    mesh.computeBoundingSphere();
    group.add(mesh);
  });
  return group;
}
