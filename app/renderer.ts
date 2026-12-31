// The one place a renderer is made. WebGPU where the machine has it, WebGL2 where not.
import { WebGPURenderer, ACESFilmicToneMapping, PCFSoftShadowMap, SRGBColorSpace } from 'three/webgpu';

export async function createRenderer(width: number, height: number, pixelRatio = 1): Promise<WebGPURenderer> {
  const forceWebGL = new URLSearchParams(location.search).has('webgl');
  const renderer = new WebGPURenderer({ antialias: true, forceWebGL });
  renderer.setPixelRatio(pixelRatio);
  renderer.setSize(width, height);
  renderer.toneMapping = ACESFilmicToneMapping;
  renderer.outputColorSpace = SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = PCFSoftShadowMap;
  await renderer.init();
  return renderer;
}

export function backendName(renderer: WebGPURenderer): string {
  return (renderer.backend as { isWebGPUBackend?: boolean }).isWebGPUBackend ? 'WebGPU' : 'WebGL2';
}
