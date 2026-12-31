// Shared surfaces for buildings and streets. Models carry only material names.
import {
  Color, DoubleSide, MeshPhysicalNodeMaterial, MeshStandardNodeMaterial, RepeatWrapping, SRGBColorSpace,
  Texture, TextureLoader, Vector2, type Material, type Node, type Scene,
} from 'three/webgpu';
import {
  float, materialColor, mix, mx_fractal_noise_float, mx_noise_float, normalView, normalWorld,
  positionViewDirection, positionWorld, smoothstep, texture, uniform, vec3,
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
  // rain marks and grime, heavier low down on each pane
  const dirt = smoothstep(0.1, 0.7, mx_fractal_noise_float(positionWorld.mul(1.7), 4)).mul(0.24)
    .add(smoothstep(0.2, 0.7, mx_fractal_noise_float(positionWorld.mul(vec3(9, 0.8, 9)), 3)).mul(0.14));
  m.roughnessNode = dirt.mul(0.7).add(0.02);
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
  // brickwork: soot washed down in streaks, pale salts, patches that drift warm and cool
  const wall = async (name: string, tile: [number, number], tint: number, normal = 1.3) => {
    const m = await surface(name, tile, { tint, vary: 0.4, normal });
    const p = positionWorld;
    const streak = smoothstep(0.05, 0.6, mx_fractal_noise_float(p.mul(vec3(2.4, 0.2, 2.4)), 4)).mul(0.42);
    const soot = smoothstep(0.1, 0.55, mx_fractal_noise_float(p.mul(0.55).add(17), 5)).mul(0.3);
    const salt = smoothstep(0.42, 0.75, mx_fractal_noise_float(p.mul(1.1).add(41), 5)).mul(0.14);
    const drift = mix(vec3(1.09, 0.97, 0.9), vec3(0.9, 0.98, 1.06), mx_noise_float(p.mul(0.19).add(7)).add(0.5).clamp(0, 1));
    m.colorNode = mix((m.colorNode as Node<'vec3'>).mul(drift).mul(float(1).sub(streak)).mul(float(1).sub(soot)), vec3(0.42, 0.38, 0.33), salt);
    return m;
  };
  /** Things inside a shop, with a share of bounced light so they never drop to black. */
  const stock = async (lit: boolean, colour: number, map?: string, repeat: [number, number] = [1, 1]) => {
    const m = new MeshStandardNodeMaterial({ color: colour, roughness: 0.7, side: DoubleSide });
    m.envMapIntensity = 0.1;
    if (map) m.map = await tex(map, true, repeat);
    const k = time === 'night' ? (lit ? 0.75 : 0.012) : lit ? 0.3 : 0.16;
    const pool = mx_noise_float(positionWorld.mul(1.1)).mul(0.5).add(1);
    const high = smoothstep(0, 2.8, positionWorld.y).mul(0.8).add(0.35);
    const warm = time === 'night' ? vec3(1.0, 0.72, 0.45) : vec3(1.0, 0.95, 0.88);
    m.emissiveNode = (m.map ? texture(m.map).rgb : vec3(1)).mul(materialColor.rgb).mul(warm).mul(pool).mul(high).mul(k);
    return m;
  };
  const tube = (lit: boolean) => {
    const m = plain(0xbdbab0, 0.3);
    if (lit && time === 'night') {
      m.emissive.set(0xffe2b8);
      m.emissiveIntensity = 7;
    }
    return m;
  };
  /** The far wall of an upstairs room: by night a lamp is burning in it. */
  const roomBack = async () => {
    const m = new MeshStandardNodeMaterial({ roughness: 1, side: DoubleSide });
    m.envMapIntensity = 0.04;
    m.map = await tex('rooms.jpg');
    m.color.set(time === 'night' ? 0x302820 : 0x5a544c);
    if (time === 'night') {
      m.emissiveNode = texture(m.map).rgb.mul(vec3(1.0, 0.8, 0.55)).mul(mx_noise_float(positionWorld.mul(0.6)).mul(0.6).add(1.15));
    }
    return m;
  };
  const curtainLit = async (tint: number) => {
    const m = await fabric(tint);
    if (time === 'night') m.emissiveNode = materialColor.rgb.mul(vec3(1.0, 0.6, 0.3)).mul(smoothstep(-0.5, 0.6, mx_noise_float(positionWorld.mul(1.9))).mul(0.55).add(0.1));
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
    brick: await wall('ph/red_brick_03', [1.15, 1.15], brickTint),
    brick_mixed: await wall('ph/brick_wall_001', [1.35, 1.35], brickTint),
    brick_white: await wall('ph/whitewashed_brick', [1.7, 1.7], brickTint, 1),
    brick_brown: await wall('ph/factory_brick', [1.3, 1.3], brickTint),
    brick_painted: await wall('ph/painted_worn_brick', [2.0, 2.0], new Color(brickTint).multiply(new Color(0xa79c92)).getHex(), 1.6),
    brick_old: await wall('ph/castle_brick_02_red', [1.6, 1.6], brickTint, 1.4),
    plywood: await surface('ph/weathered_brown_planks', [3.4, 3.4], { tint: 0xe8d6b4, vary: 0.5, normal: 0.5 }),
    shutter: await surface('ph/painted_metal_shutter', [1.5, 1.5], { tint: 0xb4b8b0, metal: 0.45, vary: 0.45 }),
    shutter_rust: await surface('ph/rusty_metal_shutter', [1.5, 1.5], { metal: 0.45, vary: 0.45 }),
    terracotta: plain(0x8a4a30, 0.85),
    graffiti: await decal('graffiti.png', 0.95),
    ghostsign: await decal('ghostsign.png', 1),
    scorch: await decal('scorch.png', 1),
    banner: await (async () => {
      const m = new MeshStandardNodeMaterial({ roughness: 0.95, side: DoubleSide });
      m.map = await tex('banner.jpg');
      return m;
    })(),
    room_burnt: await surface('ph/damaged_plaster', [2.2, 2.2], { tint: 0xb4a490, vary: 0.9 }),
    room_wall_lit: await stock(true, 0xb7b39c, 'ph/damaged_plaster_diff.jpg', [0.4, 0.4]),
    room_wall_dim: await stock(false, 0x9a9488, 'ph/damaged_plaster_diff.jpg', [0.4, 0.4]),
    room_floor_lit: await stock(true, 0x9a9a9a, 'floor.jpg'),
    room_floor_dim: await stock(false, 0x8a8a8a, 'floor.jpg'),
    room_shelf_lit: await stock(true, 0x6b5a46),
    room_shelf_dim: await stock(false, 0x5c4a38),
    room_goods_lit: await stock(true, 0xffffff, 'labels.jpg'),
    room_goods_dim: await stock(false, 0xd8d8d8, 'labels.jpg'),
    room_tube_lit: tube(true),
    room_tube_dim: tube(false),
    sign_laundry: await sign('sign_laundry'),
    sign_market: await sign('sign_market'),
    stone: await surface('ph/rough_concrete', [1.2, 1.2], { tint: 0x9d9b94, vary: 0.45 }),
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
    room_lit: await roomBack(),
    curtain_a_lit: await curtainLit(0x8a3f34),
    curtain_b_lit: await curtainLit(0xbfb59a),
    curtain_c_lit: await curtainLit(0x4a5a66),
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
  const m = await surface('ph/hessian_230', [0.42, 0.42], { tint: 0xc9bd94, vary: 0.6, normal: 3.6 });
  const dust = smoothstep(-0.1, 0.55, mx_fractal_noise_float(positionWorld.mul(3.3), 4));
  // shade under each belly and dirt ground into it, pale dust on top
  const up = normalWorld.y.mul(0.5).add(0.5);
  const grey = materialColor.rgb.dot(vec3(0.3, 0.55, 0.15));
  // under lamps, fire and muzzle flash a tan weave turns orange: at night the cloth itself is taken cooler
  // and greyer, so what reaches the eye still reads as burlap
  const night = uniform(0).onRenderUpdate(({ scene }) => ((scene as Scene).userData.time === 'night' ? 1 : 0));
  const cloth = mix(vec3(grey), materialColor.rgb, mix(float(0.6), float(0.3), night)).mul(mix(vec3(1), vec3(0.68, 0.84, 1.08), night));
  m.colorNode = cloth.mul(mix(float(0.55), float(1.18), smoothstep(0.1, 0.95, up)))
    .mul(mix(vec3(0.66, 0.62, 0.56), vec3(1.08, 1.04, 0.96), dust))
    .mul(mx_fractal_noise_float(positionWorld.mul(9), 3).mul(0.25).add(1));
  return m;
}


