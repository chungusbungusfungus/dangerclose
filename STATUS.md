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
`DEMO.md` leg 1 is done: a playable one-block demo (`npm start` or `play.bat`; old battle at `?mode=battle`), also a
private web page (`tools/web/README.md`). **Now leg 2.**
1. Nathan plays it: frame rate (backquote), mouse aim, how it feels.
2. Leg 2, then leg 3. After the demo: the old list (look shots, look gate).

## Broken or unproven
- No frame rate measured (no GPU here); checked only in headless WebGL2. Mid-fight it draws about 2,000-2,500 calls and 14-15M triangles a frame, mostly buildings (not simplified yet). `?quality=low` does not lower that.
- Motion is computed in code, not captured: feet slide, the fallen are stiff and can overlap or pass into walls and sandbags, reload is only a tilt, no throw/crouch/aim up and down for other soldiers.
- Two soldier faces repeat; the machine gunner and medic carry the rifle. Zombies are eight bodies.
- From above, soldiers are small and dark; the rings do the work.
- Possible stutter the first time each effect appears (shaders compile then).
- Triangles far over plan in the source models. Building look pictures predate the last merge.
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
