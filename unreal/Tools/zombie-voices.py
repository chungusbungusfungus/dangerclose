"""Make the zombie voice, bite and death sounds from the CC0 recordings already in the game.

Usage (from unreal/): python -I Tools/zombie-voices.py Saved/AudioWav ../public/assets/audio
Saved/AudioWav comes from Tools/export-audio.py; then import with Tools/sounds.py.
The old clips were bright, as long as 2.5 s and about 15 dB louder than the rifle. These keep the darker
takes only, slow them slightly, take the hiss off and level them. A death is a short breath and a body fall.
"""
import array, math, random, sys, wave

src, out = sys.argv[1], sys.argv[2]
RATE = 44100
random.seed(7)


def load(name):
    w = wave.open('%s/%s.wav' % (src, name), 'rb')
    assert w.getframerate() == RATE and w.getnchannels() == 1
    return [v / 32768 for v in array.array('h', w.readframes(w.getnframes()))]


def slow(x, rate):
    n = int((len(x) - 1) / rate)
    y = []
    for i in range(n):
        p = i * rate
        j = int(p)
        y.append(x[j] + (x[j + 1] - x[j]) * (p - j))
    return y


def lowpass(x, hz, times=2):
    a = 1 - math.exp(-2 * math.pi * hz / RATE)
    for _ in range(times):
        s, y = 0.0, []
        for v in x:
            s += a * (v - s)
            y.append(s)
        x = y
    return x


def trim(x, longest):
    top = max(map(abs, x))
    start = next(i for i, v in enumerate(x) if abs(v) > top * 0.12)
    return x[max(0, start - 400):start + int(longest * RATE)]


def fade(x, rise, fall):
    r, f = int(rise * RATE), min(int(fall * RATE), len(x))
    y = list(x)
    for i in range(min(r, len(y))):
        y[i] *= i / r
    for i in range(f):
        y[-1 - i] *= (i / f) ** 2
    return y


def level(x, rms_db, peak_db=-3):
    top = max(map(abs, x))
    loud = [v for v in x if abs(v) > 0.02 * top]
    gain = 10 ** (rms_db / 20) / math.sqrt(sum(v * v for v in loud) / len(loud))
    gain = min(gain, 10 ** (peak_db / 20) / top)
    return [v * gain for v in x]


def save(name, x):
    w = wave.open('%s/%s.wav' % (out, name), 'wb')
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(RATE)
    w.writeframes(array.array('h', (int(max(-1, min(1, v)) * 32767) for v in x)).tobytes())
    print(name, '%.2f s' % (len(x) / RATE))


def thud(weight):
    """a body hitting the road: a low knock with a scuff of cloth"""
    n = int(0.45 * RATE)
    scuff = lowpass([random.uniform(-1, 1) for _ in range(n)], 420)
    y, phase = [], 0.0
    for i in range(n):
        t = i / RATE
        phase += 2 * math.pi * (45 + 55 * math.exp(-t * 30)) / RATE
        y.append(math.sin(phase) * math.exp(-t * 16) * 0.8 * weight + scuff[i] * math.exp(-t * 11) * 1.4)
    return fade(y, 0.004, 0.1)


# low, throaty takes only: moan1, 2, 4 and 10 were the shrill ones
for i, (name, rate) in enumerate([('moan5', 0.92), ('moan7', 0.9), ('moan8', 0.95), ('moan6', 0.88),
                                  ('moan11', 0.85), ('moan9', 0.85), ('growl6', 0.9), ('growl7', 0.86)], 1):
    save('zvoice%d' % i, level(fade(lowpass(trim(slow(load(name), rate), 1.7), 2600), 0.12, 0.45), -23))

for i, (name, rate) in enumerate([('growl2', 0.95), ('growl3', 0.9), ('growl1', 0.95)], 1):
    save('zbite%d' % i, level(fade(lowpass(trim(slow(load(name), rate), 0.7), 3200), 0.02, 0.25), -18))

for i, (name, rate, weight) in enumerate([('growl3', 0.72, 1.0), ('growl2', 0.68, 0.8), ('growl7', 0.7, 1.1), ('moan7', 0.75, 0.9)], 1):
    breath = level(fade(lowpass(trim(slow(load(name), rate), 0.42), 1500), 0.03, 0.3), -27, -8)
    fall = level(thud(weight), -20, -6)
    at = int(random.uniform(0.82, 0.95) * RATE)   # the falling clip lands about now
    y = [0.0] * (at + len(fall))
    for j, v in enumerate(breath):
        y[j] += v
    for j, v in enumerate(fall):
        y[at + j] += v
    save('zdeath%d' % i, y)
