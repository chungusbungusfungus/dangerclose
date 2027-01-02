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
- [ ] Soldiers hold guns wrongly. The rifle is bolted to the right hand with a fixed rotation (`Game.cpp`, `Aiming`),
      so nothing makes the left hand, stock or shoulder line up. Expect to need a real two-handed hold: a proper rifle
      animation set and/or two-bone IK for the left hand, stock in the shoulder, muzzle where they are looking.
- [ ] First-person hold: hands are capsules with no arms. Check grip, forearms, framing, and what the sight hides.
- [ ] Dead bodies look terrible. Look closely first: pose, limbs through ground, sameness, floating or sliding,
      material and colour, no blood or impact. Consider physics ragdoll that settles then freezes, several death poses,
      blood pools. Keep the frame cost measured with a horde.

## Then everything else
- [ ] Zombies and soldiers in motion (feet, turning, attacking, crowding/overlap, popping).
- [ ] Muzzle flash, tracers, hits, explosions, fire, smoke.
- [ ] Buildings, ground, props, cars, lights, sky, lighting at both views.
- [ ] HUD, menus, icons, text.

## Found defects
(add here)

## Rules
- CLAUDE.md rules hold. One simulation. Realistic but fictional guns. Log outside assets in `ASSETS.md`.
- Ask Nathan before spending money, making an account, accepting license terms, installing anything, publishing.
  Content already installed with the engine is fine to use if its licence already allows it.
- Never commit `unreal/Config/DefaultEngine.ini`. Stop only programs you started.
- Commit and push to `claude/optimistic-pasteur-76nybu` as pieces are proven. Update `STATUS.md` at the end.
- Nathan cares about usage: no subagents unless clearly cheaper, small screenshots, short messages.
- Finish by sending Nathan a few before/after pictures and saying plainly what still looks weak.
