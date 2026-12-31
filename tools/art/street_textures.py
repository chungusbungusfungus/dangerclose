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
    wear = tex.smooth(0.56, 0.72, tex.tile_fbm((size[1], size[0]), 26, 5, sum(map(ord, text)) % 97, cells_y=5))
    a = tex.mix(a, a * 0.5 + 0.18, wear)
    a *= (0.7 + 0.5 * tex.tile_fbm((size[1], size[0]), 6, 5, 93, cells_y=2))[..., None]
    tex.save(out / f'{name}.jpg', a, 90)


def extras(out):
    """Shop goods labels, spray paint, a faded painted advertisement, shop floor."""
    def font(s, serif=False):
        for p in ('/usr/share/fonts/truetype/dejavu/DejaVu%s-Bold.ttf' % ('Serif' if serif else 'SansCondensed'), '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
            if Path(p).exists():
                return ImageFont.truetype(p, s)
        return ImageFont.load_default(s)

    rng = np.random.default_rng(5)
    atlas = Image.new('RGB', (1024, 1024))
    d = ImageDraw.Draw(atlas)
    names = ['OATS', 'BEANS', 'SOAP', 'RICE', 'TONIC', 'SALT', 'MILK', 'NAILS', 'PEAS', 'BRAN', 'LYE', 'COLA', 'TEA', 'CORN', 'GAUZE', 'RYE']
    cols = [(150, 46, 36), (222, 208, 168), (40, 74, 100), (196, 150, 44), (60, 96, 62), (214, 214, 206), (110, 52, 80), (184, 92, 36)]
    for i, name in enumerate(names):
        x, y = (i % 4) * 256, (i // 4) * 256
        bg = cols[i % 8]
        fg = (245, 238, 214) if sum(bg) < 450 else (60, 34, 26)
        d.rectangle((x, y, x + 255, y + 255), fill=bg)
        d.rectangle((x, y + int(rng.integers(150, 190)), x + 255, y + 215), fill=cols[(i + 3) % 8])
        d.ellipse((x + 48, y + 28, x + 208, y + 108), outline=fg, width=7)
        f = font(58)
        d.text((x + 128 - d.textlength(name, font=f) / 2, y + 112), name, font=f, fill=fg)
        for k in range(3):
            d.line((x + 40, y + 222 + k * 11, x + 216 - k * 30, y + 222 + k * 11), fill=fg, width=4)
    a = np.asarray(atlas, np.float32) / 255 * (0.8 + 0.35 * tex.tile_fbm(1024, 9, 5, 95))[..., None]
    tex.save(out / 'labels.jpg', a, 88)
    # spray paint: 2 x 4 cells, 512 x 256 each
    words = ['CLEARED', 'NO FOOD', 'DEAD\nWITHIN', 'X  3', 'GO NORTH', 'HELP US\n2ND FL', 'STAY OUT', 'ALIVE?']
    sheet = Image.new('L', (1024, 1024), 0)
    for i, word in enumerate(words):
        cell = Image.new('L', (512, 256), 0)
        c = ImageDraw.Draw(cell)
        f = font(92 if '\n' in word else 104)
        c.multiline_text((256, 128), word, font=f, fill=255, anchor='mm', align='center', spacing=4)
        for _ in range(14):  # runs
            x, y = int(rng.integers(40, 470)), int(rng.integers(100, 190))
            if cell.getpixel((x, y)) > 128:
                c.line((x, y, x, y + int(rng.integers(20, 90))), fill=200, width=int(rng.integers(3, 7)))
        cell = cell.rotate(float(rng.uniform(-6, 6)), resample=Image.BILINEAR).filter(ImageFilter.GaussianBlur(1.6))
        sheet.paste(cell, ((i % 2) * 512, (i // 2) * 256))
    al = np.asarray(sheet, np.float32) / 255 * tex.smooth(0.2, 0.55, tex.tile_fbm(1024, 60, 4, 96)) * 0.95
    rgb = np.zeros((1024, 1024, 3), np.float32)
    for i in range(8):
        col = [(0.62, 0.07, 0.04), (0.85, 0.83, 0.76), (0.05, 0.05, 0.05), (0.75, 0.4, 0.03)][(i * 3) % 4]
        rgb[(i // 2) * 256:(i // 2 + 1) * 256, (i % 2) * 512:(i % 2 + 1) * 512] = col
    tex.save(out / 'graffiti.png', np.dstack([rgb, al]))
    # ghost sign
    g = Image.new('RGBA', (1024, 600), (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    d.rectangle((14, 14, 1010, 586), fill=(46, 54, 66, 235), outline=(206, 192, 158, 255), width=16)
    for text, size, y in (('PELLMAN\'S', 128, 120), ('COFFEE', 190, 300), ('ROASTED DAILY  5\u00a2', 62, 480)):
        d.text((512, y), text, font=font(size, True), fill=(214, 200, 166, 255), anchor='mm')
    a = np.asarray(g, np.float32) / 255
    wear = tex.smooth(0.34, 0.66, tex.tile_fbm((600, 1024), 7, 6, 97, cells_y=4)) * tex.smooth(0.2, 0.6, tex.tile_fbm((600, 1024), 90, 2, 98, cells_y=55))
    a[..., 3] *= 0.2 + 0.65 * wear
    tex.save(out / 'ghostsign.png', a)
    # soot: a plume that rises and spreads
    h, w = 512, 512
    y, x = np.mgrid[0:h, 0:w].astype(np.float32) / 512
    n = tex.tile_fbm(512, 7, 6, 101)
    spread = 0.16 + 0.34 * (1 - y)
    a = tex.smooth(1.0, 0.25, np.abs(x - 0.5 + (tex.tile_fbm(512, 4, 4, 102) - 0.5) * 0.35) / spread + (n - 0.5) * 1.3)
    a *= tex.smooth(0.0, 0.3, y) * tex.smooth(1.0, 0.72, y)
    tex.save(out / 'scorch.png', np.dstack([np.full((h, w), v, np.float32) for v in (0.018, 0.015, 0.013)] + [np.clip(a * 1.15, 0, 0.93)]))
    # a painted bedsheet
    sheet = Image.new('RGB', (1024, 430), (206, 200, 186))
    d = ImageDraw.Draw(sheet)
    d.text((512, 140), 'ALIVE INSIDE', font=font(140), fill=(132, 22, 16), anchor='mm')
    d.text((512, 305), '2 KIDS  NEED WATER', font=font(84), fill=(34, 32, 30), anchor='mm')
    sheet = sheet.filter(ImageFilter.GaussianBlur(1.4))
    a = np.asarray(sheet, np.float32) / 255 * (0.62 + 0.6 * tex.tile_fbm((430, 1024), 6, 6, 103, cells_y=3))[..., None]
    a = tex.mix(a, [0.25, 0.2, 0.14], tex.smooth(0.55, 0.8, tex.tile_fbm((430, 1024), 9, 5, 104, cells_y=4)) * 0.6)
    tex.save(out / 'banner.jpg', a, 88)
    # the backs of rooms seen through a lit window: 2 x 2 cells of 512
    def room_view(wall, lamp, seed):
        r = np.random.default_rng(seed)
        im = Image.new('RGB', (512, 512), wall)
        d = ImageDraw.Draw(im)
        for x in range(0, 512, 34):  # wallpaper
            d.line((x, 0, x, 512), fill=tuple(int(c * 0.86) for c in wall), width=7)
        d.rectangle((0, 420, 512, 512), fill=(60, 40, 28))
        dx = int(r.integers(30, 120))
        d.rectangle((dx, 120, dx + 120, 420), fill=(74, 48, 32), outline=(150, 118, 80), width=8)
        sx = int(r.integers(270, 340))
        d.rectangle((sx, 190, sx + 140, 420), fill=(48, 32, 22))
        for y in (232, 288, 344):
            d.line((sx, y, sx + 140, y), fill=(128, 96, 62), width=6)
            x = sx + 6
            while x < sx + 130:
                w = int(r.integers(7, 18))
                d.rectangle((x, y - int(r.integers(22, 44)), x + w, y - 3), fill=tuple(int(v) for v in r.integers(40, 170, 3)))
                x += w + 2
        for _ in range(2):
            x, y = int(r.integers(180, 270)), int(r.integers(110, 220))
            d.rectangle((x, y, x + 56, y + 70), fill=(110, 112, 96), outline=(44, 30, 20), width=7)
        a = np.asarray(im, np.float32) / 255
        yy, xx = np.mgrid[0:512, 0:512].astype(np.float32)
        lx, ly = lamp
        dist = np.hypot(xx - lx, (yy - ly) * 1.2) / 512
        a = a * (0.16 + 1.5 * np.exp(-dist * 4.2))[..., None]
        a += (np.exp(-(dist / 0.045) ** 2) * 0.9)[..., None] * np.array([1.0, 0.86, 0.6], np.float32)
        return a * (0.8 + 0.4 * tex.tile_fbm(512, 6, 5, seed))[..., None]

    atlas = np.concatenate([
        np.concatenate([room_view((176, 138, 96), (250, 150), 201), room_view((150, 160, 140), (130, 90), 202)], 1),
        np.concatenate([room_view((160, 110, 84), (400, 330), 203), room_view((188, 170, 132), (256, 60), 204)], 1)], 0)
    tex.save(out / 'rooms.jpg', atlas, 88)
    # shop floor: worn chequer tiles
    n = 512
    y, x = np.mgrid[0:n, 0:n]
    check = ((x // 128 + y // 128) % 2).astype(np.float32)
    col = tex.mix([0.12, 0.14, 0.13], [0.55, 0.52, 0.43], check) * (0.6 + 0.8 * tex.tile_fbm(n, 7, 5, 99))[..., None]
    col = col * (1 - 0.6 * ((x % 128 < 3) | (y % 128 < 3)))[..., None]
    tex.save(out / 'floor.jpg', col, 86)


def build(out):
    extras(out)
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
    sign(out, 'sign_laundry', 'SUDS COIN WASH', (36, 70, 96), (230, 232, 222))
    sign(out, 'sign_market', "KOWAL'S MARKET", (110, 34, 30), (232, 214, 170))
