# Cuts the downloaded CC0 recordings into the game's clips (public/assets/audio). Sources in ASSETS.md.
# Usage: python3 tools/sounds.py <folder with x/ and dl/>. Needs ffmpeg.
import array, subprocess, sys, os
src, out = sys.argv[1], 'public/assets/audio'
RATE = 44100

def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(RATE), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return array.array('f', raw)

def pieces(x, loud, gap, longest):
    """Where each sound starts and ends: louder than `loud` of the peak, parted by `gap` seconds of quiet."""
    top = max(map(abs, x))
    found, start, last = [], None, 0
    for i, v in enumerate(x):
        if abs(v) > top * loud:
            if start is None: start = i
            elif i - last > gap * RATE:
                found.append((start, last)); start = i
            last = i
    if start is not None: found.append((start, last))
    return [(a, min(b, a + int(longest * RATE))) for a, b in found]

def save(name, x, rate='96k'):
    top = max(map(abs, x)) or 1
    fade = min(len(x) // 3, int(0.12 * RATE))
    y = array.array('f', (v * 0.9 / top for v in x))
    for i in range(fade): y[len(y) - 1 - i] *= i / fade
    for i in range(min(40, len(y))): y[i] *= i / 40
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(RATE), '-ac', '1', '-i', '-', '-b:a', rate, f'{out}/{name}.mp3'], input=y.tobytes(), check=True)
    print(name, f'{len(y) / RATE:.2f} s')

def shots(name, files, many):
    n = 0
    for f in files:
        x = load(f'{src}/x/guns/Prepared SFX Library/{f}')
        for a, _ in pieces(x, 0.3, 0.25, 1):
            if n == many: return
            n += 1
            save(f'{name}{n}', x[max(0, a - 200):a + int(1.3 * RATE)])

shots('rifle', ['AR-15/D_32P.wav', 'AR-15/D_24P.wav'], 5)
shots('mg', ['AK-47/C_28P.wav'], 4)

n = 0
for f in [f'x/undead-moans/undead-{i}.ogg' for i in (1, 2, 3, 4)] + [f'x/zombiemoans_-_wav/ZombieMoans - Track {i} - ZombieMoan{i - 4}.wav' for i in (5, 6, 7)]:
    n += 1; save(f'moan{n}', load(f'{src}/{f}'), '64k')
x = load(f'{src}/dl/darsycho__zombie-moans_0.ogg')
for a, b in pieces(x, 0.08, 0.3, 3):
    if b - a > 0.8 * RATE and n < 13:
        n += 1; save(f'moan{n}', x[a:b], '64k')
for i, k in enumerate((1, 4, 7, 12, 16, 17, 18, 21), 1):
    save(f'growl{i}', load(f'{src}/x/zombies/zombies/zombie-{k}.wav'), '64k')

reload = load(f'{src}/dl/assaultriflereload1_0.wav')
save('reload', reload)
save('clip', load(f'{src}/dl/clipload1.wav'))
