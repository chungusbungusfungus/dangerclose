// Shapes of everything the simulation owns. Plain data only, so it can be saved, compared and replayed.
// Axes: x east, z south, y up. Yaw 0 looks north (-z); positive yaw turns left.

export type Role = 'sergeant' | 'rifleman' | 'gunner' | 'medic';
export type OrderKind = 'move' | 'attack' | 'hold' | 'fallback';
export type Driver = 'ai' | 'player';

export interface Box {
  id: number;
  kind: 'building' | 'sandbag' | 'barrier' | 'car';
  minX: number; maxX: number; minZ: number; maxZ: number;
  height: number;
}
export interface CoverPoint { x: number; z: number; yaw: number; boxId: number }
export interface Slot { x: number; z: number; yaw: number; coverId: number | null }
export interface Point { x: number; z: number }

export interface PlayerInput { moveX: number; moveZ: number; run: boolean; yaw: number; pitch: number; fire: boolean; aim?: boolean }

export interface Unit {
  id: number;
  groupId: number;
  role: Role;
  name: string;
  x: number; z: number; yaw: number; pitch: number;
  health: number; alive: boolean;
  mag: number; reserve: number;
  reloadTicks: number; cooldown: number;
  kills: number;
  supplies: number;         // health a medic still has to give
  driver: Driver;
  input: PlayerInput | null;
  resume: boolean;          // just handed back to the AI
  slot: Slot;
  path: Point[];
  targetId: number | null;
  aimTicks: number;
  hurtTick?: number;        // when last hit, for healing in the demo
  meleeTicks?: number;      // until the next blow can be struck
}

export interface Zombie {
  id: number;
  x: number; z: number; yaw: number;
  health: number; alive: boolean;
  speed: number;
  wakeTick: number;
  awake: boolean;
  attackCooldown: number;
  stun?: number;            // ticks knocked back
  diedTick?: number;
}

export interface Group {
  id: number;               // also the number key that picks it
  name: string;
  order: { kind: OrderKind; x: number; z: number };
  overrun: boolean;
  lastAlertTick: number;
}

export type Hit =
  | { kind: 'zombie' | 'unit' | 'box'; id: number }
  | { kind: 'ground' | 'none' };

export type SimEvent =
  | { tick: number; type: 'shot'; by: number; from: [number, number, number]; to: [number, number, number]; hit: Hit }
  | { tick: number; type: 'death'; id: number }
  | { tick: number; type: 'bite'; id: number; by: number }
  | { tick: number; type: 'overrun'; groupId: number }
  | { tick: number; type: 'melee'; by: number; hit: boolean; to: [number, number, number] };

/** The endless one-block fight. */
export interface Waves {
  wave: number;          // 0 before the first
  toSpawn: number;       // still to come from the street ends
  nextTick: number;      // next spawn, or the next wave when nothing is left
  nextId: number;
}

export interface World {
  seed: number;
  rng: number;
  tick: number;
  boxes: Box[];
  cover: CoverPoint[];
  groups: Group[];
  units: Unit[];
  zombies: Zombie[];
  controlledId: number | null;
  events: SimEvent[];
  scent: Point[];           // where the zombies last sensed soldiers; in the world so a reload matches
  demo?: Waves;
}

export type Command =
  | { type: 'order'; groupId: number; kind: OrderKind; x: number; z: number }
  | { type: 'takeControl'; unitId: number }
  | { type: 'release' }
  | { type: 'input'; input: PlayerInput }
  | { type: 'reload' }
  | { type: 'melee' };
