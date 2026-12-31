// The hands during a reload: the left arm reaches to the magazine, pulls it, takes it out of sight, brings a
// fresh one up, seats it and goes back to the handguard. Worked on top of whatever pose was just applied.
import { Object3D, Quaternion, Vector3 } from 'three/webgpu';

/** Where the wrist sits to hold the magazine, in the rifle's own space (+Z to the muzzle, +X the left). */
const GRAB = new Vector3(0.05, -0.19, 0.05);
type Key = [at: number, x: number, y: number, z: number];
/** How far the magazine has been moved from seated, through the reload (0..1). */
const MAGAZINE: Key[] = [
  [0, 0, 0, 0], [0.18, 0, 0, 0], [0.3, 0, -0.13, 0.01], [0.44, 0.1, -0.36, -0.08], [0.52, 0.14, -0.45, -0.14],
  [0.66, 0.01, -0.14, 0.01], [0.74, 0, 0, 0], [0.78, 0, -0.02, 0], [0.81, 0, 0.008, 0], [1, 0, 0, 0],
];
const smooth = (t: number) => t * t * (3 - 2 * t);
const ramp = (p: number, from: number, to: number) => smooth(Math.min(1, Math.max(0, (p - from) / (to - from))));

export function magazineOffset(p: number, into: Vector3): Vector3 {
  const i = Math.max(1, MAGAZINE.findIndex((k) => k[0] >= p));
  const [a, b] = [MAGAZINE[i - 1], MAGAZINE[i]];
  const t = smooth(Math.min(1, Math.max(0, (p - a[0]) / (b[0] - a[0]))));
  return into.set(a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t);
}

const s = new Vector3(), e = new Vector3(), h = new Vector3(), dir = new Vector3(), pole = new Vector3();
const from = new Vector3(), to = new Vector3(), target = new Vector3(), offset = new Vector3();
const hint = new Vector3();
const turnBy = new Quaternion(), world = new Quaternion(), parent = new Quaternion(), grip = new Quaternion();

/** Turn a bone so that the direction `from` comes to point along `to`, both in the world. */
function swing(bone: Object3D, a: Vector3, b: Vector3) {
  turnBy.setFromUnitVectors(a.normalize(), b.normalize());
  bone.getWorldQuaternion(world).premultiply(turnBy);
  bone.quaternion.copy(bone.parent!.getWorldQuaternion(parent).invert().multiply(world));
  bone.updateWorldMatrix(false, true);
}

/** Two-bone reach: put the wrist on `at`, the elbow out towards `elbow`, the hand turned as it was. */
export function reach(upper: Object3D, fore: Object3D, hand: Object3D, at: Vector3, elbow: Vector3) {
  upper.getWorldPosition(s);
  fore.getWorldPosition(e);
  hand.getWorldPosition(h);
  hand.getWorldQuaternion(grip);
  const l1 = s.distanceTo(e), l2 = e.distanceTo(h);
  dir.copy(at).sub(s);
  const d = Math.min(l1 + l2 - 1e-4, Math.max(Math.abs(l1 - l2) + 1e-4, dir.length()));
  dir.normalize();
  pole.copy(e).sub(s).normalize().lerp(hint.copy(elbow).normalize(), 0.85);
  pole.addScaledVector(dir, -pole.dot(dir)).normalize();
  const cos = Math.min(1, Math.max(-1, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)));
  to.copy(dir).multiplyScalar(cos).addScaledVector(pole, Math.sqrt(1 - cos * cos));
  swing(upper, from.copy(e).sub(s), to);
  fore.getWorldPosition(e);
  hand.getWorldPosition(h);
  to.copy(s).addScaledVector(dir, d).sub(e);
  swing(fore, from.copy(h).sub(e), to);
  hand.quaternion.copy(hand.parent!.getWorldQuaternion(parent).invert().multiply(grip));
  hand.updateWorldMatrix(false, true);
}

/**
 * `progress` 0..1 through the reload, 0 when not reloading. `character` and `rifle` must already be posed
 * for this frame.
 */
export function reloadHands(character: Object3D, rifle: Object3D, progress: number, elbow: Vector3, shoulder?: Vector3) {
  const magazine = rifle.getObjectByName('rifle_magazine')!;
  magazine.visible = !(progress > 0.45 && progress < 0.53);
  if (progress <= 0) { magazine.position.set(0, 0, 0); return; }
  magazine.position.copy(magazineOffset(progress, offset));
  const upper = character.getObjectByName('mixamorigLeftArm')!;
  const fore = character.getObjectByName('mixamorigLeftForeArm')!;
  const hand = character.getObjectByName('mixamorigLeftHand')!;
  upper.updateWorldMatrix(true, true);
  rifle.updateWorldMatrix(true, true);
  const on = ramp(progress, 0, 0.18) * (1 - ramp(progress, 0.82, 1));
  // seen from behind the eyes the shoulder has to move out of the way, or the sleeve fills the screen
  if (shoulder) {
    upper.getWorldPosition(s).addScaledVector(shoulder, on);
    upper.position.copy(upper.parent!.worldToLocal(s));
    upper.updateWorldMatrix(false, true);
  }
  rifle.localToWorld(target.copy(GRAB).add(offset));
  hand.getWorldPosition(h);
  // eased in and out from where the hand already is, elbow and all
  if (on <= 0) return;
  reach(upper, fore, hand, target.lerpVectors(h.clone(), target.clone(), on), elbow);
}
