// Saves every look-check picture to shots/. Usage: npm run shots [-- id ...]
import { mkdirSync } from 'node:fs';
import { createServer } from 'vite';
import { chromium } from 'playwright';

// No reload or file watching: an edit elsewhere must not restart a picture halfway.
const server = await createServer({ server: { port: 0, hmr: false, watch: null }, logLevel: 'error' });
await server.listen();
const base = server.resolvedUrls!.local[0];
const browser = await chromium.launch({
  args: ['--enable-unsafe-webgpu', '--ignore-gpu-blocklist', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
});
let failed = 0;
try {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  page.setDefaultTimeout(60 * 60_000); // the software renderer is slow with a whole horde on screen
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });

  await page.goto(`${base}?shot=__list`);
  const all: string[] = await page.evaluate(async () => {
    // Served by Vite, so the browser can import the registry directly.
    const path = '/lookcheck/shots.ts';
    const mod = await import(/* @vite-ignore */ path);
    return mod.lookShots.map((s: { id: string }) => s.id);
  });
  const wanted = process.argv.slice(2).length ? process.argv.slice(2) : all;
  if (!wanted.length) console.log('No look shots registered yet.');
  // SHOTS_DIR lets agents working side by side keep their pictures apart.
  const out = process.env.SHOTS_DIR ?? 'shots';
  mkdirSync(out, { recursive: true });
  for (const id of wanted) {
    errors.length = 0;
    // WebGL2 here: the software renderer's WebGPU is not dependable.
    await page.goto(`${base}?shot=${id}&webgl`);
    await page.waitForFunction(() => window.__ready || window.__error);
    const error = await page.evaluate(() => window.__error);
    if (error || errors.length) {
      failed++;
      console.error(`FAIL ${id}: ${error ?? errors.join('\n')}`);
      continue;
    }
    await page.screenshot({ path: `${out}/${id}.png` });
    console.log(`saved ${out}/${id}.png`);
  }
} finally {
  await browser.close();
  await server.close();
}
process.exit(failed ? 1 : 0);
