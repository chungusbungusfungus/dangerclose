// Film-like finish: soft contact shadows, bloom, slight vignette and grain. All can be turned off.
import { RenderPipeline, type Node, type PerspectiveCamera, type Scene, type WebGPURenderer } from 'three/webgpu';
import {
  builtinAOContext, float, mix, mrt, normalView, pass, renderOutput, screenCoordinate, screenUV, smoothstep, vec2, vec3, vec4,
} from 'three/tsl';
import { ao } from 'three/addons/tsl/display/GTAONode.js';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import { fxaa } from 'three/addons/tsl/display/FXAANode.js';
import { quality } from './quality.ts';

export interface PostOptions { ao?: boolean; bloom?: number; grain?: number; vignette?: number }

export function createPost(renderer: WebGPURenderer, scene: Scene, camera: PerspectiveCamera, opts: PostOptions = {}) {
  const pipeline = new RenderPipeline(renderer);
  const scenePass = pass(scene, camera);
  if (opts.ao !== false && quality.ao) {
    const pre = pass(scene, camera);
    pre.transparent = false;
    pre.setMRT(mrt({ output: normalView }));
    const aoPass = ao(pre.getTextureNode('depth'), pre.getTextureNode(), camera);
    aoPass.resolutionScale = 1;
    aoPass.radius.value = 0.3;
    aoPass.thickness.value = 0.5;
    aoPass.samples.value = 24;
    scenePass.contextNode = builtinAOContext(aoPass.getTextureNode().sample(screenUV).r);
  }
  const colour = scenePass.getTextureNode();
  const lit = colour.add(bloom(colour, opts.bloom ?? 0.22, 0.55, 0.9));
  const mapped = renderOutput(lit);
  const smoothEdges = fxaa(mapped) as unknown as Node<'vec4'>;
  const d = screenUV.sub(vec2(0.5)).length();
  const vignette = float(1).sub(smoothstep(0.35, 0.85, d).mul(opts.vignette ?? 0.3));
  const seed = screenCoordinate.x.mul(12.9898).add(screenCoordinate.y.mul(78.233));
  const grain = seed.sin().mul(43758.5453).fract().sub(0.5).mul(opts.grain ?? 0.025);
  pipeline.outputColorTransform = false;
  let graded: Node<'vec3'> = smoothEdges.rgb;
  if (quality.grade) {
    // film grade: a gentle S curve, cool shadows against warm highlights, a little less saturation
    const c = graded.clamp(0, 1);
    const curved = mix(c, c.mul(c).mul(vec3(3).sub(c.mul(2))), 0.3);
    const luma = curved.dot(vec3(0.2126, 0.7152, 0.0722));
    const tone = mix(vec3(0.95, 1.0, 1.07), vec3(1.06, 1.01, 0.93), smoothstep(0.05, 0.75, luma));
    graded = mix(vec3(luma), curved.mul(tone), 0.94);
  }
  pipeline.outputNode = vec4(graded.mul(vignette).add(grain), 1);
  return () => pipeline.render();
}
