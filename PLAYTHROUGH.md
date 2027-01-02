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

- Play: `play.bat` at the repo root. Escape quits.
- On a fresh copy of the repo: `casting.ps1` and `street.ps1`, then `sounds.py` and `retarget.py` (see their first lines), then `unreal/Tools/build.ps1`.
- Checked: compiles; five hands-off games (`-dcauto`) are won in about 6 minutes; two in-game pictures (`sh Tools/shot.sh`) match the mock-ups closely; 14 to 17 ms a frame at 1920x1080 in wave 1.
- NOT checked: a person on keyboard and mouse, sound by ear, frame rate with a full horde.
- Rough: soldiers are the kit soldier in one firing pose and slide when they move (the green MetaHuman has no rifle animations); no smoke, explosions or radio strikes; the hands-off game never loses, so difficulty needs a real player.
