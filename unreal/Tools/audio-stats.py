"""Length, level, brightness and clipping of WAV files. Usage: python -I Tools/audio-stats.py file.wav..."""
import array, cmath, math, sys, wave


def fft(x):
    n = len(x)
    if n == 1:
        return x
    even, odd = fft(x[0::2]), fft(x[1::2])
    t = [cmath.exp(-2j * math.pi * k / n) * odd[k] for k in range(n // 2)]
    return [even[k] + t[k] for k in range(n // 2)] + [even[k] - t[k] for k in range(n // 2)]


def db(v):
    return 20 * math.log10(max(v, 1e-6))


def load(path):
    w = wave.open(path, 'rb')
    ch, rate = w.getnchannels(), w.getframerate()
    x = array.array('h', w.readframes(w.getnframes()))
    return ch, rate, [sum(x[i:i + ch]) / ch / 32768 for i in range(0, len(x), ch)]


if __name__ == '__main__':
    print('%-10s %2s %6s %6s %6s %7s %6s %6s' % ('name', 'ch', 'sec', 'peak', 'rms', 'centre', 'hi%', 'attack'))
    for path in sys.argv[1:]:
        ch, rate, x = load(path)
        peak = max(map(abs, x))
        rms = math.sqrt(sum(v * v for v in x) / len(x))
        power = [0.0] * 1024
        for s in range(0, len(x) - 2048, 4096):
            f = fft([x[s + i] * (0.5 - 0.5 * math.cos(2 * math.pi * i / 2047)) for i in range(2048)])
            for k in range(1024):
                power[k] += abs(f[k]) ** 2
        total = sum(power) or 1
        centre = sum(p * k * rate / 2048 for k, p in enumerate(power)) / total
        high = sum(power[int(4000 * 2048 / rate):]) / total
        attack = next(i for i, v in enumerate(x) if abs(v) > peak / 2) / rate
        print('%-10s %2d %6.2f %6.1f %6.1f %7.0f %6.1f %6.2f' % (path.split('/')[-1][:-4], ch, len(x) / rate, db(peak), db(rms), centre, 100 * high, attack))
