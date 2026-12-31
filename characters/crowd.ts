// Many of the same dead for the price of a few: each character file is posed once, the posed shape is baked
// into plain geometry, and every zombie wearing it is one instance of that geometry.
import {
  BufferAttribute, BufferGeometry, Color, Group, InstancedMesh, Matrix4, MeshStandardMaterial, Quaternion,
  SkinnedMesh, Vector3, Vector4,
} from 'three/webgpu';
import { MeshoptSimplifier } from 'three/addons/libs/meshopt_simplifier.module.js';
import { loadCharacter, type Character } from './load.ts';

export interface Part {
  geometry: BufferGeometry;
  material: MeshStandardMaterial;
  castShadow: boolean;
  renderOrder: number;
}

/** A posed character frozen into plain meshes, in the character's own space (feet near y = 0). */
export interface Baked {
  parts: Part[];
  /** Where each foot touches, and how high the ankle is off the ground. */
  feet: { at: Vector3; yaw: number; lift: number }[];
  /** How far the lowest vertex sits above y = 0; lower the instance by this much to plant it. */
  floor: number;
}

/** Freezes a character that has already been posed (and whose group has not been moved). */
export function bake(character: Character): Baked {
  character.group.updateMatrixWorld(true);
  const parts: Part[] = [];
  const at = new Map<string, Vector3>();
  let floor = Infinity;
  character.group.traverse((o) => {
    if ((o as { isBone?: boolean }).isBone) at.set(o.name.replace(/^mixamorig:?/, ''), o.getWorldPosition(new Vector3()));
    const mesh = o as SkinnedMesh;
    if (!mesh.isSkinnedMesh) return;
    mesh.skeleton.update();
    const src = mesh.geometry;
    const geometry = new BufferGeometry();
    geometry.setIndex(src.index);
    for (const name in src.attributes) if (name !== 'skinIndex' && name !== 'skinWeight') geometry.setAttribute(name, src.attributes[name]);
    const count = src.attributes.position.count;
    const position = new Float32Array(count * 3), normal = new Float32Array(count * 3);
    const v = new Vector3(), n = new Vector4();
    for (let i = 0; i < count; i++) {
      mesh.getVertexPosition(i, v).applyMatrix4(mesh.matrixWorld);
      v.toArray(position, i * 3);
      floor = Math.min(floor, v.y);
      const sn = src.attributes.normal;
      mesh.applyBoneTransform(i, n.set(sn.getX(i), sn.getY(i), sn.getZ(i), 0));
      v.set(n.x, n.y, n.z).transformDirection(mesh.matrixWorld).toArray(normal, i * 3);
    }
    geometry.setAttribute('position', new BufferAttribute(position, 3));
    geometry.setAttribute('normal', new BufferAttribute(normal, 3));
    geometry.computeBoundingSphere();
    parts.push({ geometry, material: mesh.material as MeshStandardMaterial, castShadow: mesh.castShadow, renderOrder: mesh.renderOrder });
  });
  const feet: Baked['feet'] = [];
  for (const side of ['Left', 'Right']) {
    const ankle = at.get(`${side}Foot`), toe = at.get(`${side}ToeBase`);
    if (!ankle || !toe) continue;
    feet.push({
      at: ankle.clone().lerp(toe, 0.6).setY(0),
      yaw: Math.atan2(toe.x - ankle.x, toe.z - ankle.z),
      lift: Math.max(0, ankle.y - floor - 0.1),
    });
  }
  return { parts, feet, floor };
}

/**
 * Loose hair is made of thousands of separate strands, each the same ten vertices (tools/art/zombie.py).
 * Far off they are far thinner than a pixel, so every `keep`th one is drawn, that much wider, in two
 * segments instead of four: the same cover on screen.
 */
export function fewerStrands(g: BufferGeometry, keep: number): BufferGeometry {
  const VERTS = 10, strands = g.attributes.position.count / VERTS;
  if (!Number.isInteger(strands)) return g;
  const source = g.attributes.position;
  const position = Float32Array.from(source.array as Float32Array);
  const index: number[] = [];
  const a = new Vector3(), b = new Vector3(), mid = new Vector3();
  for (let s = 0; s < strands; s += keep) {
    const at = s * VERTS;
    for (let pair = at; pair < at + VERTS; pair += 2) {
      a.fromBufferAttribute(source, pair);
      b.fromBufferAttribute(source, pair + 1);
      mid.addVectors(a, b).multiplyScalar(0.5);
      a.sub(mid).multiplyScalar(keep).add(mid).toArray(position, pair * 3);
      b.sub(mid).multiplyScalar(keep).add(mid).toArray(position, (pair + 1) * 3);
    }
    for (const q of [at, at + 4]) index.push(q, q + 1, q + 5, q, q + 5, q + 4);
  }
  const out = new BufferGeometry();
  for (const name in g.attributes) out.setAttribute(name, g.attributes[name]);
  out.setAttribute('position', new BufferAttribute(position, 3));
  out.setIndex(index);
  out.boundingSphere = g.boundingSphere;
  return out;
}

export interface Detail {
  /** Share of the triangles to aim for. */
  keep: number;
  /** How far the surface may move, as a share of the body's size. */
  error: number;
  /** One strand of loose hair in this many is drawn. */
  strands: number;
  /** Keep the teeth, tongue, lashes and clear domes of the eyes. */
  face: boolean;
}

/** The distance version: fewer triangles, and without the things inside a face that no one can see from there. */
export async function thin(baked: Baked, detail: Detail): Promise<Baked> {
  await MeshoptSimplifier.ready;
  const seen = baked.parts.filter((p) => detail.face || !/teeth|tongue|lashes|cornea|brows/.test(p.material.name));
  const parts = seen.map((p) => {
    const g = p.geometry;
    if (/hair_strands/.test(p.material.name)) return { ...p, geometry: fewerStrands(g, detail.strands) };
    const index = Uint32Array.from(g.index!.array);
    const target = Math.floor((index.length * detail.keep) / 3) * 3;
    const [out] = MeshoptSimplifier.simplify(index, g.attributes.position.array as Float32Array, 3, target, detail.error);
    const geometry = new BufferGeometry();
    for (const name in g.attributes) geometry.setAttribute(name, g.attributes[name]);
    geometry.setIndex(new BufferAttribute(out, 1));
    geometry.boundingSphere = g.boundingSphere;
    return { ...p, geometry };
  });
  return { ...baked, parts };
}

export async function bakeCharacter(name: string, pose: string): Promise<Baked> {
  const c = await loadCharacter(name);
  c.setPose(pose);
  return bake(c);
}

export interface Placement {
  matrix: Matrix4;
  /** Multiplies the clothes, so two people from one file are not dressed alike. */
  clothes?: Color;
}

/** One instanced mesh per surface of the baked character. */
export function instances(baked: Baked, placed: Placement[]): Group {
  const g = new Group();
  for (const part of baked.parts) {
    const mesh = new InstancedMesh(part.geometry, part.material, placed.length);
    const dressed = /clothes/.test(part.material.name);
    placed.forEach((p, i) => {
      mesh.setMatrixAt(i, p.matrix);
      if (dressed) mesh.setColorAt(i, p.clothes ?? new Color(1, 1, 1));
    });
    mesh.castShadow = part.castShadow;
    mesh.receiveShadow = true;
    mesh.renderOrder = part.renderOrder;
    // bounds that cover every placement, so a shadow cascade that cannot reach them skips the whole lot
    mesh.computeBoundingSphere();
    g.add(mesh);
  }
  return g;
}

/** Stands a baked character on the ground at x, z. */
export function standing(baked: Baked, x: number, z: number, turn: number, scale: number): Matrix4 {
  return new Matrix4().compose(
    new Vector3(x, -baked.floor * scale, z),
    new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), turn),
    new Vector3(scale, scale, scale),
  );
}
