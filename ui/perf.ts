// Performance display. Toggle with the backquote key (`).
import type { WebGPURenderer } from 'three/webgpu';

export interface PerfSample { simMs: number; zombies: number; }

export function createPerfDisplay(renderer: WebGPURenderer, backend: string) {
  const el = document.createElement('pre');
  el.style.cssText = 'position:fixed;right:8px;top:96px;margin:0;padding:8px 10px;background:#000b;color:#cfe;font:12px/1.4 monospace;pointer-events:none;z-index:50;display:none';
  document.body.appendChild(el);
  addEventListener('keydown', (e) => {
    if (e.code === 'Backquote') el.style.display = el.style.display === 'none' ? 'block' : 'none';
  });
  let last = performance.now();
  let frameMs = 16.7;
  let shownAt = 0;
  return {
    /** Call once after each rendered frame. */
    frame(sample: PerfSample) {
      const now = performance.now();
      frameMs += (now - last - frameMs) * 0.1;
      last = now;
      if (now - shownAt < 250) return;
      shownAt = now;
      el.textContent = [
        `${backend}`,
        `frame      ${frameMs.toFixed(1)} ms (${(1000 / frameMs).toFixed(0)} fps)`,
        `draw calls ${renderer.info.render.drawCalls}`,
        `triangles  ${renderer.info.render.triangles}`,
        `zombies    ${sample.zombies}`,
        `sim        ${sample.simMs.toFixed(2)} ms`,
      ].join('\n');
    },
  };
}
