// Turns player actions into sim commands. No DOM and no graphics, so tests drive the game
// through exactly the same calls the keyboard and mouse make.
import { aimFromCamera, shoulderCamera } from './aim.ts';
import { applyCommand, createWorld, direction, dist, raycast, step, yawTo, DT, EYE_HEIGHT, WEAPONS, type Command, type OrderKind, type PlayerInput, type Scenario, type Unit, type World } from '../sim/index.ts';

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
  /** Over the shoulder instead of through the eyes. */
  third = false;
  aiming = false;
  /** The demo only: its start screen, its pause and its end. */
  started: boolean;
  paused = false;
  over: { name: string; wave: number; kills: number } | null = null;
  /** Bumped when the overseer camera should centre on the selected group. */
  focusRequest = 0;
  readonly keys = new Set<string>();
  readonly log: { tick: number; cmd: Command }[] = [];
  private firing = false;
  private clicked = false;   // a press shorter than one step still fires once
  private lastInput = '';
  private climb = 0;          // recoil still to settle, radians
  /** A short word for the player, such as why R did nothing. */
  notice: { text: string; tick: number } | null = null;
  private accumulator = 0;

  constructor(seed = 1, scenario: Scenario = {}) {
    this.world = createWorld(seed, scenario);
    this.started = !scenario.demo;
    if (scenario.demo) {
      this.takeControl(this.world.units[0].id);
      this.look = { yaw: 0, pitch: 0 };
    }
  }

  get kills(): number { return this.world.units.reduce((n, u) => n + u.kills, 0); }
  /** Nothing moves and no game key works: the start, pause or death screen is up. */
  get held(): boolean { return !this.started || this.paused; }

  pause(): void {
    if (!this.world.demo || !this.started || this.over) return;
    this.paused = true;
    this.releaseAll();
  }
  play(): void { this.started = true; this.paused = false; }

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
    if (this.mode === 'first' && u.id === this.world.controlledId) return;
    this.send({ type: 'takeControl', unitId: u.id });
    this.mode = 'first';
    this.speed = 'normal';
    this.selectedGroup = u.groupId;
    this.selectedUnit = u.id;
    this.look = this.viewOf(u);
    this.climb = 0;
    this.firing = this.clicked = false;
    this.lastInput = '';
    this.deathNotice = null;
    if (this.alert?.groupId === u.groupId) this.alert = null;
  }

  /** Where to look on arriving: at what the soldier is aiming at, else the nearest zombie in sight. */
  private viewOf(u: Unit): { yaw: number; pitch: number } {
    const w = this.world;
    const aimed = w.zombies.find((z) => z.id === u.targetId && z.alive);
    if (aimed) return { yaw: u.yaw, pitch: u.pitch };
    const seen = w.zombies
      .filter((z) => z.alive && dist(u.x, u.z, z.x, z.z) < 60)
      .sort((a, b) => dist(u.x, u.z, a.x, a.z) - dist(u.x, u.z, b.x, b.z))
      .find((z) => {
        const yaw = yawTo(z.x - u.x, z.z - u.z);
        const pitch = Math.atan2(1.2 - EYE_HEIGHT, dist(u.x, u.z, z.x, z.z));
        const hit = raycast(w, [u.x, EYE_HEIGHT, u.z], direction(yaw, pitch), 70, u.id).hit;
        return hit.kind === 'zombie';
      });
    return seen ? { yaw: yawTo(seen.x - u.x, seen.z - u.z), pitch: 0 } : { yaw: u.yaw, pitch: u.pitch };
  }

  leave(): void {
    if (this.mode !== 'first') return;
    this.send({ type: 'release' });
    this.mode = 'overseer';
    this.firing = this.clicked = false;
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
    if (!this.members(id).some((u) => u.alive)) return;
    this.selectGroup(id);
    if (this.mode === 'first') this.takeControl();
  }

  keyDown(code: string, shift = false): void {
    if (this.keys.has(code)) return;   // auto-repeat
    this.keys.add(code);
    if (code === 'KeyP' && this.world.demo) { if (this.paused) this.play(); else this.pause(); return; }
    if (this.held || this.over) return;
    if (code === 'KeyV' && this.mode === 'first') { this.third = !this.third; return; }
    if (code === 'KeyE' && this.mode === 'first') { this.sendInput(); this.send({ type: 'melee' }); return; }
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
    else if (code === 'KeyT') this.answerAlert();
    else if (code === 'Space' && this.mode === 'overseer') {
      const want = shift ? 'slow' : 'paused';
      this.speed = this.speed === want ? 'normal' : want;
    } else if (code === 'KeyR' && this.mode === 'first') {
      const u = this.controlled;
      if (u && u.mag >= WEAPONS[u.role].mag) this.notice = { text: 'Magazine full', tick: this.world.tick };
      this.send({ type: 'reload' });
    }
  }

  keyUp(code: string): void { this.keys.delete(code); }
  releaseAll(): void { this.keys.clear(); this.firing = this.clicked = this.aiming = false; }

  setFiring(down: boolean): void {
    this.firing = down && this.mode === 'first' && !this.held;
    if (this.firing) this.clicked = true;
  }

  setAiming(down: boolean): void { this.aiming = down && this.mode === 'first' && !this.held; }

  mouseLook(dx: number, dy: number): void {
    if (this.mode !== 'first' || this.held) return;
    const speed = LOOK_SPEED * (this.aiming ? 0.6 : 1);
    this.look.yaw -= dx * speed;
    this.look.pitch = Math.max(-PITCH_LIMIT, Math.min(PITCH_LIMIT, this.look.pitch - dy * speed));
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
      fire: this.firing || this.clicked,
    };
    if (this.aiming) input.aim = true;
    const me = this.controlled;
    // From over the shoulder the crosshair sits on the camera's line, so the gun is turned to meet it.
    if (this.third && me) Object.assign(input, aimFromCamera(this.world, me, shoulderCamera(this.world, me, yaw, pitch, this.aiming), yaw, pitch));
    const key = JSON.stringify(input);
    if (key === this.lastInput) return;
    this.lastInput = key;
    this.send({ type: 'input', input });
  }

  /** Each round lifts the aim a little; it settles back once the firing stops. */
  private kick(u: Unit | undefined): void {
    const fired = u && this.world.events.some((e) => e.type === 'shot' && e.by === u.id && e.tick === this.world.tick);
    const back = this.climb * 0.16;
    this.climb -= back;
    this.look.pitch -= back;
    if (!fired) return;
    const up = this.aiming ? 0.008 : 0.013;
    this.climb += up;
    this.look.pitch = Math.min(PITCH_LIMIT, this.look.pitch + up);
    // sideways it wanders, and stays where it went
    this.look.yaw += Math.sin(this.world.tick * 12.9898) * up * 0.3;
  }

  /** One sim step. */
  tick(): void {
    if (!this.over) this.sendInput();
    this.clicked = false;
    const driven = this.controlled;
    step(this.world);
    this.kick(driven);
    if (this.mode === 'first' && driven && !driven.alive) {
      // Killed while driving: the camera goes back up.
      this.mode = 'overseer';
      this.firing = this.clicked = false;
      // Whatever was held to move the soldier must not now drive the camera off the spot.
      this.keys.clear();
      this.selectedUnit = null;
      this.deathNotice = { name: driven.name, tick: this.world.tick };
      this.focusRequest++;
      this.aiming = false;
      if (this.world.demo) this.over = { name: driven.name, wave: this.world.demo.wave, kills: this.kills };
    }
    if (this.world.demo && !this.over && this.world.units.every((u) => !u.alive)) {
      this.over = { name: 'Alpha', wave: this.world.demo.wave, kills: this.kills };
    }
    for (const e of this.world.events) {
      // Only this step's calls: two groups can call on the same step.
      if (e.type !== 'overrun' || e.tick !== this.world.tick) continue;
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
    if (this.held) { this.accumulator = 0; return 0; }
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
