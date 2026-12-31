// Turns player actions into sim commands. No DOM and no graphics, so tests drive the game
// through exactly the same calls the keyboard and mouse make.
import { applyCommand, createWorld, step, DT, type Command, type OrderKind, type PlayerInput, type Scenario, type Unit, type World } from '../sim/index.ts';

export type Mode = 'overseer' | 'first';
export const LOOK_SPEED = 0.0024;   // radians per pixel of mouse travel
export const PITCH_LIMIT = 1.45;
const SLOW = 0.25;

export interface Alert { groupId: number; tick: number }

export class Game {
  world: World;
  mode: Mode = 'overseer';
  selectedGroup = 1;
  selectedUnit: number | null = null;
  speed: 'normal' | 'slow' | 'paused' = 'normal';
  look = { yaw: 0, pitch: 0 };
  alert: Alert | null = null;
  deathNotice: { name: string; tick: number } | null = null;
  /** Bumped when the overseer camera should centre on the selected group. */
  focusRequest = 0;
  readonly keys = new Set<string>();
  readonly log: { tick: number; cmd: Command }[] = [];
  private firing = false;
  private lastInput = '';
  private accumulator = 0;
  private alertSeen = -1;

  constructor(seed = 1, scenario: Scenario = {}) {
    this.world = createWorld(seed, scenario);
  }

  private send(cmd: Command): void {
    this.log.push({ tick: this.world.tick, cmd });
    applyCommand(this.world, cmd);
  }

  unit(id: number | null): Unit | undefined {
    return this.world.units.find((u) => u.id === id);
  }
  get controlled(): Unit | undefined {
    return this.unit(this.world.controlledId);
  }
  members(groupId: number): Unit[] {
    return this.world.units.filter((u) => u.groupId === groupId);
  }

  /** The member you would take over: the one picked, else the sergeant, else anyone alive. */
  private candidate(groupId: number): Unit | undefined {
    const living = this.members(groupId).filter((u) => u.alive);
    return living.find((u) => u.id === this.selectedUnit) ?? living.find((u) => u.role === 'sergeant') ?? living[0];
  }

  selectGroup(groupId: number): void {
    if (!this.world.groups.some((g) => g.id === groupId)) return;
    this.selectedGroup = groupId;
    this.selectedUnit = null;
    this.focusRequest++;
  }

  /** A click on a soldier, on the map or in the unit row. */
  clickUnit(id: number): void {
    const u = this.unit(id);
    if (!u || !u.alive) return;
    this.selectedGroup = u.groupId;
    this.selectedUnit = id;
  }

  order(kind: OrderKind, x: number, z: number): void {
    if (this.mode !== 'overseer') return;
    this.send({ type: 'order', groupId: this.selectedGroup, kind, x, z });
  }

  takeControl(unitId?: number): void {
    const u = unitId === undefined ? this.candidate(this.selectedGroup) : this.unit(unitId);
    if (!u || !u.alive) return;
    this.send({ type: 'takeControl', unitId: u.id });
    this.mode = 'first';
    this.speed = 'normal';
    this.selectedGroup = u.groupId;
    this.selectedUnit = u.id;
    this.look = { yaw: u.yaw, pitch: u.pitch };
    this.firing = false;
    this.lastInput = '';
    this.deathNotice = null;
    if (this.alert?.groupId === u.groupId) this.alert = null;
  }

  leave(): void {
    if (this.mode !== 'first') return;
    this.send({ type: 'release' });
    this.mode = 'overseer';
    this.firing = false;
    this.focusRequest++;
  }

  private nextMember(): void {
    const living = this.members(this.selectedGroup).filter((u) => u.alive);
    if (!living.length) return;
    const current = this.mode === 'first' ? this.world.controlledId : this.candidate(this.selectedGroup)!.id;
    const next = living[(living.findIndex((u) => u.id === current) + 1) % living.length];
    if (this.mode === 'first') this.takeControl(next.id);
    else this.selectedUnit = next.id;
  }

  private answerAlert(): void {
    if (!this.alert) return;
    const id = this.alert.groupId;
    this.alert = null;
    this.selectGroup(id);
    if (this.mode === 'first') this.takeControl();
  }

  keyDown(code: string, shift = false): void {
    if (this.keys.has(code)) return;   // auto-repeat
    this.keys.add(code);
    const digit = /^(?:Digit|Numpad)([1-9])$/.exec(code);
    if (digit) {
      const groupId = Number(digit[1]);
      if (this.mode === 'overseer') this.selectGroup(groupId);
      else if (groupId !== this.selectedGroup && this.members(groupId).some((u) => u.alive)) {
        this.selectedUnit = null;
        this.takeControl(this.candidate(groupId)!.id);
      }
      return;
    }
    if (code === 'KeyF') { if (this.mode === 'first') this.leave(); else this.takeControl(); }
    else if (code === 'Tab') this.nextMember();
    else if (code === 'KeyJ') this.answerAlert();
    else if (code === 'Space' && this.mode === 'overseer') {
      const want = shift ? 'slow' : 'paused';
      this.speed = this.speed === want ? 'normal' : want;
    } else if (code === 'KeyR' && this.mode === 'first') this.send({ type: 'reload' });
  }

  keyUp(code: string): void { this.keys.delete(code); }
  releaseAll(): void { this.keys.clear(); this.firing = false; }

  setFiring(down: boolean): void { this.firing = down && this.mode === 'first'; }

  mouseLook(dx: number, dy: number): void {
    if (this.mode !== 'first') return;
    this.look.yaw -= dx * LOOK_SPEED;
    this.look.pitch = Math.max(-PITCH_LIMIT, Math.min(PITCH_LIMIT, this.look.pitch - dy * LOOK_SPEED));
  }

  private sendInput(): void {
    if (this.mode !== 'first') return;
    const held = (c: string) => (this.keys.has(c) ? 1 : 0);
    const ahead = held('KeyW') - held('KeyS');
    const side = held('KeyD') - held('KeyA');
    const { yaw, pitch } = this.look;
    const input: PlayerInput = {
      moveX: -Math.sin(yaw) * ahead + Math.cos(yaw) * side,
      moveZ: -Math.cos(yaw) * ahead - Math.sin(yaw) * side,
      run: this.keys.has('ShiftLeft') || this.keys.has('ShiftRight'),
      yaw, pitch,
      fire: this.firing,
    };
    const key = JSON.stringify(input);
    if (key === this.lastInput) return;
    this.lastInput = key;
    this.send({ type: 'input', input });
  }

  /** One sim step. */
  tick(): void {
    this.sendInput();
    const driven = this.controlled;
    step(this.world);
    if (this.mode === 'first' && driven && !driven.alive) {
      // Killed while driving: the camera goes back up.
      this.mode = 'overseer';
      this.firing = false;
      this.selectedUnit = null;
      this.deathNotice = { name: driven.name, tick: this.world.tick };
      this.focusRequest++;
    }
    for (const e of this.world.events) {
      if (e.type !== 'overrun' || e.tick <= this.alertSeen) continue;
      this.alertSeen = e.tick;
      const inIt = this.mode === 'first' && this.controlled?.groupId === e.groupId;
      if (!inIt) this.alert = { groupId: e.groupId, tick: e.tick };
    }
    // A call that is no longer true comes off the screen.
    if (this.alert) {
      const age = (this.world.tick - this.alert.tick) * DT;
      const stillBad = this.world.groups.find((g) => g.id === this.alert!.groupId)!.overrun;
      if (age > 12 || (age > 4 && !stillBad)) this.alert = null;
    }
  }

  /** Real seconds in, whole fixed steps out. Returns how many steps ran. */
  advance(seconds: number): number {
    if (this.speed === 'paused') { this.accumulator = 0; this.sendInput(); return 0; }
    this.accumulator += Math.min(seconds, 0.2) * (this.speed === 'slow' ? SLOW : 1);
    let steps = 0;
    while (this.accumulator >= DT) {
      this.tick();
      this.accumulator -= DT;
      steps++;
    }
    return steps;
  }

  /** Fraction of the way to the next step, for smooth drawing. */
  get blend(): number { return this.accumulator / DT; }
}
