"""Our own fictional field pattern, evaluated in 3D so it has no seams."""
import numpy as np
import tex

BASE = np.array([0.43, 0.40, 0.30])
TONES = [  # colour, noise scale, threshold, seed
    (np.array([0.33, 0.34, 0.23]), 9.0, 0.53, 3),
    (np.array([0.27, 0.22, 0.15]), 13.0, 0.60, 11),
    (np.array([0.57, 0.52, 0.39]), 18.0, 0.62, 23),
    (np.array([0.17, 0.17, 0.13]), 34.0, 0.68, 41),
]


def colour(p):
    out = np.broadcast_to(BASE, p.shape).copy()
    warp = np.stack([tex.fbm(p, 14, 3, s) - 0.5 for s in (5, 6, 7)], -1) * 0.07
    q = (p + warp) * np.array([1.0, 1.0, 1.7])
    for c, scale, th, seed in TONES:
        m = tex.smooth(th - 0.012, th + 0.012, tex.fbm(q, scale, 3, seed))
        out = tex.mix(out, c, m)
    return out
