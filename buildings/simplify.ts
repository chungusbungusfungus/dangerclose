// Cuts triangles for the game. The good simplifier is WebAssembly, which some hosting pages refuse to run;
// then a rough one in plain script does the job, so loading never stops on it.
import { MeshoptSimplifier } from 'three/addons/libs/meshopt_simplifier.module.js';

export let simplifier = 'loading';
export const simplifierReady: Promise<void> = MeshoptSimplifier.ready.then(
  () => { simplifier = 'meshopt'; },
  (error) => { simplifier = 'rough'; console.warn('mesh simplifier unavailable', error); },
);

/** `xyz` is three numbers a vertex; `error` is how far the surface may move, in metres. */
export function simplify(index: Uint32Array, xyz: Float32Array, target: number, error: number, flags: string[] = []): Uint32Array {
  if (simplifier === 'meshopt') {
    // @ts-expect-error: the flags argument is missing from the types
    return MeshoptSimplifier.simplify(index, xyz, 3, target, error, flags)[0];
  }
  // rough: merge the vertices that share a cell of a grid and drop the triangles that close up
  const cell = Math.max(0.005, error);
  const first = new Map<string, number>();
  const to = new Uint32Array(xyz.length / 3);
  for (let i = 0; i < to.length; i++) {
    const key = `${Math.round(xyz[i * 3] / cell)},${Math.round(xyz[i * 3 + 1] / cell)},${Math.round(xyz[i * 3 + 2] / cell)}`;
    let j = first.get(key);
    if (j === undefined) first.set(key, (j = i));
    to[i] = j;
  }
  const out: number[] = [];
  for (let i = 0; i < index.length; i += 3) {
    const a = to[index[i]], b = to[index[i + 1]], c = to[index[i + 2]];
    if (a !== b && b !== c && a !== c) out.push(a, b, c);
  }
  return new Uint32Array(out);
}
