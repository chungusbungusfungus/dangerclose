// The expensive effects, by tier. Look pictures use 'ultra'; the game picks a tier to hold the speed targets
// in PLAN.md section 4.
export type Tier = 'low' | 'high' | 'ultra';

// How much mesh is kept: the share of triangles on each sandbag and building (and how far a surface may move,
// in metres, to get there), a factor on the people's detail levels, and the drawing resolution. 'ultra' is
// the look pictures, so it keeps the buildings as built.
const TIERS = {
  low: { sackShare: 0.035, buildingShare: 0.25, buildingError: 0.035, people: 0.5, pixelRatio: 0.85, ao: false, contactShadows: false, reflections: false, shadowMap: 1024, volumetrics: false, grade: false, softParticles: false, post: false, peopleShadows: false, texture: 512 },
  high: { sackShare: 0.08, buildingShare: 0.5, buildingError: 0.008, people: 1, pixelRatio: 1, ao: true, contactShadows: false, reflections: false, shadowMap: 2048, volumetrics: true, grade: true, softParticles: true, post: true, peopleShadows: true, texture: 1024 },
  ultra: { sackShare: 0.4, buildingShare: 1, buildingError: 0, people: 1, pixelRatio: 1, ao: true, contactShadows: true, reflections: true, shadowMap: 4096, volumetrics: true, grade: true, softParticles: true, post: true, peopleShadows: true, texture: 8192 },
};

export const quality = { ...TIERS.ultra };

/** The film and lens touches. Players can switch each one off (PLAN.md section 5). */
export const film = { grain: true, vignette: true, lens: true, bloom: true };

export function setQuality(tier: Tier) {
  Object.assign(quality, TIERS[tier]);
}
