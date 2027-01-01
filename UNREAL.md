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

## Baton U2: the rules of the battle
- [ ] The overseer view and first person on one world: groups, orders, take control of any soldier and leave
  again. Port the behaviour from `sim/` and keep its tests' cases as Unreal automation tests.
## Baton U3: dying, attacking, sound
## Baton U4: the street (rubble, road, night you can see in, destruction)
## Baton U5: support and vehicles (bombers, AC-130, tank), then the rest of `PLAN.md`
Write each one out in detail when the one before it passes.
