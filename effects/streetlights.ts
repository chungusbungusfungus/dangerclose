// Warm sodium light under each street lamp, with a soft shaft in the night haze.
// Only the nearest `shadowed` cast shadows.
import {
  AdditiveBlending, CylinderGeometry, DoubleSide, Group, Mesh, MeshBasicNodeMaterial, SpotLight, Vector3,
} from 'three/webgpu';
import { color, mx_noise_float, normalView, positionViewDirection, positionWorld, smoothstep, uv } from 'three/tsl';
import { quality } from './quality.ts';

function shaft(head: Vector3): Mesh {
  const height = head.y - 0.1;
  const m = new MeshBasicNodeMaterial({ transparent: true, depthWrite: false, blending: AdditiveBlending, side: DoubleSide, fog: false });
  // brightest where we look through the middle of the cone, fading down and at the rim
  const through = normalView.dot(positionViewDirection).abs().pow(2.5);
  const down = smoothstep(0.0, 0.85, uv().y).pow(1.6);
  const drift = mx_noise_float(positionWorld.mul(1.3)).mul(0.35).add(0.85);
  m.colorNode = color(0xffa24a);
  m.opacityNode = through.mul(down).mul(drift).mul(0.05);
  const cone = new Mesh(new CylinderGeometry(0.16, 2.6, height, 40, 1, true), m);
  cone.position.set(head.x, head.y - height / 2, head.z);
  cone.renderOrder = 3;
  return cone;
}

export function streetLights(heads: Vector3[], shadowed = 1): Group {
  const group = new Group();
  heads.forEach((head, i) => {
    const spot = new SpotLight(0xffa24a, 120, 22, 1.2, 0.75, 2);
    spot.position.copy(head);
    spot.target.position.set(head.x, 0, head.z);
    if (i < shadowed) {
      spot.castShadow = true;
      spot.shadow.mapSize.set(quality.shadowMap / 2, quality.shadowMap / 2);
      spot.shadow.bias = -0.0004;
      spot.shadow.normalBias = 0.02;
      spot.shadow.radius = 4;
    }
    group.add(spot, spot.target);
    if (quality.volumetrics) group.add(shaft(head));
  });
  return group;
}
