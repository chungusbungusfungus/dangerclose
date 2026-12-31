import type { LookShot } from './types.ts';
import { cornerShot } from './scenes/corner.ts';
import { mockupFiveShot, rifleShot } from './scenes/combat.ts';
import { soldierShot, zombieShot } from './scenes/people.ts';

/** The look checks in the order of PLAN.md section 5. */
export const lookShots: LookShot[] = [
  soldierShot('1-soldier-day', 'Soldier face and chest at 1.5 m, day', 'day'),
  soldierShot('1-soldier-night', 'Soldier face and chest at 1.5 m, night', 'night'),
  rifleShot('2-rifle-idle', 'First-person rifle, idle', 'day', false),
  rifleShot('2-rifle-firing', 'First-person rifle, firing', 'day', true),
  rifleShot('2-rifle-firing-night', 'First-person rifle, firing at night', 'night', true),
  zombieShot('3-zombie-day', 'Zombie at 2 m, day', 'day'),
  zombieShot('3-zombie-night', 'Zombie at 2 m, night', 'night'),
  cornerShot('4-corner-day', 'Building corner at 5 m, day', 'day'),
  cornerShot('4-corner-night', 'Building corner at 5 m, night', 'night'),
  mockupFiveShot('5-mockup5-night', 'The view of mockup 5', 'night'),
  mockupFiveShot('5-mockup5-day', 'The view of mockup 5, in daylight', 'day'),
];
