// State and Fifth: the one intersection every camera looks at. +Z is south (toward the squad).
import { Group, Vector3 } from 'three/webgpu';
import { loadBuilding, type BuildingName } from './index.ts';
import { createStreet, lampPost } from './street.ts';
import { dressStreet } from './props.ts';
import { mergeStatic } from './merge.ts';
import type { TimeOfDay } from '../effects/lighting.ts';

export interface District {
  group: Group;
  /** Lamp head positions, for scenes to light. */
  lamps: Vector3[];
}

const WIDTH: Record<BuildingName, number> = { corner_drug: 9, corner_tap: 9, row_diner: 8, row_hardware: 10, row_flats: 9, row_loft: 11 };
const KERB_Y = 0.13;

export async function createDistrict(time: TimeOfDay): Promise<District> {
  const group = new Group();
  const lamps: Vector3[] = [];
  group.add(await createStreet({ crossZ: 0, wet: time === 'night' ? 0.7 : 0.45 }));

  const put = async (name: BuildingName, x: number, z: number, turn: number, tint?: number) => {
    const b = await loadBuilding(name, time, tint);
    b.position.set(x, KERB_Y, z);
    b.rotation.y = turn;
    group.add(b);
  };
  group.add(await dressStreet());

  // the four corners
  await put('corner_drug', -17, -8, 0);
  await put('corner_tap', 8, -8, 0, 0xd8b290);
  await put('corner_tap', -8, 8, Math.PI, 0xc0b2a4);
  await put('corner_drug', 17, 8, Math.PI, 0xe0c4a0);
  // down the street, and along the cross street
  const blocks: [BuildingName, number | undefined][] = [
    ['row_diner', undefined], ['row_flats', undefined], ['row_hardware', 0xd9c4ae], ['row_loft', undefined], ['row_diner', 0xc8b4a4],
  ];
  for (const side of [-1, 1]) {
    let z = -20.2;
    for (let i = 0; i < blocks.length; i++) {
      const [name, tint] = blocks[side < 0 ? i : (i + 3) % blocks.length];
      const w = WIDTH[name];
      // turned to face the road
      await put(name, side * 8, side < 0 ? z : z - w, side < 0 ? Math.PI / 2 : -Math.PI / 2, tint);
      z -= w + 0.05;
    }
  }
  for (const [name, x, tint] of [['row_flats', -26.1, undefined], ['row_diner', -34.2, 0xd8c8b8], ['row_loft', -45.3, undefined], ['row_hardware', -55.4, 0xc0ac9c]] as const) await put(name, x, -8.4, 0, tint);
  for (const [name, x, tint] of [['row_loft', 17.1, undefined], ['row_flats', 28.2, 0xd8c4b0], ['row_diner', 37.3, undefined], ['row_hardware', 45.4, 0xc8b4a0]] as const) await put(name, x, -8.4, 0, tint);
  // the south side of the cross street
  for (const [name, x, tint] of [['row_loft', -17.2, undefined], ['row_diner', -28.3, 0xd0bca8], ['row_flats', -36.4, undefined], ['row_hardware', -45.5, 0xc8b4a4]] as const) await put(name, x, 8.4, Math.PI, tint);
  for (const [name, x, tint] of [['row_flats', 26.1, 0xc8bcb0], ['row_loft', 37.2, undefined], ['row_diner', 45.3, 0xd8c0a8]] as const) await put(name, x, 8.4, Math.PI, tint);
  // both ends of the cross street and the street behind the squad are closed: no camera sees the world stop
  await put('row_loft', -56, 8, Math.PI / 2);
  await put('row_flats', -56, -3, Math.PI / 2);
  await put('row_diner', 55, -11, -Math.PI / 2);
  await put('row_loft', 55, -3, -Math.PI / 2);
  await put('row_hardware', 10, 58, Math.PI);
  await put('row_flats', 0, 58.3, Math.PI);
  // closing the far end of the street
  await put('row_hardware', -9.5, -78, 0, 0xc4a488);
  await put('row_diner', 0.6, -78.3, 0, 0x9a8c84);
  await put('row_flats', -18.6, -78.2, 0);
  await put('row_loft', 8.7, -78.2, 0);

  for (const [x, z, turn] of [[-5.6, -9.6, 0], [5.6, -23, Math.PI], [-5.6, -38, 0], [5.6, 9.6, Math.PI]]) {
    const lamp = lampPost(time === 'night');
    lamp.group.position.set(x, KERB_Y, z);
    lamp.group.rotation.y = turn;
    group.add(lamp.group);
    lamps.push(lamp.head.clone().applyAxisAngle(new Vector3(0, 1, 0), turn).add(lamp.group.position));
  }
  return { group: mergeStatic(group), lamps };
}
