"""Paste PNG screenshots into one grid, shrunk. Usage: python -I Tools/montage.py out.png columns shrink in.png..."""
import struct, sys, zlib


def read(path):
    data = open(path, 'rb').read()
    pos, idat = 8, b''
    while pos < len(data):
        n, kind = struct.unpack('>I4s', data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if kind == b'IHDR':
            w, h, depth, colour = struct.unpack('>IIBB', body[:10])
        if kind == b'IDAT':
            idat += body
        pos += n + 12
    assert depth == 8
    bpp = 4 if colour == 6 else 3
    raw = zlib.decompress(idat)
    stride, prev, rows = w * bpp, bytearray(w * bpp), []
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if f == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif f == 2:
            line = bytearray((a + b) & 255 for a, b in zip(line, prev))
        elif f == 3:
            for i in range(stride):
                line[i] = (line[i] + ((line[i - bpp] if i >= bpp else 0) + prev[i]) // 2) & 255
        elif f == 4:
            for i in range(stride):
                a, b, c = (line[i - bpp] if i >= bpp else 0), prev[i], (prev[i - bpp] if i >= bpp else 0)
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(line)
        prev = line
    return w, h, bpp, rows


def chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))


if __name__ == '__main__':
    out, cols, shrink, paths = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
    cells = []
    for p in paths:
        w, h, bpp, rows = read(p)
        cells.append([bytes(v for x in range(0, w - w % shrink, shrink) for v in rows[y][x * bpp:x * bpp + 3])
                      for y in range(0, h - h % shrink, shrink)])
    cw, ch = len(cells[0][0]), len(cells[0])
    lines = (len(cells) + cols - 1) // cols
    body = b''
    for line in range(lines):
        row = cells[line * cols:(line + 1) * cols]
        for y in range(ch):
            body += b'\0' + b''.join(c[y] + b'\xff' * 6 for c in row) + bytes((cw + 6) * (cols - len(row)))
        if line < lines - 1:
            body += (b'\0' + b'\xff' * ((cw + 6) * cols)) * 2


    W, H = (cw + 6) * cols // 3, lines * ch + (lines - 1) * 2
    open(out, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
                          + chunk(b'IDAT', zlib.compress(body)) + chunk(b'IEND', b''))
    print(out, W, H)
