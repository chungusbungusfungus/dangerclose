// Build unreal/Proof/R1/review.html from the casting pictures and audition frames.
// Run from the repo root: node unreal/Tools/review-page.mjs
import { readFileSync, writeFileSync } from 'node:fs';
import { chromium } from 'playwright';

const W = 320, H = 360;
const dataUrl = (file) => 'data:image/png;base64,' + readFileSync(file).toString('base64');
const clips = JSON.parse(readFileSync('unreal/Saved/Audition/clips.json', 'utf8'));

const browser = await chromium.launch({ channel: 'msedge' }); // the Edge already on Windows, nothing to download
const page = await browser.newPage();

// Draw several images into one JPEG, so the page stays a single small file.
const sheet = (urls, w, h) => page.evaluate(async ({ urls, w, h }) => {
  const canvas = Object.assign(document.createElement('canvas'), { width: w * urls.length, height: h });
  const ctx = canvas.getContext('2d');
  for (const [i, url] of urls.entries()) {
    const img = new Image();
    img.src = url;
    await img.decode();
    ctx.drawImage(img, i * w, 0, w, h);
  }
  return canvas.toDataURL('image/jpeg', 0.78);
}, { urls, w, h });

for (const c of clips) {
  const files = Array.from({ length: c.frames }, (_, i) =>
    `unreal/Saved/Audition/${c.pack}__${c.name}__${String(i).padStart(2, '0')}.png`);
  c.sheet = await sheet(files.map(dataUrl), W, H);
}
const stills = [];
for (const name of ['soldier_face', 'zombie_2m', 'side']) {
  for (const time of ['day', 'night']) {
    stills.push({ label: `${name.replace('_', ' ')}, ${time}`,
      src: await sheet([dataUrl(`unreal/Proof/R1/${name}_${time}.png`)], 800, 450) });
  }
}
const bases = [];
for (const name of ['line_up', 'soldier_face', 'zombie_face']) {
  for (const time of ['day', 'night']) {
    bases.push({ label: `${name.replace('_', ' ')}, ${time}`,
      src: await sheet([dataUrl(`unreal/Proof/R1/mh_${name}_${time}.png`)], 800, 450) });
  }
}
await browser.close();

const kind = (n) => /walk/i.test(n) ? 'Walks' : /death/i.test(n) ? 'Deaths'
  : /attack|run/i.test(n) ? 'Attacks and runs (lunge candidates)' : /burst/i.test(n) ? 'Bursts (look like blast knockdowns)' : 'Hit reactions';
const groups = ['Walks', 'Attacks and runs (lunge candidates)', 'Deaths', 'Bursts (look like blast knockdowns)', 'Hit reactions'];
const card = (c) => `<figure><canvas width="${W}" height="${H}" data-n="${c.frames}" data-fps="${c.fps}" data-src="${c.sheet}"></canvas>
<figcaption><b>${c.pack}</b> ${c.name.replace(/^(anim_|A_Infected_|SK_)/, '')} · ${c.seconds}s${c.seconds > c.frames / c.fps + 0.2 ? ` (first ${Math.round(c.frames / c.fps)}s)` : ''}</figcaption></figure>`;

writeFileSync('unreal/Proof/R1/review.html', `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Danger Close R1: casting</title>
<style>
body{background:#15171a;color:#e8e6e1;font:15px/1.5 system-ui,sans-serif;margin:0 auto;max-width:1320px;padding:24px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px}
figure{margin:0}canvas,img{width:100%;height:auto;border-radius:6px}
.stills{grid-template-columns:repeat(auto-fill,minmax(420px,1fr))}
table{border-collapse:collapse}td,th{border:1px solid #3a3d42;padding:6px 10px;text-align:left;vertical-align:top}
a{color:#9cc3ff}
</style></head><body>
<h1>R1 casting: for you to decide</h1>
<p>Decide three things: the look, the zombie motion, and whether to spend money.</p>
<h2>Look (baseline)</h2>
<p>These are the <b>old free models in their rest pose</b>. The MetaHuman bases follow.</p>
<div class="grid stills">${stills.map((s) => `<figure><img src="${s.src}" alt="${s.label}"><figcaption>${s.label}</figcaption></figure>`).join('')}</div>
<h2>MetaHumans with free Fab parts</h2>
<p>Soldier: a free tactical outfit and helmet, tinted green (a rifle modelled on its back still shows). Zombie: the free "Death Walker", which arrived as a rotted head and body with <b>no clothes</b>. The two on each outer end of the line up are the MetaHumans; the two in the middle are the current free models.</p>
<div class="grid stills">${bases.map((s) => `<figure><img src="${s.src}" alt="${s.label}"><figcaption>${s.label}</figcaption></figure>`).join('')}</div>
<h2>Zombie motion</h2>
<p>Each plays on the plain mannequin (Darkania's long deaths at 6 frames a second). No pack labels any clip a lunge.</p>
${groups.map((g) => { const list = clips.filter((c) => kind(c.name) === g);
  return `<h3>${g} (${list.length})</h3><div class="grid">${list.map(card).join('')}</div>`; }).join('')}
<h2>Licences</h2>
<table><tr><th>Source</th><th>Licence</th><th>State</th></tr>
<tr><td>QuokkaVoid, Zombie Animation Pack: Standard</td><td><a href="https://www.fab.com/eula">Fab Standard</a></td><td>Auditioned</td></tr>
<tr><td>Cosindra, Infected NPC Sampler</td><td>Fab Standard</td><td>Auditioned</td></tr>
<tr><td>Gem Games, Free Zombie Animations Vol. 1</td><td>Fab Standard</td><td>Auditioned</td></tr>
<tr><td>Darkania Works, FREE Dramatic Death</td><td><a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>: we must credit the author</td><td>Auditioned</td></tr>
<tr><td>Epic Game Animation Sample (soldier motion)</td><td>Fab Standard</td><td>Downloaded, not yet tried on the soldier</td></tr>
<tr><td>MetaHuman</td><td><a href="https://www.metahuman.com/license">Unreal Engine licence</a>, free under $1M revenue</td><td>Bases built</td></tr></table>
<p><b>Credit we must ship if we use it:</b> "FREE Dramatic Death – Animation Performances for NPCs &amp; Cinematics" by Darkania Works,
<a href="https://www.fab.com/listings/5aab4fdc-7cea-4acd-b1ff-2ca3b3706c02">fab.com listing</a>, CC BY 4.0. Rendered here on the mannequin; motion unchanged.</p>
<p>Not auditioned: the Quaternius and CMU motion from the browser game.</p>
<h2>What money would buy</h2>
<p><a href="https://www.fab.com/bundles/c73acccc-507f-4768-8622-c6d9f053e7ba">Complete Zombie Animation Bundle (Fab)</a>:
listed as four packs, 153 motion-capture animations, including deaths and crawls. Price and quality not checked.
It would break the "free art only" decision. Military clothing and gear for MetaHuman soldiers is a second gap; no price research done.</p>
<script>
for (const canvas of document.querySelectorAll('canvas')) {
  const img = new Image(), ctx = canvas.getContext('2d'), n = +canvas.dataset.n;
  img.src = canvas.dataset.src;
  setInterval(() => { const i = Math.floor(performance.now() / 1000 * canvas.dataset.fps) % n;
    if (img.complete) ctx.drawImage(img, i * ${W}, 0, ${W}, ${H}, 0, 0, ${W}, ${H}); }, 50);
}
</script></body></html>`);
console.log(`review.html: ${clips.length} clips`);
