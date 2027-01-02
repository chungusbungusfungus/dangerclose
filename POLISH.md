# Picky polish pass (started 2027-01-02)

Nathan, after seeing pictures from the last run (commit d2f3977):
"The guns still look like they're being held entirely weird, and the dead bodies look terrible.
Do some play tests like you... are being picky. Be picky about everything you notice doesn't look good and fix it."

So the last run's "looks right" judgements were too generous. A passing test or a build is not proof. A picture has to
look right to someone who plays shooters.

## How to work
1. Play-test and capture first, fix second. Tools: `unreal/Tools/gun-test.sh` (`-dcgun`), `car-test.sh`, `shot.sh`
   (`-dchorde` etc.), `test.sh`, `montage.py`. Add camera angles where needed: every held gun from front, side, back and
   3/4, close, in idle, walk, run, aim, fire, reload; every first-person weapon at hip, aim, fire, reload; dead bodies
   close up and from the overseer view.
2. Write every defect you see into the list below, worst first. Then fix, recapture the same view, and compare.
   Only tick an item when the new picture is clearly good.

## Known worst (Nathan)
- [x] Soldiers hold guns wrongly. The rifle is now placed in the right shoulder and both arms reach to it (`Arms.cpp`).
- [x] First-person hold: real sleeves and hands instead of tubes; left hand goes to the magazine, pouch and bolt.
- [x] Dead bodies: whole-body ragdolls (`Ragdoll.cpp`), settle then freeze, blood pools.

## Found and fixed
- [x] Head and (on soldiers) arms sank into the road: the imported physics shapes lacked them.
- [x] Soldiers aimed with chin on chest.
- [x] Magazine floated apart from the hand during a reload.
- [x] Fire and blasts were smooth yellow balls; now ragged flames.
- [x] Thin red bomb-target circles showed at eye level; now only from above.
- [x] Every zombie was the same height.

## Still weak (seen, not fixed)
- Fire and explosions are still grainy spheres up close, most of all the big blast from above. Needs real particle effects.
- One zombie model: crowds look like copies, and walk in step-like columns.
- The wrecked truck is flat and blocky next to the buildings.
- Dead tend to curl on their sides; bodies can overlap each other; none are thrown by explosions.
- Soldiers have one crouched firing pose: no relaxed or running pose.
- Occasional stutters (0.4 to 0.8 s) in the horde test; average 14 to 16 ms. Cause not found.
- The red flare column looks like a red cloud more than a smoke flare.
- Not checked in this pass: menus and icons.

## Rules
- CLAUDE.md rules hold. One simulation. Realistic but fictional guns. Log outside assets in `ASSETS.md`.
- Ask Nathan before spending money, making an account, accepting license terms, installing anything, publishing.
  Content already installed with the engine is fine to use if its licence already allows it.
- Never commit `unreal/Config/DefaultEngine.ini`. Stop only programs you started.
- Commit and push to `claude/optimistic-pasteur-76nybu` as pieces are proven. Update `STATUS.md` at the end.
- Nathan cares about usage: no subagents unless clearly cheaper, small screenshots, short messages.
- Finish by sending Nathan a few before/after pictures and saying plainly what still looks weak.
