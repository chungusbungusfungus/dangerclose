// The seven fixed cameras from PLAN.md section 5. Lane A supplies the scenes.
import type { PerspectiveCamera, Scene, WebGPURenderer } from 'three/webgpu';

export interface LookShot {
  id: string;           // also the file name in shots/
  title: string;
  /** Build a still scene. May load assets; the screenshot waits for it. */
  build(renderer: WebGPURenderer, width: number, height: number): Promise<{
    scene: Scene;
    camera: PerspectiveCamera;
    /** Optional custom render, e.g. post-processing. Default: renderer.render. */
    render?: () => void | Promise<void>;
  }>;
}
