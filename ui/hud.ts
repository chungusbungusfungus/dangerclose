// All on-screen text and buttons. Reads the game; acts only through the same Game calls as the keys.
import { WEAPONS, type OrderKind, type Unit } from '../sim/index.ts';
import type { Game } from '../app/game.ts';

const CSS = `
#hud{position:fixed;inset:0;pointer-events:none;font:15px/1.35 system-ui,sans-serif;user-select:none;z-index:10}
#hud .p{position:absolute;background:#10141bd9;padding:10px 14px;pointer-events:auto}
#hud button{font:inherit;color:inherit;background:#2a3140;border:1px solid #4a5366;padding:4px 10px;cursor:pointer}
#hud button:hover{background:#3a4356}
#hud button.on{background:#d8b64a;color:#111}
#goal{left:16px;top:16px}
#goal b{font-size:19px}
#squad{left:16px;bottom:16px;min-width:330px}
#squad .row{display:grid;grid-template-columns:120px 1fr 74px;gap:10px;align-items:center;padding:3px 6px;cursor:pointer;border:1px solid transparent}
#squad .row.on{border-color:#d8b64a}
#squad .row.dead{opacity:.45;text-decoration:line-through}
.bar{height:8px;background:#444;display:block}.bar i{display:block;height:100%;background:#f2ede1}.bar i.low{background:#ff6b4a}
#alert{left:50%;top:76px;transform:translateX(-50%);background:#e0573a!important;color:#111;font-weight:700}
#state{left:50%;top:16px;transform:translateX(-50%);font-weight:700}
#health{left:16px;bottom:16px;min-width:260px}
#ammo{right:16px;bottom:16px;font-size:18px}#ammo b{font-size:34px}
#hint{right:16px;top:16px;opacity:.75;font-size:13px;max-width:290px}
#cross{position:absolute;left:50%;top:50%;width:22px;height:22px;transform:translate(-50%,-50%);
 background:linear-gradient(#fff,#fff) center/2px 7px no-repeat,linear-gradient(#fff,#fff) center/7px 2px no-repeat;filter:drop-shadow(0 0 1px #000)}
#hurt{position:absolute;inset:0;box-shadow:inset 0 0 140px 50px #c0200f;opacity:0;transition:opacity .25s}
#menu{display:flex;flex-direction:column;gap:3px}
#screen{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;background:#0b0e13b8;pointer-events:auto;text-align:center}
#screen h1{margin:0;font-size:52px;letter-spacing:.08em;text-transform:uppercase}
#screen p{margin:0;max-width:620px}#screen button{font-size:20px;padding:10px 34px;background:#d8b64a;color:#111;font-weight:700}
.tag{position:absolute;transform:translate(-50%,-100%);background:#10141bd9;padding:2px 8px;font-weight:700;white-space:nowrap;pointer-events:auto;cursor:pointer}
.tag.on{background:#d8b64a;color:#111}.tag.bad{background:#e0573a;color:#111}
`;

const bar = (health: number) => `<span class="bar"><i class="${health < 40 ? 'low' : ''}" style="width:${health}%"></i></span>`;
const ammo = (u: Unit) => (u.reloadTicks ? 'reloading' : `${u.mag} / ${u.reserve}`);

const KEYS = 'WASD move &middot; Shift run &middot; mouse look &middot; left click fire &middot; right click aim &middot; R reload &middot; E strike &middot; V first or third person &middot; Tab next soldier &middot; F overhead &middot; P pause &middot; M sound off &middot; J frame rate';

export function createHud(game: () => Game, restart: () => void, resume: () => void = () => {}) {
  const style = document.createElement('style');
  style.textContent = CSS;
  const root = document.createElement('div');
  root.id = 'hud';
  document.head.appendChild(style);
  document.body.appendChild(root);

  const cache = new Map<string, string>();
  const make = (id: string, className = 'p') => {
    const el = document.createElement('div');
    el.id = id;
    el.className = className;
    root.appendChild(el);
    return el;
  };
  const hurt = make('hurt', '');
  const tags = make('tags', '');
  const [goal, squad, alert, state, health, ammoBox, hint, cross, menu] =
    ['goal', 'squad', 'alert', 'state', 'health', 'ammo', 'hint', 'cross', 'menu'].map((id) => make(id, id === 'cross' ? '' : 'p'));

  const set = (el: HTMLElement, html: string) => {
    if (cache.get(el.id) === html) return;
    cache.set(el.id, html);
    el.innerHTML = html;
    el.style.display = html || el === cross ? '' : 'none';
  };
  const show = (el: HTMLElement, on: boolean) => { el.style.display = on ? '' : 'none'; };

  let menuAt: { x: number; z: number } | null = null;
  const closeMenu = () => { menuAt = null; set(menu, ''); };
  closeMenu();
  const screen = make('screen', '');

  // pointerdown, not click: the panels are redrawn as numbers change.
  root.addEventListener('pointerdown', (e) => {
    const el = (e.target as HTMLElement).closest<HTMLElement>('[data-act]');
    e.stopPropagation();
    if (!el || e.button !== 0) return;
    e.preventDefault();
    const g = game();
    const { act, arg } = el.dataset;
    if (act === 'unit') g.clickUnit(Number(arg));
    if (act === 'group') g.selectGroup(Number(arg));
    if (act === 'take') g.takeControl();
    if (act === 'jump') g.keyDown('KeyT'), g.keyUp('KeyT');
    if (act === 'restart') restart();
    if (act === 'play') resume();
    if (act === 'order' && menuAt) { g.order(arg as OrderKind, menuAt.x, menuAt.z); closeMenu(); }
  });

  let lastHealth = 100;
  let lastId: number | null = null;
  let hurtUntil = 0;

  return {
    openMenu(screenX: number, screenY: number, at: { x: number; z: number }) {
      menuAt = at;
      set(menu, (['move', 'attack', 'hold', 'fallback'] as const)
        .map((k) => `<button data-act="order" data-arg="${k}">${k === 'fallback' ? 'Fall back' : k[0].toUpperCase() + k.slice(1)}</button>`).join(''));
      menu.style.left = `${Math.min(screenX, innerWidth - 130)}px`;
      menu.style.top = `${Math.min(screenY, innerHeight - 180)}px`;
    },
    closeMenu,
    /** project gives the screen position of a spot on the ground, or null if behind the camera. */
    update(project: (x: number, y: number, z: number) => { x: number; y: number } | null, locked: boolean) {
      const g = game();
      const w = g.world;
      const first = g.mode === 'first';
      const u = g.controlled;
      if (first) closeMenu();

      const zombies = w.zombies.filter((z) => z.alive).length;
      const living = (id: number) => g.members(id).filter((m) => m.alive).length;
      const d = w.demo;
      set(goal, d
        ? `<b>${d.wave ? `Wave ${d.wave}` : 'Get ready'}</b><br>${d.toSpawn || zombies ? `Dead still coming ${zombies + d.toSpawn}` : 'Next wave coming'}<br>Kills ${g.kills} &middot; Squad ${living(1)}/${g.members(1).length}`
        : `<b>Hold both intersections</b><br>Zombies left ${zombies}<br>${w.groups.map((gr) => `${gr.name} ${living(gr.id)}/${g.members(gr.id).length}`).join(' &middot; ')}`);
      set(screen, !d ? '' : !g.started
        ? `<h1>Danger Close</h1><p>Hold the crossroads. They come from all four streets, and they do not stop.</p><button data-act="play">Start (Enter)</button><p><small>${KEYS}</small></p>`
        : g.over
          ? `<h1>${g.over.name} is dead</h1><p>Wave ${g.over.wave} &middot; ${g.over.kills} kills</p><button data-act="restart">Fight again (Enter)</button>`
          : g.paused ? `<h1>Paused</h1><button data-act="play">Resume (P)</button><p><small>${KEYS}</small></p>` : '');

      set(squad, first ? '' :
        `<div>${w.groups.map((gr) => `<button class="${gr.id === g.selectedGroup ? 'on' : ''}" data-act="group" data-arg="${gr.id}">${gr.id} ${gr.name}</button>`).join(' ')}
         &nbsp;order: ${w.groups.find((gr) => gr.id === g.selectedGroup)!.order.kind}</div>` +
        g.members(g.selectedGroup).map((m) => `<div class="row ${m.id === g.selectedUnit ? 'on' : ''} ${m.alive ? '' : 'dead'}" data-act="unit" data-arg="${m.id}">
          <span>${m.name} <small>${m.role === 'gunner' ? 'MG' : m.role}</small></span>${bar(m.health)}<small>${ammo(m)}</small></div>`).join('') +
        `<button data-act="take">Take control (F)</button>`);

      const over = !living(1) && !living(2);
      const won = !zombies && !over;
      set(state, d ? (g.speed === 'paused' ? 'PAUSED (Space)' : g.speed === 'slow' ? 'SLOW (Shift+Space)' : '') : over || won
        ? `${won ? 'Horde cleared' : 'Both groups are lost'} &nbsp;<button data-act="restart">New fight (Enter)</button>`
        : g.speed === 'normal'
          ? (g.deathNotice && w.tick - g.deathNotice.tick < 150 ? `${g.deathNotice.name} is dead` : '')
          : g.speed === 'paused' ? 'PAUSED (Space)' : 'SLOW (Shift+Space)');

      set(alert, g.alert ? `${w.groups.find((gr) => gr.id === g.alert!.groupId)!.name}: we are being overrun! <button data-act="jump">T &nbsp;jump there</button>` : '');

      set(health, first && u ? `<b>${u.name}</b>, ${u.role}, ${w.groups.find((gr) => gr.id === u.groupId)!.name}<br>Health ${u.health}${bar(u.health)}${u.role === 'medic' ? `Medical supplies ${u.supplies}: stand still beside the wounded` : ''}` : '');
      set(ammoBox, first && u ? `${WEAPONS[u.role].name} &nbsp;<b>${u.mag}</b> / ${u.reserve}${u.reloadTicks ? '<br>Reloading' : u.mag === 0 ? '<br>R to reload' : ''}${g.notice && w.tick - g.notice.tick < 45 ? `<br>${g.notice.text}` : ''}` : '');
      set(hint, first
        ? `${locked ? '' : 'Click to grab the mouse, or drag / arrow keys to look.<br>'}${d ? 'Right click aim, R reload, E strike, V view, F overhead, P pause' : 'WASD move, Shift run, click fire, R reload, Tab next soldier, 1-2 other group, F leave'}`
        : d ? 'Click a soldier. Right click the ground to order the squad. F take control. WASD pan, wheel zoom. Space pause, Shift+Space slow. ` numbers'
        : 'Click a soldier or press 1-2. Right click the ground to order. F take control. WASD pan, wheel zoom. Space pause, Shift+Space slow. T answer a call. ` numbers');
      show(cross, first);

      // Red edge when the soldier you are driving gets bitten.
      if (u && u.id === lastId && u.health < lastHealth) hurtUntil = performance.now() + 250;
      lastId = u?.id ?? null;
      lastHealth = u?.health ?? 100;
      hurt.style.opacity = performance.now() < hurtUntil ? '0.8' : '0';

      set(tags, first ? '' : w.groups.map((gr) => {
        const alive = g.members(gr.id).filter((m) => m.alive);
        if (!alive.length) return '';
        const x = alive.reduce((s, m) => s + m.x, 0) / alive.length;
        const z = alive.reduce((s, m) => s + m.z, 0) / alive.length;
        const p = project(x, 3.2, z);
        if (!p) return '';
        // A group off screen keeps its label at the edge, pointing the way.
        const px = Math.min(innerWidth - 80, Math.max(80, p.x));
        const py = Math.min(innerHeight - 200, Math.max(150, p.y));
        const calling = g.alert?.groupId === gr.id;
        return `<div class="tag ${calling ? 'bad' : gr.id === g.selectedGroup ? 'on' : ''}" style="left:${Math.round(px)}px;top:${Math.round(py)}px" data-act="group" data-arg="${gr.id}">${gr.id} ${gr.name} (${alive.length})</div>`;
      }).join(''));
    },
  };
}
