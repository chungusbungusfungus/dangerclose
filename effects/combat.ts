// Muzzle flashes, smoke, fire, tracers and ejected cases. Still frames for now.
import {
  AdditiveBlending, Color, DataTexture, Group, LinearFilter, Mesh, MeshBasicNodeMaterial, NormalBlending, PlaneGeometry,
  PointLight, RGBAFormat, Sprite, SpriteNodeMaterial, SRGBColorSpace, Vector3, DoubleSide, CylinderGeometry,
} from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { random } from '../buildings/index.ts';

function noise2(rnd: () => number, n: number) {
  const g = Array.from({ length: n * n }, rnd);
  const at = (x: number, y: number) => g[((y % n) + n) % n * n + (((x % n) + n) % n)];
  return (x: number, y: number) => {
    const xi = Math.floor(x), yi = Math.floor(y);
    let fx = x - xi, fy = y - yi;
    fx *= fx * (3 - 2 * fx);
    fy *= fy * (3 - 2 * fy);
    return (at(xi, yi) * (1 - fx) + at(xi + 1, yi) * fx) * (1 - fy) + (at(xi, yi + 1) * (1 - fx) + at(xi + 1, yi + 1) * fx) * fy;
  };
}

function paint(size: number, seed: number, pixel: (u: number, v: number, f: (x: number, y: number) => number) => [number, number, number, number]) {
  const n = noise2(random(seed), 64);
  const fbm = (x: number, y: number) => (n(x, y) + n(x * 2.1, y * 2.1) * 0.5 + n(x * 4.3, y * 4.3) * 0.25 + n(x * 8.7, y * 8.7) * 0.125) / 1.875;
  const data = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const c = pixel((x / (size - 1)) * 2 - 1, (y / (size - 1)) * 2 - 1, fbm);
      data.set(c.map((k) => Math.round(Math.min(1, Math.max(0, k)) * 255)), (y * size + x) * 4);
    }
  }
  const t = new DataTexture(data, size, size, RGBAFormat);
  t.colorSpace = SRGBColorSpace;
  t.magFilter = t.minFilter = LinearFilter;
  t.needsUpdate = true;
  return t;
}

const smoothstep = (a: number, b: number, x: number) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

/** Ragged gas jet seen face on: a few uneven petals, white hot in the middle. */
const flashFace = (seed: number) => paint(256, seed, (u, v, f) => {
  const r = Math.hypot(u, v), a = Math.atan2(v, u);
  const petals = 0.35 + 0.65 * f(a * 2.6 + 11, seed) ** 1.5;
  const body = smoothstep(petals, petals * 0.15, r + (f(u * 7 + 3, v * 7) - 0.5) * 0.35);
  const core = smoothstep(0.3, 0.0, r);
  return [1, 0.55 + 0.45 * core, 0.18 + 0.75 * core, body];
});

/** The same jet from the side, pointing along +u. */
const flashSide = (seed: number) => paint(256, seed, (u, v, f) => {
  const t = (u + 1) / 2;
  const width = 0.5 * Math.sin(Math.min(1, t * 1.15) * Math.PI) ** 0.7 * (1 - t * 0.55);
  const d = Math.abs(v + (f(t * 9, seed) - 0.5) * 0.35) + (f(u * 9, v * 9 + 7) - 0.5) * 0.28;
  const body = smoothstep(width, width * 0.2, d) * smoothstep(1.0, 0.6, t);
  const core = smoothstep(0.12, 0.0, d) * smoothstep(0.55, 0.0, t);
  return [1, 0.5 + 0.45 * core, 0.14 + 0.7 * core, body];
});

const puff = (seed: number) => paint(128, seed, (u, v, f) => {
  const r = Math.hypot(u, v);
  const n = f(u * 3.2 + 9, v * 3.2 + 4);
  const a = smoothstep(1.0, 0.25, r + (n - 0.5) * 1.1) * (0.55 + n * 0.6) * smoothstep(1.0, 0.8, r);
  const shade = 0.72 + (f(u * 6, v * 6) - 0.5) * 0.8 + v * 0.2;
  return [shade, shade, shade, a];
});

const flame = (seed: number) => paint(128, seed, (u, v, f) => {
  const t = (v + 1) / 2; // bottom to top
  const sway = (f(u * 2 + seed, v * 3) - 0.5) * 0.9 * t;
  const width = 0.75 * (1 - t) ** 0.6 * smoothstep(0, 0.2, t);
  const d = Math.abs(u + sway) + (f(u * 7, v * 5) - 0.5) * 0.55;
  const a = smoothstep(width, width * 0.25, d);
  const hot = smoothstep(0.6, 0.05, t) * smoothstep(0.35, 0.0, Math.abs(u + sway));
  return [1, 0.33 + hot * 0.55, 0.04 + hot * 0.4, a];
});

/** A short-lived flash at `at` pointing along `dir`, with its light. */
export function muzzleFlash(at: Vector3, dir: Vector3, size = 0.3, seed = 1, light = 5): Group {
  const g = new Group();
  const d = dir.clone().normalize();
  const card = (map: DataTexture, w: number, h: number, intensity: number) => {
    const m = new MeshBasicNodeMaterial({ map, transparent: true, blending: AdditiveBlending, depthWrite: false, side: DoubleSide, fog: false });
    m.color.setScalar(intensity);
    return new Mesh(new PlaneGeometry(w, h), m);
  };
  const face = card(flashFace(seed * 7 + 3), size * 0.72, size * 0.72, 5);
  face.position.copy(at).addScaledVector(d, size * 0.12);
  face.lookAt(face.position.clone().add(d));
  g.add(face);
  const side = flashSide(seed * 13 + 5);
  for (let i = 0; i < 2; i++) {
    const s = card(side, size * 1.25, size * 0.55, 3.2);
    s.position.copy(at).addScaledVector(d, size * 0.55);
    s.quaternion.setFromUnitVectors(new Vector3(1, 0, 0), d);
    s.rotateX(i * Math.PI / 2 + seed);
    g.add(s);
  }
  if (light > 0) {
    const l = new PointLight(0xffa850, light, 9, 2);
    l.position.copy(at).addScaledVector(d, 0.12).add(new Vector3(0, 0.06, 0));
    g.add(l);
  }
  return g;
}

export interface SmokeOptions {
  count?: number;
  spread?: Vector3;
  size?: number;
  colour?: number;
  /** Colour of light from below, mixed into the lower puffs. */
  glow?: number;
  opacity?: number;
  grow?: number;
  seed?: number;
}

/** A column or cloud of soft puffs, lit from within at its base. */
export function smoke(at: Vector3, opts: SmokeOptions = {}): Group {
  const { count = 40, spread = new Vector3(1, 3, 1), size = 1.4, colour = 0x3a3634, glow, opacity = 0.55, grow = 1.4, seed = 5 } = opts;
  const rnd = random(seed);
  const maps = [puff(seed), puff(seed + 1), puff(seed + 2)];
  const g = new Group();
  for (let i = 0; i < count; i++) {
    const h = i / count;
    const m = new SpriteNodeMaterial({ map: maps[i % 3], transparent: true, depthWrite: false, blending: NormalBlending, rotation: rnd() * 6.28 });
    m.color.set(colour).multiplyScalar(0.75 + rnd() * 0.5);
    if (glow !== undefined) m.color.lerp(new Color(glow), Math.max(0, 1 - h * 3.2) * 0.85);
    m.opacity = opacity * (1 - h * 0.55);
    const s = new Sprite(m);
    s.position.copy(at).add(new Vector3((rnd() - 0.5) * spread.x * (0.4 + h), h * spread.y + (rnd() - 0.5) * 0.4, (rnd() - 0.5) * spread.z * (0.4 + h)));
    s.scale.setScalar(size * (0.7 + rnd() * 0.6) * (1 + h * grow));
    s.renderOrder = 4;
    g.add(s);
  }
  return g;
}

/** Flames with their own light. */
export function fire(at: Vector3, size = 1, light = 30, seed = 9): Group {
  const rnd = random(seed);
  const maps = [flame(seed), flame(seed + 4), flame(seed + 9)];
  const g = new Group();
  for (let i = 0; i < 34; i++) {
    const m = new SpriteNodeMaterial({ map: maps[i % 3], transparent: true, depthWrite: false, blending: AdditiveBlending });
    m.color.setScalar(0.5 + rnd() * 1.1);
    const s = new Sprite(m);
    const h = size * (0.25 + rnd() * rnd() * 1.3);
    s.position.copy(at).add(new Vector3((rnd() - 0.5) * size * 1.7, h * 0.42 + rnd() * rnd() * size * 0.5, (rnd() - 0.5) * size * 1.4));
    m.rotation = (rnd() - 0.5) * 0.5;
    s.scale.set(h * 0.65, h, 1);
    s.renderOrder = 5;
    g.add(s);
  }
  if (light > 0) {
    const l = new PointLight(0xff7a22, light, 26, 2);
    l.position.copy(at).add(new Vector3(0, size * 0.8, 0));
    g.add(l);
  }
  return g;
}

export function tracer(from: Vector3, to: Vector3, width = 0.008): Mesh {
  const d = to.clone().sub(from);
  const m = new MeshBasicNodeMaterial({ transparent: true, blending: AdditiveBlending, depthWrite: false, opacity: 0.9, fog: false });
  m.color.setRGB(6, 3.2, 1.2);
  const mesh = new Mesh(new CylinderGeometry(width, width * 0.2, d.length(), 5, 1, true), m);
  mesh.position.copy(from).addScaledVector(d, 0.5);
  mesh.quaternion.setFromUnitVectors(new Vector3(0, 1, 0), d.normalize());
  return mesh;
}

/** Spent cases tumbling from the ejection port toward `dir`. */
export async function casings(from: Vector3, dir: Vector3, count = 3, seed = 3): Promise<Group> {
  const gltf = await new GLTFLoader().loadAsync('./assets/weapons/casing.glb');
  const rnd = random(seed);
  const g = new Group();
  for (let i = 0; i < count; i++) {
    const c = gltf.scene.clone();
    const t = (i + 0.6) / count;
    c.position.copy(from).addScaledVector(dir, t * 0.34).add(new Vector3((rnd() - 0.5) * 0.03, t * 0.12 - t * t * 0.14, (rnd() - 0.5) * 0.05));
    c.rotation.set(rnd() * 6, rnd() * 6, rnd() * 6);
    g.add(c);
  }
  return g;
}
