// The running game: browser input in, one scene out, through two cameras.
import { PerspectiveCamera, Plane, Raycaster, Vector2, Vector3, type WebGPURenderer } from 'three/webgpu';
import { Game, LOOK_SPEED } from './game.ts';
import { createWorldView } from '../view-overseer/worldView.ts';
import { createOverseerCamera, type Pose } from '../view-overseer/camera.ts';
import { shoulderCamera } from './aim.ts';
import { createViewModel, firstPersonPose } from '../view-firstperson/firstPerson.ts';
import { createHud } from '../ui/hud.ts';
import { createPerfDisplay } from '../ui/perf.ts';
import { createSound } from '../audio/sound.ts';
import { createPost } from '../effects/post.ts';
import { quality, setQuality, type Tier } from '../effects/quality.ts';
import { backendName, gpuName } from './renderer.ts';
import { simplifier } from '../buildings/simplify.ts';

const SWITCH_SECONDS = 0.7;

export async function startGame(renderer: WebGPURenderer, tier: Tier = 'high') {
  const canvas = renderer.domElement;
  const params = new URLSearchParams(location.search);
  let seed = Number(params.get('seed')) || 1;
  // ?time=night; ?manual waits for frame() calls, for recording
  const time = params.get('time') === 'night' ? 'night' : 'day';
  setQuality(tier);
  renderer.setPixelRatio(quality.pixelRatio);
  renderer.setSize(innerWidth, innerHeight);
  // the one-block demo unless the old two-squad battle is asked for
  const scenario = { demo: params.get('mode') !== 'battle' };
  let game = new Game(seed, scenario);
  const view = await createWorldView(renderer, game.world, time);
  const camera = new PerspectiveCamera(40, innerWidth / innerHeight, 1, 500);
  const overseer = createOverseerCamera();
  const viewModel = await createViewModel(camera, time);
  view.scene.add(camera);
  const render = createPost(renderer, view.scene, camera);

  // Draw everything once now, behind the loading screen. Left to the fight, each new body and effect stalls
  // a frame while its shader compiles and its textures go to the graphics chip.
  camera.position.set(0, 6, 12);
  camera.lookAt(0, 0.5, -3);
  camera.updateMatrixWorld();
  for (const level of [0, 1, 2]) {
    view.warm(level);
    viewModel.warm(true);
    render();
    await new Promise((r) => setTimeout(r, 30));
  }
  view.warm(null);
  viewModel.warm(false);

  // Browsers only let sound start after a key or a click. M mutes.
  let audio: AudioContext | null = null;
  let sound: ReturnType<typeof createSound> | null = null;
  const hear = () => {
    if (!audio) {
      try { audio = new AudioContext(); } catch { return; }
      sound = createSound(audio);
      sound.reset(game.world);
    }
  };
  for (const type of ['keydown', 'pointerdown']) addEventListener(type, hear, true);

  const restart = () => {
    game = new Game(++seed, scenario);
    game.play();
    view.reset(game.world);
    sound?.reset(game.world);
    focusSeen = -1;
    subject = null;
    switching = 1;
    if (game.mode === 'first') lock(); else unlock();
  };
  const hud = createHud(() => game, () => restart(), () => { game.play(); if (game.mode === 'first') lock(); });
  const gpu = gpuName(renderer);
  let sharpness = quality.pixelRatio;   // lowered while frames are slow
  let slow = 0, slowFor = 0;
  const perf = createPerfDisplay(renderer, backendName(renderer), () => [
    gpu, `graphics ${tier}, picture ${Math.round(sharpness * 100)}%, simplifier ${simplifier}`,
  ]);
  /** Trade sharpness for frame rate: fewer pixels while it runs under 45. It never goes back up, because
   *  every change rebuilds the screen buffers and stalls a frame. */
  const keepUp = (dt: number) => {
    slow += (dt - slow) * 0.05;
    slowFor = slow > 1 / 45 ? slowFor + dt : 0;
    const want = slowFor > 4 ? Math.max(0.6, sharpness - 0.1) : sharpness;
    if (want === sharpness) return;
    sharpness = want;
    slowFor = 0;
    renderer.setPixelRatio(sharpness);
    renderer.setSize(innerWidth, innerHeight);
  };

  let simMs = 0;
  let focusSeen = -1;
  let subject: string | null = null;   // whom we are with and how, null for overseer
  let same = false;
  let posed = false;
  let switching = 1;                   // 0..1 through a camera move
  let from: Pose | null = null;
  const mouse = { x: innerWidth / 2, y: innerHeight / 2, inside: false, dragging: false };

  const locked = () => document.pointerLockElement === canvas;
  // Pointer lock can be refused (headless, embedded pages, just after Esc). Dragging still looks around.
  const lock = () => {
    if (locked()) return;
    try { (canvas.requestPointerLock() as unknown as Promise<void> | undefined)?.catch(() => {}); } catch { /* not available */ }
  };
  const unlock = () => { if (locked()) document.exitPointerLock(); };

  const projected = new Vector3();
  const project = (x: number, y: number, z: number) => {
    projected.set(x, y, z).project(camera);
    if (projected.z > 1) return null;
    return { x: (projected.x * 0.5 + 0.5) * innerWidth, y: (-projected.y * 0.5 + 0.5) * innerHeight };
  };
  const raycaster = new Raycaster();
  const ground = new Plane(new Vector3(0, 1, 0), 0);
  const groundAt = (sx: number, sy: number) => {
    raycaster.setFromCamera(new Vector2((sx / innerWidth) * 2 - 1, -(sy / innerHeight) * 2 + 1), camera);
    return raycaster.ray.intersectPlane(ground, new Vector3());
  };
  const soldierAt = (sx: number, sy: number) => {
    let best: number | null = null;
    let bd = 26;
    for (const u of game.world.units) {
      if (!u.alive) continue;
      for (const y of [0.3, 1, 1.6]) {
        const p = project(u.x, y, u.z);
        const d = p ? Math.hypot(p.x - sx, p.y - sy) : Infinity;
        if (d < bd) { bd = d; best = u.id; }
      }
    }
    return best;
  };

  addEventListener('keydown', (e) => {
    if (e.code === 'Tab' || e.code === 'Space' || e.code.startsWith('Arrow')) e.preventDefault();
    // Browser shortcuts (Ctrl+R, Cmd+Tab) are not game keys, and their key-up often never arrives.
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.repeat) return;
    if (e.code === 'KeyM' && sound) { sound.muted = !sound.muted; return; }
    if (game.world.demo) {
      if (e.code === 'Enter' && game.over) return restart();
      if (e.code === 'Enter' && game.held) { game.play(); if (game.mode === 'first') lock(); return; }
      if (e.code === 'Escape' && game.mode === 'first') return game.pause();
    } else if (e.code === 'Enter' && (game.world.zombies.every((z) => !z.alive) || game.world.units.every((u) => !u.alive))) return restart();
    if (e.code === 'Escape') hud.closeMenu();
    const was = game.mode;
    game.keyDown(e.code, e.shiftKey);
    if (e.code === 'KeyP' && !game.held && game.mode === 'first') lock();
    if (e.code === 'KeyP' && game.paused) unlock();
    if (game.mode !== was) { mouse.inside = false; hud.closeMenu(); if (game.mode === 'first') lock(); else unlock(); }
  });
  addEventListener('keyup', (e) => game.keyUp(e.code));
  addEventListener('blur', () => { game.releaseAll(); mouse.dragging = false; });
  canvas.addEventListener('contextmenu', (e) => e.preventDefault());
  canvas.addEventListener('pointerdown', (e) => {
    if (game.mode === 'first') {
      if (game.held || game.over) return;
      mouse.dragging = true;
      if (e.button === 0) game.setFiring(true);
      if (e.button === 2) game.setAiming(true);
      lock();
      return;
    }
    hud.closeMenu();
    if (e.button === 0) {
      const id = soldierAt(e.clientX, e.clientY);
      if (id !== null) game.clickUnit(id);
    } else if (e.button === 2) {
      const p = groundAt(e.clientX, e.clientY);
      if (p) hud.openMenu(e.clientX, e.clientY, { x: p.x, z: p.z });
    }
  });
  addEventListener('pointerup', (e) => {
    mouse.dragging = false;
    if (e.button === 0) game.setFiring(false);
    if (e.button === 2) game.setAiming(false);
  });
  // Esc, or switching away, lets go of the mouse: that pauses the demo.
  document.addEventListener('pointerlockchange', () => { if (!locked() && game.mode === 'first' && !game.over) game.pause(); });
  addEventListener('pointercancel', () => { mouse.dragging = false; game.setFiring(false); game.setAiming(false); });
  addEventListener('pointermove', (e) => {
    // A second button pressed or let go while one is held arrives as a move, not a down or up.
    if (game.mode === 'first' && e.button === 0) game.setFiring((e.buttons & 1) !== 0);
    if (game.mode === 'first' && e.button === 2) game.setAiming((e.buttons & 2) !== 0);
    // Pointer lock reports no real position, and browsers can emit a still "move" at 0,0 around it,
    // which would read as the mouse resting on a screen edge. Only a real, free move counts.
    if (!locked() && (e.movementX || e.movementY) && (e.clientX || e.clientY)) Object.assign(mouse, { x: e.clientX, y: e.clientY, inside: true });
    // Some browsers report one huge jump as the pointer is grabbed.
    if ((locked() || mouse.dragging) && Math.abs(e.movementX) < 400 && Math.abs(e.movementY) < 400) {
      game.mouseLook(e.movementX, e.movementY);
    }
  });
  document.addEventListener('pointerleave', () => (mouse.inside = false));
  addEventListener('wheel', (e) => { if (game.mode === 'overseer') overseer.zoom(e.deltaY); });
  addEventListener('resize', () => {
    renderer.setSize(innerWidth, innerHeight);
    camera.aspect = innerWidth / innerHeight;
    camera.updateProjectionMatrix();
  });

  let lens = 0;
  const muzzle = new Vector3();
  const frame = (dt: number) => {
    const k = (c: string) => (game.keys.has(c) ? 1 : 0);

    if (game.mode === 'first') {
      // Arrow keys look, for when the mouse cannot be grabbed.
      const turn = (900 * dt) / (LOOK_SPEED * 400);
      game.mouseLook((k('ArrowRight') - k('ArrowLeft')) * turn * 1.0, (k('ArrowDown') - k('ArrowUp')) * turn * 0.6);
    }

    const t0 = performance.now();
    const steps = game.advance(dt);
    if (steps) simMs = (performance.now() - t0) / steps;
    if (game.mode === 'overseer') unlock();

    if (focusSeen !== game.focusRequest) {
      focusSeen = game.focusRequest;
      const living = game.members(game.selectedGroup).filter((u) => u.alive);
      if (living.length) {
        overseer.centreOn(living.reduce((s, u) => s + u.x, 0) / living.length, living.reduce((s, u) => s + u.z, 0) / living.length);
      }
    }
    if (game.mode === 'overseer') {
      const edge = (at: number, size: number) => (!mouse.inside ? 0 : at < 4 ? -1 : at > size - 5 ? 1 : 0);
      const ahead = k('KeyW') + k('ArrowUp') - k('KeyS') - k('ArrowDown') - edge(mouse.y, innerHeight);
      const side = k('KeyD') + k('ArrowRight') - k('KeyA') - k('ArrowLeft') + edge(mouse.x, innerWidth);
      overseer.pan(Math.sign(ahead), Math.sign(side), dt);
    }

    const driven = game.mode === 'first' ? game.controlled : undefined;
    const key = driven ? `${driven.id}${game.third ? ' third' : ''}` : null;
    if (key !== subject) {
      // Changing view on the same soldier is a short slide; going to another goes up and over.
      same = !!driven && !!subject && parseInt(subject, 10) === driven.id;
      subject = key;
      from = { position: camera.position.clone(), quaternion: camera.quaternion.clone(), fov: camera.fov, near: camera.near };
      // the first picture starts where it belongs
      switching = posed ? 0 : 1;
    }
    const high = overseer.pose(dt);
    // the soldier's smoothed place is updated below; the sim's own is used on the very first frame
    const third = !!driven && game.third;
    let to = high;
    if (driven) {
      const at = view.unitPosition(driven.id);
      to = firstPersonPose(at, game.look.yaw, game.look.pitch, game.aiming);
      if (third) {
        to.position.set(...shoulderCamera(game.world, at, game.look.yaw, game.look.pitch, game.aiming));
        to.fov = game.aiming ? 44 : 60;
        to.near = 0.1;
      }
    }
    switching = Math.min(1, switching + dt / (same ? 0.25 : SWITCH_SECONDS));
    const s = switching * switching * (3 - 2 * switching);
    if (switching < 1 && from) {
      camera.position.lerpVectors(from.position, to.position, s);
      // Hopping between two soldiers goes up and over, not through the buildings.
      const hop = !same && from.fov > 40 && from.near < 0.5 && driven ? Math.min(40, from.position.distanceTo(to.position)) * 0.7 : 0;
      camera.position.y += Math.sin(Math.PI * s) * hop;
      camera.quaternion.slerpQuaternions(from.quaternion, to.quaternion, s);
      camera.fov = from.fov + (to.fov - from.fov) * s;
      camera.near = Math.min(from.near, to.near);
    } else {
      camera.position.copy(to.position);
      camera.quaternion.copy(to.quaternion);
      // aiming in and out is eased
      camera.fov += (to.fov - camera.fov) * Math.min(1, dt * 14);
      camera.near = to.near;
    }
    posed = true;
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
    viewModel.update(game.world, driven && !third && switching > 0.8 ? driven : undefined, dt, game.aiming);
    camera.updateMatrixWorld(true);
    view.update(dt, {
      group: game.selectedGroup, unit: game.selectedUnit, overseer: !driven,
      // Hide your own body once the camera is nearly inside it.
      hidden: driven && !third && switching > 0.7 ? driven.id : null,
    }, camera, driven && !third && switching > 0.8 ? viewModel.muzzle(muzzle) : null);

    // Shadows and the cut-off southern blocks follow the camera up and down.
    const above = !driven || switching < 0.5;
    view.cutaway(above, !!driven && switching > 0.9);
    const { cascades, reach } = view.lighting;
    const shape = camera.fov + camera.near * 1000;
    if (cascades.camera && Math.abs(shape - lens) > 0.5) {
      lens = shape;
      Object.assign(reach, above ? { far: 130, near: 55 } : { far: 60, near: 9 });
      cascades.maxFar = reach.far;
      cascades.updateFrustums();
    }

    if (audio && sound) {
      // silent while the start, pause or death screen holds the game
      if (game.held) void audio.suspend();
      else {
        if (audio.state === 'suspended') void audio.resume();
        const at = camera.position;
        sound.update(game.world, { x: driven?.x ?? at.x, z: driven?.z ?? at.z - 8, yaw: driven ? game.look.yaw : 0 }, dt, driven);
      }
    }
    hud.update(project, locked());
    render();
    perf.frame({ simMs, zombies: game.world.zombies.filter((z) => z.alive).length });
  };
  // and one real frame from the soldier's eyes, still behind the loading screen
  frame(0);
  if (!params.has('manual')) {
    let last = performance.now();
    renderer.setAnimationLoop(() => {
      const now = performance.now();
      const dt = Math.min(0.2, (now - last) / 1000);
      last = now;
      if (!game.held) keepUp(dt);
      frame(dt);
    });
  }

  // Read by the browser checks.
  return { get game() { return game; }, info: () => ({ ...renderer.info.memory }), project, camera, frame, get switching() { return switching; } };
}
