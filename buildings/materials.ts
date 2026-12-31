// Shared surfaces for buildings and streets. Models carry only material names.
import {
  DoubleSide, MeshPhysicalNodeMaterial, MeshStandardNodeMaterial, RepeatWrapping, SRGBColorSpace,
  Texture, TextureLoader, Vector2, type Material,
} from 'three/webgpu';
import {
  float, materialColor, mix, mx_fractal_noise_float, mx_noise_float, normalView,
  positionViewDirection, positionWorld, smoothstep, vec3,
} from 'three/tsl';
import { streetReflection, type TimeOfDay } from '../effects/lighting.ts';

const loader = new TextureLoader();
const files = new Map<string, Promise<Texture>>();

export function tex(file: string, colour = true, repeat: [number, number] = [1, 1]): Promise<Texture> {
  const key = `${file}:${repeat}`;
  let t = files.get(key);
  if (!t) {
    t = loader.loadAsync(`./assets/buildings/${file}`).then((x) => {
      x.colorSpace = colour ? SRGBColorSpace : '';
      x.wrapS = x.wrapT = RepeatWrapping;
      x.repeat.set(...repeat);
      x.anisotropy = 8;
      x.flipY = false; // the models use glTF texture coordinates
      return x;
    });
    files.set(key, t);
  }
  return t;
}

/** `tile` is the size in metres that one copy of the texture covers. */
async function surface(name: string, tile: [number, number], opts: { tint?: number; metal?: number; rough?: number; vary?: number; normal?: number } = {}) {
  const repeat: [number, number] = [1 / tile[0], 1 / tile[1]];
  const m = new MeshStandardNodeMaterial({ color: opts.tint ?? 0xffffff, metalness: opts.metal ?? 0, roughness: 1 });
  // `ph/...` are photo-scanned sets from Poly Haven; the rest are generated
  const [d, n, r] = name.startsWith('ph/') ? ['_diff', '_nor', '_rough'] : ['', '_n', '_r'];
  m.map = await tex(`${name}${d}.jpg`, true, repeat);
  m.normalMap = await tex(`${name}${n}.jpg`, false, repeat);
  m.roughnessMap = await tex(`${name}${r}.jpg`, false, repeat);
  m.normalScale = new Vector2(opts.normal ?? 1, -(opts.normal ?? 1));
  m.roughness = opts.rough ?? 1;
  // broad patches of weathering, so the tile never reads as a tile
  const vary = opts.vary ?? 0.35;
  const broad = mx_fractal_noise_float(positionWorld.mul(0.42), 4).mul(vary).add(1);
  const damp = smoothstep(1.3, 0.05, positionWorld.y.add(mx_noise_float(positionWorld.mul(2.3)).mul(0.35)));
  m.colorNode = materialColor.mul(broad).mul(mix(float(1), float(0.68), damp));
  return m;
}

const plain = (color: number, rough: number, metal = 0, env = 1) => {
  const m = new MeshStandardNodeMaterial({ color, roughness: rough, metalness: metal });
  m.envMapIntensity = env;
  return m;
};

async function decal(file: string, opacity: number) {
  const m = new MeshStandardNodeMaterial({ roughness: 0.9, transparent: true, depthWrite: false, opacity, side: DoubleSide });
  m.map = await tex(file);
  m.polygonOffset = true;
  m.polygonOffsetFactor = -2;
  return m;
}

function glass(strength: number, envMap: Texture) {
  const m = new MeshPhysicalNodeMaterial({ color: 0x0a1116, roughness: 0.04, metalness: 0, transparent: true, depthWrite: false, side: DoubleSide });
  m.envMap = envMap;
  m.premultipliedAlpha = true;
  m.ior = 1.6;
  m.envMapIntensity = strength;
  m.specularIntensity = 1;
  const facing = normalView.dot(positionViewDirection).abs();
  const dirt = smoothstep(0.1, 0.7, mx_fractal_noise_float(positionWorld.mul(1.7), 4)).mul(0.28);
  m.opacityNode = mix(float(0.22), float(0.92), float(1).sub(facing).pow(3)).add(dirt).min(1);
  return m;
}

/** The inside of a room: fades toward the floor and corners so it reads as a space. */
function interior(time: TimeOfDay, lit: boolean, shell: boolean) {
  const m = new MeshStandardNodeMaterial({ roughness: 1, side: DoubleSide });
  m.envMapIntensity = 0.04;
  const paper = mx_noise_float(positionWorld.mul(vec3(0.9, 0.3, 0.9))).mul(0.5).add(0.5);
  const wall = mix(vec3(0.075, 0.062, 0.05), vec3(0.052, 0.062, 0.058), paper);
  const stripes = positionWorld.x.add(positionWorld.z).mul(38).sin().mul(0.07).add(0.95);
  const base = wall.mul(stripes).mul(shell ? 0.55 : 1);
  m.colorNode = base;
  if (lit && time === 'night') {
    // a lamp somewhere in the room: bright pool, falling away
    const glow = mx_fractal_noise_float(positionWorld.mul(1.35), 3).mul(0.7).add(0.55).max(0.08);
    m.emissiveNode = vec3(1.0, 0.56, 0.22).mul(glow).mul(shell ? 0.45 : 1.1).mul(stripes);
  }
  return m;
}

export async function buildingMaterials(time: TimeOfDay, brickTint = 0xffffff): Promise<Record<string, Material>> {
  const paint = async (tint: number, metal = 0, rough = 1) => surface('paint', [1.2, 1.2], { tint, metal, rough, vary: 0.2, normal: 0.6 });
  const fabric = async (tint: number) => {
    const m = await surface('canvas', [0.9, 0.9], { tint, vary: 0.45 });
    m.side = DoubleSide;
    return m;
  };
  const sign = async (name: string) => {
    const m = new MeshStandardNodeMaterial({ roughness: 0.55 });
    m.map = await tex(`${name}.jpg`);
    return m;
  };
  const reflection = await streetReflection(time);
  const posters = new MeshStandardNodeMaterial({ roughness: 0.85 });
  posters.map = await tex('posters.jpg');
  posters.polygonOffset = true;
  posters.polygonOffsetFactor = -3;

  return {
    brick: await surface('ph/red_brick_03', [1.15, 1.15], { tint: brickTint, vary: 0.45, normal: 1.3 }),
    stone: await surface('ph/rough_concrete', [1.2, 1.2], { tint: 0xc9c0ae, vary: 0.3 }),
    concrete: await surface('ph/concrete_wall_008', [2.7, 2.7]),
    tar: await surface('tar', [3, 3]),
    wood: await surface('ph/weathered_brown_planks', [1.8, 1.8], { tint: 0xc8b49a }),
    frame: await paint(0xcfc8b4),
    trim: await paint(0x2c4236),
    door: await paint(0x57251c),
    metal: await paint(0x565b5c, 0.6, 0.85),
    metal_light: await paint(0xa9a79c, 0.35),
    iron: await paint(0x24221f, 0.6),
    brass: plain(0xa8823a, 0.35, 0.9),
    blind: await paint(0xd8d0ba),
    curtain_a: await fabric(0x8a3f34),
    curtain_b: await fabric(0xbfb59a),
    curtain_c: await fabric(0x4a5a66),
    awning_a: await fabric(0x2f5a45),
    awning_b: await fabric(0xd9d0b8),
    glass: glass(1.3, reflection),
    glass_shop: glass(1.0, reflection),
    room_lit: interior(time, true, false),
    room_lit_shell: interior(time, true, true),
    room_dark: interior(time, false, false),
    room_dark_shell: interior(time, false, true),
    furniture: plain(0x2a1c12, 0.8, 0, 0.08),
    goods_a: plain(0x7a2f26, 0.55, 0, 0.25),
    goods_b: plain(0x8f8a78, 0.6, 0, 0.25),
    goods_c: plain(0x28455a, 0.5, 0, 0.25),
    sign_drug: await sign('sign_drug'),
    sign_diner: await sign('sign_diner'),
    sign_tap: await sign('sign_tap'),
    sign_hardware: await sign('sign_hardware'),
    streaks: await decal('streaks.png', 0.85),
    grime: await decal('grime.png', 0.9),
    posters,
  };
}

export async function burlapMaterial(): Promise<MeshStandardNodeMaterial> {
  const m = await surface('ph/hessian_230', [0.3, 0.3], { tint: 0xc9bfa6, vary: 0.6, normal: 1.6 });
  const dust = smoothstep(-0.1, 0.55, mx_fractal_noise_float(positionWorld.mul(3.3), 4));
  m.colorNode = materialColor.mul(mix(vec3(0.78, 0.74, 0.7), vec3(1.12, 1.08, 1.0), dust))
    .mul(mx_fractal_noise_float(positionWorld.mul(9), 3).mul(0.25).add(1));
  return m;
}


