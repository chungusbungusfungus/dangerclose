"""Level of each test sound in Saved/BouncedWavFiles/AudioTest.wav, left and right (see ADCGameMode::AudioTest).

Usage (from unreal/): sh Tools/audio-test.sh
"""
import array, math, sys, wave

w = wave.open(sys.argv[1], 'rb')
ch, rate = w.getnchannels(), w.getframerate()
x = array.array('h', w.readframes(w.getnframes()))
names = ['zombie voice', 'zombie death', 'rifle']
spots = ['2 m ahead', '8 m ahead', '16 m ahead', '28 m ahead', '40 m ahead', '8 m left', '8 m right', '8 m behind']


def db(part):
    return 20 * math.log10(max(math.sqrt(sum(v * v for v in part) / len(part)) / 32768, 1e-6)) if part else -120


print('%-13s %-11s %7s %7s  (loudest 0.2 s, dB below full scale)' % ('sound', 'where', 'left', 'right'))
for n, name in enumerate(names):
    for i, spot in enumerate(spots):
        start = int((2 + (n * 8 + i) * 2 - 0.4) * rate)
        out = []
        for c in range(2):
            side = x[start * ch + c:(start + int(1.95 * rate)) * ch:ch]
            step = int(0.2 * rate)
            out.append(max(db(side[s:s + step]) for s in range(0, max(1, len(side) - step), step // 4)))
        print('%-13s %-11s %7.1f %7.1f' % (name, spot, out[0], out[1]))
