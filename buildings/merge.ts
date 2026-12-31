// Folds the thousands of small static meshes of a district into one per surface and city block, so the renderer
// (and each shadow cascade) has a few hundred things to draw instead of a few thousand. The picture is the same.
import { Box3, Group, Mesh, Vector3, type BufferGeometry, type Material, type Object3D } from 'three/webgpu';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

/** Side of the squares that are merged separately, in metres: small enough for off-screen ones to be skipped. */
const BLOCK = 48;

export function mergeStatic(root: Group): Group {
  root.updateMatrixWorld(true);
  const groups = new Map<string, Mesh[]>();
  const centre = new Vector3();
  const box = new Box3();
  root.traverse((o: Object3D) => {
    const m = o as Mesh & { isInstancedMesh?: boolean; isReflector?: boolean };
    // instanced scatter is cheap already, and anything with children (the wet road) keeps its own place
    if (!m.isMesh || m.isInstancedMesh || m.children.length || Array.isArray(m.material) || !m.visible) return;
    box.setFromObject(m).getCenter(centre);
    const g = m.geometry;
    const layout = Object.keys(g.attributes).sort().map((n) => `${n}${g.attributes[n].itemSize}${g.attributes[n].array.constructor.name}`);
    const key = [
      (m.material as Material).uuid, m.castShadow, m.receiveShadow, m.renderOrder, !!g.index, layout,
      Math.floor(centre.x / BLOCK), Math.floor(centre.z / BLOCK),
    ].join('|');
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key)!.push(m);
  });
  for (const list of groups.values()) {
    if (list.length < 2) continue;
    const merged = mergeGeometries(list.map((m): BufferGeometry => m.geometry.clone().applyMatrix4(m.matrixWorld)));
    if (!merged) continue;
    const one = new Mesh(merged, list[0].material);
    one.castShadow = list[0].castShadow;
    one.receiveShadow = list[0].receiveShadow;
    one.renderOrder = list[0].renderOrder;
    for (const m of list) m.removeFromParent();
    // the root may itself be moved later: keep the merged mesh in its frame
    one.applyMatrix4(root.matrixWorld.clone().invert());
    root.add(one);
  }
  return root;
}
