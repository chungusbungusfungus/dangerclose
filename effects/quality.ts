// The expensive effects, by tier. Look pictures use 'ultra'; the game picks a tier to hold the speed targets
// in PLAN.md section 4.
export type Tier = 'low' | 'high' | 'ultra';

const TIERS = {
  low: { ao: false, reflections: false, shadowMap: 1024, volumetrics: false, grade: false },
  high: { ao: true, reflections: false, shadowMap: 2048, volumetrics: true, grade: true },
  ultra: { ao: true, reflections: true, shadowMap: 4096, volumetrics: true, grade: true },
};

export const quality = { ...TIERS.ultra };

export function setQuality(tier: Tier) {
  Object.assign(quality, TIERS[tier]);
}
