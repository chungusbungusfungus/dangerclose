import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';

describe('sim/ stays headless', () => {
  it('imports nothing outside itself and uses no DOM or unseeded randomness', () => {
    for (const file of readdirSync('sim', { recursive: true, encoding: 'utf8' })) {
      if (!file.endsWith('.ts')) continue;
      const src = readFileSync(join('sim', file), 'utf8');
      for (const [, spec] of src.matchAll(/(?:from|import)\s*\(?\s*['"]([^'"]+)['"]/g)) {
        expect(spec.startsWith('./'), `${file} imports ${spec}`).toBe(true);
      }
      expect(src, file).not.toMatch(/\b(window|document|requestAnimationFrame|Math\.random|Date\.now|performance\.now)\b/);
    }
  });
});
