// The one lighting rig, day and night. Every camera (overseer or first person) uses this.
import {
  DataTexture, DataUtils, DirectionalLight, EquirectangularReflectionMapping, FloatType, HalfFloatType,
  ACESFilmicToneMapping, HemisphereLight, NeutralToneMapping, Scene, Vector3, type WebGPURenderer, type DirectionalLightShadow,
} from 'three/webgpu';
import { color, float, fog, positionView, positionWorld } from 'three/tsl';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { CSMShadowNode } from 'three/addons/csm/CSMShadowNode.js';
import { quality } from './quality.ts';

export type TimeOfDay = 'day' | 'night';

export interface LightingOptions {
  /** Where shadows need to be sharp. */
  focus?: Vector3;
  /** Half width of the shadowed area in metres. */
  radius?: number;
  /** Direction toward the sun or moon. */
  sunDirection?: Vector3;
  /** How far from the camera the sun casts shadows, and where the sharp cascade ends. A game camera that
   *  moves between heights changes these and calls `cascades.updateFrustums()`. */
  reach?: { far: number; near: number };
}

// Skies are Poly Haven HDRIs (see ASSETS.md). `sunU`/`sunV` is where the sun or moon sits in the picture.
const SKY = {
  day: {
    sky: 'kloofendal_48d_partly_cloudy_puresky_2k', street: 'german_town_street_1k', sunU: 0.595, sunV: 0.233, cap: 14,
    envI: 1.3, skyI: 0.8, exposure: 1.1, sun: 0xfff2e2, sunI: 3.9, fill: 1.0, skyFill: 0xd4dae2, bounce: 0x968a7c,
    fog: 0xa9b4bd, fogDensity: 0.0032,
    // Open shade is lit by blue sky alone; a camera white-balances that away, so the light (not the
    // sky you see) is pulled most of the way to neutral, and sunlit walls throw warm light back.
    envNeutral: 0.7, bounceI: 0.9, bounceColour: 0xffd6a8, rimI: 0, rimColour: 0xffffff,
  },
  night: {
    sky: 'rogland_moonlit_night_2k', street: 'cobblestone_street_night_1k', sunU: 0.6, sunV: 0.332, cap: 5,
    envI: 0.34, skyI: 0.11, exposure: 1.12, sun: 0x8eb6da, sunI: 1.35, fill: 0.55, skyFill: 0x486f8e, bounce: 0x40342a,
    fog: 0x141c2e, fogDensity: 0.01,
    // a second cool light from behind the far side draws an edge round anyone coming at you
    envNeutral: 0.2, bounceI: 0.25, bounceColour: 0xff9a55, rimI: 0.4, rimColour: 0x74a6d8,
  },
};

/** How far from the camera the sun still casts shadows, in metres. */
const SHADOW_REACH = 60;

const skies = new Map<string, Promise<DataTexture>>();

/** An HDRI with its sun capped, so the one directional light stays in charge of hard light and shadow.
 *  `neutral` (0 to 1) pulls its colour toward grey. */
function hdri(name: string, cap: number, neutral = 0): Promise<DataTexture> {
  const key = `${name}:${neutral}`;
  let t = skies.get(key);
  if (!t) {
    const loader = new HDRLoader();
    loader.setDataType(FloatType);
    t = loader.loadAsync(`./assets/env/${name}.hdr`).then((x) => {
      const d = x.image.data as Float32Array;
      const half = new Uint16Array(d.length);
      for (let i = 0; i < d.length; i += 4) {
        const luma = 0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2];
        for (let k = 0; k < 4; k++) {
          const v = k === 3 ? d[i + k] : d[i + k] + (luma - d[i + k]) * neutral;
          half[i + k] = DataUtils.toHalfFloat(Math.min(v, cap));
        }
      }
      x.image.data = half;
      x.type = HalfFloatType;
      x.mapping = EquirectangularReflectionMapping;
      x.needsUpdate = true;
      return x;
    });
    skies.set(key, t);
  }
  return t;
}

/** A street-level panorama for window glass to reflect. */
export const streetReflection = (time: TimeOfDay) => hdri(SKY[time].street, SKY[time].cap);

export async function createLighting(scene: Scene, renderer: WebGPURenderer, time: TimeOfDay, opts: LightingOptions = {}) {
  const s = SKY[time];
  const focus = opts.focus ?? new Vector3();
  const radius = opts.radius ?? 8;
  const dir = (opts.sunDirection ?? new Vector3(0.45, 0.72, 0.55)).clone().normalize();

  // turn the sky so that its sun agrees with the shadows
  const env = await hdri(s.sky, s.cap);
  const turn = (s.sunU - 0.5) * Math.PI * 2 - Math.atan2(dir.z, dir.x);
  scene.environment = s.envNeutral ? await hdri(s.sky, s.cap, s.envNeutral) : env;
  scene.background = env;
  // the night sky photo has fat bright stars that read as snowfall unless softened
  scene.backgroundBlurriness = time === 'night' ? 0.035 : 0;
  scene.userData.time = time;
  scene.environmentRotation.set(0, turn, 0);
  scene.backgroundRotation.set(0, turn, 0);
  scene.environmentIntensity = s.envI;
  scene.backgroundIntensity = s.skyI;
  // Neutral keeps skin and camouflage their true colour by day; the filmic curve suits fire at night.
  renderer.toneMapping = time === 'day' ? NeutralToneMapping : ACESFilmicToneMapping;
  renderer.toneMappingExposure = s.exposure;

  // haze that thickens with distance and pools near the ground
  const low = positionWorld.y.max(0).mul(-0.07).exp();
  const amount = float(1).sub(positionView.z.negate().sub(8).max(0).mul(s.fogDensity).mul(low).negate().exp());
  scene.fogNode = fog(color(s.fog), amount);

  const sun = new DirectionalLight(s.sun, s.sunI);
  sun.position.copy(focus).addScaledVector(dir, 40);
  sun.target.position.copy(focus);
  sun.castShadow = true;
  // One box round the focus left a hard-edged slab on the road where it ran out: everything past it was lit.
  // Cascades follow the camera instead, fine close up and reaching down the street.
  sun.shadow.mapSize.set(quality.shadowMap / 2, quality.shadowMap / 2);
  Object.assign(sun.shadow.camera, { left: -radius, right: radius, top: radius, bottom: -radius, near: 1, far: 250 });
  const reach = opts.reach ?? { far: SHADOW_REACH, near: 9 };
  const cascades = new CSMShadowNode(sun, {
    cascades: 2, maxFar: reach.far, lightMargin: 45, mode: 'custom',
    customSplitsCallback: (_n: number, _near: number, far: number, breaks: number[]) => breaks.push(reach.near / far, 1),
  });
  cascades.fade = true;
  (sun.shadow as DirectionalLightShadow & { shadowNode?: CSMShadowNode }).shadowNode = cascades;
  sun.shadow.bias = -0.00012;
  sun.shadow.normalBias = 0.008;
  sun.shadow.radius = quality.shadowMap / 1024;
  scene.add(sun, sun.target);
  scene.add(new HemisphereLight(s.skyFill, s.bounce, s.fill));

  // unshadowed helpers: light thrown back off the street, and at night the edge light
  const helper = (colour: number, intensity: number, from: Vector3) => {
    if (!intensity) return;
    const l = new DirectionalLight(colour, intensity);
    l.position.copy(focus).addScaledVector(from.normalize(), 40);
    l.target.position.copy(focus);
    scene.add(l, l.target);
  };
  const flat = new Vector3(dir.x, 0, dir.z).normalize();
  helper(s.bounceColour, s.bounceI, flat.clone().applyAxisAngle(new Vector3(0, 1, 0), -0.9).setY(0.12));
  helper(s.rimColour, s.rimI, flat.clone().negate().setY(0.3));
  return { sun, cascades, reach };
}
