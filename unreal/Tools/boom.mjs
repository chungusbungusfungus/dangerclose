// Makes public/assets/audio/boom.wav, our own explosion sound: a thump under fading, muffled noise.
import { writeFileSync } from 'node:fs'
const rate = 44100, count = Math.floor(rate * 2.2), data = Buffer.alloc(44 + count * 2)
let seed = 7, low = 0, lower = 0
const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647) * 2 - 1
for (let i = 0; i < count; i++) {
  const t = i / rate
  low += (random() - low) * Math.max(0.015, 0.5 * Math.exp(-t * 6)) // the crack dulls into a rumble
  lower += (low - lower) * 0.2
  const thump = Math.sin(2 * Math.PI * (55 * t - 9 * t * t)) * Math.exp(-t * 3.5)
  const value = Math.tanh((lower * 3.2 * Math.exp(-t * 2.1) + thump * 0.9) * 1.6) * Math.min(1, t * 400)
  data.writeInt16LE(Math.round(value * 30000), 44 + i * 2)
}
data.write('RIFF', 0); data.writeUInt32LE(36 + count * 2, 4); data.write('WAVEfmt ', 8)
data.writeUInt32LE(16, 16); data.writeUInt16LE(1, 20); data.writeUInt16LE(1, 22); data.writeUInt32LE(rate, 24)
data.writeUInt32LE(rate * 2, 28); data.writeUInt16LE(2, 32); data.writeUInt16LE(16, 34)
data.write('data', 36); data.writeUInt32LE(count * 2, 40)
writeFileSync(new URL('../../public/assets/audio/boom.wav', import.meta.url), data)
