# Status: the baton

Rewrite this file at the end of every work session. Keep it under one page.

**Current baton:** 1, two proofs (not finished, look gate not passed)
**Last finished:** 0, set up
**Playable build:** `npm start` opens the demo (day; `?time=night`, `?quality=low`).
**Branch:** `claude/optimistic-pasteur-76nybu` (no pull request)

## Done
- Lane B (switch): sim, overseer, first person, 21 tests passing. Real mouse aim, frame rate and WebGPU unchecked.
- Lane A (look): soldier, 8 zombie types, rifle, first-person arms, street, day and night, as **still scenes only** (`npm run shots`, pictures in `shots/`, earlier set in `shots/before/`).

## Done since
- New art is in the game: street built from the sim's boxes (`buildings/level.ts`), animated soldiers and dead (`view-overseer/actors.ts`, `characters/animate.ts`), first-person arms and rifle, game lighting. `tools/clip.ts` records scripted play.

## Next
`DEMO.md` legs 1 and 2 are done: a playable one-block demo (`npm start` or `play.bat`; old battle at
`?mode=battle`), also a private web page (`tools/web/README.md`). **Now leg 3.**
1. Nathan plays it: frame rate (backquote), mouse aim, sound, how it feels.
2. Leg 3. After the demo: the old list (look shots, look gate).

## Broken or unproven
- No frame rate measured (no GPU here); only headless WebGL2. A 30-zombie view draws about 2,000 calls and 7.6M
  triangles a frame (`?quality=low`: 1,600 and 5.3M).
- Sound has never been heard by a person: each one was only checked to make a signal.
- Falls: bodies pass through each other and the living; a dead soldier's rifle stays stuck to the hand; seen only
  in a few screenshots (walls are covered by a test, not looked at).
- Reload: framed for a wide screen; squadmates' reload not looked at closely.
- Walking: feet still slide, the side step lifts the knee oddly from behind, backing steps look hurried.
- No throw, crouch or aim up and down animation beyond the upper-body tilt.
- Two soldier faces repeat; the machine gunner and medic carry the rifle. Zombies are eight bodies.
- From above, soldiers are small and dark; the rings do the work.
- Possible stutter the first time each effect appears (shaders compile then).
- Triangles far over plan in the source models. Building look pictures predate leg 2's lighter meshes.
- Third-party notices (three.js MIT, DejaVu fonts) needed before release.

## Waiting on Nathan
- Look gate: looks good enough? switching fun? stay with Three.js?

## Decisions made since the plan
- 2026-12-31: Free art only; no paid packs.
- 2026-12-31: Own cloud environment `dangerclose` (art download hosts, `npm ci` setup script, unproven in a fresh chat). Mixamo needs an Adobe account, not made.
- 2026-12-31: In first person R reloads and J answers a radio call.
- 2026-12-31: Nathan wants usage saved: few agents, short chats.

## Art rebuilds
See `tools/art/README.md` (needs a Python venv with `bpy` and downloaded CC0 packs, which do not survive a new chat). Only needed to change models; the built files are committed.
