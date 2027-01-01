# Unreal relay: restart, same game

Rewritten 2026-12-31 from Nathan's new brief. The concept stays (`CLAUDE.md` rules, `PLAN.md` design and the five
mockups). The build starts fresh in `unreal/`. The browser game and `POLISH.md` are reference only; do not delete
them. Everything runs on Nathan's Omen.

## The game in one paragraph
You start on a city block with **two intersections**, behind barriers, with a few soldiers. You fight in first person.
When you have cleared enough, you **push the barriers out** and take more ground. That opens **overseer mode**: buy
and place tanks, soldiers and support, call strikes, and, with a UAV, see the hordes coming. Then drop back into any
soldier or vehicle and hold the new line. It is one battle seen two ways.

```
hold the line -> clear it -> push barriers out -> command from above -> drop back in
```

*Reading of "progress your barriers back": the barriers move outward and you gain ground. Nathan to confirm.*

## What Nathan asked for (every baton must respect these)
- Characters very realistic: as good as the mockups' mood, and far better than their models.
- The best motion capture available, above all for zombies: walks, **lunges**, grabs, deaths.
- Sound with depth. A far zombie sounds far. Not every zombie makes noise; some only when dying, some only walking.
- Soldiers have human pain and death voices, never zombie sounds.
- Believable deaths: no bodies bent to unreal angles. Close attacks must look good.
- Rubble in believable heaps, not pebbles spread evenly. Good road.
- No frame drops on the Omen.
- Recoil you feel, a flash that never blocks the sight, reload that works, human walk and run speeds.
- Bombers, an AC-130, tanks, a UAV. Friendly fire.
- Not like Project Zomboid. Fictional guns.
- Large files on D:. Save usage: few agents, short chats.

## Rules for every baton
- One baton per chat. Finish, prove, update `STATUS.md`, commit, push to `claude/optimistic-pasteur-76nybu`, tag.
- Prove it with a clip or screenshot from the running game plus `stat unit` numbers. Say what was not checked.
- **One simulation.** Both views read and change the same world, from the first gray box on.
- Speed budget holds from R2 on: 60 fps at the resolution Nathan plays at. A baton that breaks it is not done.
- Ask Nathan before installing, accepting terms, spending money or making accounts.
- Log every outside asset in `ASSETS.md` with its licence before use. Keep downloaded packs out of git.
- After two failed fixes, stop and start again with a better brief.

## Where the art and motion come from
Licences and current availability are confirmed in R1, before anything is used.

| Need | First choice | Notes |
|---|---|---|
| Soldier and civilian faces and bodies | MetaHuman (built into Unreal) | Free under $1M revenue; creating them needs internet. https://www.metahuman.com/license |
| Zombies | MetaHuman bases with decay, wounds and torn clothes | Check the licence allows it. Crowd versions need their own budget. |
| Soldier motion | Epic's Game Animation Sample | Free; Nathan accepts the terms. |
| Zombie motion | Free Fab zombie packs, Quaternius CC0, CMU mocap | Audition side by side in R1. |
| Better zombie motion | A paid mocap pack, e.g. https://www.fab.com/bundles/c73acccc-507f-4768-8622-c6d9f053e7ba | **Nathan decides:** it breaks "free art only". |
| Lunges nobody sells well | Nathan or a friend acts them on camera; Unreal's markerless capture | Check the plugin's terms and quality first. |
| Rubble, road, buildings | Free Fab scans, Poly Haven, ambientCG | |
| Sound | Sources listed in `POLISH.md`; Sonniss only with Nathan's OK | Its licence bans AI training. |

## The batons

### U0: machine and project. Done (tag `unreal-u0`, notes in `unreal/SETUP.md`).

### R1: casting (the look gate)
- [ ] One soldier, one zombie, one rifle, side by side under day and night light.
- [ ] Audition zombie motion: at least 3 walks, 2 lunges, 3 deaths, from every source we may use.
- [ ] A page for Nathan: pictures, clips, licences, and what money would buy.
- Check: soldier face at 1.5 m and zombie at 2 m. **Nathan decides** the look, the motion and whether to spend.

### R2: the loop in gray boxes (prove it is fun)
- [ ] The block with two intersections, barriers, the simulation (port the rules and test cases from `sim/`, `tests/`).
- [ ] Hold, clear, push barriers out, overseer mode, drop into any soldier, leave again.
- [ ] A few things to buy with points: a soldier, a barrier, one placeholder support call.
- Check: `PLAN.md` section 7 tests 1 to 6 as automation tests; a 5 minute clip of two pushes.
  **Nathan decides:** is this the game?

### R3: the gun and the body
- [ ] First and third person: walk, run, crouch with planted feet.
- [ ] Rifle: recoil, small varied flash, casings, clear sight, reload with correct hands; R always answers.
- [ ] Hit marker, health and ammo feedback, mouse speed and volume settings.
- Check: clip of firing, aiming and reloading in both views. Nathan says it feels right.

### R4: zombies that move and die right
- [ ] Dragging walks, limps, twitches, no two in step; some runners.
- [ ] **Lunge** from a short range, grab, claw, bite: hands reach you, damage on contact, a shove to break free.
- [ ] Hit reactions by where the round lands; shot legs make crawlers.
- [ ] Recorded death handing over to physics with joint limits. Soldiers drop rifles. No passing through bodies.
- Check: clips of a walk, a lunge at 0.5 m, and 10 deaths.

### R5: sound
- [ ] Distance falloff, air muffling, street echo, walls blocking, direction in headphones.
- [ ] About a quarter groan walking, a quarter cry only dying, a few both, the rest silent. At most 3 voices.
- [ ] Human voices for soldiers. Gunfire, reload, hits on flesh, brick and metal, bites, falls, steps, quiet wind.
- Check: recording while walking away from a groan. Nathan listens with headphones.

### R6: the block, finished
- [ ] Both intersections with real buildings, shop fronts, window depth, road wear, rubble heaps, day and night.
- [ ] Real barriers that visibly move when you push out. Zombies visible at 30 m at night.
- Check: mockups 1 and 5 recreated from fixed cameras, frame rate held. **Nathan decides.**

### R7: squad and horde
- [ ] Soldiers take cover, reload, cover friends, retreat, call on the radio; named soldiers stay dead.
- [ ] Move, attack, hold, fall back from above; pause and slow.
- [ ] Hundreds of zombies drawn by noise, piling at barriers (check Unreal's Mass and MetaHuman Crowds docs).
- Check: 300 zombies and 24 soldiers at 60 fps at 1080p; a squad holds 3 minutes, and loses if badly placed.

### R8: UAV and tank
- [ ] UAV: shows incoming hordes, their size and direction, before they arrive. Costs points, can run out.
- [ ] One fictional tank, AI or player; crushes cars, breaks walls, draws the dead.
- Check: spot a horde by UAV, move the tank, hit it from the side; pressure on the first squad drops.

### R9: strikes
- [ ] Mortars, bombing run, supply drop, medevac, then the AC-130 thermal view. Friendly fire on.
- Check: mockups 2 and 3 as real moments, seen correctly from both views.

### R10: taking the district
- [ ] Each push opens a new block with new threats; what you saved funds the next.
- [ ] Breakable buildings, fires, craters, civilians, save and load, the morning-after screen (mockup 4).
- Check: save, quit, reload: same barriers, holes, bodies and survivors.

### R11: a short campaign
Three districts, difficulty, teaching the switch in the first two minutes. An hour of play without help.

### R12: ship it
Music and sound pass, menus, rebinding, controller, accessibility, notices, Steam page (check Steam's current
rules). **Nothing is published until Nathan says "publish".**

## How to report a problem
One per line, what you were doing, a clip or screenshot, and an example of what "right" looks like.
