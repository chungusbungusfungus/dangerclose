// Caps the size of a model's pictures. Unpacked, the people's textures at full size are over 2 GB of memory,
// which stalls or crashes a browser. Do this before the first draw.
import { Mesh, type Object3D, type Texture } from 'three/webgpu';
import { quality } from '../effects/quality.ts';

/** `near` is for what is held right up to the eyes, which gets twice the size. */
export function shrinkTextures(model: Object3D, near = false) {
  const cap = quality.texture * (near ? 2 : 1);
  model.traverse((o) => {
    if (!(o as Mesh).isMesh) return;
    for (const value of Object.values((o as Mesh).material as object)) {
      const texture = value as Texture | null;
      if (!texture?.isTexture) continue;
      const image = texture.image as HTMLImageElement | ImageBitmap;
      const scale = cap / Math.max(image.width, image.height);
      if (scale >= 1) continue;
      const canvas = document.createElement('canvas');
      canvas.width = Math.round(image.width * scale);
      canvas.height = Math.round(image.height * scale);
      canvas.getContext('2d')!.drawImage(image, 0, 0, canvas.width, canvas.height);
      (image as ImageBitmap).close?.();
      texture.image = canvas;
      texture.needsUpdate = true;
    }
  });
}
