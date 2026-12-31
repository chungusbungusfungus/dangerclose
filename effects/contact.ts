// The dark that gathers where something touches the ground. Shadow maps and screen-space occlusion lose it
// at a few metres, and without it feet float.
import {
  CircleGeometry, InstancedBufferAttribute, InstancedMesh, MeshBasicNodeMaterial, MeshStandardNodeMaterial,
  Object3D, PlaneGeometry, Vector3,
} from 'three/webgpu';
import { attribute, float, mx_noise_float, positionWorld, smoothstep, uv, vec3 } from 'three/tsl';

export interface Contact {
  x: number;
  z: number;
  /** Full width and length in metres. */
  width: number;
  length: number;
  yaw?: number;
  /** 0 to 1. */
  strength?: number;
  y?: number;
}

export function contactShadows(spots: Contact[]): InstancedMesh {
  const geometry = new PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
  geometry.setAttribute('strength', new InstancedBufferAttribute(new Float32Array(spots.map((s) => s.strength ?? 0.7)), 1));
  const m = new MeshBasicNodeMaterial({ color: 0x000000, transparent: true, depthWrite: false });
  const r = uv().sub(0.5).length().mul(2);
  m.opacityNode = float(1).sub(r).clamp(0, 1).pow(1.3).mul(attribute<'float'>('strength', 'float'));
  m.polygonOffset = true;
  m.polygonOffsetFactor = -4;
  const mesh = new InstancedMesh(geometry, m, spots.length);
  const o = new Object3D();
  spots.forEach((s, i) => {
    o.position.set(s.x, s.y ?? 0.008, s.z);
    o.rotation.y = s.yaw ?? 0;
    o.scale.set(s.width, 1, s.length);
    o.updateMatrix();
    mesh.setMatrixAt(i, o.matrix);
  });
  mesh.renderOrder = 1;
  mesh.frustumCulled = false;
  return mesh;
}

/** A dark, wet stain with a ragged edge. */
export function bloodPool(at: Vector3, radius: number, seed = 1): Object3D {
  const m = new MeshStandardNodeMaterial({ color: 0x240202, roughness: 0.5, transparent: true, depthWrite: false });
  m.envMapIntensity = 0.25; // wet, but a mirror of the sky would read as water
  const ragged = uv().sub(0.5).length().mul(2)
    .add(mx_noise_float(vec3(positionWorld.x.mul(5.5), seed, positionWorld.z.mul(5.5))).mul(0.55));
  m.opacityNode = smoothstep(0.95, 0.6, ragged).mul(0.92);
  m.polygonOffset = true;
  m.polygonOffsetFactor = -3;
  const mesh = new InstancedMesh(new CircleGeometry(radius, 24).rotateX(-Math.PI / 2), m, 1);
  const o = new Object3D();
  o.position.copy(at);
  o.updateMatrix();
  mesh.setMatrixAt(0, o.matrix);
  mesh.receiveShadow = true;
  mesh.renderOrder = 1;
  mesh.frustumCulled = false;
  return mesh;
}
