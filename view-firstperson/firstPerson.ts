// The camera behind a soldier's eyes, with the gray-box gun in its hands.
import { BoxGeometry, Euler, Group as Node3, Mesh, MeshBasicMaterial, MeshStandardMaterial, Quaternion, Vector3, type PerspectiveCamera } from 'three/webgpu';
import { EYE_HEIGHT, type Unit, type World } from '../sim/index.ts';
import type { Pose } from '../view-overseer/camera.ts';

export function firstPersonPose(position: { x: number; z: number }, yaw: number, pitch: number): Pose {
  return {
    position: new Vector3(position.x, EYE_HEIGHT, position.z),
    quaternion: new Quaternion().setFromEuler(new Euler(pitch, yaw, 0, 'YXZ')),
    fov: 70,
    near: 0.05,
  };
}

export function createViewModel(camera: PerspectiveCamera) {
  const root = new Node3();
  const dark = new MeshStandardMaterial({ color: 0x2b2e33, roughness: 0.7 });
  const arm = new MeshStandardMaterial({ color: 0x70757c, roughness: 0.9 });
  const geometry = new BoxGeometry(1, 1, 1);
  const part = (w: number, h: number, d: number, x: number, y: number, z: number, m: MeshStandardMaterial | MeshBasicMaterial) => {
    const mesh = new Mesh(geometry, m);
    mesh.scale.set(w, h, d);
    mesh.position.set(x, y, z);
    root.add(mesh);
    return mesh;
  };
  part(0.07, 0.1, 0.5, 0, 0, -0.1, dark);                // receiver
  const barrel = part(0.03, 0.03, 0.34, 0, 0.015, -0.5, dark);
  part(0.02, 0.05, 0.03, 0, 0.075, -0.3, dark);          // sight
  const magazine = part(0.05, 0.16, 0.08, 0, -0.11, -0.12, dark);
  part(0.09, 0.09, 0.45, 0.06, -0.12, 0.14, arm);
  part(0.09, 0.09, 0.45, -0.1, -0.1, -0.12, arm).rotation.y = -0.45;
  const flash = part(0.09, 0.09, 0.09, 0, 0.015, -0.72, new MeshBasicMaterial({ color: 0xffd070 }));
  camera.add(root);

  let kick = 0;
  let lastShot = 0;
  return {
    update(world: World, unit: Unit | undefined, dt: number) {
      root.visible = !!unit;
      if (!unit) return;
      const shot = world.events.findLast((e) => e.type === 'shot' && e.by === unit.id);
      if (shot && shot.tick !== lastShot) { lastShot = shot.tick; kick = 1; }
      kick = Math.max(0, kick - dt * 10);
      const reloading = unit.reloadTicks > 0;
      root.position.set(0.19, -0.2 - (reloading ? 0.14 : 0), -0.42 + kick * 0.04);
      root.rotation.set(reloading ? -0.5 : kick * 0.05, 0, reloading ? 0.4 : 0);
      magazine.visible = !reloading;
      barrel.visible = true;
      flash.visible = !!shot && world.tick - shot.tick <= 1;
    },
  };
}
