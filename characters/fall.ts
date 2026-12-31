// Turns a ragdoll back into a pose: each part of the body is swung from how it stood at death to where its
// points are now, and every bone rides on the part above it.
import { Matrix4, Quaternion, Vector3, type Object3D } from 'three/webgpu';
import { JOINTS, createRagdoll, point, stepRagdoll, type Joint, type Point3, type Ragdoll } from './ragdoll.ts';
import type { Frame } from './animate.ts';
import type { Character } from './load.ts';
import type { Box } from '../sim/types.ts';

const P = 'mixamorig';
const BONE: Record<Joint, string> = {
  pelvis: 'Hips', lHip: 'LeftUpLeg', rHip: 'RightUpLeg', neck: 'Neck', lShoulder: 'LeftArm', rShoulder: 'RightArm', head: 'Head',
  lElbow: 'LeftForeArm', rElbow: 'RightForeArm', lHand: 'LeftHand', rHand: 'RightHand', lKnee: 'LeftLeg', rKnee: 'RightLeg',
  lFoot: 'LeftFoot', rFoot: 'RightFoot',
};
/** [bone that swings, from, to, the part it hangs from], parents first. */
const PARTS: [string, Joint, Joint, string][] = [
  ['Head', 'neck', 'head', 'Spine'],
  ['LeftArm', 'lShoulder', 'lElbow', 'Spine'], ['LeftForeArm', 'lElbow', 'lHand', 'LeftArm'],
  ['RightArm', 'rShoulder', 'rElbow', 'Spine'], ['RightForeArm', 'rElbow', 'rHand', 'RightArm'],
  ['LeftUpLeg', 'lHip', 'lKnee', 'Hips'], ['LeftLeg', 'lKnee', 'lFoot', 'LeftUpLeg'],
  ['RightUpLeg', 'rHip', 'rKnee', 'Hips'], ['RightLeg', 'rKnee', 'rFoot', 'RightUpLeg'],
];

export interface Fall {
  step(dt: number): boolean;
  /** Where the hips are now, in the world. */
  at(): Point3;
}

const v = new Vector3(), w = new Vector3(), q = new Quaternion(), m = new Matrix4(), n = new Matrix4();

/** A trunk's facing from its two sides and its spine. */
function basis(into: Matrix4, left: Point3, right: Point3, low: Point3, high: Point3): Matrix4 {
  const x = new Vector3(...left).sub(v.set(...right)).normalize();
  const y = new Vector3(...high).sub(v.set(...low));
  y.addScaledVector(x, -y.dot(x)).normalize();
  return into.makeBasis(x, y, new Vector3().crossVectors(x, y));
}

/**
 * Start a fall from the pose the character is drawn in. `root` is the object holding the character (it must
 * stay put afterwards); `speed` gives each point its first velocity, in the world.
 */
export function startFall(
  character: Character, root: Object3D, pose: Frame, speed: (joint: Joint, at: Point3) => Point3,
  ground: (x: number, z: number) => number, boxes: Box[],
): Fall {
  character.apply(pose);
  root.updateMatrixWorld(true);
  const bones: Object3D[] = [];
  const named = new Map<string, Object3D>();
  character.group.traverse((o) => {
    if ((o as { isBone?: boolean }).isBone) { bones.push(o); named.set(o.name, o); }
  });
  const world = {} as Record<Joint, Point3>;
  for (const j of JOINTS) {
    named.get(P + BONE[j])!.getWorldPosition(v);
    // the head point is the middle of the skull, a little above where the bone starts
    if (j === 'head') v.y += 0.11;
    world[j] = [v.x, v.y, v.z];
  }
  const doll: Ragdoll = createRagdoll(world, speed, ground, boxes);

  // everything below is worked in the character's own space, which is what a pose is written in
  const toOwn = character.group.matrixWorld.clone().invert();
  const own = (p: Point3): Point3 => { w.set(...p).applyMatrix4(toOwn); return [w.x, w.y, w.z]; };
  const start = Object.fromEntries(JOINTS.map((j) => [j, own(world[j])])) as Record<Joint, Point3>;
  const first = Object.fromEntries(Object.entries(pose.bones).map(([k, b]) => [k, new Quaternion(...b)]));
  const rootAtDeath: Point3 = [...pose.root];
  const trunk0 = basis(new Matrix4(), start.lShoulder, start.rShoulder, start.pelvis, start.neck).invert();
  const hips0 = basis(new Matrix4(), start.lHip, start.rHip, start.pelvis, start.neck).invert();
  // which part each bone rides on: itself if it swings, else the nearest one above that does
  const swinging = new Set(['Hips', 'Spine', ...PARTS.map((p) => p[0])]);
  const rides = bones.map((bone) => {
    let o: Object3D | null = bone;
    while (o && !swinging.has(o.name.slice(P.length))) o = o.parent;
    return o ? o.name.slice(P.length) : 'Hips';
  });
  const swing: Record<string, Quaternion> = {};
  const dir = new Vector3(), now = new Vector3();
  const out: Frame = { root: [...rootAtDeath], bones: {} };

  const draw = () => {
    const c = Object.fromEntries(JOINTS.map((j) => [j, own(point(doll, j))])) as Record<Joint, Point3>;
    swing.Hips = (swing.Hips ?? new Quaternion())
      .setFromRotationMatrix(m.multiplyMatrices(basis(n, c.lHip, c.rHip, c.pelvis, c.neck), hips0));
    swing.Spine = (swing.Spine ?? new Quaternion())
      .setFromRotationMatrix(m.multiplyMatrices(basis(n, c.lShoulder, c.rShoulder, c.pelvis, c.neck), trunk0));
    for (const [name, from, to, parent] of PARTS) {
      dir.set(...start[to]).sub(v.set(...start[from])).applyQuaternion(swing[parent]).normalize();
      now.set(...c[to]).sub(v.set(...c[from])).normalize();
      (swing[name] ??= new Quaternion()).setFromUnitVectors(dir, now).multiply(swing[parent]);
    }
    bones.forEach((bone, i) => {
      q.copy(swing[rides[i]]);
      const was = first[bone.name];
      if (was) q.multiply(was);
      const b = (out.bones[bone.name] ??= [0, 0, 0, 1]);
      b[0] = q.x; b[1] = q.y; b[2] = q.z; b[3] = q.w;
    });
    for (let k = 0; k < 3; k++) out.root[k] = rootAtDeath[k] + c.pelvis[k] - start.pelvis[k];
    character.apply(out);
  };
  draw();

  return {
    step(dt) {
      if (!stepRagdoll(doll, dt)) return false;
      draw();
      return true;
    },
    at: () => point(doll, 'pelvis'),
  };
}
