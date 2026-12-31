import { describe, expect, it } from 'vitest';
import { JOINTS, createRagdoll, point, stepRagdoll, type Joint, type Point3 } from '../characters/ragdoll.ts';

const standing: Record<Joint, Point3> = {
  pelvis: [0, 0.98, 0], lHip: [0.1, 0.93, 0], rHip: [-0.1, 0.93, 0], neck: [0, 1.5, 0], lShoulder: [0.18, 1.44, 0],
  rShoulder: [-0.18, 1.44, 0], head: [0, 1.68, 0], lElbow: [0.22, 1.16, 0], rElbow: [-0.22, 1.16, 0], lHand: [0.24, 0.9, 0.05],
  rHand: [-0.24, 0.9, 0.05], lKnee: [0.11, 0.52, 0.02], rKnee: [-0.11, 0.52, 0.02], lFoot: [0.12, 0.09, 0], rFoot: [-0.12, 0.09, 0],
};
const wall = { id: 1, kind: 'barrier' as const, minX: -2, maxX: 2, minZ: -1.2, maxZ: -0.6, height: 1.1 };

describe('ragdoll', () => {
  const r = createRagdoll(standing, () => [0, 0, -2.5], () => 0, [wall]);
  for (let i = 0; i < 400 && stepRagdoll(r, 1 / 30); i++);
  it('ends up lying on the ground', () => {
    for (const j of JOINTS) {
      const [x, y, z] = point(r, j);
      expect(Number.isFinite(x + y + z)).toBe(true);
      expect(y).toBeGreaterThan(0);
    }
    expect(point(r, 'head')[1]).toBeLessThan(1.3);
    expect(point(r, 'pelvis')[1]).toBeLessThan(0.7);
  });
  it('does not end inside a wall', () => {
    for (const j of JOINTS) {
      const [, y, z] = point(r, j);
      expect(y > wall.height || z > wall.maxZ || z < wall.minZ).toBe(true);
    }
  });
  it('stops being worked out once settled', () => expect(stepRagdoll(r, 1 / 30)).toBe(false));
});
