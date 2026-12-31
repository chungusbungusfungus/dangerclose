# Demo baton: one street block, first and third person

Nathan's ask (2026-12-31): "work on what still looks fake and just make me a playable demo where i can fight in a
one city street block and have zombies coming at me, also have first and 3rd person views". Then: "do it in the
most credit friendly way but dont skimp on anything, open a new chat if you need and run a baton plan".
Unreal Engine is on his Omen "if you need it"; not needed now. Stay in Three.js. Switching engines is still his call.

Work one leg per chat, do it yourself (no subagents unless truly needed), read only what the leg needs, commit and
push to `claude/optimistic-pasteur-76nybu` (no pull request), tick the leg here, then open the next chat.

## Leg 0: motion data (done)
`tools/mocap.ts` turns CMU recordings into `public/assets/motion.json` (logged in ASSETS.md). Per clip:
`fps, frames, speed` (m/s), `hips` (xyz per frame, offset from rest hips, travel removed, metres) and `bones`
(quat per frame, same meaning as `PoseData.bones`: world turn on top of rest, faces +Z, no `mixamorig` prefix).
Clips: walk 1.28, run 3.76, march 1.01, march2 1.01, limp 0.67, wounded 0.67, drunk 0 (in place), idle.
Not seen on screen yet. limp and wounded came out with identical figures: check they differ, else drop one.
Play clips at `actual speed / clip speed` so feet do not slide. To rebuild:
`git clone --depth 1 --filter=blob:none --sparse https://github.com/una-dinosauria/cmu-mocap` (outside the repo),
`git sparse-checkout set data/009 data/020 data/021 data/035 data/077 data/137 data/139 data/140`.

## Leg 1: the playable demo (done)
Playable: `npm start`, or the private web page (see `tools/web/README.md`). 26 tests pass. Seen only in headless
WebGL2; nobody has played it with a real mouse. Seen in frames and still to fix (leg 2): stiff bodies, reload has no
hand motion, soldiers' legs sometimes drop into a deep lunge when moving sideways or back, no sound.
The plan for this leg, as built:
- Sim (`createWorld` scenario `demo`, default scenario and its tests unchanged): one block. One intersection at
  0,0, all arms closed about 40-46 m out (end walls must be sim boxes, and `buildings/level.ts` must face them;
  it assumes two junctions and BOUNDS today). One group: player sergeant plus two squadmates.
- Endless waves from the street ends (8 + 4n, cap about 40 alive), mostly shamblers 0.9-1.3 m/s with some
  runners; drop the oldest bodies past about 60; view makes actors from a pool by zombie id (today one per
  zombie at load). Health regen after 5 s, ammo refilled per wave, melee on E.
- `npm start` opens the demo, straight into the sergeant; old battle at `?mode=battle`. Start/pause/death
  screens, wave and kill count (new small HUD). F may still go overhead and back.
- V toggles first/third person. Third: over the right shoulder, own body shown, camera kept out of boxes;
  aim from the camera ray and send the sim the eye-to-target yaw/pitch so the crosshair is true.
  Right mouse aims down sights (FP: line up the `sight` node of the rifle with screen centre).
- Use the clips: zombies full body, one walk per zombie; soldiers legs and hips only (upper body and rifle keep
  the ready/aim pose), turn legs toward travel, reverse when backing.
- `play.bat` for the Omen (Node 22+, `npm ci` if needed, `npm start`).

## Leg 2: what still looks fake (done)
- Falls: Verlet ragdoll (`characters/ragdoll.ts`, `fall.ts`), thrown by the shot; ground and sim boxes.
- Reload: left-arm IK and the magazine out and back (`characters/reload.ts`), first person and other soldiers.
- Sound: synthesised (`audio/sound.ts`); M mutes.
- Soldiers side-step and back-step (no more hip twist and lunge).
- Speed: in a 30-zombie view, 11.9M to 7.6M triangles a frame; `?quality=low` 9.6M to 5.3M, 0.8 resolution.
- Web page updated (`tools/web/README.md`). 29 tests pass.

## Leg 3: prove it and show Nathan (done)
Nathan cancelled a long headless recording: send a few screenshots and the link, not a clip. Play it through
headless (a couple of waves, die, restart, overhead and back, night, `?quality=low`), fix what breaks, say plainly
what still looks fake or is untested (list in `STATUS.md`), and ask for his frame rate (backquote key) on the Omen.
Done, with Nathan's playtest fixes on top (see `STATUS.md`). Next: his results from the Omen.
