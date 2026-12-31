// Plays the game by itself in your own Chrome and measures it: `npm run bench`. A window opens; leave it in
// front for about four minutes. The numbers are printed and saved to bench.json, with a picture of each run.
import { writeFileSync } from 'node:fs';
import { createServer } from 'vite';
import { chromium } from 'playwright';

const SECONDS = Number(process.argv[2]) || 75;
const server = await createServer({ server: { port: 0, hmr: false }, logLevel: 'error' });
await server.listen();
const browser = await chromium.launch({
  channel: 'chrome', headless: false,
  args: ['--force_high_performance_gpu', '--autoplay-policy=no-user-gesture-required', '--start-maximized'],
});
const results: unknown[] = [];
try {
  for (const tier of ['high', 'low']) {
    const page = await browser.newPage({ viewport: null });
    page.setDefaultTimeout(5 * 60_000);
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message));
    const started = Date.now();
    await page.goto(server.resolvedUrls!.local[0]);
    await page.getByText(tier === 'low' ? 'Play: fast graphics' : 'Play: full graphics').click();
    await page.waitForFunction(() => window.__ready || window.__error);
    const loadSeconds = (Date.now() - started) / 1000;
    await page.keyboard.press('Enter');
    await page.keyboard.press('KeyJ');
    // a simple player: face the nearest of the dead, shoot, never die
    await page.evaluate(() => {
      const times: number[] = [];
      let last = performance.now();
      const tick = (now: number) => { times.push(now - last); last = now; requestAnimationFrame(tick); };
      requestAnimationFrame(tick);
      (window as unknown as { __times: number[] }).__times = times;
      setInterval(() => {
        const g = window.__dc!.game, u = g.controlled;
        if (g.held) g.play();
        if (!u) return;
        for (const m of g.world.units) m.health = 100;
        const near = g.world.zombies.filter((z) => z.alive)
          .sort((a, b) => Math.hypot(a.x - u.x, a.z - u.z) - Math.hypot(b.x - u.x, b.z - u.z))[0];
        if (near) g.look.yaw = Math.atan2(-(near.x - u.x), -(near.z - u.z));
        g.setFiring(!!near && Math.hypot(near.x - u.x, near.z - u.z) < 25);
      }, 100);
    });
    await page.waitForTimeout(SECONDS * 1000);
    const measured = await page.evaluate(() => {
      // leave out the first five seconds
      const all = (window as unknown as { __times: number[] }).__times;
      let skipped = 0, from = 0;
      while (from < all.length && skipped < 5000) skipped += all[from++];
      const t = all.slice(from).sort((a, b) => a - b);
      const at = (q: number) => Math.round(t[Math.min(t.length - 1, Math.floor(t.length * q))]);
      return {
        averageFps: Math.round((1000 * t.length) / t.reduce((a, b) => a + b, 0)),
        medianMs: at(0.5), p95Ms: at(0.95), p99Ms: at(0.99), worstMs: at(1),
        over50ms: t.filter((v) => v > 50).length, frames: t.length,
        wave: window.__dc!.game.world.demo!.wave,
        box: document.querySelector('pre')?.textContent,
      };
    });
    await page.screenshot({ path: `bench-${tier}.png` });
    results.push({ tier, loadSeconds, ...measured, errors });
    console.log(JSON.stringify(results.at(-1), null, 1));
    await page.close();
  }
} finally {
  writeFileSync('bench.json', JSON.stringify(results, null, 1));
  await browser.close();
  await server.close();
}
