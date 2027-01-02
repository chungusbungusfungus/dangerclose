"""Cut the middle out of PNG screenshots and paste them side by side, full size. Usage: python -I Tools/crop.py out.png x y w h columns in.png..."""
import os, sys, struct, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from montage import read, chunk

out = sys.argv[1]
x, y, w, h, cols = (int(a) for a in sys.argv[2:7])
cells = []
for p in sys.argv[7:]:
    _, _, bpp, rows = read(p)
    cells.append([bytes(v for i in range(x, x + w) for v in rows[j][i * bpp:i * bpp + 3]) for j in range(y, y + h)])
lines = (len(cells) + cols - 1) // cols
body = b''
for line in range(lines):
    row = cells[line * cols:(line + 1) * cols]
    for j in range(h):
        body += b'\0' + b''.join(c[j] for c in row) + bytes(w * 3 * (cols - len(row)))
open(out, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w * cols, h * lines, 8, 2, 0, 0, 0))
                      + chunk(b'IDAT', zlib.compress(body)) + chunk(b'IEND', b''))
