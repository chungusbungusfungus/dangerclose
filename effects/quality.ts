// The expensive effects, by tier. Look pictures use 'ultra'; the game picks a tier to hold the speed targets
// in PLAN.md section 4.
export type Tier = 'low' | 'high' | 'ultra';

const TIERS = {
  low: { ao: false, contactShadows: false, reflections: false, shadowMap: 1024, volumetrics: false, grade: false, softParticles: false },
  high: { ao: true, contactShadows: false, reflections: false, shadowMap: 2048, volumetrics: true, grade: true, softParticles: true },
  ultra: { ao: true, contactShadows: true, reflections: true, shadowMap: 4096, volumetrics: true, grade: true, softParticles: true },
};

export const quality = { ...TIERS.ultra };

/** The film and lens touches. Players can switch each one off (PLAN.md section 5). */
export const film = { grain: true, vignette: true, lens: true, bloom: true };

export function setQuality(tier: Tier) {
  Object.assign(quality, TIERS[tier]);
}
