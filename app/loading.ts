// The screens before the game: nothing heavy happens until the player asks for it, loading says what it is
// doing, and anything that goes wrong is written on the screen.
import { DefaultLoadingManager } from 'three/webgpu';
import type { Tier } from '../effects/quality.ts';

const box = () => {
  const el = document.createElement('div');
  el.style.cssText = 'position:fixed;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;text-align:center;padding:20px;background:#0b0e13;z-index:100';
  document.body.appendChild(el);
  return el;
};
const line = (into: HTMLElement, text = '', size = 16) => {
  const p = document.createElement('p');
  p.textContent = text;
  p.style.cssText = `margin:0;max-width:640px;font-size:${size}px;white-space:pre-wrap`;
  into.appendChild(p);
  return p;
};

/** Waits for the player to choose. The web copy suggests low graphics; on your own machine, full. */
export function titleScreen(): Promise<Tier> {
  const suggested = (localStorageGet('dc-graphics') as Tier | null) ?? (import.meta.env.PROD ? 'low' : 'high');
  const el = box();
  line(el, 'DANGER CLOSE', 46);
  line(el, 'Play in Chrome or Edge on a computer with a keyboard and mouse. The browser inside the Claude app can freeze.');
  line(el, 'About 130 MB loads when you press a button.', 13);
  return new Promise((resolve) => {
    for (const [tier, label] of [['low', 'Play: fast graphics'], ['high', 'Play: full graphics (needs a strong GPU)']] as const) {
      const b = document.createElement('button');
      b.textContent = label;
      b.style.cssText = `font:700 18px system-ui;padding:10px 28px;cursor:pointer;border:1px solid #4a5366;background:${tier === suggested ? '#d8b64a;color:#111' : '#2a3140;color:#f2ede1'}`;
      b.onclick = () => {
        try { localStorage.setItem('dc-graphics', tier); } catch { /* private window */ }
        el.remove();
        resolve(tier);
      };
      el.appendChild(b);
    }
  });
}

function localStorageGet(key: string): string | null {
  try { return localStorage.getItem(key); } catch { return null; }
}

export function loadingScreen() {
  const el = box();
  const head = line(el, 'Loading the street…', 24);
  const count = line(el);
  const trouble = line(el);
  trouble.style.color = '#ffb09a';
  let bytes = 0, items = '', latest = '', moved = performance.now(), failed = false;
  const show = () => { count.textContent = `${(bytes / 1e6).toFixed(0)} MB${items}\n${latest}`; };
  const watch = new PerformanceObserver((list) => {
    for (const e of list.getEntries() as PerformanceResourceTiming[]) {
      bytes += e.decodedBodySize;
      latest = e.name.startsWith('blob:') ? latest : e.name.split('/').pop()!;
      moved = performance.now();
    }
    show();
  });
  watch.observe({ type: 'resource', buffered: true });
  DefaultLoadingManager.onProgress = (_url, loaded, total) => { items = `, file ${loaded} of ${total}`; moved = performance.now(); show(); };
  DefaultLoadingManager.onError = (url) => { trouble.textContent = `Could not load ${url.split('/').pop()}`; };
  const fail = (err: unknown) => {
    if (failed) return;
    failed = true;
    head.textContent = 'The game could not start';
    trouble.textContent = `${String((err as Error)?.message ?? err)}\n\nReload the page. If it happens again, send a screenshot of this.`;
  };
  const rejected = (e: PromiseRejectionEvent) => { trouble.textContent = String(e.reason?.message ?? e.reason); };
  addEventListener('unhandledrejection', rejected);
  const clock = setInterval(() => {
    const still = Math.round((performance.now() - moved) / 1000);
    if (!failed && still > 30) trouble.textContent = `Nothing has arrived for ${still} s. A slow connection, or the graphics chip is still busy. Reload if it does not move.`;
  }, 1000);
  return {
    fail,
    done() {
      clearInterval(clock);
      watch.disconnect();
      removeEventListener('unhandledrejection', rejected);
      el.remove();
    },
  };
}
