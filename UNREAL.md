# Unreal relay

Nathan decided on 2026-12-31: "lets just do unreal from the start now before we keep going". This replaces the
browser work (`POLISH.md` and Three.js in `PLAN.md`). The design in `PLAN.md` and the rules in `CLAUDE.md` still
hold. The browser game stays on this branch as a working reference; do not delete it.

All building happens on Nathan's Omen (Windows, NVIDIA RTX, Unreal already installed, repo at
`D:\GameDev\dangerclose`), in chats that run locally there. Cloud chats cannot reach it.

## Rules for every baton
- One baton per chat, then update `STATUS.md`, commit, push to `claude/optimistic-pasteur-76nybu`, hand on.
- Ask Nathan before installing anything, accepting terms, spending money or making accounts.
- Prove each step: a screenshot or short clip from the running game and `stat unit` / `stat fps` numbers.
- Few agents, short chats. Say what was not checked.
- Log every outside asset in `ASSETS.md` before use. Sources already checked are listed in `POLISH.md`. Sonniss:
  downloading accepts its licence (which also bans AI training), so ask Nathan first.
- The complaints in `POLISH.md` ("What Nathan said") are requirements here too: sound with depth and not from
  every zombie, soldiers with human voices, believable deaths and close attacks, good rubble, no frame drops.

## Baton U0: the machine and the project
- [x] Report the Unreal version, free disk space, and whether Visual Studio with the C++ game workload and Git
  LFS are there. Ask before installing any.
- [x] Create the project in `unreal/` (name it DangerClose), with a `.gitignore` for Unreal and Git LFS for
  `.uasset` and `.umap`. GitHub's free LFS allowance is limited: keep downloaded packs out of the repo and ask
  before anything that would cost money.
- [x] Find how to drive the editor from a chat: Python editor scripting, command-line builds, and any official
  MCP server for this version (check the docs; do not assume).
- Check: the empty project opens, builds and saves a screenshot without Nathan clicking through it.

## Baton U1: the test slice (the go/no-go)
- [ ] One city street, a soldier in first and third person with a rifle that fires, and 40 zombies that walk in,
  attack and die, with real animations (Epic's Game Animation Sample and free Fab packs after Nathan accepts
  their licences; Quaternius CC0 zombie clips).
- [ ] Recoil, reload, muzzle flash that does not fill the sight, spatial sound with attenuation.
- Check: 60 fps at his screen's resolution with 40 zombies; a clip.
- **Nathan decides:** clearly better than the browser game? If not, return to `POLISH.md`.

## After U1
U1's **Nathan decides** comes first. Then one baton per chat, in this order. Each starts by writing its own short
checklist, and ends with Nathan playing it. The later ones get more detail when we reach them; design detail is
in `PLAN.md` sections 1, 3, 5 and 7.

## Baton U2: zombies that look right
- [ ] Several slow, dragging walks with limps and twitches, no two in step; some runners.
- [ ] Attacks up close: stop at arm's length, grab, claw and bite with hands reaching you, damage on the hit.
- [ ] Hit reactions by where the round lands; shot legs make crawlers.
- [ ] Deaths: a recorded death that hands over to physics with joint limits. No necks or knees at impossible
  angles. Soldiers drop their rifles. Bodies do not pass through each other or walls.
- [ ] At least 8 bodies of different age, build and sex; mixed town clothing.
- Check: clips of a walk, an attack at 0.5 m, and 10 deaths.

## Baton U3: sound
- [ ] Depth: attenuation, air muffling, street echo, walls blocking, and direction in headphones.
- [ ] Each zombie gets a voice: about a quarter groan while walking, a quarter cry out only on dying, a few do
  both, the rest are silent. At most 3 voices at once, nearest first.
- [ ] Soldiers have human pain and death voices, never zombie sounds.
- [ ] Recorded gunfire, reload, bullet hits (flesh, brick, metal), bites, body falls, footsteps, quiet wind.
- Check: a recording while walking away from a groan; Nathan listens with headphones.

## Baton U4: the gun and the body
- [ ] Walk, run and crouch at human speeds with feet planted.
- [ ] A fictional rifle: recoil you can feel, a small flash that never fills the sight, casings, a clear sight,
  and a reload where the hands and magazine look right. R always answers (says "Magazine full").
- [ ] First and third person; hit marker; health and ammo feedback; mouse speed and volume settings.
- Check: a clip of firing, aiming and reloading in both views; Nathan says it feels right.

## Baton U5: the street
- [ ] Rubble in heaps where something broke, not pebbles spread evenly. Cracked, patched, stained road and kerbs.
- [ ] Buildings with window depth, shop fronts, weathering and no obvious repeats.
- [ ] Day and night. At night zombies are still visible at 30 m.
- Check: before and after pictures from fixed cameras, day and night; frame rate not lower.

## Baton U6: command from above (the point of the game)
- [ ] Overseer view of the same world: squads, move, attack, hold, fall back; pause and slow.
- [ ] Take over any soldier and leave again; Tab to the next; radio calls from a squad in trouble.
- [ ] Soldier AI that takes cover, reloads, covers friends, retreats; named soldiers who stay dead.
- [ ] The tests in `PLAN.md` section 7, as Unreal automation tests, with `tests/` as the reference.
- Check: those tests pass; a squad holds the crossroads alone for 3 minutes, and loses if badly placed.

## Baton U7: the horde
- [ ] Hundreds of zombies with crowd movement, noise drawing them, piling at barriers, detail levels
  (look at Unreal's Mass and animation budgeting; check the docs for 5.9).
- Check: on the Omen at 1080p, 300 active zombies and 24 soldiers at 60 fps; 600 at 45 or better.

## Baton U8: the crossroads, finished
Nothing placeholder anywhere; mockups 1 and 5 for real. **Nathan decides.**
## Baton U9: the tank and the flank
One fictional tank, AI or player; breaks walls, crushes cars. The flanking story in `PLAN.md` section 1 plays.
## Baton U10: air support
Mortars, bombing run, supply drop, medevac, then the AC-130 thermal view. Friendly fire on. Mockups 2 and 3.
## Baton U11: lasting damage and the morning after
Breakable buildings, fires, craters, civilians, save and load, results built from the real battle (mockup 4).
## Baton U12: a short campaign
Three districts, earning support, difficulty, teaching switching in the first two minutes.
## Baton U13: ship it
Sound and music pass, menus, rebinding, controller, accessibility, notices, Steam page (check Steam's current
rules). **Nothing is published until Nathan says "publish".**

## How each chat works
From https://code.claude.com/docs/en/best-practices: one task per fresh chat; a check that passes or fails;
evidence, not claims; after two failed fixes, start again with a better brief.
What helps from Nathan: one problem per line, what he was doing, a clip or screenshot, and an example of "right".
