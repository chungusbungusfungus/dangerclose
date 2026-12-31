// The road, pavements, street furniture and litter.
// The main street runs along Z (kerbs at x = ±5, building fronts at x = ±8); a cross street at `crossZ`.
import {
  BoxGeometry, CircleGeometry, CylinderGeometry, DoubleSide, Group, IcosahedronGeometry, InstancedMesh, Mesh,
  MeshStandardNodeMaterial, Object3D, PlaneGeometry, TorusGeometry, Vector2, Vector3,
  type Node,
} from 'three/webgpu';
import {
  float, materialColor, mix, mx_fractal_noise_float, mx_noise_float, normalView, positionViewDirection,
  positionWorld, reflector, smoothstep, texture, vec2, vec3,
} from 'three/tsl';
import { random } from './index.ts';
import { tex } from './materials.ts';
import { quality } from '../effects/quality.ts';

const inside = (v: Node<'float'>, centre: number, half: number) => smoothstep(half + 0.008, half - 0.008, v.sub(centre).abs());

async function road(crossZ: number, wet: number) {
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
  const x = p.x, z = p.z;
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
  const puddle = texture(await tex('puddles.jpg', false), vec2(p.x, p.z).div(17)).r.mul(wet);
  m.colorNode = colour.mul(mix(float(1), float(0.45), puddle));
  m.roughnessNode = mix(rough, float(0.04), puddle);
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

async function paving() {
  const m = new MeshStandardNodeMaterial({ roughness: 1 });
  m.map = await tex('ph/concrete_pavement_diff.jpg', true, [1 / 1.8, 1 / 1.8]);
  m.normalMap = await tex('ph/concrete_pavement_nor.jpg', false, [1 / 1.8, 1 / 1.8]);
  m.roughnessMap = await tex('ph/concrete_pavement_rough.jpg', false, [1 / 1.8, 1 / 1.8]);
  m.normalScale = new Vector2(1, -1);
  const p = positionWorld;
  const stains = smoothstep(0.1, 0.55, mx_fractal_noise_float(p.mul(1.4), 5)).mul(0.4);
  const gum = smoothstep(0.62, 0.68, mx_noise_float(p.mul(14))).mul(0.5);
  m.colorNode = materialColor.mul(float(1).sub(stains)).mul(float(1).sub(gum));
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
  stone.map = await tex('stone.jpg', true, [1, 0.3]);
  stone.normalMap = await tex('stone_n.jpg', false, [1, 0.3]);
  const add = (mesh: Mesh, x: number, y: number, z: number) => {
    mesh.position.set(x, y, z);
    mesh.castShadow = mesh.receiveShadow = true;
    group.add(mesh);
    return mesh;
  };
  // four raised corners with a kerb of individual stones
  const reach = 60, far = reach / 2 + 5;
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      add(new Mesh(worldUV(new BoxGeometry(reach - 0.3, 0.13, reach - 0.3)), walk), sx * (5.15 + reach / 2), 0.065, crossZ + sz * (5.15 + reach / 2));
      for (let d = 5; d < 5 + far; d += 1.0) {
        for (const alongZ of [true, false]) {
          const k = new Mesh(new BoxGeometry(alongZ ? 0.17 : 0.985, 0.155, alongZ ? 0.985 : 0.17), stone);
          add(k, alongZ ? sx * 5.085 : sx * (d + 0.5), 0.075 + (rnd() - 0.5) * 0.012, alongZ ? crossZ + sz * (d + 0.5) : crossZ + sz * 5.085);
          k.rotation.y = (rnd() - 0.5) * 0.012;
        }
      }
    }
  }
  // ironwork
  const iron = new MeshStandardNodeMaterial({ color: 0x2a2724, roughness: 0.5, metalness: 0.7 });
  for (const [x, z] of [[1.9, crossZ + 2.2], [-2.6, crossZ - 14], [2.1, crossZ + 12.5]]) {
    add(new Mesh(new CircleGeometry(0.36, 40), iron), x, 0.004, z).rotation.x = -Math.PI / 2;
    for (const r of [0.34, 0.24, 0.12]) add(new Mesh(new TorusGeometry(r, 0.008, 6, 40), iron), x, 0.006, z).rotation.x = -Math.PI / 2;
  }
  // litter: torn paper, grit and broken brick, leaves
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
