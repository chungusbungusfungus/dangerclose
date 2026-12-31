// All sound, made from noise and oscillators as it is needed: no recordings. Reads the sim, never changes it.
import { WEAPONS, type SimEvent, type Unit, type World } from '../sim/index.ts';

/** Where the listener is and which way they face (yaw 0 looks -z, as in the sim). */
export interface Ear { x: number; z: number; yaw: number }

const MAX_VOICES = 28;

export function createSound(ctx: BaseAudioContext) {
  const out = ctx.createDynamicsCompressor();
  const master = ctx.createGain();
  master.gain.value = 0.9;
  out.connect(master).connect(ctx.destination);

  const noise = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate);
  const samples = noise.getChannelData(0);
  for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1;

  let voices = 0;
  /** Somewhere to plug a sound in: quieter and duller with distance, panned by bearing. */
  const place = (ear: Ear, x: number, z: number) => {
    const dx = x - ear.x, dz = z - ear.z, d = Math.hypot(dx, dz);
    const gain = ctx.createGain();
    gain.gain.value = 1 / (1 + d / 9);
    const dull = ctx.createBiquadFilter();
    dull.type = 'lowpass';
    dull.frequency.value = 18000 / (1 + d / 10);
    const pan = ctx.createStereoPanner();
    const right = dx * Math.cos(ear.yaw) - dz * Math.sin(ear.yaw);
    pan.pan.value = d < 0.5 ? 0 : (right / d) * Math.min(1, d / 4) * 0.85;
    gain.connect(dull).connect(pan).connect(out);
    return gain;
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

  const gunshot = (into: AudioNode) => {
    burst(into, 'lowpass', 9000, 700, 0.9, 0.16);
    tone(into, 'sine', 160, 45, 0.8, 0.13);
    burst(into, 'highpass', 3000, 2000, 0.35, 0.04);
    // the street throwing it back
    burst(into, 'lowpass', 1100, 250, 0.16, 0.7, 0.07, 0.04);
  };
  const click = (into: AudioNode, delay: number, pitch: number, loud: number) => {
    burst(into, 'bandpass', pitch, pitch * 0.8, loud, 0.035, delay);
    tone(into, 'triangle', pitch * 0.5, pitch * 0.3, loud * 0.4, 0.025, delay);
  };
  /** A dead voice: a rough low note through two mouth-like resonances. */
  const groan = (into: AudioNode, pitch: number, length: number, loud: number) => {
    const at = ctx.currentTime;
    const o = ctx.createOscillator();
    o.type = 'sawtooth';
    o.frequency.setValueAtTime(pitch, at);
    o.frequency.linearRampToValueAtTime(pitch * (1.05 + Math.random() * 0.2), at + length * 0.4);
    o.frequency.linearRampToValueAtTime(pitch * 0.7, at + length);
    const shake = ctx.createOscillator(), depth = ctx.createGain();
    shake.frequency.value = 18 + Math.random() * 14;
    depth.gain.value = pitch * 0.09;
    shake.connect(depth).connect(o.frequency);
    const body = env(into, at, loud, length * 0.25, length);
    for (const [f, q] of [[380 + Math.random() * 220, 6], [900 + Math.random() * 400, 9]]) {
      const mouth = ctx.createBiquadFilter();
      mouth.type = 'bandpass';
      mouth.frequency.value = f;
      mouth.Q.value = q;
      o.connect(mouth).connect(body);
    }
    count(o);
    for (const s of [o, shake]) { s.start(at); s.stop(at + length + 0.02); }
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
  windGain.gain.value = 0.11;
  wind.connect(low).connect(windGain).connect(out);
  wind.start();
  gust.start();

  let seen = new WeakSet<SimEvent>();
  let nextGroan = 1.5;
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
          if (own || voices < MAX_VOICES) gunshot(place(ear, own ? ear.x : e.from[0], own ? ear.z : e.from[2]));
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
          groan(into, z ? 95 : 160, 0.45, 2.4);
          // the body meeting the road
          burst(into, 'lowpass', 500, 90, 0.8, 0.18, 0.45 + Math.random() * 0.2);
        } else if (e.type === 'bite') {
          const u = world.units.find((m) => m.id === e.id);
          if (u && voices < MAX_VOICES) burst(place(ear, u.x, u.z), 'bandpass', 1100, 300, 0.9, 0.16);
        }
      }

      // the groaning of whoever is close
      nextGroan -= dt;
      if (nextGroan <= 0) {
        const near = world.zombies.filter((z) => z.alive && Math.hypot(z.x - ear.x, z.z - ear.z) < 30);
        nextGroan = near.length ? 0.35 + (Math.random() * 3) / Math.sqrt(near.length) : 0.5;
        const z = near[Math.floor(Math.random() * near.length)];
        if (z && voices < MAX_VOICES) groan(place(ear, z.x, z.z), 65 + (z.id % 7) * 11, 0.7 + Math.random() * 0.9, 2.4);
      }

      const own = place.bind(null, ear, ear.x, ear.z);
      if (driven && driven.id === who) {
        // magazine out, dropped, in, slapped home: timed with the hands (characters/reload.ts)
        const p = driven.reloadTicks ? 1 - driven.reloadTicks / WEAPONS[driven.role].reloadTicks : 0;
        for (const [at, pitch, loud] of [[0.2, 2600, 0.5], [0.34, 1500, 0.4], [0.73, 1800, 0.7], [0.8, 3200, 0.8]]) {
          if (reloading < at && p >= at) click(own(), 0, pitch, loud);
        }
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
