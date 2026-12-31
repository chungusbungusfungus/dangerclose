# The web copy of the demo

Private claude.ai page (only Nathan can open it): https://claude.ai/artifact/TJT7zchFfYsweKv5RwU1Mg
Slug `d4fd58bc-7ee0-4676-8c8b-79506da660c7`. To update it after a change:

1. `npx vite build --base=./ --outDir <out>`
2. `node tools/web/slim.mjs <out>/assets/characters` then `python3 tools/web/textures.py <out>/assets` (needs Pillow).
   This shrinks about 230 MB to 133 MB; the repo's art is untouched.
3. In `<out>/index.html`, first in `<head>`: `<script>self.createImageBitmap = undefined;</script>` (textures load
   through `<img>`), plus a `claude:search` meta tag. Add `notices.txt` (three.js licence and ASSETS.md).
4. Publish the files to the same slug. At most 64 MiB a call. If only code changed, skip step 2 and send just
   `index.html` and the new `.js`, removing the old `.js`.

The built page opens on a title screen and loads nothing heavy until a button is pressed; it suggests fast
graphics. Sounds and `motion.json` are ordinary files under `assets/`: send them too when they change.
`notices.txt` is three.js's licence followed by `ASSETS.md`.
