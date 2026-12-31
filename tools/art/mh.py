"""Reads the CC0 MakeHuman data package (humanforge `assets/human`) and evaluates a person.

Everything comes out in Blender space: metres, Z up, the person facing -Y.
The fitting maths follows the package's documented layout (shape deltas, proxy refs).
"""
import gzip, json, struct
from pathlib import Path
import numpy as np

_DTYPE = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_SIZE = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def read_glb(path):
    b = gzip.open(path).read()
    jl = struct.unpack('<I', b[12:16])[0]
    j = json.loads(b[20:20 + jl])
    bin0 = 20 + jl + 8

    def read(i):
        a = j['accessors'][i]
        v = j['bufferViews'][a['bufferView']]
        t, n = _DTYPE[a['componentType']], _SIZE[a['type']]
        start = bin0 + v.get('byteOffset', 0) + a.get('byteOffset', 0)
        stride = v.get('byteStride', n * t().itemsize)
        raw = np.frombuffer(b, np.uint8, count=stride * (a['count'] - 1) + n * t().itemsize, offset=start)
        rows = np.lib.stride_tricks.sliding_window_view(raw, n * t().itemsize)[::stride]
        out = np.frombuffer(rows.tobytes(), t).reshape(a['count'], n)
        if a.get('normalized'):
            out = out.astype(np.float32) / np.iinfo(t).max
        return out

    prim = j['meshes'][0]['primitives'][0]
    attrs = {k: read(i) for k, i in prim['attributes'].items()}
    return attrs, read(prim['indices']).ravel().astype(np.int64)


class Package:
    def __init__(self, root):
        self.root = Path(root)
        self.man = json.loads((self.root / 'manifest.json').read_text())
        sh = self.man['shapes']
        raw = np.frombuffer(gzip.open(self.root / sh['file']).read(), np.uint8)
        N = self.N = self.man['vertexCount']

        def unplane(at, n, bits, signed):
            if bits == 16:
                v = raw[at:at + n].astype(np.uint16) | (raw[at + n:at + 2 * n].astype(np.uint16) << 8)
                v = np.cumsum(v, dtype=np.uint16)
                return v.view(np.int16) if signed else v
            return np.cumsum(raw[at:at + n], dtype=np.uint8).view(np.int8).astype(np.int16)

        self.base = np.stack([sh['baseMin'][k] + unplane(sh['baseOffset'] + k * N * 2, N, 16, False) * sh['baseScale'][k]
                              for k in range(3)], 1)
        self.morphs = {}
        for m in sh['morphs']:
            n = m['count']
            idx = unplane(m['offset'], n, 16, False)
            at, d = m['offset'] + n * 2, []
            for _ in range(3):
                d.append(unplane(at, n, m['bits'], True))
                at += n * (2 if m['bits'] == 16 else 1)
            self.morphs[m['name']] = (idx.astype(np.int64), np.stack(d, 1) * m['scale'])
        self.body_attrs, self.body_index = read_glb(self.root / self.man['body']['file'])
        self.bones = self.man['bones']

    def shape(self, gender=1.0, age_years=28, muscle=0.5, weight=0.5, race=(0, 0, 1), detail=None, expressions=None):
        """All MakeHuman vertices (MakeHuman space: Y up, facing +Z), feet on y=0."""
        P = self.base.copy()

        def add(name, w):
            m = self.morphs.get(name)
            if m is not None and abs(w) > 1e-4:
                np.add.at(P, m[0], m[1] * w)

        S = 'M' if gender >= 0.5 else 'F'
        add('macro/sex' + S, abs(gender - 0.5) * 2)
        for v, up, down in ((muscle, 'muscleUp', 'muscleDown'), (weight, 'weightUp', 'weightDown')):
            add(f'macro/{up if v >= 0.5 else down}{S}', abs(v - 0.5) * 2)
        if age_years < 25:
            add('macro/ageYoung' + S, (25 - age_years) / 7)
        else:
            add('macro/ageOld' + S, (age_years - 25) / 65)
        total = sum(race) or 1
        for r, x in zip(('african', 'asian', 'caucasian'), race):
            add(f'macro/{r}{S}', x / total)
        for name, w in {**(detail or {}), **(expressions or {})}.items():
            if name not in self.morphs:
                raise KeyError(f'no morph {name}; have e.g. {list(self.morphs)[-20:]}')
            add(name, w)
        P[:, 1] -= P[self.man['groundVerts'], 1].mean()
        return P

    def proxy(self, full_id, P):
        """Fitted clothing/eyes/hair: (positions, uv, triangles, joints, weights, meta)."""
        meta = next(p for p in self.man['proxies'] if f"{p['kind']}-{p['id']}" == full_id)
        a, index = read_glb(self.root / meta['file'])
        refs, refw, offs = a['_REFS'].astype(np.int64), a['_REFW'], a['_OFFS']
        s = np.array([abs(P[i, k] - P[j, k]) / d for k, (i, j, d) in enumerate(meta['scale'])])
        pos = (P[refs] * refw[:, :, None]).sum(1) + offs * s
        return pos, a['TEXCOORD_0'], index.reshape(-1, 3), a['_JOINTS'], a['_WEIGHTS'], meta

    def body(self, P, worn=()):
        """The skin mesh, with faces hidden under the worn proxies removed."""
        a = self.body_attrs
        mh = a['_MH'].ravel().astype(np.int64)
        hidden = np.zeros(self.N, bool)
        for full_id in worn:
            meta = next(p for p in self.man['proxies'] if f"{p['kind']}-{p['id']}" == full_id)
            for lo, hi in meta.get('deleteVerts', []):
                hidden[lo:hi + 1] = True
        tris = self.body_index.reshape(-1, 3)
        tris = tris[~hidden[mh[tris]].any(1)]
        return P[mh], a['TEXCOORD_0'], tris, a['JOINTS_0'], a['WEIGHTS_0'], mh

    def joints(self, P):
        """Bone name -> (head, tail, parent name) in MakeHuman space."""
        return {b['name']: (P[b['head']].mean(0), P[b['tail']].mean(0),
                            self.bones[b['parent']]['name'] if b['parent'] >= 0 else None) for b in self.bones}


def to_blender(p):
    """MakeHuman (x, y up, z front) to Blender (x, -z front, y up)."""
    p = np.asarray(p, dtype=np.float64)
    return np.stack([p[..., 0], -p[..., 2], p[..., 1]], -1)
