# Status: the baton

Rewrite this file at the end of every work session. Keep it under one page.

**Current baton:** `UNREAL.md` Baton R1 (casting), **started, not finished**, on the Omen. The browser game below is reference only.
**Last finished:** U0, Unreal machine and project (tag `unreal-u0`)
**Playable build:** `npm start` opens the demo (day; `?time=night`, `?quality=low`).
**Branch:** `claude/optimistic-pasteur-76nybu` (no pull request)

## Done
- Lane B (switch): sim, overseer, first person, 21 tests passing. Real mouse aim, frame rate and WebGPU unchecked.
- Lane A (look): soldier, 8 zombie types, rifle, first-person arms, street, day and night, as **still scenes only** (`npm run shots`, pictures in `shots/`, earlier set in `shots/before/`).

## Done since
- New art is in the game: street built from the sim's boxes (`buildings/level.ts`), animated soldiers and dead (`view-overseer/actors.ts`, `characters/animate.ts`), first-person arms and rifle, game lighting. `tools/clip.ts` records scripted play.

Leg 3 also took Nathan's playtest: click-to-play screen with fast or full graphics, load progress and errors on
screen, a fallback when WebAssembly is blocked (the likely endless "Loading"), textures capped (character
textures alone were about 2.1 GB unpacked), slower walk and run, recoil, smaller flash and none through the
sight, recorded CC0 gunfire, groans and reload (`tools/sounds.py`), a CC0 zombie walk (`tools/zombie.ts`),
J (or backquote) for the frame rate, radio calls moved to T.

## R1 so far
- Downloaded: Game Animation Sample (`D:\Unreal\Projects\GameAnimationSample`), four zombie packs in
  `unreal/Content/` (not in git). Terms accepted by Nathan 2026-12-31.
- 36 zombie motions auditioned (with Darkania Works' 11 deaths, CC BY 4.0, credit required): `unreal/Tools/audition.ps1`, then `node unreal/Tools/review-page.mjs`.
- Casting stage: `unreal/Tools/casting.ps1`, old free models in rest pose. A baseline, not the new look.
- Not done: MetaHuman soldier and zombie, Game Animation Sample on the soldier, CMU and Quaternius motion,
  `stat unit`. No clip is labelled a lunge.
- `unreal/Tools/metahuman.ps1` is written but has never finished: without the core data the editor crashes.
- Keep new work under `unreal/` so the browser game can be deleted later. `casting.py` reads `public/assets/`
  once: commit or copy what is kept before deleting.

## Paused 2027-01-01 (Nathan needed the laptop). Pick up here
- Nathan chose **look D, night firelight**, and asked for it as a street scene with buildings and props.
- Street: `powershell -File unreal/Tools/street.ps1` (takes several minutes) saves three pictures to
  `unreal/Saved/Street/`. The first run worked, but no pose applied to anyone (bone names), so people stood
  arms-out and rifles floated; fires glared and tyres stood on edge. **All fixed in the scripts, not yet
  rendered**: the second run was stopped partway. Next: run it, check the pictures, send them to Nathan.
- Engine: `C:\Users\natha\Epic Games\UE_5.9` is now a **real copy** (31 GB), no longer a junction. The original
  `D:\Unreal\UE_5.9` is untouched and the scripts use it. Next: install core data into the C: copy (Epic
  launcher, screen must be unlocked), `robocopy /MIR` C: to D:, delete the C: folder, recreate the junction
  (or just delete the C: copy and relink if MetaHuman is dropped). Then `metahuman.ps1`.
- `unreal/Tools/looks.py` renders the five mood options on the casting stage.

## Next
Follow `UNREAL.md` (rewritten 2026-12-31: restart in Unreal, same concept). `PLAN.md` batons and `POLISH.md` are replaced.

## Broken or unproven
- No frame rate measured (no GPU here); only headless WebGL2. Fast graphics draws about 1,200 calls and 5M
  triangles in a fight. None of the choppiness fixes is proven on real hardware, and WebGPU never ran.
- The endless "Loading" cause is a guess: it was reproduced by blocking WebAssembly, not seen on his machine.
- "Reload does not work" was not reproduced: R works with a part-used magazine, and now says so when full.
- No sound has been heard by a person. Recordings were chosen by source and loudness, not by ear. The reload
  sound is from an airsoft gun; impacts, steps and wind are still synthesised.
- Recoil is small and untried with a mouse.
- Fast graphics has no post effects and the dead throw no shadows, so it looks flatter.
- Falls: bodies pass through each other; a dead soldier's rifle stays stuck to the hand.
- Soldiers' walking: feet slide, the side step lifts the knee oddly, backing looks hurried.
- No throw, crouch or aim up and down animation beyond the upper-body tilt.
- Two soldier faces repeat; the machine gunner and medic carry the rifle. Zombies are eight bodies.
- From above, soldiers are small and dark; the rings do the work.
- Night is dark enough that zombies are hard to pick out at range.
- Triangles far over plan in the source models. Building look pictures predate the lighter meshes.
- Third-party notices (three.js MIT, DejaVu fonts) needed before release.

## Waiting on Nathan
- R1: decide the look, the motion and spending from `unreal/Proof/R1/review.html`.
- R1: MetaHumans are blocked. The launcher will not add "MetaHuman Creator core data" (1.7 GB download, 5.8 GB
  on disk) because the engine folder is a junction to `D:\Unreal\UE_5.9`. Nathan picks how to fix that.

## Decisions made since the plan
- 2026-12-31: Free art only; no paid packs.
- 2026-12-31: Own cloud environment `dangerclose` (art download hosts, `npm ci` setup script, unproven in a fresh chat). Mixamo needs an Adobe account, not made.
- 2026-12-31: In first person R reloads; J shows the frame rate and T answers a radio call.
- 2026-12-31: Nathan wants usage saved: few agents, short chats.

## Art rebuilds
See `tools/art/README.md` (needs a Python venv with `bpy` and downloaded CC0 packs, which do not survive a new chat). Only needed to change models; the built files are committed.
