# Status: the baton

Rewrite this file at the end of every work session. Keep it under one page.

**Current baton:** 1, two proofs (not finished, look gate not passed)
**Last finished:** 0, set up
**Playable build:** `npm start`. Switching and battle work, but it draws grey boxes and block people.
**Branch:** `claude/optimistic-pasteur-76nybu` (no pull request)

## Done
- Lane B (switch): sim, overseer, first person, 21 tests passing. Real mouse aim, frame rate and WebGPU unchecked.
- Lane A (look): soldier, 8 zombie types, rifle, first-person arms, street, day and night, as **still scenes only** (`npm run shots`, pictures in `shots/`, earlier set in `shots/before/`).

## Next
1. Put the new art into the playable game (Nathan asked). Read sim for the level, so what you see matches what collides. People need walk, aim, fire and death motion. Must run on a laptop. Play it, show Nathan a clip.
2. Re-render `5-mockup5-day` and `-night` (they predate the last merge) and look at every shot.
3. Stop at the look gate.

## Broken or unproven
- Last merge (mesh merging in `buildings/merge.ts`, arm and flash fix, horde LOD) was stopped before finishing: typecheck and tests pass, pictures not reviewed, draw and triangle savings not measured.
- Before the merge the battle view cost about 10,500 draws and 36M triangles a frame. No frame rate measured (no GPU here).
- Triangles far over plan: soldier about 91k (target 25-40k), zombies 47-94k (target 20k).
- Look checks: a strict reviewer (before the last fixes) passed only the building corner.
- No animations, only fixed poses. No sling.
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
