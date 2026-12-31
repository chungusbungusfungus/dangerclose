// Plays the game by script, frame by frame, and saves what is on screen. Usage: npx tsx tools/clip.ts <dir> <script.mjs>
import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { createServer } from 'vite';
import { chromium, type Page } from 'playwright';

const [out, script, query = ''] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const server = await createServer({ server: { port: 0, hmr: false, watch: null }, logLevel: 'error' });
await server.listen();
const browser = await chromium.launch({ args: ['--ignore-gpu-blocklist', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
try {
  const page = await browser.newPage({ viewport: { width: 960, height: 540 } });
  page.setDefaultTimeout(20 * 60_000);
  page.on('pageerror', (e) => console.error(e.message));
  page.on('console', (m) => { if (m.type() === 'error') console.error(m.text()); });
  const started = Date.now();
  await page.goto(`${server.resolvedUrls!.local[0]}?webgl&manual${query}`);
  await page.waitForFunction(() => window.__ready || window.__error);
  const error = await page.evaluate(() => window.__error);
  if (error) throw new Error(error);
  console.log(`loaded in ${(Date.now() - started) / 1000} s`);
  const run = (await import(resolve(script))).default as (page: Page, out: string) => Promise<void>;
  await run(page, out);
} finally {
  await browser.close();
  await server.close();
}
