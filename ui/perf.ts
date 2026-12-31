// Frame rate. A small line always shows; J (or the backquote key) opens the full box, again to hide it all.
import type { WebGPURenderer } from 'three/webgpu';

export interface PerfSample { simMs: number; zombies: number; }

export function createPerfDisplay(renderer: WebGPURenderer, backend: string, about: () => string[] = () => []) {
  const el = document.createElement('pre');
  el.style.cssText = 'position:fixed;left:50%;transform:translateX(-50%);bottom:6px;margin:0;padding:3px 10px;background:#000b;color:#cfe;font:13px/1.4 monospace;pointer-events:none;z-index:50;white-space:pre';
  document.body.appendChild(el);
  let shown = 0;   // 0 small, 1 full, 2 none
  addEventListener('keydown', (e) => {
    if ((e.code !== 'KeyJ' && e.code !== 'Backquote') || e.repeat) return;
    shown = (shown + 1) % 3;
    el.style.display = shown === 2 ? 'none' : 'block';
    el.style.bottom = shown === 1 ? 'auto' : '6px';
    el.style.top = shown === 1 ? '8px' : 'auto';
    shownAt = 0;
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
      const fps = `${(1000 / frameMs).toFixed(0)} fps`;
      el.textContent = shown === 0 ? `${fps}   (J for details)` : [
        `${fps}   ${frameMs.toFixed(1)} ms`,
        backend,
        ...about(),
        `draw calls ${renderer.info.render.drawCalls}`,
        `triangles  ${renderer.info.render.triangles}`,
        `zombies    ${sample.zombies}`,
        `sim        ${sample.simMs.toFixed(2)} ms`,
      ].join('\n');
    },
  };
}
