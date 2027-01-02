# To-do: a playable run in Unreal (asked by Nathan, 2027-01-01)

Goal: Nathan double-clicks one file and plays: night street (look D), fight in first person, press Tab to command
from above, push the barriers out, win or lose. Covers the core of `UNREAL.md` R2 to R5, at first-pass quality.
Nathan asked for this as one run, so it replaces "one baton per chat" for this list. Work top to bottom; tick,
commit and push after each step, so a new chat can continue from the first unticked box.

- [x] 1. C++ game in `unreal/Source/` (Visual Studio 2026 is at `D:\VisualStudio\2026`): gray-box street with two
      intersections and barriers, soldiers, zombies that walk at them and attack. Port the rules from `sim/*.ts`.
      Proof: it compiles and an automated test runs a fight.
- [x] 2. First person: move, shoot, recoil, reload (R always answers), health and ammo on screen, restart.
- [x] 3. Tab to overseer view; click a soldier to drop in; push barriers out when clear; buy a soldier or barrier.
      `play.bat` at the repo root starts the game. **Send Nathan a first playable here.**
- [x] 4. Art: the street from `unreal/Tools/street.py`, the green MetaHuman soldier (`dress.py`, `tint.py`), the
      current free zombie retargeted so the Fab walk, attack and death clips play on it.
- [x] 5. Sound from `public/assets/audio/`, quieter with distance; most zombies silent.
- [x] 6. Check: 60 fps at Nathan's resolution (`stat unit`), screenshots from both views, a scripted play to the
      end. Update `STATUS.md`, say plainly what is rough or untested.

Not in this run: tank, UAV, air strikes, AC-130, campaign (`UNREAL.md` R8 on).

Save usage: no subagents, short messages, check with logs and few screenshots. After two failed fixes, note it and
move on. Ask Nathan (with a phone push) only for installs, licences, money or something only they can press.

## Done 2027-01-01, and what is still rough

- Play: `play.bat` at the repo root. Escape quits. Q calls an air strike; [ and ] change mouse speed.
- On a fresh copy of the repo: `casting.ps1` and `street.ps1`, then `sounds.py`, `retarget.py` and `fx.py` (see their first lines), then `unreal/Tools/build.ps1`.
- Checked by script: `sh Tools/test.sh` (from `unreal/`) plays five games with nobody at the controls and presses the keys; `sh Tools/shot.sh -dchorde` takes pictures with 60 zombies and an air strike (16 to 17 ms a frame at 1920x1080).
- NOT checked: a person playing it, and sound by ear.
- Rough: explosions and smoke are simple shapes; soldiers do not turn their bodies to aim up or down; one zombie model; whether the difficulty is right needs a real player.

## Balance (2027-01-01, 200 computer games each)

| Who is playing | Wins | Where it loses |
| --- | --- | --- |
| Nobody (only pushes the barriers out) | 0% | wave 3 |
| Commands from above: buys soldiers, calls strikes | 40% | mostly wave 3, then 5 and 6 |
| Commands and also fights as a soldier | 82% | mostly wave 6 |

Run again with `sh Tools/balance.sh` from `unreal/` (settings can be overridden, see the script). `-dcbot` plays three whole games inside the real game. A computer is not a person: expect to adjust after real play. Fixed on the way: zombies snagged on sandbag corners, so a wave could never end.
