// The point and spot lights nearest to mattering this frame, shared with the shaders that need to know about
// them: the glowing haze in post.ts and the fire-lit smoke in combat.ts. Positions are in view space.
import { Color, PointLight, SpotLight, Vector3, Vector4, type PerspectiveCamera, type Scene } from 'three/webgpu';
import { uniform, uniformArray } from 'three/tsl';
import type { Node } from 'three/webgpu';

export const MAX_LIGHTS = 16;

/** xyz = position, w = range. */
export const lightPos = uniformArray(Array.from({ length: MAX_LIGHTS }, () => new Vector4()), 'vec4');
/** rgb times intensity. */
export const lightCol = uniformArray(Array.from({ length: MAX_LIGHTS }, () => new Vector3()), 'vec3');
/** xyz = spot direction, w = cosine of the cone; w = -2 for a point light. */
export const lightCone = uniformArray(Array.from({ length: MAX_LIGHTS }, () => new Vector4()), 'vec4');
export const lightCount = uniform(0, 'int');

export const lightAt = (i: Node<'int'>) => lightPos.element(i) as unknown as Node<'vec4'>;
export const lightColourAt = (i: Node<'int'>) => lightCol.element(i) as unknown as Node<'vec3'>;
export const lightConeAt = (i: Node<'int'>) => lightCone.element(i) as unknown as Node<'vec4'>;

const at = new Vector3(), to = new Vector3();
const tint = new Color();

export function updateLights(scene: Scene, camera: PerspectiveCamera) {
  scene.updateMatrixWorld();
  camera.updateMatrixWorld();
  const found: (PointLight | SpotLight)[] = [];
  scene.traverseVisible((o) => {
    if (((o as PointLight).isPointLight || (o as SpotLight).isSpotLight) && (o as PointLight).intensity > 0) found.push(o as PointLight);
  });
  // brightest as seen from here first
  const weight = (l: PointLight) => l.intensity / (20 + l.getWorldPosition(at).distanceToSquared(camera.position));
  found.sort((a, b) => weight(b as PointLight) - weight(a as PointLight));
  const n = Math.min(found.length, MAX_LIGHTS);
  for (let i = 0; i < n; i++) {
    const l = found[i];
    l.getWorldPosition(at).applyMatrix4(camera.matrixWorldInverse);
    (lightPos.array![i] as Vector4).set(at.x, at.y, at.z, l.distance || 30);
    tint.copy(l.color).multiplyScalar(l.intensity);
    (lightCol.array![i] as Vector3).set(tint.r, tint.g, tint.b);
    const spot = l as SpotLight;
    if (spot.isSpotLight) {
      to.setFromMatrixPosition(spot.target.matrixWorld).sub(l.getWorldPosition(at)).normalize().transformDirection(camera.matrixWorldInverse);
      (lightCone.array![i] as Vector4).set(to.x, to.y, to.z, Math.cos(spot.angle));
    } else (lightCone.array![i] as Vector4).set(0, -1, 0, -2);
  }
  lightCount.value = n;
}
