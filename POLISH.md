# Polish relay: make the one-block demo play and look right

This is the current work. It comes before the rest of `PLAN.md`. One baton per chat.

## What Nathan said (2026-12-31, after playing on the Omen)
- "Massive frame drops." "I should be able to play it. On this graphics card, especially since it's not a full game."
- Teammates dying play zombie sounds.
- Not every zombie should make a sound dying. Some on death, some while walking, some never. "There's too much."
- Sound has no depth: every zombie sounds right next to him.
- "The way people die is stupid." Bodies turn to unreal angles.
- Zombies attacking up close look terrible.
- The rocks on the ground don't look great.
- Polish as much as possible, with every reliable free motion capture, sound, texture and model source. Gather them
  before doing the work. Research what makes Claude work better.
- "Should I be using Unreal Engine? And letting you have access to my Omen?"

## How every baton works
From Anthropic's Claude Code guidance (https://code.claude.com/docs/en/best-practices): each task needs a check
that passes or fails, evidence instead of claims, a fresh chat per task, and a new approach after two failed
corrections.
- Read `STATUS.md`, this file's current baton, and only the code it names. No subagents unless truly needed
  (Nathan wants usage saved).
- Every fix has a check written below. Run it and show the result. A picture or a number, never "looks good".
- Say what was not checked. Nothing was heard by ear or run on the Omen unless it says so.
- Commit and push to `claude/optimistic-pasteur-76nybu` (no pull request). Update `STATUS.md`, tick the baton,
  send Nathan what to try, then start the next chat.
- Ask Nathan before money, accounts, licence terms, installs on his PC, or publishing.

What helps from Nathan (not required): one complaint per line, what he was doing when it happened, a screenshot
or short clip, and what "right" looks like (a game or video to copy the feel of, never its assets).

## Where things stand
- Fixed on 2026-12-31, not yet felt on his PC: all bodies and effects upload behind the loading screen; one blood
  material (each kill used to compile a new shader); zombie shadows only within 12 m; half-resolution ambient
  occlusion; distance, echo and direction in the sound. `npm run bench` plays the game in his Chrome and
  writes `bench.json` (never run yet).
- His PC: NVIDIA RTX card plus Intel UHD. The game is at `D:\GameDev\dangerclose` (`play.bat`). A cloud chat
  cannot reach that folder. The session "Game setup and GPU configuration" on the Omen can run commands there;
  it asked for Chrome view access, which needs Nathan's approval. Browsers are view-only to computer use, so
  measuring is done with `npm run bench`, not by clicking.

## Sources (checked 2026-12-31; download and log in `ASSETS.md` before use)

| Source | For | Licence | State |
|---|---|---|---|
| https://quaternius.com/packs/universalanimationlibrary.html (also opengameart `universal-animation-library`) | death, crawl, jog, sprint | CC0 | read |
| https://quaternius.com/packs/universalanimationlibrary2.html (in use: zombie walk, idle, scratch) | zombie moves, hit combos | CC0 | read |
| CMU mocap, https://github.com/una-dinosauria/cmu-mocap (in use) | walks, falls | free, no restrictions | used in leg 0 |
| https://polyhaven.com (`rock_07`, `rock_09`, `concrete_road_barrier_02`; textures `concrete_debris`, `cracked_concrete`, `damaged_concrete_floor*`, `asphalt_0*`) | rubble, road | CC0 | read |
| https://ambientcg.com | ground and wall textures | CC0 | licence read |
| https://files.makehumancommunity.org (in use) | people and clothes | CC0 per pack | used |
| opengameart `grunts-male-death-and-pain` | soldiers' pain and death | CC0 | licence read |
| opengameart `male-gruntyelling-sounds` | more soldier voices | OGA-BY 3.0 and CC0: use the CC0 option | licence read |
| opengameart `80-cc0-creature-sfx`, `ghost-monster-voice-moaning-growling` | zombie variety | CC0 | licence read |
| opengameart `8-wet-squish-slurp-impacts`, `2-wooden-squish-splatter-sequences`, `squish-sounds-effects` | bites, hits | CC0 | licence read |
| opengameart `metal-footsteps-on-concrete` | footsteps | CC0 | licence read |
| opengameart `the-free-firearm-sound-library` (in use) | gunfire | CC0 | used |
| https://sonniss.com/gameaudiogdc | impacts, ambience | unread | refused us (403); confirm licence first |
| https://kenney.nl (audio) | impacts, steps | unread | refused us (403) |
| https://rancidmilk.itch.io/free-character-animations | more motion | unread | refused us (403) |
| Mixamo | zombie attacks and deaths | free in games; needs an Adobe account | ask Nathan |
| Unreal Game Animation Sample (500+ clips), Fab free packs | only if moving to Unreal | Epic terms | ask Nathan |

Bullet impacts and body falls have no checked source yet: find a CC0 one, or keep the synthesised ones.

## Baton 0: gather everything (no game code)
- [ ] Download every row marked read or used that Batons 2 to 5 need, into a folder outside the repo. Try the
  unread ones once; skip any that stays refused.
- [ ] Log each file to be shipped in `ASSETS.md` with source, licence and link.
- Check: a list of files with their licences; `ASSETS.md` rows match.

## Baton 1: frame rate (first, because nothing else matters if it drops)
- [ ] Get real numbers: ask Nathan to run, or have the Omen session run, `git pull` then `npm run bench`. It
  reports average, 95th and 99th percentile and worst frame for both graphics settings, and the graphics chip.
- [ ] Confirm it says NVIDIA, not Intel, and WebGPU.
- [ ] Fix what the numbers show. Likely: about 1,200 to 2,000 draw calls (merge each zombie into one or two
  meshes with a shared texture atlas; instance distant ones), triangles (lower source models, not runtime
  thinning), per-frame CPU in `view-overseer/actors.ts`, shader stalls, screen resolution.
- Check: on the Omen at 1080p or its own screen, 40 zombies: average 60 fps, 99th percentile under 33 ms, no
  frame over 100 ms after loading.
- **Nathan decides** after the numbers: stay in the browser or move to Unreal (below).

## Baton 2: sound (`audio/sound.ts`, `tools/sounds.py`)
- [ ] Soldiers die and get hurt with human voices. Today a soldier's death plays a zombie growl (the `death`
  branch uses `growl` for both).
- [ ] Each zombie gets a voice from its id: about 25% groan while walking, 25% cry out only when dying, 5% do
  both, the rest are silent. At most 3 voices at once, nearest first. Attacks still growl.
- [ ] Depth: keep distance, echo and direction; tune level and far-off muffling by ear. Walls between you and
  the sound muffle it.
- [ ] Body falls, footsteps on road, bullet hits on flesh, brick, metal. Lower the wind under it all.
- Check: unit test for the voice shares and the cap; rendered levels at 2, 10 and 30 m; Nathan listens with
  headphones.

## Baton 3: dying (`characters/ragdoll.ts`, `characters/fall.ts`, `view-overseer/actors.ts`)
- [ ] Joint limits: necks, knees, elbows, spine and hips cannot bend past a human's range or twist.
- [ ] Play a recorded death (Universal Animation Library) for the first half second, then hand over to the
  ragdoll with its speed; shot direction and headshots pick the clip.
- [ ] Soldiers drop their rifle instead of holding it. Bodies do not pass through each other or walls.
- Check: a test that no joint exceeds its limit over 100 random falls; a strip of pictures of 8 falls.

## Baton 4: attacks up close
- [ ] Zombies stop at arm's length, not inside the camera or each other.
- [ ] Attack with real clips (scratch now, grab and bite), hands reaching the victim, timed to the damage.
- [ ] You feel it: camera jolt, blood on the screen edge, the sound, a shove with E that visibly staggers them.
- [ ] Zombies react when hit (stagger by where the round lands); crawlers when legs are shot.
- Check: first- and third-person pictures of an attack at 0.5 m, start, middle and end.

## Baton 5: the street (`buildings/level.ts`, `buildings/props.ts`)
- [ ] Replace the rock and litter scatter with scanned rubble in heaps where something broke, not evenly spread.
- [ ] Road with cracks, patches and stains; kerbs; fewer repeated pieces.
- [ ] Night readable: zombies visible at 30 m (rim light or lamps), still dark.
- Check: before and after pictures from the same camera, day and night, and the bench numbers have not dropped.

## Baton 6: the rest of the polish
- [ ] Soldiers' feet stop sliding; side and back steps from real clips.
- [ ] Recoil, reload and weapon sway tuned with Nathan; hit marker; ammo and health feedback.
- [ ] Menu: volume, mouse speed, graphics, restart. Waves announced.
- [ ] Third-party notices shipped (three.js MIT, DejaVu).
- Check: a full run from title to death to restart, with pictures; Nathan's list of what still looks fake.

## Should this be Unreal?
An RTX card should run this scene easily, so the drops point at how it is built for the browser. Not proven until
Baton 1 measures it.

| | Stay in Three.js | Move to Unreal |
|---|---|---|
| Looks and crowds | hand-built; limited | much stronger lighting, animation and crowd tools |
| Work | fix what is there | rebuild nearly everything; the sim's rules carry over as design, not code |
| Who can test | cloud chats, headless | needs chats running on the Omen; large downloads; Epic licence to accept |
| Sharing | a web link | an installed program |

Recommendation: do Baton 1. If the targets cannot be met, or Nathan wants a look the browser cannot give, move to
Unreal before spending Batons 3 to 6 here.
