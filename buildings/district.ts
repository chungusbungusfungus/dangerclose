// State and Fifth: the one intersection every camera looks at. +Z is south (toward the squad).
import { Group, Vector3 } from 'three/webgpu';
import { loadBuilding, type BuildingName } from './index.ts';
import { createStreet, lampPost } from './street.ts';
import { dressStreet } from './props.ts';
import type { TimeOfDay } from '../effects/lighting.ts';

export interface District {
  group: Group;
  /** Lamp head positions, for scenes to light. */
  lamps: Vector3[];
}

const WIDTH: Record<BuildingName, number> = { corner_drug: 9, corner_tap: 9, row_diner: 8, row_hardware: 10 };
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
    ['row_diner', undefined], ['row_hardware', 0xd9b48e], ['row_diner', 0xb8a89c], ['row_hardware', undefined], ['row_diner', 0xe6c6a0],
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
  await put('row_hardware', -27.2, -8.4, 0, 0xb9a18c);
  await put('row_diner', -35.4, -8.4, 0);
  await put('row_diner', 17.1, -8.4, 0, 0xcaa68a);
  await put('row_hardware', 25.2, -8.4, 0);
  await put('row_hardware', -45.6, -8.4, 0, 0xa89890);
  await put('row_diner', 35.4, -8.4, 0, 0xb09888);
  // the south side of the cross street
  for (const [name, x, tint] of [['row_hardware', -17.2, 0xd2b098], ['row_diner', -27.4, 0xb8a090], ['row_hardware', -35.6, 0xc8b4a4]] as const) await put(name, x, 8.4, Math.PI, tint);
  for (const [name, x, tint] of [['row_diner', 25.2, 0xd0b4a0], ['row_hardware', 35.4, 0xb49c8c], ['row_diner', 43.6, 0xd8c0a8]] as const) await put(name, x, 8.4, Math.PI, tint);
  // closing the far end of the street
  await put('row_hardware', -9.5, -78, 0, 0xc4a488);
  await put('row_diner', 0.6, -78.3, 0, 0x9a8c84);

  for (const [x, z, turn] of [[-5.6, -9.6, 0], [5.6, -23, Math.PI], [-5.6, -38, 0], [5.6, 9.6, Math.PI]]) {
    const lamp = lampPost(time === 'night');
    lamp.group.position.set(x, KERB_Y, z);
    lamp.group.rotation.y = turn;
    group.add(lamp.group);
    lamps.push(lamp.head.clone().applyAxisAngle(new Vector3(0, 1, 0), turn).add(lamp.group.position));
  }
  return { group, lamps };
}
