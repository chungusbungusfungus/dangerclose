"""Generated PBR surfaces for buildings and streets. Our own work; no outside images."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from pathlib import Path
import tex


def _save(out, name, col, h=None, rough=None, strength=2.0):
    tex.save(out / f'{name}.jpg', col, 86)
    if h is not None:
        tex.save(out / f'{name}_n.jpg', tex.normal_map(h.astype(np.float32), strength), 88)
    if rough is not None:
        tex.save(out / f'{name}_r.jpg', np.dstack([np.clip(rough, 0.03, 1)] * 3), 80)


def brick(out, size=2048):
    """2.25 m x 2.40 m of running-bond brick: 10 bricks by 32 courses."""
    cols, rows = 10, 32
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    wob = (tex.tile_fbm(size, 24, 3, 1) - 0.5) * 0.07
    row = y / size * rows + wob
    ri = np.floor(row).astype(int) % rows
    col_ = x / size * cols + (ri % 2) * 0.5 + wob * 0.4
    ci = np.floor(col_).astype(int) % cols
    fx, fy = col_ - np.floor(col_), row - np.floor(row)
    # distance to the joint in metres, with ragged edges
    rag = (tex.tile_fbm(size, 90, 3, 2) - 0.5) * 0.007
    dx = np.minimum(fx, 1 - fx) * 0.225 + rag
    dy = np.minimum(fy, 1 - fy) * 0.075 + rag
    face = tex.smooth(0.0042, 0.0072, np.minimum(dx, dy))
    rng = np.random.default_rng(7)
    per = rng.random((rows, cols, 3)).astype(np.float32)
    a, b = per[ri, ci, 0], per[ri, ci, 1]
    base = tex.mix([0.40, 0.155, 0.095], [0.52, 0.25, 0.15], a)
    base = tex.mix(base, [0.25, 0.11, 0.09], tex.smooth(0.78, 0.9, b))
    base = tex.mix(base, [0.58, 0.36, 0.23], tex.smooth(0.90, 0.95, per[ri, ci, 2]))
    blotch = tex.tile_fbm(size, 40, 4, 3)
    fine = tex.tile_fbm(size, 320, 2, 4)
    base = base * (0.72 + 0.56 * blotch)[..., None] * (0.85 + 0.3 * fine)[..., None]
    pits = tex.smooth(0.70, 0.78, tex.tile_fbm(size, 180, 2, 5))
    base = base * (1 - pits * 0.35)[..., None]
    mortar = np.array([0.55, 0.51, 0.45], np.float32) * (0.75 + 0.5 * tex.tile_fbm(size, 150, 3, 6))[..., None]
    col = tex.mix(mortar, base, face)
    efflor = tex.smooth(0.6, 0.85, tex.tile_fbm(size, 5, 5, 8))
    col = tex.mix(col, [0.66, 0.60, 0.54], efflor * 0.22)
    soot = tex.smooth(0.5, 0.8, tex.tile_fbm(size, 4, 5, 9))
    col = col * (1 - soot * 0.22)[..., None]
    h = face * (2.6 + (blotch - 0.5) * 2.2 + (per[ri, ci, 2] - 0.5) * 0.9) + fine * 0.9 - pits * face * 1.4 + (1 - face) * fine * 1.4
    _save(out, 'brick', col, h, 0.88 - face * 0.08 + (fine - 0.5) * 0.15, 1.8)


def stone(out, name, colour, seed, size=1024, joints=False):
    broad, mid, fine = tex.tile_fbm(size, 4, 6, seed), tex.tile_fbm(size, 30, 4, seed + 1), tex.tile_fbm(size, 220, 2, seed + 2)
    col = np.asarray(colour, np.float32) * (0.62 + 0.76 * broad)[..., None] * (0.82 + 0.36 * mid)[..., None] * (0.9 + 0.2 * fine)[..., None]
    pits = tex.smooth(0.72, 0.8, tex.tile_fbm(size, 140, 2, seed + 3))
    col = col * (1 - pits * 0.3)[..., None]
    stain = tex.smooth(0.55, 0.78, tex.tile_fbm(size, 6, 5, seed + 4))
    col = tex.mix(col, [0.20, 0.17, 0.12], stain * 0.35)
    warp = (tex.tile_fbm(size, 12, 4, seed + 5) - 0.5) * 0.5
    cracks = tex.smooth(0.012, 0.0, np.abs(tex.tile_fbm(size, 5, 4, seed + 6) + warp * 0.2 - 0.5)) * tex.smooth(0.5, 0.65, tex.tile_fbm(size, 3, 3, seed + 7))
    col = col * (1 - cracks * 0.55)[..., None]
    h = mid * 1.6 + fine * 0.9 - pits * 1.2 - cracks * 2.5
    _save(out, name, col, h, 0.85 - stain * 0.15 + (fine - 0.5) * 0.15, 1.4)


def asphalt(out, size=2048):
    """6 m x 6 m of worn road."""
    y, x = np.mgrid[0:size, 0:size]
    broad = tex.tile_fbm(size, 4, 6, 41)
    grain = tex.tile_fbm(size, 512, 2, 42)
    stones = tex.smooth(0.60, 0.72, tex.tile_fbm(size, 420, 1, 43))
    col = np.array([0.155, 0.152, 0.150], np.float32) * (0.7 + 0.6 * broad)[..., None] * (0.7 + 0.6 * grain)[..., None]
    col = tex.mix(col, [0.36, 0.34, 0.31], stones * 0.55)
    warp = tex.tile_fbm(size, 16, 4, 44) - 0.5
    cr = np.abs(tex.tile_fbm(size, 6, 5, 45) + warp * 0.12 - 0.5)
    cracks = tex.smooth(0.010, 0.001, cr) * tex.smooth(0.42, 0.58, tex.tile_fbm(size, 3, 3, 46))
    col = col * (1 - cracks * 0.7)[..., None]
    oil = tex.smooth(0.62, 0.8, tex.tile_fbm(size, 8, 5, 47))
    col = col * (1 - oil * 0.35)[..., None]
    patch = tex.smooth(0.655, 0.665, tex.tile_fbm(size, 3, 3, 48))
    col = tex.mix(col, col * 0.6, patch)
    h = grain * 1.4 + stones * 1.8 - cracks * 3.5 + patch * 1.0
    _save(out, 'asphalt', col, h, 0.93 - oil * 0.28 + (grain - 0.5) * 0.2, 1.3)
    # puddle mask, sampled at a much larger scale by the road shader
    p = tex.tile_fbm(1024, 5, 6, 49)
    tex.save(out / 'puddles.jpg', np.dstack([tex.smooth(0.545, 0.575, p)] * 3), 90)


def cloth(out, name, colour, seed, size=1024, weave=7.0, ribbed=False):
    y, x = np.mgrid[0:size, 0:size]
    w = (np.abs(np.sin(x / weave * math.pi)) * ((np.floor(y / weave) % 2) * 0.6 + 0.4)
         + np.abs(np.sin(y / weave * math.pi)) * ((np.floor(x / weave) % 2) * 0.6 + 0.4)) * 0.5
    wr = tex.tile_fbm(size, 5, 5, seed)
    wr2 = tex.tile_fbm(size, 17, 4, seed + 1)
    dirt = tex.smooth(0.45, 0.78, tex.tile_fbm(size, 7, 6, seed + 2))
    col = np.asarray(colour, np.float32) * (0.82 + 0.36 * wr)[..., None] * (0.82 + 0.3 * w)[..., None] * (0.9 + 0.2 * tex.tile_fbm(size, 200, 2, seed + 3))[..., None]
    col = tex.mix(col, [0.27, 0.21, 0.14], dirt * 0.55)
    h = w * 1.3 + wr * 7 + wr2 * 3
    _save(out, name, col, h, 0.9 - 0.05 * w, 1.3)


def wood(out, size=1024):
    grain = tex.tile_fbm((size, size), 3, 4, 61, cells_y=90)
    fine = tex.tile_fbm(size, 300, 2, 62)
    col = tex.mix([0.20, 0.13, 0.08], [0.40, 0.29, 0.18], grain) * (0.85 + 0.3 * fine)[..., None]
    _save(out, 'wood', col, grain * 2 + fine * 0.5, 0.7 + (grain - 0.5) * 0.3)


def paint(out, size=1024):
    """Grimy chipped paint, tinted in the game: frames, doors, metalwork."""
    broad = tex.tile_fbm(size, 5, 6, 71)
    fine = tex.tile_fbm(size, 200, 2, 72)
    col = np.ones((size, size, 3), np.float32) * (0.72 + 0.4 * broad)[..., None] * (0.93 + 0.14 * fine)[..., None]
    chip = tex.smooth(0.69, 0.705, tex.tile_fbm(size, 16, 5, 73))
    col = tex.mix(col, [0.32, 0.22, 0.15], chip * 0.9)
    rust = tex.smooth(0.55, 0.8, tex.tile_fbm(size, 9, 5, 74))
    col = tex.mix(col, [0.45, 0.27, 0.14], rust * 0.35)
    _save(out, 'paint', col, fine * 0.4 - chip * 1.5 + broad, 0.55 + rust * 0.3 + chip * 0.2 + (fine - 0.5) * 0.1, 1.2)


def decals(out):
    """Alpha maps: rain streaks, street-level grime, scorch."""
    w, h = 512, 1024
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    lines = tex.smooth(0.42, 0.72, tex.tile_fbm((h, w), 48, 3, 81, cells_y=2))
    a = lines * tex.smooth(1.0, 0.1, y / h) ** 1.5 * tex.smooth(0, 0.12, x / w) * tex.smooth(1, 0.88, x / w)
    a *= 0.6 + 0.8 * tex.tile_fbm((h, w), 6, 4, 82, cells_y=12)
    tex.save(out / 'streaks.png', np.dstack([np.full((h, w), v, np.float32) for v in (0.09, 0.075, 0.055)] + [np.clip(a, 0, 1)]))
    size = 1024
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    g = tex.tile_fbm(size, 9, 6, 83)
    a = tex.smooth(0.3, 1.0, y + (g - 0.5) * 1.1) * 0.85
    tex.save(out / 'grime.png', np.dstack([np.full((size, size), v, np.float32) for v in (0.085, 0.07, 0.05)] + [np.clip(a, 0, 1)]))


def paper(out):
    """Posters and litter: our own made-up notices."""
    def font(s):
        for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
            if Path(p).exists():
                return ImageFont.truetype(p, s)
        return ImageFont.load_default(s)

    sheet = Image.new('RGB', (1024, 512), (190, 182, 160))
    d = ImageDraw.Draw(sheet)
    d.rectangle((8, 8, 504, 504), outline=(140, 40, 30), width=14)
    d.text((34, 40), 'CURFEW', font=font(112), fill=(140, 40, 30))
    d.text((34, 180), 'STAY INDOORS 8 PM - 6 AM', font=font(30), fill=(30, 28, 25))
    for i in range(7):
        d.line((34, 250 + i * 30, 470 - (i % 3) * 60, 250 + i * 30), fill=(70, 66, 58), width=9)
    d.rectangle((512, 0, 1024, 512), fill=(206, 190, 120))
    d.text((552, 30), 'MISSING', font=font(104), fill=(30, 28, 25))
    d.rectangle((610, 170, 920, 400), fill=(120, 112, 96))
    d.ellipse((715, 200, 815, 310), fill=(82, 74, 62))
    d.pieslice((665, 300, 865, 500), 180, 360, fill=(82, 74, 62))
    d.text((590, 420), 'LAST SEEN ON FIFTH', font=font(34), fill=(30, 28, 25))
    a = np.asarray(sheet, np.float32) / 255
    a = a * (0.75 + 0.4 * tex.tile_fbm((512, 1024), 8, 6, 91, cells_y=4))[..., None]
    tex.save(out / 'posters.jpg', a, 88)


def sign(out, name, text, bg, fg, size=(1024, 160)):
    def font(s):
        for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
            if Path(p).exists():
                return ImageFont.truetype(p, s)
        return ImageFont.load_default(s)

    img = Image.new('RGB', size, bg)
    d = ImageDraw.Draw(img)
    f = font(104)
    w = d.textlength(text, font=f)
    d.text(((size[0] - w) / 2, 22), text, font=f, fill=fg)
    d.rectangle((10, 10, size[0] - 11, size[1] - 11), outline=fg, width=4)
    a = np.asarray(img, np.float32) / 255
    wear = tex.smooth(0.56, 0.72, tex.tile_fbm((size[1], size[0]), 26, 5, hash(text) % 97, cells_y=5))
    a = tex.mix(a, a * 0.5 + 0.18, wear)
    a *= (0.7 + 0.5 * tex.tile_fbm((size[1], size[0]), 6, 5, 93, cells_y=2))[..., None]
    tex.save(out / f'{name}.jpg', a, 90)


def build(out):
    brick(out)
    stone(out, 'stone', (0.56, 0.52, 0.45), 11)
    stone(out, 'concrete', (0.40, 0.39, 0.36), 21)
    stone(out, 'tar', (0.10, 0.095, 0.09), 31, 512)
    asphalt(out)
    cloth(out, 'burlap', (0.45, 0.40, 0.29), 51, weave=6.0)
    cloth(out, 'canvas', (0.80, 0.78, 0.72), 55, size=512, weave=4.0)
    wood(out, 512)
    paint(out, 512)
    decals(out)
    paper(out)
    sign(out, 'sign_drug', 'MERCER DRUG', (38, 74, 58), (224, 214, 182))
    sign(out, 'sign_diner', 'LANTERN DINER', (132, 44, 30), (236, 220, 180))
    sign(out, 'sign_tap', 'OLD MILL TAP', (52, 50, 36), (222, 188, 112))
    sign(out, 'sign_hardware', 'HARLAN HARDWARE', (178, 140, 52), (34, 30, 24))
