// Where the over-the-shoulder camera sits, and how the gun is turned so shots land under its crosshair.
import { boxDistance, direction, raycast, yawTo, EYE_HEIGHT, type Unit, type World } from '../sim/index.ts';

type V = [number, number, number];

/** Behind and to the right of the soldier's eyes, pulled in wherever a wall is in the way. */
export function shoulderCamera(w: World, at: { x: number; z: number }, yaw: number, pitch: number, aiming: boolean): V {
  const eye: V = [at.x, EYE_HEIGHT + 0.12, at.z];
  const right: V = [Math.cos(yaw), 0, -Math.sin(yaw)];
  const side = boxDistance(w, eye, right, aiming ? 0.5 : 0.62, 0.2);
  const shoulder: V = [eye[0] + right[0] * side, eye[1], eye[2] + right[2] * side];
  const d = direction(yaw, pitch);
  const back: V = [-d[0], -d[1], -d[2]];
  const far = boxDistance(w, shoulder, back, aiming ? 1.4 : 2.7, 0.2);
  return [shoulder[0] + back[0] * far, Math.max(0.3, shoulder[1] + back[1] * far), shoulder[2] + back[2] * far];
}

/** The yaw and pitch from the eyes to whatever the middle of the camera's picture is on. */
export function aimFromCamera(w: World, u: Unit, cam: V, yaw: number, pitch: number): { yaw: number; pitch: number } {
  const d = direction(yaw, pitch);
  // start level with the soldier, so nothing between camera and soldier is aimed at
  const skip = Math.max(0, (u.x - cam[0]) * d[0] + (EYE_HEIGHT - cam[1]) * d[1] + (u.z - cam[2]) * d[2]) + 0.4;
  const from: V = [cam[0] + d[0] * skip, cam[1] + d[1] * skip, cam[2] + d[2] * skip];
  const hit = raycast(w, from, d, 120, u.id).point;
  const x = hit[0] - u.x, y = hit[1] - EYE_HEIGHT, z = hit[2] - u.z;
  return { yaw: yawTo(x, z), pitch: Math.atan2(y, Math.hypot(x, z)) };
}
