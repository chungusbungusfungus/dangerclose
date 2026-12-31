// Gunfire, the dead and the reload are CC0 recordings (public/assets/audio, see ASSETS.md); impacts, steps and
// wind are made from noise as needed. Reads the sim, never changes it.
import { WEAPONS, type SimEvent, type Unit, type World } from '../sim/index.ts';

/** Where the listener is and which way they face (yaw 0 looks -z, as in the sim). */
export interface Ear { x: number; z: number; yaw: number }

const MAX_VOICES = 28;

export function createSound(ctx: BaseAudioContext) {
  const out = ctx.createDynamicsCompressor();
  const master = ctx.createGain();
  master.gain.value = 0.9;
  ctx.listener.positionX?.setValueAtTime(0, 0);
  out.connect(master).connect(ctx.destination);

  const noise = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate);
  const samples = noise.getChannelData(0);
  for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1;

  let voices = 0;

  // the street itself: walls on both sides throw everything back, later and duller
  const echo = ctx.createBuffer(2, Math.floor(ctx.sampleRate * 1.8), ctx.sampleRate);
  for (let side = 0; side < 2; side++) {
    const tail = echo.getChannelData(side);
    let smooth = 0;
    for (let i = 0; i < tail.length; i++) {
      const t = i / ctx.sampleRate;
      smooth += (Math.random() * 2 - 1 - smooth) * 0.25;
      tail[i] = t < 0.02 ? 0 : smooth * Math.exp(-t / 0.35);
    }
    // the first slaps off the nearest fronts
    for (const [at, loud] of [[0.031, 0.5], [0.057, 0.35], [0.094, 0.3], [0.16, 0.2]]) tail[Math.floor((at + side * 0.007) * ctx.sampleRate)] += loud;
  }
  const street = ctx.createConvolver();
  street.buffer = echo;
  street.connect(out);

  /**
   * Somewhere to plug a sound in. Further off it is quieter, duller and more echo than voice, and it comes
   * from its own side (HRTF, so headphones tell front from back).
   */
  const place = (ear: Ear, x: number, z: number) => {
    const dx = x - ear.x, dz = z - ear.z, d = Math.hypot(dx, dz);
    const input = ctx.createGain();
    // one's own sounds are simply there
    if (d < 0.5) {
      input.connect(out);
      const back = ctx.createGain();
      back.gain.value = 0.12;
      input.connect(back).connect(street);
      return input;
    }
    const right = dx * Math.cos(ear.yaw) - dz * Math.sin(ear.yaw);
    const ahead = -(dx * Math.sin(ear.yaw) + dz * Math.cos(ear.yaw));
    const air = ctx.createBiquadFilter();
    air.type = 'lowpass';
    // the air takes the top off, and so does your own head from behind
    air.frequency.value = (16000 / (1 + (d / 6) ** 1.5)) * (ahead < 0 ? 0.6 : 1) + 250;
    const direct = ctx.createGain();
    direct.gain.value = Math.min(1, (3 / (2 + d)) ** 1.4);
    const pan = ctx.createPanner();
    pan.panningModel = 'HRTF';
    pan.rolloffFactor = 0;
    pan.positionX.value = right / d;
    pan.positionZ.value = -ahead / d;
    input.connect(air).connect(direct).connect(pan).connect(out);
    // the echo falls away far more slowly than the sound itself
    const wet = ctx.createGain();
    wet.gain.value = 1.1 / (4 + d);
    air.connect(wet).connect(street);
    return input;
  };

  const env = (into: AudioNode, at: number, peak: number, attack: number, length: number) => {
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, at);
    g.gain.exponentialRampToValueAtTime(peak, at + attack);
    g.gain.exponentialRampToValueAtTime(0.0001, at + length);
    g.connect(into);
    return g;
  };
  const count = (source: AudioScheduledSourceNode) => {
    voices++;
    source.onended = () => { voices--; };
  };

  /** A filtered burst of noise, the filter sliding from `from` to `to` Hz. */
  const burst = (into: AudioNode, type: BiquadFilterType, from: number, to: number, peak: number, length: number, delay = 0, attack = 0.002) => {
    const at = ctx.currentTime + delay;
    const source = ctx.createBufferSource();
    source.buffer = noise;
    const filter = ctx.createBiquadFilter();
    filter.type = type;
    filter.frequency.setValueAtTime(from, at);
    filter.frequency.exponentialRampToValueAtTime(to, at + length);
    source.connect(filter).connect(env(into, at, peak, attack, length));
    count(source);
    source.start(at, Math.random());
    source.stop(at + length + 0.02);
  };
  const tone = (into: AudioNode, type: OscillatorType, from: number, to: number, peak: number, length: number, delay = 0, attack = 0.005) => {
    const at = ctx.currentTime + delay;
    const o = ctx.createOscillator();
    o.type = type;
    o.frequency.setValueAtTime(from, at);
    o.frequency.exponentialRampToValueAtTime(to, at + length);
    o.connect(env(into, at, peak, attack, length));
    count(o);
    o.start(at);
    o.stop(at + length + 0.02);
  };

  // the recordings arrive while the game starts; until one has, its sound is simply missing
  const sets = { rifle: 4, mg: 4, moan: 11, growl: 8, reload: 1, clip: 1 };
  const clips: Record<string, AudioBuffer[]> = {};
  for (const [name, many] of Object.entries(sets)) {
    clips[name] = [];
    for (let i = 1; i <= many; i++) {
      const file = many > 1 ? `${name}${i}` : name;
      fetch(`./assets/audio/${file}.mp3`)
        .then((r) => r.arrayBuffer())
        .then((data) => ctx.decodeAudioData(data))
        .then((buffer) => clips[name].push(buffer))
        .catch((error) => console.warn(`sound ${file}`, error));
    }
  }
  const lastPick: Record<string, number> = {};
  /** One of a set, never the same twice running, a little higher or lower each time. */
  const sample = (into: AudioNode, name: string, loud: number, rate = 1, spread = 0.08, delay = 0, from = 0, length?: number) => {
    const set = clips[name];
    if (!set.length) return;
    let i = Math.floor(Math.random() * set.length);
    if (i === lastPick[name]) i = (i + 1) % set.length;
    lastPick[name] = i;
    const source = ctx.createBufferSource();
    source.buffer = set[i];
    source.playbackRate.value = rate * (1 + (Math.random() - 0.5) * spread);
    const gain = ctx.createGain();
    gain.gain.value = loud;
    source.connect(gain).connect(into);
    count(source);
    source.start(ctx.currentTime + delay, from, length);
  };

  // wind down the street, for as long as the game runs
  const wind = ctx.createBufferSource();
  wind.buffer = noise;
  wind.loop = true;
  const low = ctx.createBiquadFilter();
  low.type = 'lowpass';
  low.frequency.value = 320;
  const gust = ctx.createOscillator(), gustDepth = ctx.createGain();
  gust.frequency.value = 0.11;
  gustDepth.gain.value = 170;
  gust.connect(gustDepth).connect(low.frequency);
  const windGain = ctx.createGain();
  windGain.gain.value = 0.07;
  wind.connect(low).connect(windGain).connect(out);
  wind.start();
  gust.start();

  let seen = new WeakSet<SimEvent>();
  let nextGroan = 1.5;
  let groaning = 0;
  let reloading = 0, health = 100, walked = 0, who = -1;
  let last: { x: number; z: number } | null = null;

  return {
    set muted(on: boolean) { master.gain.value = on ? 0 : 0.9; },
    get muted() { return master.gain.value === 0; },
    /** Forget what has happened, for a new game. */
    reset(world: World) {
      seen = new WeakSet(world.events);
      who = -1;
    },
    update(world: World, ear: Ear, dt: number, driven: Unit | undefined) {
      for (const e of world.events) {
        if (seen.has(e)) continue;
        seen.add(e);
        if (e.type === 'shot') {
          const own = e.by === driven?.id;
          // one's own gun is always heard
          const gun = world.units.find((m) => m.id === e.by)?.role === 'gunner' ? 'mg' : 'rifle';
          if (own || voices < MAX_VOICES) sample(place(ear, own ? ear.x : e.from[0], own ? ear.z : e.from[2]), gun, own ? 0.9 : 0.7, 1, 0.06);
          if (e.hit.kind !== 'none' && voices < MAX_VOICES) {
            const into = place(ear, e.to[0], e.to[2]);
            if (e.hit.kind === 'zombie' || e.hit.kind === 'unit') burst(into, 'bandpass', 700, 220, 0.9, 0.09, 0.02);
            else burst(into, 'bandpass', 3800, 1800, 0.35, 0.07, 0.02);
          }
        } else if (e.type === 'melee') {
          const u = world.units.find((m) => m.id === e.by);
          if (!u) continue;
          const into = place(ear, u.x, u.z);
          burst(into, 'bandpass', 500, 1800, 0.35, 0.18, 0, 0.08);
          if (e.hit) { burst(into, 'lowpass', 900, 150, 1, 0.14, 0.12); tone(into, 'sine', 120, 50, 0.7, 0.12, 0.12); }
        } else if (e.type === 'death') {
          const z = world.zombies.find((m) => m.id === e.id);
          const at = z ?? world.units.find((m) => m.id === e.id);
          if (!at || voices >= MAX_VOICES) continue;
          const into = place(ear, at.x, at.z);
          sample(into, 'growl', 0.6, z ? 0.85 : 1.15);
          // the body meeting the road
          burst(into, 'lowpass', 500, 90, 0.8, 0.18, 0.45 + Math.random() * 0.2);
        } else if (e.type === 'bite') {
          const u = world.units.find((m) => m.id === e.id);
          if (u && voices < MAX_VOICES) {
            const into = place(ear, u.x, u.z);
            sample(into, 'growl', 0.7, 1);
            burst(into, 'bandpass', 1100, 300, 0.9, 0.16);
          }
        }
      }

      // the groaning of whoever is close
      nextGroan -= dt;
      if (nextGroan <= 0) {
        const near = world.zombies.filter((z) => z.alive && Math.hypot(z.x - ear.x, z.z - ear.z) < 30);
        nextGroan = near.length ? 1.1 + (Math.random() * 3.5) / Math.sqrt(near.length) : 0.5;
        const z = near[Math.floor(Math.random() * near.length)];
        // each throat has its own pitch
        if (z && voices < MAX_VOICES && groaning < 3) {
          groaning++;
          setTimeout(() => groaning--, 1800);
          sample(place(ear, z.x, z.z), 'moan', 0.9, 0.82 + (z.id % 7) * 0.045, 0.06);
        }
      }

      const own = place.bind(null, ear, ear.x, ear.z);
      if (driven && driven.id === who) {
        // the magazine out, then in and the bolt home: timed with the hands (characters/reload.ts)
        const p = driven.reloadTicks ? 1 - driven.reloadTicks / WEAPONS[driven.role].reloadTicks : 0;
        if (reloading < 0.2 && p >= 0.2) sample(own(), 'reload', 0.9, 1, 0, 0, 0.15, 0.4);
        if (reloading < 0.45 && p >= 0.45) sample(own(), 'clip', 0.45, 0.8, 0);
        if (reloading < 0.68 && p >= 0.68) sample(own(), 'reload', 1, 1, 0, 0, 0.92, 0.6);
        reloading = p;
        if (driven.health < health) tone(own(), 'sawtooth', 170, 95, 0.3, 0.28);
        if (last) walked += Math.hypot(driven.x - last.x, driven.z - last.z);
        if (walked > 1.5) { walked = 0; burst(own(), 'lowpass', 700, 180, 0.3, 0.07); }
      } else reloading = walked = 0;
      who = driven?.id ?? -1;
      health = driven?.health ?? 100;
      last = driven ? { x: driven.x, z: driven.z } : null;
    },
  };
}
