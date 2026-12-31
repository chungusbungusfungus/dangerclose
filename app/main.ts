import { createRenderer } from './renderer.ts';
import { startGame } from './play.ts';
import { loadingScreen, titleScreen } from './loading.ts';
import { quality, setQuality, type Tier } from '../effects/quality.ts';
import { lookShots } from '../lookcheck/shots.ts';

declare global { interface Window { __ready?: boolean; __error?: string; __dc?: Awaited<ReturnType<typeof startGame>> } }

async function runShot(id: string) {
  const shot = lookShots.find((s) => s.id === id);
  if (!shot) throw new Error(`no look shot "${id}"`);
  const renderer = await createRenderer(innerWidth, innerHeight, devicePixelRatio);
  document.body.appendChild(renderer.domElement);
  const built = await shot.build(renderer, innerWidth, innerHeight);
  const draw = built.render ?? (() => renderer.render(built.scene, built.camera));
  // A few frames so shadows, textures and any temporal effect settle.
  for (let i = 0; i < 4; i++) {
    await draw();
    await new Promise((r) => requestAnimationFrame(r));
  }
}

async function main() {
  const params = new URLSearchParams(location.search);
  const shot = params.get('shot');
  if (shot === '__list') return; // tools/shots.ts reads the registry from this blank page
  if (shot) {
    await runShot(shot);
    window.__ready = true;
    return;
  }
  // the tools drive the game themselves and skip the title screen
  const manual = params.has('manual');
  const asked = params.get('quality') as Tier | null;
  const tier = asked ?? (manual ? 'high' : await titleScreen());
  const screen = loadingScreen();
  try {
    setQuality(tier);
    const renderer = await createRenderer(innerWidth, innerHeight, quality.pixelRatio, tier !== 'low');
    document.body.appendChild(renderer.domElement);
    window.__dc = await startGame(renderer, tier);
    screen.done();
    window.__ready = true;
  } catch (err) {
    screen.fail(err);
    throw err;
  }
}

main().catch((err) => {
  window.__error = String(err?.stack ?? err);
  console.error(err);
});
