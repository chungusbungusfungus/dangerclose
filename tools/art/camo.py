"""Our own fictional field pattern, evaluated in 3D so it has no seams."""
import numpy as np
import tex

BASE = np.array([0.40, 0.375, 0.295])
TONES = [  # colour, noise scale, threshold, seed
    (np.array([0.30, 0.32, 0.245]), 15.0, 0.52, 3),
    (np.array([0.285, 0.235, 0.175]), 21.0, 0.59, 11),
    (np.array([0.49, 0.455, 0.355]), 27.0, 0.63, 23),
    (np.array([0.19, 0.185, 0.14]), 42.0, 0.67, 41),
]


def colour(p):
    out = np.broadcast_to(BASE, p.shape).copy()
    # soft two-tone ground, so the gaps between blotches are never one flat colour
    wash = tex.smooth(0.35, 0.65, tex.fbm(p, 11, 3, 2))
    out = tex.mix(out, np.array([0.37, 0.37, 0.285]), wash)
    warp = np.stack([tex.fbm(p, 26, 3, s) - 0.5 for s in (5, 6, 7)], -1) * 0.026
    q = (p + warp) * np.array([1.0, 1.0, 1.25])
    for c, scale, th, seed in TONES:
        m = tex.smooth(th - 0.010, th + 0.010, tex.fbm(q, scale, 3, seed))
        out = tex.mix(out, c, m)
    # small broken flecks that keep the edges busy up close
    for c, scale, th, seed in ((TONES[2][0], 95.0, 0.76, 51), (TONES[3][0], 120.0, 0.76, 53)):
        out = tex.mix(out, c, tex.smooth(th - 0.015, th + 0.015, tex.fbm(q, scale, 2, seed)))
    return out
