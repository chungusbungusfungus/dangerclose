// The one place a renderer is made. WebGPU where the machine has it, WebGL2 where not.
import { WebGPURenderer, ACESFilmicToneMapping, PCFShadowMap, SRGBColorSpace } from 'three/webgpu';

export async function createRenderer(width: number, height: number, pixelRatio = 1, antialias = true): Promise<WebGPURenderer> {
  const forceWebGL = new URLSearchParams(location.search).has('webgl');
  // asks a two-GPU laptop for the fast one (the browser may still say no)
  const renderer = new WebGPURenderer({ antialias, forceWebGL, powerPreference: 'high-performance' });
  renderer.setPixelRatio(pixelRatio);
  renderer.setSize(width, height);
  renderer.toneMapping = ACESFilmicToneMapping;
  renderer.outputColorSpace = SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = PCFShadowMap;
  await renderer.init();
  return renderer;
}

export function backendName(renderer: WebGPURenderer): string {
  return (renderer.backend as { isWebGPUBackend?: boolean }).isWebGPUBackend ? 'WebGPU' : 'WebGL2';
}

/** The graphics chip the browser is drawing with, as far as it will say. */
export function gpuName(renderer: WebGPURenderer): string {
  const gl = (renderer.backend as { gl?: WebGL2RenderingContext }).gl ?? document.createElement('canvas').getContext('webgl2');
  const info = gl?.getExtension('WEBGL_debug_renderer_info');
  return gl && info ? String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL)).replace(/^ANGLE \(|\)$/g, '').slice(0, 60) : 'unknown GPU';
}
