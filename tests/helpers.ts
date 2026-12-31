import { Game, LOOK_SPEED } from '../app/game.ts';
import { dist, EYE_HEIGHT, yawTo } from '../sim/index.ts';

export const run = (g: Game, seconds: number) => { for (let i = 0; i < Math.round(seconds * 30); i++) g.tick(); };
export const press = (g: Game, code: string) => { g.keyDown(code); g.keyUp(code); };

/** Turn toward a point by moving the mouse, as a player would. */
export function aim(g: Game, x: number, y: number, z: number): void {
  const u = g.controlled!;
  const yaw = yawTo(x - u.x, z - u.z);
  const pitch = Math.atan2(y - EYE_HEIGHT, dist(u.x, u.z, x, z));
  const turn = Math.atan2(Math.sin(yaw - g.look.yaw), Math.cos(yaw - g.look.yaw));
  g.mouseLook(-turn / LOOK_SPEED, -(pitch - g.look.pitch) / LOOK_SPEED);
}

export const alive = <T extends { alive: boolean }>(list: T[]) => list.filter((e) => e.alive);
