# Status: the baton

Rewrite this file at the end of every work session. Keep it under one page.

**Current baton:** `UNREAL.md` Baton R1 (casting), **started, not finished**, on the Omen. The browser game below is reference only.
**Last finished:** U0, Unreal machine and project (tag `unreal-u0`)
**Playable build:** `npm start` opens the demo (day; `?time=night`, `?quality=low`).
**Branch:** `claude/optimistic-pasteur-76nybu` (no pull request)

## Polish run 2027-01-02 (from Nathan's playtest): done and committed

- **Zombie sound:** new distance curve per sound; far ones are quiet and duller, silent past 22 to 32 m. Measured from
  the game's own output (`sh Tools/audio-test.sh`): voice -33 dB at 2 m, -42 at 8, -55 at 16, -74 at 28, nothing at
  40; left, right and behind come from the right side. New voice, bite and death sounds (`Tools/zombie-voices.py`).
  Your own gun and reload are no longer placed out in the street. From above you hear the spot you are looking at.
- **Gun:** the sight is see-through with a red dot, reload shows the magazine out and in (it used to drop off
  screen), gloved hands on the grip and handguard, soldiers' rifles ride on the right hand (`sh Tools/gun-test.sh`).
- **The dead now fall.** Death clips had root motion on, so the dead stood upright. Soldier walk fixed too.
- **Cars and traffic lights** finished (`sh Tools/car-test.sh`). Balance, 100 games each: idle 0%, commander 44%,
  player 89%; no stuck zombies; three `-dcbot` games won; key test passes.
- **Only Nathan can judge:** how the new sounds actually sound (nobody has heard them), the feel of aim and reload,
  and whether the hands, still simple shapes, are good enough.
- A short red kill marker on the crosshair when you drop one; the death thud is timed to the fall.
- A fresh copy also needs `sounds.py`, `retarget.py` and `fx.py` rerun.

## Now: a playable game in Unreal (2027-01-01)

`play.bat` starts it. The list, what was checked and what is rough are at the end of `PLAYTHROUGH.md`. Next: Nathan plays it and says what is wrong.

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
- Casting stage: `unreal/Tools/casting.ps1`, old free models in rest pose (baseline).
- Nathan chose **look D, night firelight**. Street scene in that look: `unreal/Tools/street.ps1` (three pictures
  in `unreal/Saved/Street/`, sent to Nathan 2027-01-01). `looks.py` renders the five mood options.
- MetaHuman core data is installed; `MH_Soldier` and `MH_Zombie` are built (`metahuman.ps1`, needs an Epic
  sign-in in the PC's browser when the editor asks). They are **bare base bodies**: bald, underwear, no uniform,
  gear or zombie damage. Pictures: `mhshots.py`, `unreal/Proof/R1/mh_*.png`.
- The engine is back on `D:\Unreal\UE_5.9`, with the C: junction restored.
- Not done: dressing the MetaHumans, Game Animation Sample on the soldier, CMU and Quaternius motion,
  `stat unit`, gear price research. No clip is labelled a lunge.
- Keep new work under `unreal/` so the browser game can be deleted later. `casting.py` and `street.py` read
  `public/assets/`: commit or copy what is kept before deleting.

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
- R1 models: Nathan left the pick to Claude (2027-01-01). Soldier: the dressed MetaHuman, tinted military green
  (`unreal/Tools/dress.py`, then `tint.py`). Zombie: keep the current free one (Death Walker has no clothes).
- Open: the outfit has a sniper rifle modelled on its back (slot 9, `M_Sniper`, in
  `MH_Soldier_Outfits_2`). Making that material masked, and swapping in a new invisible one, both left it
  showing, cause unknown. Try next: cut it from the outfit's FBX source in Blender, or hide the section on the
  component. Until then it is not checked against "fictional guns only".

## Decisions made since the plan
- 2026-12-31: Free art only; no paid packs.
- 2026-12-31: Own cloud environment `dangerclose` (art download hosts, `npm ci` setup script, unproven in a fresh chat). Mixamo needs an Adobe account, not made.
- 2026-12-31: In first person R reloads; J shows the frame rate and T answers a radio call.
- 2026-12-31: Nathan wants usage saved: few agents, short chats.

## Art rebuilds
See `tools/art/README.md` (needs a Python venv with `bpy` and downloaded CC0 packs, which do not survive a new chat). Only needed to change models; the built files are committed.

## Picky polish pass (2027-01-02)
- Done: two-handed rifle hold for soldiers and first person (`Arms.cpp`), real first-person arms, ragdoll dead with blood (`Ragdoll.cpp`), better flames.
- Checked: key test 10/10, three computer-played games won, no crashes; close pictures with `Tools/pose-test.sh` and `gun-test.sh`.
- Still weak: listed in `POLISH.md`. Nobody has played it by hand since this pass.
