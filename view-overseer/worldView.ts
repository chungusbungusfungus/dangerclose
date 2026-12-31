// The scene both cameras look at. It only reads the simulation: gray boxes for whatever is there.
import {
  BoxGeometry, BufferGeometry, Color, DirectionalLight, Float32BufferAttribute, Group as Node3, HemisphereLight,
  LineBasicMaterial, LineSegments, Mesh, MeshBasicMaterial, MeshStandardMaterial, RingGeometry, Scene,
} from 'three/webgpu';
import { BOUNDS, B_X, type World } from '../sim/index.ts';

const MAX_TRACERS = 80;

interface Body { node: Node3; material: MeshStandardMaterial; ring?: Mesh; down: boolean }

export interface Selection { group: number; unit: number | null; hidden: number | null; overseer: boolean }

export function createWorldView(world: World) {
  const scene = new Scene();
  scene.background = new Color(0x3d4656);
  scene.add(new HemisphereLight(0xdce4f6, 0x5a544a, 2.4));
  const sun = new DirectionalLight(0xfff0dc, 1.9);
  sun.position.set(-25, 60, 30);
  sun.target.position.set(27, 0, 0);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -80, right: 80, top: 60, bottom: -60, near: 1, far: 160 });
  scene.add(sun, sun.target);

  const materials = new Map<number, MeshStandardMaterial>();
  const gray = (color: number) => {
    let m = materials.get(color);
    if (!m) materials.set(color, (m = new MeshStandardMaterial({ color, roughness: 0.9 })));
    return m;
  };
  const unitBox = new BoxGeometry(1, 1, 1);
  const box = (w: number, h: number, d: number, x: number, y: number, z: number, material: MeshStandardMaterial) => {
    const m = new Mesh(unitBox, material);
    m.scale.set(w, h, d);
    m.position.set(x, y, z);
    m.castShadow = m.receiveShadow = true;
    return m;
  };

  // Ground, sidewalks and lane lines, so direction and distance read in both views.
  const width = BOUNDS.maxX - BOUNDS.minX, depth = BOUNDS.maxZ - BOUNDS.minZ;
  scene.add(box(width, 0.2, depth, BOUNDS.minX + width / 2, -0.1, 0, gray(0x4a4d52)));
  for (let x = BOUNDS.minX + 1; x < BOUNDS.maxX; x += 4) {
    if (Math.abs(x) > 8 && Math.abs(x - B_X) > 8) scene.add(box(2, 0.02, 0.15, x, 0.01, 0, gray(0xb9a45a)));
  }
  for (const cx of [0, B_X]) {
    for (let z = BOUNDS.minZ + 1; z < BOUNDS.maxZ; z += 4) {
      if (Math.abs(z) > 8) scene.add(box(0.15, 0.02, 2, cx, 0.01, z, gray(0xb9a45a)));
    }
  }

  const boxColor = { building: 0x6b6e74, sandbag: 0x9c968a, barrier: 0x8d9094, car: 0x55585e };
  for (const b of world.boxes) {
    const w = b.maxX - b.minX, d = b.maxZ - b.minZ, cx = b.minX + w / 2, cz = b.minZ + d / 2;
    scene.add(box(w, b.height, d, cx, b.height / 2, cz, gray(boxColor[b.kind])));
    if (b.kind !== 'building') continue;
    // Floor bands and a roof lip give the blocks scale.
    for (let y = 3; y < b.height; y += 3) scene.add(box(w + 0.1, 0.18, d + 0.1, cx, y, cz, gray(0x55585e)));
    scene.add(box(w + 0.3, 0.3, d + 0.3, cx, b.height, cz, gray(0x7d8087)));
  }

  const units = new Map<number, Body>();
  const zombies = new Map<number, Body>();
  const ringGeometry = new RingGeometry(0.55, 0.75, 24).rotateX(-Math.PI / 2);
  const ringColor = new MeshBasicMaterial({ color: 0x6fe08a });
  const pickedColor = new MeshBasicMaterial({ color: 0xffd45a });

  for (const u of world.units) {
    const material = new MeshStandardMaterial({ color: u.groupId === 1 ? 0x5f86b8 : 0x5fa58c, roughness: 0.8 });
    const node = new Node3();
    node.add(
      box(0.5, 0.75, 0.32, 0, 1.0, 0, material), box(0.36, 0.62, 0.25, 0, 0.31, 0, material),
      box(0.3, 0.3, 0.3, 0, 1.56, 0, material), box(0.09, 0.11, 0.85, 0.17, 1.33, -0.4, gray(0x1d1f22)),
    );
    if (u.role === 'sergeant') node.add(box(0.34, 0.07, 0.34, 0, 1.76, 0, gray(0xe8d26a)));
    if (u.role === 'medic') node.add(box(0.34, 0.07, 0.34, 0, 1.76, 0, gray(0xe9e9e9)));
    if (u.role === 'gunner') node.add(box(0.16, 0.18, 0.3, 0.17, 1.25, -0.35, gray(0x1d1f22)));
    const ring = new Mesh(ringGeometry, ringColor);
    scene.add(node, ring);
    units.set(u.id, { node, material, ring, down: false });
  }
  for (const z of world.zombies) {
    const material = new MeshStandardMaterial({ color: 0xa8766c, roughness: 0.95 });
    const node = new Node3();
    node.add(
      box(0.46, 0.7, 0.3, 0, 1.02, 0, material), box(0.32, 0.67, 0.24, 0, 0.33, 0, material),
      box(0.28, 0.3, 0.28, 0, 1.57, 0, gray(0xc9a89a)),
      box(0.11, 0.11, 0.6, -0.2, 1.25, -0.35, material), box(0.11, 0.11, 0.6, 0.2, 1.22, -0.35, material),
    );
    scene.add(node);
    zombies.set(z.id, { node, material, down: false });
  }

  const marker = new Mesh(new RingGeometry(0.9, 1.15, 32).rotateX(-Math.PI / 2), new MeshBasicMaterial({ color: 0xffd45a }));
  scene.add(marker);

  const tracerPositions = new Float32Array(MAX_TRACERS * 6);
  const tracerGeometry = new BufferGeometry();
  tracerGeometry.setAttribute('position', new Float32BufferAttribute(tracerPositions, 3));
  const tracers = new LineSegments(tracerGeometry, new LineBasicMaterial({ color: 0xffdf8a }));
  tracers.frustumCulled = false;
  scene.add(tracers);
  const hits = Array.from({ length: 24 }, () => {
    const m = new Mesh(unitBox, new MeshBasicMaterial({ color: 0xffd9a0 }));
    m.scale.setScalar(0.12);
    m.visible = false;
    scene.add(m);
    return m;
  });

  const place = (body: Body, e: { x: number; z: number; yaw: number; alive: boolean }, ease: number) => {
    const p = body.node.position;
    const fresh = p.x === 0 && p.z === 0;
    p.x += (e.x - p.x) * (fresh ? 1 : ease);
    p.z += (e.z - p.z) * (fresh ? 1 : ease);
    if (e.alive) body.node.rotation.set(0, e.yaw, 0);
    else if (!body.down) {
      // Bodies stay where they fell.
      body.down = true;
      p.set(e.x, 0.18, e.z);
      body.node.rotation.set(Math.PI / 2, 0, e.yaw, 'ZXY');
      body.material.color.multiplyScalar(0.4);
    }
  };

  return {
    scene,
    /** Smoothed position of a soldier, which the first-person camera rides on. */
    unitPosition: (id: number) => units.get(id)!.node.position,
    update(dt: number, selection: Selection) {
      const ease = Math.min(1, dt * 22);
      for (const u of world.units) {
        const body = units.get(u.id)!;
        place(body, u, ease);
        body.node.visible = u.id !== selection.hidden;
        const ring = body.ring!;
        ring.visible = selection.overseer && u.alive && u.groupId === selection.group;
        ring.position.set(body.node.position.x, 0.04, body.node.position.z);
        ring.material = u.id === selection.unit ? pickedColor : ringColor;
        ring.scale.setScalar(u.id === selection.unit ? 1.25 : 1);
      }
      for (const z of world.zombies) place(zombies.get(z.id)!, z, ease);

      const group = world.groups.find((g) => g.id === selection.group)!;
      marker.visible = selection.overseer && group.order.kind !== 'hold';
      marker.position.set(group.order.x, 0.05, group.order.z);

      let n = 0;
      let h = 0;
      for (const e of world.events) {
        if (e.type !== 'shot' || world.tick - e.tick > 2 || n >= MAX_TRACERS) continue;
        const from = [...e.from];
        const len = Math.hypot(e.to[0] - from[0], e.to[1] - from[1], e.to[2] - from[2]);
        // Start the streak a little way out, below the eye, where a muzzle would be.
        const s = Math.min(0.5, 1.2 / Math.max(len, 0.1));
        for (let a = 0; a < 3; a++) from[a] += (e.to[a] - from[a]) * s;
        from[1] -= 0.18 * (1 - s);
        tracerPositions.set([...from, ...e.to], n * 6);
        n++;
        if (e.hit.kind !== 'none' && h < hits.length) {
          hits[h].visible = true;
          hits[h++].position.set(e.to[0], e.to[1], e.to[2]);
        }
      }
      for (; h < hits.length; h++) hits[h].visible = false;
      tracerGeometry.setDrawRange(0, n * 2);
      tracerGeometry.attributes.position.needsUpdate = true;
      tracers.visible = n > 0;
    },
  };
}
