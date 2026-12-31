# Danger Close (working title)

A single-player PC game where you command the military in a zombie outbreak. Run the battle from above, then take over any soldier or vehicle in first person. Both views are the same battle, so everything you do in one shows up in the other.

![Overseer view of a squad holding an intersection](mockups/1-on-the-street.png)

**Status:** a one-block demo is playable.

## Play the demo (Windows)

1. Install Node.js 22 or newer from [nodejs.org](https://nodejs.org).
2. Get this branch: `git clone -b claude/optimistic-pasteur-76nybu https://github.com/chungusbungusfungus/dangerclose.git`
3. Double-click `play.bat` in the folder. The first run installs; a browser tab then opens. Use Chrome or Edge.

WASD move, Shift run, mouse look, left click fire, right click aim, R reload, E strike, V first or third person,
Tab next soldier, F overhead, P or Esc pause, backquote for frame rate. If it runs slowly, add `?quality=low` to the
address. The old two-squad battle is at `?mode=battle`.

| File | What it is |
|---|---|
| [PLAN.md](PLAN.md) | The full baton plan, including all five mockups |
| [STATUS.md](STATUS.md) | Where the work is right now. Start here |
| [CLAUDE.md](CLAUDE.md) | Rules Claude Code follows in every chat |
| [ASSETS.md](ASSETS.md) | Source and license of every outside asset |
| [reference-code/](reference-code/) | The code that drew the mockups |

Private project. The mockups show layout and mood, not final art quality.
