// The high camera: pans, zooms and centres on the selected group.
import { Euler, Quaternion, Vector3 } from 'three/webgpu';
import { BOUNDS } from '../sim/index.ts';

const YAW = 0.3;
const PITCH = -0.96;

export interface Pose { position: Vector3; quaternion: Quaternion; fov: number; near: number }

export function createOverseerCamera() {
  const focus = new Vector3(0, 0, -4);
  const goal = focus.clone();
  let distance = 40;
  const quaternion = new Quaternion().setFromEuler(new Euler(PITCH, YAW, 0, 'YXZ'));
  const forward = new Vector3(0, 0, -1).applyQuaternion(quaternion);
  return {
    centreOn(x: number, z: number) { goal.set(x, 0, z - 3); },
    zoom(wheel: number) { distance = Math.min(95, Math.max(18, distance * Math.exp(wheel * 0.001))); },
    /** ahead and side are -1..1, relative to the screen. */
    pan(ahead: number, side: number, dt: number) {
      const speed = distance * 0.9 * dt;
      goal.x += (-Math.sin(YAW) * ahead + Math.cos(YAW) * side) * speed;
      goal.z += (-Math.cos(YAW) * ahead - Math.sin(YAW) * side) * speed;
      goal.x = Math.min(BOUNDS.maxX, Math.max(BOUNDS.minX, goal.x));
      goal.z = Math.min(BOUNDS.maxZ, Math.max(BOUNDS.minZ, goal.z));
    },
    pose(dt: number): Pose {
      focus.lerp(goal, Math.min(1, dt * 8));
      return { position: focus.clone().addScaledVector(forward, -distance), quaternion: quaternion.clone(), fov: 40, near: 1 };
    },
  };
}
