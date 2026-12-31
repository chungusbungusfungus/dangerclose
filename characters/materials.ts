// What each surface on a person does with light: skin that lets a little through at the ears and nose, wet
// eyes, fuzz on cloth, worn metal and plastic, and a soft fill and edge light that keep a face readable.
// Every character shares these, so both views of the battle see the same people.
import {
  AdditiveBlending, BufferAttribute, Color, MeshPhysicalNodeMaterial, MeshSSSNodeMaterial,
  MeshStandardMaterial, type Node, type Scene, SkinnedMesh, Vector3,
} from 'three/webgpu';
import {
  attribute, float, materialColor, materialRoughness, mix, mx_noise_float, normalView, positionGeometry,
  positionView, positionViewDirection, smoothstep, uniform, vec3, vec4,
} from 'three/tsl';

/** 0 by day, 1 by night, read from whichever scene is being drawn. */
const night = uniform(0).onRenderUpdate(({ scene }) => ((scene as Scene).userData.time === 'night' ? 1 : 0));

// Directions as the camera sees them: the fill comes from just above the lens, the edge light from behind.
const KEY = vec3(...new Vector3(-0.45, 0.45, 0.77).normalize().toArray());
// the pin of light in an eye sits nearer the lens, or the upper lid hides it
const GLINT = vec3(...new Vector3(-0.22, 0.2, 0.95).normalize().toArray());
const EDGE = vec3(...new Vector3(0.75, 0.55, -0.35).normalize().toArray());

/** Added on top of the scene's lights. `fill` lifts the shaded side of the albedo; `rim` draws the outline. */
function readable(albedo: Node<'vec3'>, fill: number, rim: number): Node<'vec3'> {
  const soft = normalView.dot(KEY).mul(0.6).add(0.4).clamp(0, 1);
  const graze = float(1).sub(normalView.dot(positionViewDirection).clamp(0, 1)).pow(3);
  const side = normalView.dot(EDGE).mul(0.7).add(0.3).clamp(0, 1);
  const fillColour = mix(vec3(1.0, 0.95, 0.9), vec3(0.62, 0.72, 0.95), night);
  const rimColour = mix(vec3(1.0, 0.93, 0.82), vec3(0.3, 0.52, 0.9), night);
  const fillAmount = mix(float(fill), float(fill * 0.32), night);
  const rimAmount = mix(float(rim), float(rim * 1.4), night);
  return albedo.mul(fillColour).mul(soft).mul(fillAmount)
    .add(rimColour.mul(albedo.mul(0.7).add(0.06)).mul(graze.mul(side)).mul(rimAmount));
}

/** Fine grain in the surface, fading out before it could shimmer. -1 to 1. */
function grain(perMetre: number): Node<'float'> {
  const near = float(1).sub(smoothstep(1.5, 5, positionView.z.negate()));
  return mx_noise_float(positionGeometry.mul(perMetre)).mul(near);
}

/** Street dust that settles on whatever is near the ground (positions are the rest pose, feet at 0). */
const dust = () => float(1).sub(smoothstep(0.03, 0.5, positionGeometry.y))
  .mul(mx_noise_float(positionGeometry.mul(23)).mul(0.5).add(0.6)).clamp(0, 0.45);

/** How thin the flesh is at each vertex of a body: ears and the end of the nose glow when lit from behind. */
function addThinness(mesh: SkinnedMesh) {
  const g = mesh.geometry;
  if (g.getAttribute('thin')) return;
  const p = g.getAttribute('position'), joints = g.getAttribute('skinIndex'), weights = g.getAttribute('skinWeight');
  const head = mesh.skeleton.bones.findIndex((b) => /Head$/.test(b.name));
  const nose = new Vector3(0, 0, -Infinity), v = new Vector3();
  for (let i = 0; i < p.count; i++) {
    let w = 0;
    for (let k = 0; k < 4; k++) if (joints.getComponent(i, k) === head) w += weights.getComponent(i, k);
    if (w > 0.5 && v.fromBufferAttribute(p, i).z > nose.z) nose.copy(v);
  }
  const thin = new Float32Array(p.count);
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    // ears stand out beyond 7 cm from the middle of the head, a little above the nose tip
    const ear = Math.min(Math.max((Math.abs(v.x) - 0.072) / 0.012, 0), 1)
      * Math.exp(-(((v.y - nose.y - 0.035) / 0.035) ** 2))
      * (Math.abs(v.x) < 0.12 && v.z < nose.z - 0.08 ? 1 : 0);
    thin[i] = Math.max(ear, Math.exp(-v.distanceToSquared(nose) / 0.018 ** 2) * 0.35);
  }
  g.setAttribute('thin', new BufferAttribute(thin, 1));
}

function skin(src: MeshStandardMaterial, dead: boolean) {
  const m = new MeshSSSNodeMaterial();
  take(m, src);
  const picture = materialColor.rgb as unknown as Node<'vec3'>;
  // the grade and the warm street both add colour, so living skin is eased a little toward its own grey
  const albedo = dead ? picture : mix(vec3(picture.dot(vec3(0.2126, 0.7152, 0.0722))), picture, mix(float(0.82), float(0.66), night));
  // blood under the surface: red light bleeds past the edge of the shadow and through thin flesh.
  // The dead have little left to bleed, and it has gone dark.
  const blood = dead ? vec3(0.45, 0.3, 0.24) : vec3(0.85, 0.36, 0.22);
  // firelight already reddens a face; less bleed by night or it turns to hot wax
  m.thicknessColorNode = dead ? albedo.mul(blood) : albedo.mul(blood).mul(mix(float(1), float(0.45), night));
  m.thicknessAmbientNode = float(dead ? 0.006 : 0.012);
  m.thicknessScaleNode = attribute('thin', 'float').mul(dead ? 0.07 : 0.13);
  m.thicknessAttenuationNode = float(1);
  m.thicknessPowerNode = float(2.5);
  m.thicknessDistortionNode = float(0.35);
  // oil and pores: no two patches shine alike, which is what stops skin looking like wax
  m.roughnessNode = materialRoughness.add(grain(260).mul(0.1)).add(grain(900).mul(0.08)).clamp(dead ? 0.3 : 0.4, 0.82);
  m.colorNode = vec4(albedo.mul(grain(700).mul(0.07).add(grain(150).mul(0.04)).add(1)), alphaOf(src));
  m.ior = 1.4; // skin reflects less than the default plastic
  m.envMapIntensity = 0.75;
  // peach fuzz at grazing angles
  m.sheenNode = albedo.mul(dead ? 0.04 : 0.12);
  m.sheenRoughnessNode = float(0.55);
  m.emissiveNode = readable(albedo, dead ? 0.34 : 0.36, 0.24);
  return m;
}

/** `dusty` is how much street dust settles on it, 0 to 1. */
interface Cloth { fuzz: number; rough: number; weave: number; fuzzRough?: number; dusty: number }

function cloth(src: MeshStandardMaterial, o: Cloth) {
  const m = new MeshPhysicalNodeMaterial();
  take(m, src);
  const base = materialColor.rgb as unknown as Node<'vec3'>;
  const woven = base.mul(grain(420).mul(o.weave).add(grain(1100).mul(o.weave)).add(1));
  const d = dust().mul(o.dusty);
  const albedo = mix(woven, vec3(0.105, 0.084, 0.06), d);
  m.colorNode = vec4(albedo, alphaOf(src));
  m.roughnessNode = mix(materialRoughness.mul(o.rough).add(grain(300).mul(0.08)).clamp(0.3, 1), float(1), d);
  // loose fibres catch light edge-on, in the cloth's own colour
  m.sheenNode = albedo.mul(o.fuzz).add(o.fuzz * 0.02);
  m.sheenRoughnessNode = float(o.fuzzRough ?? 0.6);
  m.specularIntensity = 0.55;
  m.emissiveNode = readable(albedo, 0.2, 0.3);
  return m;
}

/** Footwear: creased, scuffed leather that still takes a shine, with less dust than the legs above it. */
function leather(src: MeshStandardMaterial) {
  const m = cloth(src, { fuzz: 0.02, rough: 0.68, weave: 0.1, dusty: 0.4 });
  const scuff = mx_noise_float(positionGeometry.mul(55)).mul(0.3).add(mx_noise_float(positionGeometry.mul(190)).mul(0.2));
  m.colorNode = (m.colorNode as unknown as Node<'vec4'>).mul(vec4(vec3(scuff.add(0.92)), 1));
  m.roughnessNode = materialRoughness.mul(0.68).add(scuff.mul(0.35)).clamp(0.35, 0.95);
  return m;
}

function hard(src: MeshStandardMaterial, colour: [number, number, number] | null, rough: number) {
  const m = new MeshPhysicalNodeMaterial();
  take(m, src);
  if (colour) m.color.setRGB(...colour);
  const albedo = materialColor.rgb as unknown as Node<'vec3'>;
  // handling polishes some patches and leaves others matte
  m.roughnessNode = float(rough).add(grain(45).mul(0.13)).add(grain(600).mul(0.07)).clamp(0.18, 0.9);
  m.emissiveNode = readable(albedo, 0.16, 0.2);
  return m;
}

function eyeball(src: MeshStandardMaterial, dead: boolean) {
  const m = new MeshPhysicalNodeMaterial();
  take(m, src);
  const base = materialColor.rgb as unknown as Node<'vec3'>;
  // an eye sits deep in its socket: full-strength whites look like lamps. Dead ones are filmed over.
  const albedo = dead ? mix(base, vec3(0.36, 0.37, 0.32), 0.45) : base.mul(0.9);
  m.colorNode = vec4(albedo, alphaOf(src));
  m.roughness = 0.25;
  m.clearcoat = dead ? 0.35 : 1;
  m.clearcoatRoughness = dead ? 0.3 : 0.06;
  // under a helmet brim the eye does not see the whole sky; at full strength it turns a brown iris pale blue
  m.specularIntensity = 0.25;
  if (!dead) m.clearcoat = 0.2;
  // the living also carry their pin of light here, for heads built without a separate cornea
  m.emissiveNode = dead ? readable(albedo, 0.1, 0) : readable(albedo, 0.12, 0).add(catchlight(160, 0.12, 0.08));
  return m;
}

/** The mirror image of the fill light in something wet. */
function catchlight(sharpness: number, day: number, atNight: number, from = GLINT): Node<'vec3'> {
  const mirrored = positionViewDirection.negate().reflect(normalView);
  return vec3(0.9, 0.93, 1.0).mul(mirrored.dot(from).clamp(0, 1).pow(sharpness)).mul(mix(float(day), float(atNight), night));
}

/** Hair keeps its cut-out and colour; it shines less and catches a bright edge. */
function hair(src: MeshStandardMaterial) {
  const m = new MeshPhysicalNodeMaterial();
  take(m, src);
  m.roughness = Math.max(src.roughness, 0.7);
  m.specularIntensity = 0.4;
  m.envMapIntensity = 0.6;
  m.emissiveNode = readable(materialColor.rgb as unknown as Node<'vec3'>, 0.1, 0.3);
  return m;
}

/** The clear dome over the iris: black, added on top, so only its reflections show. That is the wet glint. */
function cornea(src: MeshStandardMaterial, dead: boolean) {
  const m = new MeshPhysicalNodeMaterial();
  take(m, src);
  m.color = new Color(0, 0, 0);
  m.opacity = 1;
  m.transparent = true;
  m.blending = AdditiveBlending;
  m.depthWrite = false;
  m.fog = false; // added light must not pick up the haze colour
  m.roughness = dead ? 0.22 : 0.035;
  m.ior = 1.376;
  m.specularIntensity = 0.1;
  // a pin of light in each eye, from wherever the fill is, so a face looks alive even in shadow
  m.emissiveNode = dead ? catchlight(60, 0.06, 0.03, KEY) : catchlight(90, 1.5, 0.8);
  return m;
}

/** The picture's alpha (hair and clothing cut-outs); solid where there is no picture. */
const alphaOf = (src: MeshStandardMaterial): Node<'float'> =>
  src.map ? (materialColor as unknown as Node<'vec4'>).a : float(1);

/** Everything the file set on the old material, carried over to the new one. */
function take(to: MeshPhysicalNodeMaterial, from: MeshStandardMaterial) {
  MeshStandardMaterial.prototype.copy.call(to, from);
  to.defines = { STANDARD: '', PHYSICAL: '' };
}

const made = new WeakMap<MeshStandardMaterial, MeshStandardMaterial | MeshPhysicalNodeMaterial>();

/** Gives one mesh of a character its finished material. Characters built from the same file share it. */
export function dress(mesh: SkinnedMesh) {
  const src = mesh.material as MeshStandardMaterial;
  const name = src.name;
  const dead = name.startsWith('zombie');
  if (/_skin$/.test(name)) addThinness(mesh);
  let m = made.get(src);
  if (!m) {
    if (/_skin$/.test(name)) m = skin(src, dead);
    else if (/_eye$/.test(name)) m = eyeball(src, dead);
    else if (/cornea/.test(name)) m = cornea(src, dead);
    else if (/hair/.test(name)) m = hair(src);
    else if (/uniform|clothes/.test(name)) m = cloth(src, { fuzz: 0.18, rough: 1.05, weave: 0.09, dusty: 1 });
    else if (/cordura|webbing|pouch|helmet_cover/.test(name)) m = cloth(src, { fuzz: 0.12, rough: 0.82, weave: 0.14, fuzzRough: 0.45, dusty: 1 });
    else if (/glove|gear_pad/.test(name)) {
      m = cloth(src, { fuzz: 0.08, rough: 0.8, weave: 0.1, dusty: 0.6 });
      // the player's own gloves sit in the shade of the rifle: lifted a little so the fingers can be told apart
      if (name.startsWith('arms')) (m as MeshPhysicalNodeMaterial).color.multiplyScalar(1.9);
    }
    else if (/boots|shoes/.test(name)) m = leather(src);
    else if (/gear_metal/.test(name)) m = hard(src, [0.16, 0.15, 0.13], 0.36);
    else if (/gear_polymer/.test(name)) m = hard(src, [0.033, 0.034, 0.03], 0.46);
    else {
      m = src;
      if (/teeth|tongue/.test(name)) src.envMapIntensity = 0.5; // the inside of a mouth sees no sky
    }
    made.set(src, m);
  }
  mesh.material = m;
}
