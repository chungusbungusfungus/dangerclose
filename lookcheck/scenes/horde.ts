// The crowd of the mockup-5 view: fifty-odd dead bunched mid-street and the ones already put down.
import { Color, Euler, Group, Matrix4, Quaternion, Vector3 } from 'three/webgpu';
import { random } from '../../buildings/index.ts';
import { bake, bakeCharacter, instances, standing, thin, type Baked, type Detail, type Placement } from '../../characters/crowd.ts';
import { loadCharacter } from '../../characters/load.ts';
import { bloodPool, contactShadows, type Contact } from '../../effects/contact.ts';

const NAMES = ['zombie', 'zombie_b', 'zombie_c', 'zombie_d', 'zombie_e', 'zombie_f', 'zombie_g', 'zombie_h'] as const;
const POSES = ['lurch', 'reach'] as const;
const CLOTHES = [0xffffff, 0xb9c2d0, 0xd2c3ab, 0x9aa394, 0xc8a9a0, 0x8d8f96];
/**
 * Detail by distance from the camera. At 9 m, where the mob starts, a head is about 25 pixels tall in a
 * 1080p picture; past 14 m, half that.
 */
const LEVELS: (Detail & { within: number })[] = [
  { within: 12, keep: 0.4, error: 0.004, strands: 3, face: true },
  { within: 19, keep: 0.22, error: 0.01, strands: 5, face: false },
  { within: Infinity, keep: 0.12, error: 0.02, strands: 7, face: false },
];
/** Things standing in the street that nobody can walk through: x, z, radius. */
const IN_THE_WAY: [number, number, number][] = [[-3.6, -6.1, 1.0], [4.1, -6.4, 1.0], [-3.9, -13.5, 2.0]];

function places(count: number, rnd: () => number): [number, number][] {
  // the front of the mob first, then the thick of it
  const list: [number, number][] = [[-0.9, 1.6], [1.5, -0.2], [-2.6, -0.9], [0.2, -1.8]];
  for (let tries = 0; list.length < count && tries < 20000; tries++) {
    const z = -7.5 + (rnd() + rnd() - 1) * 9.5;
    const x = (rnd() - 0.5) * (rnd() < 0.75 ? 7.5 : 10);
    if (IN_THE_WAY.some(([a, b, r]) => Math.hypot(x - a, z - b) < r)) continue;
    if (list.some(([a, b]) => Math.hypot(x - a, (z - b) * 0.85) < 0.66)) continue;
    list.push([x, z]);
  }
  return list;
}

/** Which person stands where: two of the same are pushed as far apart on screen as can be. */
function cast(spots: [number, number][], eye: Vector3): number[] {
  const seen = spots.map(([x, z]) => [x / (eye.z - z), Math.log(eye.z - z)]);
  const used = NAMES.map(() => 0);
  const who: number[] = [];
  const most = Math.ceil(spots.length / NAMES.length);
  spots.forEach((_, i) => {
    let best = 0, bestGap = -1;
    for (let n = 0; n < NAMES.length; n++) {
      if (used[n] >= most) continue;
      let gap = 9;
      for (let j = 0; j < i; j++) if (who[j] === n) gap = Math.min(gap, Math.hypot((seen[i][0] - seen[j][0]) * 4, seen[i][1] - seen[j][1]));
      // ties go to whoever has been used least
      gap -= used[n] * 0.001;
      if (gap > bestGap) { best = n; bestGap = gap; }
    }
    used[best]++;
    who.push(best);
  });
  return who;
}

/** A body where it fell: limbs flung out in the plane it lands on. */
async function fallen(name: string, rnd: () => number): Promise<Baked> {
  const c = await loadCharacter(name);
  const bones: Record<string, [number, number, number, number]> = {};
  const swing = (parts: string[], angle: number, bend: number, fingers = false) => {
    const q = (a: number) => new Quaternion().setFromAxisAngle(new Vector3(0, 0, 1), a).toArray() as [number, number, number, number];
    bones[`mixamorig${parts[0]}`] = q(angle);
    bones[`mixamorig${parts[1]}`] = bones[`mixamorig${parts[2]}`] = q(angle + bend);
    if (fingers) {
      const side = parts[2];
      for (const f of ['Index', 'Middle', 'Pinky', 'Ring', 'Thumb']) for (const k of [1, 2, 3]) bones[`mixamorig${side}${f}${k}`] = q(angle + bend);
    }
  };
  const any = (lo: number, hi: number) => lo + rnd() * (hi - lo);
  swing(['LeftArm', 'LeftForeArm', 'LeftHand'], any(-0.7, 1.6), any(-0.9, 1.2), true);
  swing(['RightArm', 'RightForeArm', 'RightHand'], any(-1.6, 0.7), any(-1.2, 0.9), true);
  swing(['LeftUpLeg', 'LeftLeg', 'LeftFoot'], any(0, 0.45), any(-0.55, 0.1));
  swing(['RightUpLeg', 'RightLeg', 'RightFoot'], any(-0.45, 0), any(-0.1, 0.55));
  bones.mixamorigLeftToeBase = bones.mixamorigLeftFoot;
  bones.mixamorigRightToeBase = bones.mixamorigRightFoot;
  const head = new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), any(-1, 1));
  bones.mixamorigHead = head.toArray() as [number, number, number, number];
  c.poses.fallen = { ...c.poses.lurch, root: [0, 0, 0], bones };
  c.setPose('fallen');
  return bake(c);
}

export async function horde(eye: Vector3, count = 52): Promise<Group> {
  const group = new Group();
  const rnd = random(5);
  const contacts: Contact[] = [];

  const spots = places(count, rnd);
  const who = cast(spots, eye);
  const batches = new Map<string, { name: string; pose: string; level: number; placed: Placement[]; at: { x: number; z: number; turn: number; scale: number }[] }>();
  spots.forEach(([x, z], i) => {
    const name = NAMES[who[i]];
    const pose = POSES[rnd() < 0.55 ? 0 : 1];
    const level = LEVELS.findIndex((l) => eye.z - z < l.within);
    const key = `${name}:${pose}:${level}`;
    if (!batches.has(key)) batches.set(key, { name, pose, level, placed: [], at: [] });
    batches.get(key)!.at.push({ x, z, turn: (rnd() - 0.5) * 0.9, scale: 0.92 + rnd() * 0.14 });
  });
  for (const batch of batches.values()) {
    const baked = await thin(await bakeCharacter(batch.name, batch.pose), LEVELS[batch.level]);
    for (const { x, z, turn, scale } of batch.at) {
      batch.placed.push({ matrix: standing(baked, x, z, turn, scale), clothes: new Color(CLOTHES[Math.floor(rnd() * CLOTHES.length)]) });
      contacts.push({ x, z, width: 0.95, length: 0.85, strength: 0.42 });
      for (const foot of baked.feet) {
        const p = foot.at.clone().multiplyScalar(scale).applyAxisAngle(new Vector3(0, 1, 0), turn);
        contacts.push({ x: x + p.x, z: z + p.z, width: 0.22, length: 0.38, yaw: turn + foot.yaw, strength: Math.max(0, 0.85 - foot.lift * 3) });
      }
    }
    group.add(instances(baked, batch.placed));
  }

  // the ones already put down, between the line and the mob: x, z, heading, face up or down
  const bodies: [number, number, number, number][] = [
    [-2.2, 2.6, 1.2, 1], [0.7, 0.9, -0.5, -1], [2.7, 1.8, 2.3, 1], [-0.9, -0.6, 2.9, -1], [-3.7, 0.4, 0.4, 1],
    [3.6, -1.4, -1.9, -1], [1.3, -3.3, 1.8, 1], [-2.0, -3.6, -2.4, 1], [0.1, 3.4, 0.9, -1], [-4.3, 2.9, -1.1, -1],
  ];
  const whose = cast(bodies.map(([x, z]) => [x, z]), eye);
  for (const [i, [x, z, yaw, up]] of bodies.entries()) {
    // flat on the road and near the line: the finest level
    const baked = await thin(await fallen(NAMES[whose[i]], rnd), LEVELS[0]);
    const lay = new Matrix4().makeRotationFromEuler(new Euler(-up * Math.PI / 2, yaw, 0, 'YXZ'));
    // Rest it on its bulk, not on its lowest point: one toe, nose or knuckle would hold the whole body off
    // the road, so those are let into it instead.
    const heights: number[] = [];
    const v = new Vector3();
    for (const part of baked.parts) {
      const p = part.geometry.attributes.position;
      const index = part.geometry.index!;
      for (let k = 0; k < index.count; k += 5) heights.push(v.fromBufferAttribute(p, index.getX(k)).applyMatrix4(lay).y);
    }
    heights.sort((a, b) => a - b);
    const low = heights[Math.floor(heights.length * 0.09)];
    const middle = new Vector3(0, 0.95, 0).applyMatrix4(lay);
    const matrix = lay.clone().setPosition(x - middle.x, -low, z - middle.z);
    group.add(instances(baked, [{ matrix, clothes: new Color(CLOTHES[(i + 2) % CLOTHES.length]) }]));
    contacts.push({ x, z, width: 0.95, length: 1.9, yaw, strength: 0.75 });
    if (i % 3 !== 2) {
      const toHead = new Vector3(0, 1.45, 0).applyMatrix4(lay).sub(middle);
      group.add(bloodPool(new Vector3(x + toHead.x, 0.006, z + toHead.z), 0.42 + rnd() * 0.25, i));
    }
  }
  group.add(contactShadows(contacts));
  return group;
}
