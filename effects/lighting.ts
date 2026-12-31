// The one lighting rig, day and night. Every camera (overseer or first person) uses this.
import {
  DataTexture, DataUtils, DirectionalLight, EquirectangularReflectionMapping, FloatType, HalfFloatType,
  HemisphereLight, Scene, Vector3, type WebGPURenderer,
} from 'three/webgpu';
import { color, float, fog, positionView, positionWorld } from 'three/tsl';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { quality } from './quality.ts';

export type TimeOfDay = 'day' | 'night';

export interface LightingOptions {
  /** Where shadows need to be sharp. */
  focus?: Vector3;
  /** Half width of the shadowed area in metres. */
  radius?: number;
  /** Direction toward the sun or moon. */
  sunDirection?: Vector3;
}

// Skies are Poly Haven HDRIs (see ASSETS.md). `sunU`/`sunV` is where the sun or moon sits in the picture.
const SKY = {
  day: {
    sky: 'kloofendal_48d_partly_cloudy_puresky_2k', street: 'german_town_street_1k', sunU: 0.595, sunV: 0.233, cap: 14,
    envI: 0.8, skyI: 0.75, exposure: 0.92, sun: 0xffedd2, sunI: 3.6, fill: 0.35, skyFill: 0xc4d0e0, bounce: 0x9a8266,
    fog: 0x9fb0c0, fogDensity: 0.0035,
  },
  night: {
    sky: 'rogland_moonlit_night_2k', street: 'cobblestone_street_night_1k', sunU: 0.6, sunV: 0.332, cap: 5,
    envI: 0.3, skyI: 0.11, exposure: 1.25, sun: 0x8fabe6, sunI: 1.3, fill: 0.55, skyFill: 0x5c70a4, bounce: 0x3a2e28,
    fog: 0x141c2e, fogDensity: 0.011,
  },
};

const skies = new Map<string, Promise<DataTexture>>();

/** An HDRI with its sun capped, so the one directional light stays in charge of hard light and shadow. */
function hdri(name: string, cap: number): Promise<DataTexture> {
  let t = skies.get(name);
  if (!t) {
    const loader = new HDRLoader();
    loader.setDataType(FloatType);
    t = loader.loadAsync(`./assets/env/${name}.hdr`).then((x) => {
      const d = x.image.data as Float32Array;
      const half = new Uint16Array(d.length);
      for (let i = 0; i < d.length; i++) half[i] = DataUtils.toHalfFloat(Math.min(d[i], cap));
      x.image.data = half;
      x.type = HalfFloatType;
      x.mapping = EquirectangularReflectionMapping;
      x.needsUpdate = true;
      return x;
    });
    skies.set(name, t);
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
  scene.environment = scene.background = env;
  scene.environmentRotation.set(0, turn, 0);
  scene.backgroundRotation.set(0, turn, 0);
  scene.environmentIntensity = s.envI;
  scene.backgroundIntensity = s.skyI;
  renderer.toneMappingExposure = s.exposure;

  // haze that thickens with distance and pools near the ground
  const low = positionWorld.y.max(0).mul(-0.07).exp();
  const amount = float(1).sub(positionView.z.negate().sub(8).max(0).mul(s.fogDensity).mul(low).negate().exp());
  scene.fogNode = fog(color(s.fog), amount);

  const sun = new DirectionalLight(s.sun, s.sunI);
  sun.position.copy(focus).addScaledVector(dir, 40);
  sun.target.position.copy(focus);
  sun.castShadow = true;
  sun.shadow.mapSize.set(quality.shadowMap, quality.shadowMap);
  Object.assign(sun.shadow.camera, { left: -radius, right: radius, top: radius, bottom: -radius, near: 1, far: 90 });
  sun.shadow.bias = -0.00012;
  sun.shadow.normalBias = 0.008;
  sun.shadow.radius = quality.shadowMap / 1024;
  scene.add(sun, sun.target);
  scene.add(new HemisphereLight(s.skyFill, s.bounce, s.fill));
  return { sun };
}
