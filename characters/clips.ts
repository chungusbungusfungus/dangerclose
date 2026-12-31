// Captured motion (CMU recordings, built by tools/mocap.ts), sampled onto a pose.
import { Quaternion } from 'three/webgpu';
import type { Frame } from './animate.ts';

export interface Clip { fps: number; frames: number; speed: number; hips: number[]; bones: Record<string, number[]> }
export type ClipName = 'walk' | 'run' | 'march' | 'limp' | 'idle' | 'shamble' | 'zidle' | 'scratch';

const P = 'mixamorig';
export const LEGS = ['Hips', ...['Left', 'Right'].flatMap((s) => [`${s}UpLeg`, `${s}Leg`, `${s}Foot`, `${s}ToeBase`])].map((n) => P + n);

let loading: Promise<Record<ClipName, Clip>> | null = null;
export const loadClips = () => (loading ??= fetch('./assets/motion.json').then((r) => r.json() as Promise<Record<ClipName, Clip>>));

const a = new Quaternion(), b = new Quaternion();

/** Lay the clip at `time` seconds over `f`, at strength `weight`, on the named bones (all of them if none). */
export function play(f: Frame, clip: Clip, time: number, weight = 1, names?: string[]) {
  if (weight <= 0) return;
  const at = (((time * clip.fps) % clip.frames) + clip.frames) % clip.frames;
  const i = Math.floor(at), j = (i + 1) % clip.frames, t = at - i;
  for (const short in clip.bones) {
    const name = P + short;
    if (names && !names.includes(name)) continue;
    const v = clip.bones[short];
    a.fromArray(v, i * 4).slerp(b.fromArray(v, j * 4), t);
    const q = (f.bones[name] ??= [0, 0, 0, 1]);
    b.set(...q).slerp(a, weight);
    q[0] = b.x; q[1] = b.y; q[2] = b.z; q[3] = b.w;
  }
  for (let k = 0; k < 3; k++) {
    const v = clip.hips[i * 3 + k] * (1 - t) + clip.hips[j * 3 + k] * t;
    f.root[k] += (v - f.root[k]) * weight;
  }
}
