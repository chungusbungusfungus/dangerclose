// The film-like finish: ambient occlusion and contact shadows, glowing haze round every lamp and fire,
// bloom and halation, a little lens fringe, grade, vignette and grain. Tiers in quality.ts.
import {
  DirectionalLight, RenderPipeline, type Node, type PerspectiveCamera, type Scene, type WebGPURenderer,
} from 'three/webgpu';
import {
  atan, builtinAOContext, builtinShadowContext, float, Fn, getViewPosition, int, Loop, mix, mrt, normalView, pass,
  renderOutput, screenCoordinate, screenUV, smoothstep, uniform, vec2, vec3, vec4,
} from 'three/tsl';
import { ao } from 'three/addons/tsl/display/GTAONode.js';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import { fxaa } from 'three/addons/tsl/display/FXAANode.js';
import { sss } from 'three/addons/tsl/display/SSSNode.js';
import { lightAt, lightColourAt, lightConeAt, lightCount, updateLights } from './lights.ts';
import { film, quality } from './quality.ts';

export interface PostOptions { ao?: boolean; bloom?: number; grain?: number; vignette?: number; haze?: number }

export function createPost(renderer: WebGPURenderer, scene: Scene, camera: PerspectiveCamera, opts: PostOptions = {}) {
  const night = scene.userData.time === 'night';
  // low graphics: the scene straight to the screen, none of the passes below
  if (!quality.post) return () => { camera.updateMatrixWorld(); renderer.render(scene, camera); };
  const pipeline = new RenderPipeline(renderer);

  // A film crew's fill: at night a faint cool light from just above the lens, so faces and whoever is coming
  // at you stay readable against the fires. It travels with whichever camera is looking.
  // (one per scene: a second view of the same scene borrows it)
  let fill = scene.getObjectByName('lens-fill') as DirectionalLight | undefined;
  if (!fill) {
    fill = new DirectionalLight(0xaebfe6, night ? 0.7 : 0);
    fill.name = 'lens-fill';
    if (night) scene.add(fill, fill.target);
  }
  const lamp = fill;
  const placeFill = () => {
    camera.updateMatrixWorld();
    lamp.position.set(-0.35, 0.45, 0).applyMatrix4(camera.matrixWorld);
    lamp.target.position.set(0, 0, -3).applyMatrix4(camera.matrixWorld);
  };
  placeFill();
  const scenePass = pass(scene, camera);

  let sun: DirectionalLight | undefined;
  scene.traverse((o) => { if ((o as DirectionalLight).isDirectionalLight && o.castShadow) sun ??= o as DirectionalLight; });
  const wantAO = opts.ao !== false && quality.ao;
  if (wantAO || (quality.contactShadows && sun)) {
    const pre = pass(scene, camera);
    pre.transparent = false;
    pre.setMRT(mrt({ output: normalView }));
    let context: ReturnType<typeof builtinAOContext> | undefined;
    if (wantAO) {
      const aoPass = ao(pre.getTextureNode('depth'), pre.getTextureNode(), camera);
      aoPass.resolutionScale = 0.5;
      aoPass.radius.value = 0.34;
      aoPass.thickness.value = 0.6;
      aoPass.scale.value = 1.25;
      aoPass.samples.value = 16;
      context = builtinAOContext(aoPass.getTextureNode().sample(screenUV).r);
    }
    if (quality.contactShadows && sun) {
      // the fine shadows a shadow map misses: under helmet rims, straps, pouches, boots and rubble
      const contact = sss(pre.getTextureNode('depth'), camera, sun);
      contact.maxDistance.value = 0.07;
      contact.thickness.value = 0.012;
      contact.shadowIntensity.value = night ? 0.45 : 0.6;
      contact.quality.value = 0.8;
      context = builtinShadowContext((contact.getTextureNode() as unknown as { sample(at: typeof screenUV): Node<'vec4'> }).sample(screenUV).r, sun, context);
    }
    scenePass.contextNode = context!;
  }

  const colour = scenePass.getTextureNode();

  // lens: red and blue drift apart toward the corners, and a light sharpen brings out weave and brick
  const fromCentre = screenUV.sub(0.5);
  const texel = vec2(1 / 1920, 1 / 1080);
  const split = fromCentre.mul(fromCentre.dot(fromCentre)).mul(film.lens ? 0.006 : 0);
  const split3 = film.lens
    ? vec3(colour.sample(screenUV.sub(split)).r, colour.g, colour.sample(screenUV.add(split)).b)
    : colour.rgb;
  const around = colour.sample(screenUV.add(texel.mul(vec2(1, 0)))).rgb
    .add(colour.sample(screenUV.sub(texel.mul(vec2(1, 0)))).rgb)
    .add(colour.sample(screenUV.add(texel.mul(vec2(0, 1)))).rgb)
    .add(colour.sample(screenUV.sub(texel.mul(vec2(0, 1)))).rgb).mul(0.25);
  const detail = colour.rgb.sub(around).clamp(-0.06, 0.06);
  let hdr: Node<'vec3'> = split3.add(detail.mul(0.5)).max(0);

  // light scattered toward the eye by smoke and damp air: the closed-form integral along each view ray
  if (quality.volumetrics) {
    const depth = scenePass.getTextureNode('depth');
    const invProjection = uniform(camera.projectionMatrixInverse);
    const scatter = Fn(() => {
      const hit = getViewPosition(screenUV, depth.sample(screenUV).r, invProjection);
      const far = hit.length().min(80);
      const ray = hit.normalize();
      const sum = vec3(0).toVar();
      Loop({ start: int(0), end: lightCount, type: 'int' }, ({ i }) => {
        const l = lightAt(i);
        const cone = lightConeAt(i);
        const along = l.xyz.dot(ray);
        const off = l.xyz.dot(l.xyz).sub(along.mul(along)).max(0.6).sqrt();
        const glow = atan(far.sub(along).div(off)).sub(atan(along.negate().div(off))).div(off);
        const reach = float(1).sub(off.div(l.w.mul(0.55)).clamp(0, 1).pow2()).pow2();
        const near = ray.mul(along.clamp(0, far)).sub(l.xyz).add(cone.xyz.mul(0.9)).normalize();
        const inCone = cone.w.lessThan(-1.5).select(float(1), smoothstep(cone.w, cone.w.add(0.35), near.dot(cone.xyz)));
        sum.addAssign(lightColourAt(i).mul(glow.mul(reach).mul(inCone)));
      });
      return sum;
    })();
    hdr = hdr.add(scatter.mul(opts.haze ?? (night ? 0.00038 : 0.00006)));
  }

  if (film.bloom) {
    const glow = bloom(colour.min(14), opts.bloom ?? (night ? 0.3 : 0.14), 0.5, night ? 1.0 : 1.15);
    // halation: the widest part of the glow turns a touch orange, as on film
    hdr = hdr.add(glow.rgb.mul(film.lens ? vec3(1.08, 0.98, 0.9) : vec3(1)));
  }

  const mapped = renderOutput(vec4(hdr, 1));
  const smoothEdges = fxaa(mapped) as unknown as Node<'vec4'>;
  let graded: Node<'vec3'> = smoothEdges.rgb;
  if (quality.grade) {
    const c = graded.clamp(0, 1);
    // a gentle S curve; cool shadows and warm highlights at night, all but neutral by day so skin stays skin
    const curved = mix(c, c.mul(c).mul(vec3(3).sub(c.mul(2))), night ? 0.28 : 0.09);
    const luma = curved.dot(vec3(0.2126, 0.7152, 0.0722));
    const tone = night
      ? mix(vec3(0.94, 1.0, 1.08), vec3(1.06, 1.01, 0.92), smoothstep(0.04, 0.7, luma))
      : mix(vec3(1.0, 1.0, 0.99), vec3(1.025, 1.005, 0.965), smoothstep(0.1, 0.8, luma));
    graded = mix(vec3(luma), curved.mul(tone), night ? 0.96 : 0.99);
    // lift only the deepest shadows at night, so a face or a figure never drops to flat black
    if (night) graded = graded.add(vec3(0.010, 0.013, 0.02).mul(float(1).sub(luma).pow(6)));
  }
  if (film.vignette) graded = graded.mul(float(1).sub(smoothstep(0.38, 0.9, fromCentre.length()).mul(opts.vignette ?? 0.32)));
  if (film.grain) {
    const seed = screenCoordinate.x.mul(12.9898).add(screenCoordinate.y.mul(78.233));
    const noise = seed.sin().mul(43758.5453).fract().sub(0.5);
    const luma = graded.dot(vec3(0.2126, 0.7152, 0.0722));
    graded = graded.add(noise.mul(opts.grain ?? 0.03).mul(float(1).sub(luma.mul(0.7))));
  }
  pipeline.outputColorTransform = false;
  pipeline.outputNode = vec4(graded, 1);
  return () => {
    placeFill();
    updateLights(scene, camera);
    return pipeline.render();
  };
}
