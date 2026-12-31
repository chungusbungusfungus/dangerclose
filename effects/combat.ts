// Muzzle flashes, smoke, fire, tracers and ejected cases. Flames and smoke churn with time; nothing drifts yet.
import {
  AdditiveBlending, Color, DataTexture, Group, LinearFilter, Mesh, MeshBasicNodeMaterial, NormalBlending, PlaneGeometry,
  PointLight, RGBAFormat, Sprite, SpriteNodeMaterial, SRGBColorSpace, Vector3, DoubleSide, CylinderGeometry,
  type Node, type Blending,
} from 'three/webgpu';
import {
  float, Fn, int, Loop, materialOpacity, mix, mx_noise_float, positionView, smoothstep as smoothstepNode, texture, time, uniform,
  uv, vec2, vec3, vec4, viewportLinearDepth, linearDepth, cameraFar, cameraNear,
} from 'three/tsl';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { random } from '../buildings/index.ts';
import { mergeStatic } from '../buildings/merge.ts';
import { lightAt, lightColourAt, lightCount } from './lights.ts';
import { quality } from './quality.ts';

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

/** Gas jet seen face on: hard thin spikes from the muzzle brake's ports, white hot in the middle. */
const flashFace = (seed: number) => paint(256, seed, (u, v, f) => {
  const r = Math.hypot(u, v), a = Math.atan2(v, u);
  const spike = Math.max(0, Math.cos(a * 5 + seed)) ** 6 * (0.55 + 0.45 * f(a * 1.7 + 11, seed))
    + Math.max(0, Math.cos(a * 7 + seed * 2.3)) ** 12 * 0.5;
  const petals = 0.3 + 0.55 * Math.min(1, spike);
  const body = smoothstep(petals, petals * 0.65, r + (f(u * 11 + 3, v * 11) - 0.5) * 0.18);
  const core = smoothstep(0.28, 0.05, r);
  return [1, 0.52 + 0.48 * core, 0.12 + 0.83 * core, body];
});

/** The same jet from the side, pointing along +u: a hot spindle that starts at the muzzle and tears into tongues. */
const flashSide = (seed: number) => paint(256, seed, (u, v, f) => {
  const t = (u + 1) / 2;
  const width = 0.42 * Math.sin(Math.min(1, t * 1.3 + 0.08) * Math.PI) ** 0.8 * (1 - t * 0.6);
  const d = Math.abs(v + (f(t * 14, seed) - 0.5) * 0.3 * t) + (f(u * 6, v * 16 + 7) - 0.5) * 0.3 * t;
  const body = smoothstep(width, width * 0.6, d) * smoothstep(1.0, 0.75, t);
  const core = smoothstep(0.14, 0.02, d) * smoothstep(0.6, 0.0, t);
  return [1, 0.5 + 0.48 * core, 0.1 + 0.8 * core, body];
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
  const d = Math.abs(u + sway) + (f(u * 5, v * 4) - 0.5) * 0.4;
  // soft, broken edges: a flame has no outline
  const a = smoothstep(width * 1.15, -width * 0.2, d) * (0.75 + 0.5 * f(u * 3 + 5, v * 4 - seed));
  const hot = smoothstep(0.6, 0.05, t) * smoothstep(0.35, 0.0, Math.abs(u + sway));
  return [1, 0.33 + hot * 0.55, 0.04 + hot * 0.4, a];
});

/** 0 where a puff cuts into a wall or the road, 1 a little way in front of it, so no hard card edges show. */
const soft = (depth: number) => quality.softParticles
  ? viewportLinearDepth.sub(linearDepth()).mul(cameraFar.sub(cameraNear)).div(depth).clamp(0, 1)
  : float(1);

/** Smoke that takes its light from the fires and flashes around it, treating each puff as a round volume. */
function litPuff(map: DataTexture, albedo: Color, turn: number, softness: number) {
  const m = new SpriteNodeMaterial({ transparent: true, depthWrite: false, blending: NormalBlending, rotation: turn });
  const base = uniform(albedo);
  const sample = texture(map, uv().add(vec2(
    mx_noise_float(vec3(uv().mul(3), time.mul(0.25).add(turn))),
    mx_noise_float(vec3(uv().mul(3).add(7), time.mul(0.25).add(turn))),
  ).mul(0.11)));
  const lit = Fn(() => {
    // bulging toward the eye; turned with the sprite so the lit side stays toward the fire
    const q = uv().sub(0.5).mul(2);
    const c = float(Math.cos(turn)), s = float(Math.sin(turn));
    const flat = vec2(q.x.mul(c).sub(q.y.mul(s)), q.x.mul(s).add(q.y.mul(c))).add(sample.rg.sub(0.6).mul(0.7));
    const normal = vec3(flat, float(1).sub(flat.dot(flat)).max(0.1).sqrt()).normalize();
    const sum = vec3(0.8).toVar();
    Loop({ start: int(0), end: lightCount, type: 'int' }, ({ i }) => {
      const to = lightAt(i).xyz.sub(positionView);
      const d2 = to.dot(to);
      const wrap = normal.dot(to.normalize()).mul(0.6).add(0.4).max(0.05);
      sum.addAssign(lightColourAt(i).mul(wrap.mul(wrap)).div(d2.add(8)).mul(0.16));
    });
    return sum;
  })();
  m.colorNode = vec4(sample.rgb.mul(base).mul(lit), 1);
  m.opacityNode = sample.a.mul(materialOpacity).mul(soft(softness));
  return m;
}

/** A soft round glow: the halo round a flame or a flash. */
function halo(at: Vector3, size: number, colour: number, strength: number): Sprite {
  const m = new SpriteNodeMaterial({ transparent: true, depthWrite: false, blending: AdditiveBlending, fog: false });
  const tint = uniform(new Color(colour).multiplyScalar(strength));
  const r = uv().sub(0.5).length().mul(2);
  m.colorNode = vec4(tint, 1);
  m.opacityNode = float(1).sub(r).clamp(0, 1).pow(2.5).mul(soft(size * 0.25));
  const s = new Sprite(m);
  s.position.copy(at);
  s.scale.setScalar(size);
  s.renderOrder = 6;
  return s;
}

/** A short-lived flash at `at` pointing along `dir`, with its light. */
export function muzzleFlash(at: Vector3, dir: Vector3, size = 0.3, seed = 1, light = 5): Group {
  const g = new Group();
  const d = dir.clone().normalize();
  const card = (map: DataTexture, w: number, h: number, intensity: number) => {
    const m = new MeshBasicNodeMaterial({ map, transparent: true, blending: AdditiveBlending, depthWrite: false, side: DoubleSide, fog: false });
    m.color.setScalar(intensity);
    return new Mesh(new PlaneGeometry(w, h), m);
  };
  const face = card(flashFace(seed * 7 + 3), size * 0.62, size * 0.62, 4.5);
  face.position.copy(at).addScaledVector(d, size * 0.06);
  face.lookAt(face.position.clone().add(d));
  g.add(face);
  const side = flashSide(seed * 13 + 5);
  for (let i = 0; i < 2; i++) {
    const s = card(side, size * 1.15, size * 0.42, 4);
    // the card's near end sits on the muzzle itself
    s.position.copy(at).addScaledVector(d, size * 0.56);
    s.quaternion.setFromUnitVectors(new Vector3(1, 0, 0), d);
    s.rotateX(i * Math.PI / 2 + seed);
    g.add(s);
  }
  // the two side jets of a brake
  const across = new Vector3().crossVectors(d, new Vector3(0, 1, 0)).normalize();
  for (const way of [across, across.clone().negate()]) {
    const jet = way.clone().addScaledVector(d, 0.45).normalize();
    const s = card(side, size * 0.5, size * 0.16, 3);
    s.position.copy(at).addScaledVector(jet, size * 0.25);
    s.quaternion.setFromUnitVectors(new Vector3(1, 0, 0), jet);
    s.rotateX(seed);
    g.add(s);
  }
  g.add(halo(at.clone().addScaledVector(d, size * 0.1), size * 0.9, 0xff8a30, 0.22));
  const rnd = random(seed * 31 + 1);
  for (let i = 0; i < 4; i++) {
    // unburnt powder spitting forward
    const from = at.clone().addScaledVector(d, size * (0.4 + rnd() * 0.5));
    const way = d.clone().add(new Vector3(rnd() - 0.5, rnd() - 0.5, rnd() - 0.5).multiplyScalar(0.9)).normalize();
    g.add(tracer(from, from.clone().addScaledVector(way, size * (0.12 + rnd() * 0.35)), size * 0.006));
  }
  if (light > 0) {
    const l = new PointLight(0xffb468, light * 1.1, 7, 2);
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
    const turn = rnd() * 6.28;
    const tint = new Color(colour).multiplyScalar(0.75 + rnd() * 0.5);
    if (glow !== undefined) tint.lerp(new Color(glow), Math.max(0, 1 - h * 3.2) * 0.6);
    const m = litPuff(maps[i % 3], tint, turn, size * 0.35);
    m.opacity = opacity * (1 - h * 0.55);
    const s = new Sprite(m);
    s.position.copy(at).add(new Vector3((rnd() - 0.5) * spread.x * (0.4 + h), h * spread.y + (rnd() - 0.5) * 0.4, (rnd() - 0.5) * spread.z * (0.4 + h)));
    // rolls and leans as it climbs, so a column never reads as one smooth tube
    const roll = Math.min(spread.y / 12, 1) * size * h;
    s.position.x += Math.sin(h * 11 + seed) * roll * 0.55 + h * h * roll * 0.9;
    s.scale.setScalar(size * (0.7 + rnd() * 0.6) * (1 + h * grow));
    s.renderOrder = 4;
    g.add(s);
  }
  return g;
}

/** Layered fire: a scorched patch, a white-hot bed, licking tongues, a heat glow, embers, and its own light. */
export function fire(at: Vector3, size = 1, light = 30, seed = 9): Group {
  const rnd = random(seed);
  const maps = [flame(seed), flame(seed + 4), flame(seed + 9)];
  const g = new Group();
  const card = (i: number, pos: Vector3, w: number, h: number, strength: number, lean: number, blending: Blending = AdditiveBlending) => {
    const m = new SpriteNodeMaterial({ transparent: true, depthWrite: false, blending, rotation: lean });
    // the flame picture slides and wobbles upward, so it moves once the game runs
    const climb = time.mul(1.7).add(rnd() * 10);
    const wobble = mx_noise_float(vec3(uv().x.mul(3.5), uv().y.mul(3.5).sub(climb), float(i))).mul(uv().y.mul(0.22));
    const sample = texture(maps[i % 3], uv().add(vec2(wobble, wobble.mul(0.4))));
    // holes torn through the sheet, more of them higher up, so what is behind shows through
    const torn = mx_noise_float(vec3(uv().x.mul(5.5), uv().y.mul(4).sub(climb), float(i + 3)));
    const body = sample.a.mul(smoothstepNode(float(-0.45).add(uv().y.mul(0.5)), float(0.25).add(uv().y.mul(0.5)), torn));
    // temperature: yellow-white in the thick low heart, orange, then a dull red at the edges and tips
    const heat = body.mul(float(1).sub(uv().y.mul(0.85))).add(torn.mul(0.25)).clamp(0, 1);
    const ramp = mix(mix(vec3(0.32, 0.025, 0.004), vec3(1.0, 0.3, 0.025), smoothstepNode(float(0.08), float(0.42), heat)),
      vec3(1.0, 0.78, 0.3), smoothstepNode(float(0.45), float(0.85), heat));
    m.colorNode = vec4(ramp.mul(strength), 1);
    m.opacityNode = body.mul(soft(size * 0.2));
    const s = new Sprite(m);
    s.position.copy(pos);
    s.scale.set(w, h, 1);
    s.renderOrder = 5;
    g.add(s);
  };
  // rolling balls of burning gas and soot: the body the tongues lick around
  const billow = (pos: Vector3, wide: number, sooty: number, i: number) => {
    const turn = rnd() * 6.28;
    const m = new SpriteNodeMaterial({ transparent: true, depthWrite: false, blending: NormalBlending, rotation: turn });
    const sample = texture(puff(seed + 20 + (i % 3)), uv());
    const boil = mx_noise_float(vec3(uv().mul(4.5), time.mul(0.8).add(i * 1.7)))
      .add(mx_noise_float(vec3(uv().mul(10), time.mul(1.3).add(i))).mul(0.5));
    const hot = smoothstepNode(float(sooty - 0.55), float(sooty + 0.45), boil);
    m.colorNode = vec4(mix(vec3(0.025, 0.016, 0.012), mix(vec3(0.7, 0.09, 0.008), vec3(2.6, 1.1, 0.16), hot), hot).mul(sample.r.add(0.3)), 1);
    m.opacityNode = sample.a.mul(1.4).min(1).mul(soft(size * 0.3));
    const s = new Sprite(m);
    s.position.copy(pos);
    s.scale.setScalar(wide);
    s.renderOrder = 5;
    g.add(s);
  };
  const spot = (wide: number, deep: number) => new Vector3((rnd() - 0.5) * wide, 0, (rnd() - 0.5) * deep).add(at);
  // the bed: short, wide and hottest
  for (let i = 0; i < 26; i++) {
    const h = size * (0.25 + rnd() * 0.35);
    card(i, spot(size * 1.5, size * 1.2).add(new Vector3(0, h * 0.4, 0)), h * 1.25, h, 0.55 + rnd() * 0.65, (rnd() - 0.5) * 0.3);
  }
  for (let i = 0; i < 22; i++) {
    const h = i / 22;
    billow(spot(size * (1.3 - h * 0.6), size).add(new Vector3(h * h * size * 0.5, size * (0.3 + h * 2.1), 0)), size * (0.55 + rnd() * 0.45 + h * 0.25), h * 0.75 - 0.1, i);
  }
  // tongues
  for (let i = 0; i < 30; i++) {
    const h = size * (0.35 + rnd() * rnd() * 1.05);
    const p = spot(size * 1.4, size * 1.1).add(new Vector3(0, h * 0.42 + rnd() * rnd() * size * 0.55, 0));
    card(i + 1, p, h * (0.55 + rnd() * 0.3), h, 1.1 + rnd() * 2.0, (rnd() - 0.5) * 0.55, NormalBlending);
  }
  // torn-off licks above
  for (let i = 0; i < 9; i++) {
    const h = size * (0.12 + rnd() * 0.22);
    card(i + 2, spot(size * 0.9, size * 0.7).add(new Vector3(0, size * (1.0 + rnd() * 0.8), 0)), h * 0.6, h, 0.35 + rnd() * 0.5, (rnd() - 0.5) * 1.4, NormalBlending);
  }
  const embers = new Group();
  for (let i = 0; i < 70; i++) {
    const t = rnd();
    const from = spot(size * (1 + t * 2.4), size * (1 + t * 2)).add(new Vector3(t * t * size * 0.8, size * (0.5 + t * 3.8), 0));
    const way = new Vector3((rnd() - 0.3) * 0.7, 1, (rnd() - 0.5) * 0.7).normalize();
    embers.add(tracer(from, from.clone().addScaledVector(way, size * (0.025 + rnd() * 0.06)), size * 0.007 * (1 - t * 0.5)));
  }
  // each streak is a core inside a glow: lay them side by side so the two kinds merge into two draws
  embers.updateMatrixWorld(true);
  for (const core of [...embers.children]) for (const glow of [...core.children]) embers.attach(glow);
  g.add(mergeStatic(embers));
  // the body of the blaze glowing through the tongues
  g.add(halo(at.clone().add(new Vector3(0, size * 0.45, 0)), size * 2.0, 0xffa03a, 0.3));
  g.add(halo(at.clone().add(new Vector3(0, size * 0.7, 0)), size * 3.5, 0xff6a18, 0.07));
  // soot on the ground
  const soot = new MeshBasicNodeMaterial({ color: 0x050302, transparent: true, depthWrite: false });
  const ragged = uv().sub(0.5).length().mul(2).add(mx_noise_float(vec3(uv().mul(7), float(seed))).mul(0.35));
  soot.opacityNode = smoothstepNode(float(1), float(0.25), ragged).mul(0.8);
  const patch = new Mesh(new PlaneGeometry(size * 3.6, size * 3.2), soot);
  patch.rotation.x = -Math.PI / 2;
  patch.position.copy(at).setY(at.y + 0.015);
  patch.renderOrder = 1;
  g.add(patch);
  if (light > 0) {
    const l = new PointLight(0xff7a22, light, 26, 2);
    l.position.copy(at).add(new Vector3(0, size * 0.8, 0));
    g.add(l);
  }
  return g;
}

const streaks = new Map<string, MeshBasicNodeMaterial>();

/** One material for every streak of a kind, so many of them can be drawn as one. */
function streakMaterial(colour: number[], strength: number, falloff: number) {
  const key = `${colour}:${strength}:${falloff}`;
  let m = streaks.get(key);
  if (!m) {
    m = new MeshBasicNodeMaterial({ transparent: true, blending: AdditiveBlending, depthWrite: false, fog: false });
    m.colorNode = vec3(colour[0], colour[1], colour[2]) as Node<'vec3'>;
    // bright at the head, fading to nothing along the tail
    m.opacityNode = uv().y.pow(falloff).mul(strength);
    streaks.set(key, m);
  }
  return m;
}

export function tracer(from: Vector3, to: Vector3, width = 0.008): Mesh {
  const d = to.clone().sub(from);
  const length = d.length();
  const streak = (radius: number, colour: number[], strength: number, falloff: number) =>
    new Mesh(new CylinderGeometry(radius, radius * 0.08, length, 6, 1, true), streakMaterial(colour, strength, falloff));
  const mesh = streak(width * 0.8, [10, 6, 2.4], 1, 2.2);
  mesh.add(streak(width * 2.4, [3, 1.1, 0.25], 0.12, 3));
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
    c.scale.multiplyScalar(0.6); // the model is drawn larger than life
    const t = (i + 0.6) / count;
    c.position.copy(from).addScaledVector(dir, t * 0.34).add(new Vector3((rnd() - 0.5) * 0.03, t * 0.12 - t * t * 0.14, (rnd() - 0.5) * 0.05));
    c.rotation.set(rnd() * 6, rnd() * 6, rnd() * 6);
    g.add(c);
  }
  return g;
}
