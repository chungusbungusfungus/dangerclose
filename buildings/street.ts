// The road, pavements, street furniture and litter.
// The main street runs along Z (kerbs at x = ±5, building fronts at x = ±8); a cross street at `crossZ`.
import {
  BoxGeometry, CatmullRomCurve3, CircleGeometry, Color, CylinderGeometry, DoubleSide, Group, IcosahedronGeometry,
  InstancedMesh, Mesh, MeshStandardNodeMaterial, Object3D, PlaneGeometry, TorusGeometry, TubeGeometry, Vector2, Vector3,
  type BufferGeometry, type Node,
} from 'three/webgpu';
import {
  float, materialColor, mix, mx_fractal_noise_float, mx_noise_float, normalView, positionViewDirection,
  positionWorld, reflector, smoothstep, step, texture, vec2, vec3,
} from 'three/tsl';
import { random } from './index.ts';
import { tex } from './materials.ts';
import { quality } from '../effects/quality.ts';

const inside = (v: Node<'float'>, centre: number, half: number) => smoothstep(half + 0.008, half - 0.008, v.sub(centre).abs());

/** Holes in the tar: x, z, radius. */
const POTHOLES: [number, number, number][] = [[-1.7, -5.6, 0.75], [2.9, -11.5, 0.55], [-3.3, -19, 0.9], [1.1, -30, 1.3], [3.2, 4.1, 0.5], [-2.2, 10.2, 0.45], [-12.5, 2.4, 0.7]];

export async function road(crossZ: number, wet: number, secondX?: number) {
  const m = new MeshStandardNodeMaterial({ roughness: 1 });
  const p = positionWorld;
  const TILE = 3;
  const at = vec2(p.x, p.z).div(TILE);
  const albedo = texture(await tex('ph/asphalt_02_diff.jpg'), at);
  const rough = texture(await tex('ph/asphalt_02_rough.jpg', false), at).g;
  // the plane's v runs against world z: mirror the repeat so bumps sit on their own cracks
  const normals = (await tex('ph/asphalt_02_nor.jpg', false)).clone();
  normals.repeat.set(200 / TILE, -200 / TILE);
  normals.offset.set(-100 / TILE, 100 / TILE);
  m.normalMap = normals;
  m.normalScale = new Vector2(1.1, 1.1);
  const broad = mx_fractal_noise_float(p.mul(0.23), 4).mul(0.3).add(1);
  // older and newer tar, and the squared-off repairs
  const patch = smoothstep(0.3, 0.34, mx_noise_float(vec3(p.x.div(2.1).floor().mul(5.7), 0, p.z.div(3.4).floor().mul(9.1))));
  let colour = albedo.rgb.mul(broad).mul(mix(float(0.92), float(0.55), patch));
  // road paint, worn through where tyres run
  const wear = smoothstep(-0.25, 0.35, mx_fractal_noise_float(p.mul(2.6), 4).add(mx_noise_float(p.mul(21)).mul(0.35)));
  // markings are measured from whichever north-south street is nearer
  const x = secondX === undefined ? p.x : p.x.sub(step(secondX / 2, p.x).mul(secondX)), z = p.z;
  const nearCross = smoothstep(5.0, 5.2, z.sub(crossZ).abs());
  const centre = inside(x, 0.11, 0.055).add(inside(x, -0.11, 0.055)).mul(smoothstep(8.6, 8.8, z.sub(crossZ).abs()));
  colour = mix(colour, vec3(0.55, 0.36, 0.05), centre.mul(wear).mul(0.92));
  const lane = inside(x, 4.45, 0.05).add(inside(x, -4.45, 0.05)).mul(nearCross);
  // zebra crossings on both sides of the junction, and stop lines
  const bars = smoothstep(0.26, 0.24, x.add(60).div(1.0).fract().sub(0.5).abs()).mul(smoothstep(4.8, 4.6, x.abs()));
  const zebra = inside(z, crossZ + 6.7, 1.3).add(inside(z, crossZ - 6.7, 1.3)).mul(bars);
  const stop = inside(z, crossZ + 8.45, 0.2).mul(inside(x, 2.45, 2.2)).add(inside(z, crossZ - 8.45, 0.2).mul(inside(x, -2.45, 2.2)));
  const white = lane.add(zebra).add(stop).min(1).mul(wear);
  colour = mix(colour, vec3(0.62, 0.6, 0.54), white.mul(0.9));
  // dirt gathered in the gutters
  const gutter = smoothstep(4.2, 5.0, x.abs()).mul(nearCross);
  colour = mix(colour, vec3(0.09, 0.07, 0.045), gutter.mul(mx_fractal_noise_float(p.mul(3), 4).add(0.6).clamp(0, 1)).mul(0.6));
  // cracks sealed with hot tar, wandering across the lanes
  const warp = mx_noise_float(p.mul(1.9)).mul(0.22).add(mx_noise_float(p.mul(9)).mul(0.035));
  const seal = smoothstep(0.016, 0.006, mx_noise_float(vec3(p.x.mul(0.42), 3.1, p.z.mul(0.3))).add(warp.mul(0.5)).abs())
    .mul(smoothstep(-0.05, 0.2, mx_noise_float(p.mul(0.21).add(9))));
  colour = mix(colour, vec3(0.012, 0.011, 0.01), seal.mul(0.85));
  // skid marks: two tyres, swerving
  let skid: Node<'float'> = float(0);
  for (const [cx, sway, from, to] of [[1.8, 1.1, -19, -3], [-2.3, -0.7, 9, 24], [0.6, 1.9, -44, -27]]) {
    const t = z.sub(from).div(to - from);
    const mid = x.sub(cx).sub(t.mul(3.1).sin().mul(sway));
    const tyres = smoothstep(0.11, 0.05, mid.abs().sub(0.78).abs());
    const tread = mx_noise_float(vec3(x.mul(38), 0, z.mul(1.2))).mul(0.5).add(0.8);
    skid = skid.add(tyres.mul(smoothstep(0, 0.25, t)).mul(smoothstep(1, 0.75, t)).mul(tread));
  }
  colour = mix(colour, vec3(0.01, 0.009, 0.008), skid.clamp(0, 1).mul(0.7));
  // potholes: broken edges, loose aggregate inside, water in the deepest
  const ragged = mx_fractal_noise_float(p.mul(2.7), 4).mul(0.55);
  let hole: Node<'float'> = float(0), rim: Node<'float'> = float(0), pool: Node<'float'> = float(0);
  for (const [hx, hz, r] of POTHOLES) {
    const d = vec2(x.sub(hx), z.sub(hz)).length().div(r).add(ragged);
    hole = hole.add(smoothstep(1.0, 0.93, d));
    rim = rim.add(smoothstep(1.32, 1.0, d).mul(smoothstep(0.93, 1.0, d)));
    pool = pool.add(smoothstep(0.66, 0.56, d));
  }
  hole = hole.clamp(0, 1);
  pool = pool.clamp(0, 1).mul(wet > 0 ? 1 : 0);
  const rubble = texture(await tex('ph/concrete_debris_diff.jpg'), vec2(p.x, p.z).mul(1.3)).rgb;
  colour = mix(colour, rubble.mul(0.2), hole);
  colour = colour.mul(mix(float(1), float(1.55), rim.clamp(0, 1))).mul(float(1).sub(smoothstep(0.0, 0.5, hole).mul(smoothstep(1.0, 0.5, hole)).mul(0.75)));
  // standing water: the shared mask, plus what the gutters hold
  const sheet = texture(await tex('puddles.jpg', false), vec2(p.x, p.z).div(17)).r;
  const channel = inside(x.abs(), 4.75, 0.22).mul(nearCross).mul(smoothstep(-0.1, 0.25, mx_fractal_noise_float(p.mul(0.8).add(3), 3)));
  const puddle = sheet.max(channel).max(pool).mul(wet);
  m.colorNode = colour.mul(mix(float(1), float(0.45), puddle));
  m.roughnessNode = mix(mix(rough, float(0.55), seal), float(0.04), puddle);
  const mesh = new Mesh(new PlaneGeometry(200, 200), m);
  if (quality.reflections) {
    // standing water mirrors the street; damp tar only faintly, broken up by the grain
    const mirror = reflector({ resolutionScale: 0.6 });
    mesh.add(mirror.target);
    const grain = texture(normals, vec2(p.x, p.z).div(TILE)).xy.sub(0.5);
    mirror.uvNode = mirror.uvNode!.add(grain.mul(mix(float(0.05), float(0.008), puddle)));
    const grazing = float(1).sub(positionViewDirection.dot(normalView).clamp(0, 1)).pow(4).mul(0.9).add(0.06);
    m.emissiveNode = mirror.rgb.mul(grazing).mul(mix(float(0.12 * wet), float(1), puddle));
  }
  mesh.rotation.x = -Math.PI / 2;
  mesh.receiveShadow = true;
  return mesh;
}

/** Top-face UVs in metres, so paving keeps its true size on a big slab. */
function worldUV(g: BoxGeometry): BoxGeometry {
  const pos = g.attributes.position, uv = g.attributes.uv;
  for (let i = 0; i < pos.count; i++) uv.setXY(i, pos.getX(i), pos.getZ(i));
  return g;
}

export async function paving() {
  const m = new MeshStandardNodeMaterial({ roughness: 1 });
  m.map = await tex('ph/concrete_pavement_diff.jpg', true, [1 / 1.8, 1 / 1.8]);
  m.normalMap = await tex('ph/concrete_pavement_nor.jpg', false, [1 / 1.8, 1 / 1.8]);
  m.roughnessMap = await tex('ph/concrete_pavement_rough.jpg', false, [1 / 1.8, 1 / 1.8]);
  m.normalScale = new Vector2(1, -1);
  const p = positionWorld;
  const stains = smoothstep(0.1, 0.55, mx_fractal_noise_float(p.mul(1.4), 5)).mul(0.4);
  const gum = smoothstep(0.62, 0.68, mx_noise_float(p.mul(14))).mul(0.5);
  const jag = mx_noise_float(p.mul(3.7)).mul(0.14).add(mx_noise_float(p.mul(17)).mul(0.03));
  const crack = smoothstep(0.012, 0.003, mx_noise_float(p.mul(0.75).add(23)).add(jag).abs()).mul(smoothstep(0.0, 0.25, mx_noise_float(p.mul(0.33).add(5))));
  const slab = mx_noise_float(vec3(p.x.div(0.9).floor().mul(7.3), 0, p.z.div(0.9).floor().mul(3.1))).mul(0.16).add(0.97);
  const dirt = smoothstep(7.0, 8.0, p.x.abs()).mul(mx_fractal_noise_float(p.mul(2.2), 4).add(0.6).clamp(0, 1)).mul(0.35);
  m.colorNode = materialColor.mul(slab).mul(float(1).sub(stains)).mul(float(1).sub(gum)).mul(float(1).sub(crack.mul(0.8))).mul(float(1).sub(dirt));
  return m;
}

export interface StreetOptions {
  crossZ?: number;
  /** 0 dry, 1 after rain. */
  wet?: number;
}

export async function createStreet(opts: StreetOptions = {}): Promise<Group> {
  const crossZ = opts.crossZ ?? 0;
  const group = new Group();
  group.add(await road(crossZ, opts.wet ?? 0.8));
  const rnd = random(77);
  const walk = await paving();
  const stone = new MeshStandardNodeMaterial({ roughness: 0.85 });
  stone.map = await tex('ph/rough_concrete_diff.jpg', true, [1, 1]);
  stone.normalMap = await tex('ph/rough_concrete_nor.jpg', false, [1, 1]);
  stone.colorNode = materialColor.mul(mx_fractal_noise_float(positionWorld.mul(2.1), 4).mul(0.55).add(0.68));
  const add = (mesh: Mesh, x: number, y: number, z: number) => {
    mesh.position.set(x, y, z);
    mesh.castShadow = mesh.receiveShadow = true;
    group.add(mesh);
    return mesh;
  };
  // four raised corners with a kerb of individual stones
  const reach = 60, far = reach / 2 + 5;
  const stones = Array.from({ length: 5 }, (_, v) => {
    const g = new BoxGeometry(0.19, 0.16, 0.992, 3, 3, 12);
    const at = g.attributes.position;
    const chip = random(300 + v);
    for (let i = 0; i < at.count; i++) {
      const x = at.getX(i), y = at.getY(i), z = at.getZ(i);
      const edge = (Math.abs(x) > 0.09 ? 1 : 0) + (y > 0.075 ? 1 : 0) + (Math.abs(z) > 0.48 ? 1 : 0);
      if (edge < 2) continue;
      // the same nudge for every copy of a corner, so faces stay joined
      const h = Math.abs(Math.sin((x * 91 + y * 57 + z * 23 + v) * 437.5));
      const k = 0.003 + (h > 0.9 ? 0.024 : 0) + chip() * 0.002;
      at.setXYZ(i, x - Math.sign(x) * k, y - (y > 0 ? k : 0), z - Math.sign(z) * k * 0.6);
    }
    g.computeVertexNormals();
    return g;
  });
  const places: { x: number; z: number; turn: number }[] = [];
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      add(new Mesh(worldUV(new BoxGeometry(reach - 0.3, 0.13, reach - 0.3)), walk), sx * (5.15 + reach / 2), 0.065, crossZ + sz * (5.15 + reach / 2));
      for (let d = 5; d < 5 + far; d += 1.0) {
        places.push({ x: sx * 5.085, z: crossZ + sz * (d + 0.5), turn: 0 });
        places.push({ x: sx * (d + 0.5), z: crossZ + sz * 5.085, turn: Math.PI / 2 });
      }
    }
  }
  const shade = new Color();
  stones.forEach((g, v) => {
    const list = places.filter((_, i) => (i * 7 + (i >> 2)) % stones.length === v);
    const mesh = new InstancedMesh(g, stone, list.length);
    const o = new Object3D();
    list.forEach((k, i) => {
      o.position.set(k.x + (rnd() - 0.5) * 0.018, 0.074 + (rnd() - 0.5) * 0.016, k.z + (rnd() - 0.5) * 0.018);
      o.rotation.set((rnd() - 0.5) * 0.02, k.turn + (rnd() - 0.5) * 0.024, (rnd() - 0.5) * 0.03);
      o.updateMatrix();
      mesh.setMatrixAt(i, o.matrix);
      // a few stretches painted no-parking yellow, mostly worn off
      const painted = Math.abs(k.x) < 6 && k.z < crossZ - 9 && k.z > crossZ - 15;
      mesh.setColorAt(i, shade.set(painted ? 0x8a6c28 : rnd() < 0.3 ? 0x6a6a6c : 0x96989a));
    });
    mesh.castShadow = mesh.receiveShadow = true;
    group.add(mesh);
  });
  // storm drains in the gutter
  const iron = new MeshStandardNodeMaterial({ color: 0x2a2724, roughness: 0.45, metalness: 0.7 });
  const pit = new MeshStandardNodeMaterial({ color: 0x030303, roughness: 1 });
  for (const [x, z] of [[-4.72, crossZ - 9.6], [4.72, crossZ - 12], [-4.72, crossZ - 27], [4.72, crossZ + 9.8], [-4.72, crossZ + 13]]) {
    add(new Mesh(new BoxGeometry(0.42, 0.012, 0.78), pit), x, 0.002, z);
    for (let i = 0; i < 9; i++) add(new Mesh(new BoxGeometry(0.42, 0.02, 0.034), iron), x, 0.008, z - 0.36 + i * 0.09);
    for (const dx of [-0.21, 0, 0.21]) add(new Mesh(new BoxGeometry(0.035, 0.024, 0.8), iron), x + dx, 0.008, z);
  }
  await litter(group, crossZ);
  await debris(group, crossZ);
  group.add(poles());
  return group;
}

/** Torn paper, grit and broken brick, leaves. */
export async function litter(group: Group, crossZ: number) {
  const rnd = random(78);
  const scatter = (geo: PlaneGeometry | IcosahedronGeometry, mat: MeshStandardNodeMaterial, n: number, place: (o: Object3D) => void) => {
    const mesh = new InstancedMesh(geo, mat, n);
    const o = new Object3D();
    for (let i = 0; i < n; i++) {
      place(o);
      o.updateMatrix();
      mesh.setMatrixAt(i, o.matrix);
    }
    mesh.receiveShadow = true;
    mesh.castShadow = true;
    group.add(mesh);
  };
  const spot = (o: Object3D, y: number) => {
    // most of it collects along the kerbs
    const kerb = rnd() < 0.65;
    const x = kerb ? (rnd() < 0.5 ? -1 : 1) * (4.2 + rnd() * 1.7) : (rnd() - 0.5) * 10;
    o.position.set(x, y + (Math.abs(x) > 5.15 ? 0.135 : 0), crossZ + 20 - rnd() * 45);
  };
  const paper = new MeshStandardNodeMaterial({ color: 0xb8b2a0, roughness: 0.9, side: DoubleSide });
  scatter(new PlaneGeometry(0.19, 0.27, 3, 3), paper, 90, (o) => {
    spot(o, 0.008);
    o.rotation.set(-Math.PI / 2 + (rnd() - 0.5) * 0.14, 0, rnd() * 6.3);
    o.rotation.order = 'ZXY';
    o.scale.setScalar(0.4 + rnd() * 0.8);
  });
  const notices = new MeshStandardNodeMaterial({ roughness: 0.9, side: DoubleSide });
  notices.map = await tex('posters.jpg');
  scatter(new PlaneGeometry(0.3, 0.3, 4, 4), notices, 60, (o) => {
    spot(o, 0.011);
    o.rotation.set(-Math.PI / 2 + (rnd() - 0.5) * 0.1, 0, rnd() * 6.3);
    o.rotation.order = 'ZXY';
    o.scale.set(0.4 + rnd() * 0.3, 0.7 + rnd() * 0.3, 1);
  });
  const grit = new MeshStandardNodeMaterial({ color: 0x5e5248, roughness: 0.95, flatShading: true });
  scatter(new IcosahedronGeometry(0.035, 0), grit, 900, (o) => {
    spot(o, 0.008);
    o.rotation.set(rnd() * 6, rnd() * 6, rnd() * 6);
    o.scale.set(0.2 + rnd() * rnd() * 2.2, 0.2 + rnd() * 0.6, 0.2 + rnd() * rnd() * 1.6);
  });
  const leaf = new MeshStandardNodeMaterial({ color: 0x6e4a1e, roughness: 0.8, side: DoubleSide });
  scatter(new CircleGeometry(0.035, 5) as unknown as PlaneGeometry, leaf, 1100, (o) => {
    spot(o, 0.006);
    o.rotation.set(-Math.PI / 2 + (rnd() - 0.5) * 0.3, (rnd() - 0.5) * 0.3, rnd() * 6.3);
    o.scale.set(0.5 + rnd(), 0.3 + rnd() * 0.6, 1);
  });
}

/** Broken masonry, fallen bricks and window glass, heaped where things have been hit. */
export async function debris(group: Group, crossZ: number) {
  const rnd = random(911);
  const lump = (source: BufferGeometry, rough: number) => {
    const g = source.clone();
    const at = g.attributes.position;
    for (let i = 0; i < at.count; i++) {
      const x = at.getX(i), y = at.getY(i), z = at.getZ(i);
      const n = 1 + (Math.abs(Math.sin((x * 12.9 + y * 78.2 + z * 37.7) * 437.5)) - 0.5) * rough;
      at.setXYZ(i, x * n, y * n, z * n);
    }
    g.computeVertexNormals();
    return g;
  };
  const scanned = async (name: string, tint: number) => {
    const m = new MeshStandardNodeMaterial({ color: tint, roughness: 0.95, flatShading: true });
    m.map = await tex(`ph/${name}_diff.jpg`, true, [1, 1]);
    return m;
  };
  const concrete = await scanned('concrete_debris', 0xb0a89c);
  const brick = await scanned('red_brick_03', 0xc8a090);
  const glass = new MeshStandardNodeMaterial({ color: 0x8fb0b4, roughness: 0.03, metalness: 0.85, side: DoubleSide });
  const heaps: [number, number, number, number][] = [
    // x, z, radius, how much
    [-7.6, -13.6, 1.0, 60], [7.65, -16.5, 1.3, 90], [-7.8, -27, 1.6, 110], [-15.8, -7.5, 0.9, 45], [6.4, -8.1, 0.7, 30],
    [-5.0, -8.4, 0.5, 14], [11.8, -7.6, 1.5, 120], [-2.6, -12.5, 1.1, 22], [3.4, -20, 1.6, 45], [-1.0, -26, 2.0, 60], [2.2, -5.2, 0.8, 12], [7.7, -35, 1.8, 130], [-7.6, -44, 1.4, 80], [7.6, 6.9, 1.0, 40], [-7.7, 9.5, 0.8, 30],
    ...POTHOLES.map(([x, z, r]) => [x, z, r * 1.7, 16] as [number, number, number, number]),
  ];
  const stuff: [BufferGeometry, MeshStandardNodeMaterial, number, number][] = [
    [lump(new IcosahedronGeometry(0.075, 0), 0.9), concrete, 0.55, 0.05],
    [lump(new BoxGeometry(0.215, 0.066, 0.1, 2, 1, 1), 0.22), brick, 0.25, 0.034],
    [lump(new IcosahedronGeometry(0.028, 0), 0.9), concrete, 1.6, 0.012],
  ];
  const ground = (x: number) => (Math.abs(x) > 5.15 ? 0.13 : 0);
  const o = new Object3D();
  const put = (mesh: InstancedMesh, i: number) => {
    o.updateMatrix();
    mesh.setMatrixAt(i, o.matrix);
  };
  for (const [geo, mat, share, rest] of stuff) {
    const counts = heaps.map(([, , , n]) => Math.ceil(n * share));
    const mesh = new InstancedMesh(geo, mat, counts.reduce((a, b) => a + b, 0));
    let i = 0;
    heaps.forEach(([hx, hz, r], h) => {
      for (let k = 0; k < counts[h]; k++, i++) {
        const d = rnd() ** 1.7 * r, a = rnd() * 6.3;
        // fronts stop at |x| = 8: nothing heaps inside a wall
        const x = Math.max(-7.9, Math.min(7.9, hx + Math.cos(a) * d));
        const px = Math.abs(hx) > 8 ? hx + Math.cos(a) * d : x;
        const pile = Math.max(0, 1 - d / r) * (r > 0.8 && h < 10 ? 0.22 : 0) * rnd();
        o.position.set(px, ground(px) + rest + pile, crossZ + hz + Math.sin(a) * d);
        const flat = pile < 0.04 ? 0.25 : 1.5;
        o.rotation.set((rnd() - 0.5) * flat, rnd() * 6.3, (rnd() - 0.5) * flat);
        o.scale.setScalar(0.45 + rnd() * rnd() * 1.25);
        put(mesh, i);
      }
    });
    mesh.castShadow = mesh.receiveShadow = true;
    group.add(mesh);
  }
  // glass thrown out under the broken shopfronts
  const shard = new CircleGeometry(0.035, 3);
  const n = 700;
  const mesh = new InstancedMesh(shard, glass, n);
  for (let i = 0; i < n; i++) {
    const front = i % 3 === 0;
    const x = front ? -16.5 + rnd() * 8 : (i % 2 ? 1 : -1) * (7.95 - rnd() * rnd() * 1.6);
    const z = front ? -7.95 + rnd() * rnd() * 1.4 : -9 - rnd() * 34;
    o.position.set(x, 0.135, crossZ + z);
    o.rotation.set(-Math.PI / 2 + (rnd() - 0.5) * 0.25, (rnd() - 0.5) * 0.25, rnd() * 6.3);
    o.scale.set(0.3 + rnd() * 1.2, 0.2 + rnd() * 0.7, 1);
    put(mesh, i);
  }
  mesh.receiveShadow = true;
  group.add(mesh);
}

/** Leaning utility poles, sagging wires and a dead traffic signal: what hangs between the roofs. */
export function poles(): Group {
  const group = new Group();
  const wood = new MeshStandardNodeMaterial({ color: 0x3b2c20, roughness: 0.95 });
  wood.colorNode = materialColor.mul(mx_fractal_noise_float(positionWorld.mul(vec3(14, 1.2, 14)), 4).mul(0.6).add(1));
  const black = new MeshStandardNodeMaterial({ color: 0x0b0b0c, roughness: 0.6, metalness: 0.3 });
  const amber = new MeshStandardNodeMaterial({ color: 0x3a2608, roughness: 0.2 });
  const add = (geo: BufferGeometry, mat: MeshStandardNodeMaterial, x: number, y: number, z: number) => {
    const mesh = new Mesh(geo, mat);
    mesh.position.set(x, y, z);
    mesh.castShadow = mesh.receiveShadow = true;
    group.add(mesh);
    return mesh;
  };
  const wire = (a: number[], b: number[], sag: number, r = 0.009) => {
    const from = new Vector3(...a as [number, number, number]), to = new Vector3(...b as [number, number, number]);
    const pts = Array.from({ length: 17 }, (_, i) => {
      const t = i / 16;
      const p = from.clone().lerp(to, t);
      p.y -= sag * 4 * t * (1 - t);
      return p;
    });
    add(new TubeGeometry(new CatmullRomCurve3(pts), 40, r, 4), black, 0, 0, 0);
  };
  const spots = [[-5.7, -18.5, 0.02], [-5.7, -34, -0.035], [-5.7, -52, 0.015], [-5.7, 14, -0.02]];
  for (const [x, z, lean] of spots) {
    add(new CylinderGeometry(0.11, 0.17, 9.4, 10), wood, x, 4.7, z).rotation.z = lean;
    const top = x - Math.sin(lean) * 4.4;
    for (const [y, w] of [[8.95, 1.7], [8.35, 1.2]]) {
      add(new BoxGeometry(w, 0.1, 0.1), wood, top, y, z);
      for (const dx of [-0.45, -0.2, 0.2, 0.45]) add(new CylinderGeometry(0.03, 0.04, 0.11, 8), black, top + dx * w, y + 0.1, z);
    }
    add(new CylinderGeometry(0.24, 0.24, 0.7, 14), black, x + 0.3, 7.4, z);
  }
  const line = [spots[3], spots[0], spots[1], spots[2]];
  for (let i = 0; i < line.length - 1; i++) {
    const [ax, az] = line[i], [bx, bz] = line[i + 1];
    for (const dx of [-0.75, -0.34, 0.34, 0.75]) wire([ax + dx, 9.05, az], [bx + dx, 9.05, bz], 0.35 + Math.abs(dx) * 0.2);
    wire([ax, 7.1, az], [bx, 7.1, bz], 0.6, 0.018);
  }
  // service drops to the fronts, and one line torn down
  wire([-5.7, 8.3, -18.5], [8.0, 7.4, -24], 0.7);
  wire([-5.7, 8.3, -34], [8.0, 8.6, -31], 0.5);
  wire([-5.7, 8.9, -18.5], [-8.0, 6.9, -12], 0.25);
  wire([-5.7, 8.9, -34], [-4.2, 0.03, -39], 0.9, 0.012);
  // the signal over the junction, dark, hung crooked
  wire([-8, 7.6, -8], [8, 7.6, 8], 0.9, 0.012);
  wire([8, 7.6, -8], [-8, 7.6, 8], 0.9, 0.012);
  const head = new Group();
  head.position.set(0.15, 6.15, 0.15);
  head.rotation.set(0.05, 0.3, 0.13);
  head.add(new Mesh(new BoxGeometry(0.34, 0.95, 0.34), black));
  for (const [i, y] of [0.29, 0, -0.29].entries()) {
    for (const turn of [0, Math.PI / 2, Math.PI, -Math.PI / 2]) {
      const face = new Group();
      face.rotation.y = turn;
      const lens = new Mesh(new CircleGeometry(0.11, 20), i === 1 ? amber : black);
      lens.position.set(0, y, 0.172);
      const hood = new Mesh(new CylinderGeometry(0.13, 0.13, 0.14, 16, 1, true, -Math.PI / 2, Math.PI), black);
      hood.rotation.x = Math.PI / 2;
      hood.position.set(0, y + 0.01, 0.23);
      face.add(lens, hood);
      head.add(face);
    }
  }
  head.traverse((o) => { o.castShadow = true; });
  group.add(head);
  return group;
}

/** A cast-iron street lamp. Returns the lamp position so the scene can light it. */
export function lampPost(lit: boolean): { group: Group; head: Vector3 } {
  const group = new Group();
  const iron = new MeshStandardNodeMaterial({ color: 0x23302a, roughness: 0.55, metalness: 0.6 });
  iron.colorNode = materialColor.mul(mx_fractal_noise_float(positionWorld.mul(7), 4).mul(0.6).add(1));
  const add = (mesh: Mesh, x: number, y: number) => {
    mesh.position.set(x, y, 0);
    mesh.castShadow = mesh.receiveShadow = true;
    group.add(mesh);
    return mesh;
  };
  add(new Mesh(new CylinderGeometry(0.17, 0.2, 0.55, 8), iron), 0, 0.27);
  add(new Mesh(new TorusGeometry(0.17, 0.025, 8, 24), iron), 0, 0.56).rotation.x = Math.PI / 2;
  add(new Mesh(new CylinderGeometry(0.062, 0.095, 4.6, 14), iron), 0, 2.85);
  add(new Mesh(new TorusGeometry(0.07, 0.018, 8, 20), iron), 0, 5.1).rotation.x = Math.PI / 2;
  add(new Mesh(new TorusGeometry(0.75, 0.032, 8, 24, Math.PI / 2), iron), 0.75, 5.15).rotation.z = Math.PI / 2;
  add(new Mesh(new CylinderGeometry(0.1, 0.27, 0.17, 18), iron), 0.8, 5.84);
  const glow = new MeshStandardNodeMaterial({ color: 0x777060, roughness: 0.2 });
  if (lit) {
    glow.emissive.set(0xffb45a);
    glow.emissiveIntensity = 9;
  }
  add(new Mesh(new CylinderGeometry(0.19, 0.12, 0.12, 18), glow), 0.8, 5.7);
  return { group, head: new Vector3(0.8, 5.6, 0) };
}
