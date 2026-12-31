"""Posing: world-space delta rotations per bone, with two-bone IK and fitted hands.

Blender space (metres, Z up, person faces -Y, person's left is +X).
The game applies the same deltas to the exported rest skeleton, so one rig serves every pose.
"""
import json, struct
from pathlib import Path
import numpy as np

B = 'mixamorig:'
C = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)  # Blender -> glTF
FINGERS = ('Index', 'Middle', 'Ring', 'Pinky')


def unit(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v) or 1)


def rot(axis, angle):
    a = unit(axis)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(angle) * K + (1 - np.cos(angle)) * K @ K


def rx(d): return rot((1, 0, 0), np.radians(d))
def ry(d): return rot((0, 1, 0), np.radians(d))
def rz(d): return rot((0, 0, 1), np.radians(d))


def frame(fwd, up):
    f = unit(fwd)
    u = unit(np.asarray(up, float) - np.dot(up, f) * f)
    return np.column_stack([f, u, np.cross(f, u)])


def aim_basis(fwd0, up0, fwd1, up1):
    """Rotation taking the (fwd0, up0) frame to (fwd1, up1)."""
    return frame(fwd1, up1) @ frame(fwd0, up0).T


class Pose:
    def __init__(self, joints):
        """joints: name -> (head, tail, parent), already in Blender space, parents listed first."""
        self.j = joints
        self.extra = {}   # rotation applied on top of the parent's delta, in world axes
        self.fixed = {}   # absolute world delta
        self.local = {}   # delta on top of the parent's, in rest axes (fingers)
        self.twist = {}   # forearm delta name -> (axis, angle) it took from the wrist
        self.root = np.zeros(3)

    def turn(self, bone, axis, deg):
        self.extra[B + bone] = rot(axis, np.radians(deg)) @ self.extra.get(B + bone, np.eye(3))

    def solve(self):
        D, H = {}, {}
        for name, (head, tail, parent) in self.j.items():
            if parent is None:
                pD, H[name] = np.eye(3), head + self.root
            else:
                pD = D[parent]
                H[name] = H[parent] + pD @ (head - self.j[parent][0])
            if 'ForeArmTwist' in name and parent in self.twist:
                # first-person arms only: the sleeve takes the wrist's twist a little at a time, not all at the elbow
                axis, ang = self.twist[parent]
                D[name] = rot(axis, -ang * (1 - 0.5 * int(name[-1]))) @ pD
            elif name in self.fixed:
                D[name] = self.fixed[name]
            elif name in self.local:
                D[name] = pD @ self.local[name]
            else:
                D[name] = self.extra.get(name, np.eye(3)) @ pD
        return D, H

    def rest(self, bone):
        return self.j[B + bone][0]

    def point(self, bone, rest_point):
        """Where a point that rides on `bone` ends up."""
        D, H = self.solve()
        return H[B + bone] + D[B + bone] @ (np.asarray(rest_point, float) - self.rest(bone))

    def limb(self, upper, lower, end, target, pole):
        """Two-bone IK: put `end`'s head on target, elbow/knee toward `pole`. Returns (elbow, end)."""
        _, H = self.solve()
        a = H[B + upper]
        l1 = np.linalg.norm(self.rest(lower) - self.rest(upper))
        l2 = np.linalg.norm(self.rest(end) - self.rest(lower))
        v = np.asarray(target, float) - a
        d = np.linalg.norm(v)
        if d > (l1 + l2) * 1.01:
            print(f'  note: {end} target {d - l1 - l2:.3f} m out of reach')
        d = min(max(d, abs(l1 - l2) + 1e-3), (l1 + l2) * 0.999)
        n = unit(v)
        side = unit(np.asarray(pole, float) - np.dot(pole, n) * n)
        cosA = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)
        elbow = a + n * l1 * cosA + side * l1 * np.sqrt(max(0, 1 - cosA * cosA))
        wrist = a + n * d
        # keep the bend plane consistent so the upper arm and forearm do not twist oddly
        rest_n = np.cross(self.rest(lower) - self.rest(upper), self.rest(end) - self.rest(lower))
        if np.linalg.norm(rest_n) < 2e-3:
            rest_n = np.array([1.0, 0, 0])
        new_n = np.cross(elbow - a, wrist - elbow)
        if 'Leg' in upper:
            rest_n = np.array([1.0, 0, 0])
            if np.dot(new_n, rest_n) < 0:
                new_n = -new_n
        self.fixed[B + upper] = aim_basis(self.rest(lower) - self.rest(upper), rest_n, elbow - a, new_n)
        self.fixed[B + lower] = aim_basis(self.rest(end) - self.rest(lower), rest_n, wrist - elbow, new_n)
        self.twist.pop(B + lower, None)
        return elbow, wrist

    def hand_rest(self, S):
        h = self.rest(S + 'Hand')
        fwd = unit(self.rest(S + 'HandMiddle1') - h)
        across = self.rest(S + 'HandIndex1') - self.rest(S + 'HandPinky1')
        n = unit(np.cross(across, fwd))
        if n[2] > 0:
            n = -n
        return fwd, n

    def orient_hand(self, S, R, share=0.6):
        self.fixed[B + S + 'Hand'] = R
        # share the wrist twist with the forearm so the sleeve does not pinch
        fore = B + S + 'ForeArm'
        if fore in self.fixed:
            _, n0 = self.hand_rest(S)
            axis = unit(self.fixed[fore] @ (self.rest(S + 'Hand') - self.rest(S + 'ForeArm')))
            a = self.fixed[fore] @ n0
            b = R @ n0
            a = a - axis * np.dot(a, axis)
            b = b - axis * np.dot(b, axis)
            ang = np.arctan2(np.dot(np.cross(unit(a), unit(b)), axis), np.dot(unit(a), unit(b)))
            self.fixed[fore] = rot(axis, ang * share) @ self.fixed[fore]
            self.twist[fore] = (axis, ang * share + self.twist.get(fore, (axis, 0))[1])

    def fingers(self, S, curls, thumb):
        """curls: per finger (base, middle, tip, spread); thumb: (swing, across, roll, middle, tip). Degrees."""
        f0, n0 = self.hand_rest(S)
        side = np.cross(f0, n0)
        for finger, (a1, a2, a3, spread) in zip(FINGERS, curls):
            for k, angle in enumerate((a1, a2, a3), 1):
                name = f'{S}Hand{finger}{k}'
                axis = unit(np.cross(unit(self.j[B + name][1] - self.rest(name)), n0))
                local = rot(axis, np.radians(angle))
                if k == 1:
                    local = rot(n0, np.radians(spread)) @ local
                self.local[B + name] = local
        swing, across, roll, b, c = thumb
        d = unit(self.j[B + S + 'HandThumb1'][1] - self.rest(S + 'HandThumb1'))
        bend = unit(np.cross(d, n0))
        sweep = unit(np.cross(d, side))
        self.local[B + S + 'HandThumb1'] = (rot(sweep, np.radians(across)) @ rot(bend, np.radians(swing))
                                            @ rot(d, np.radians(roll)))
        for k, angle in ((2, b), (3, c)):
            name = f'{S}HandThumb{k}'
            axis = unit(np.cross(unit(self.j[B + name][1] - self.rest(name)), n0))
            self.local[B + name] = rot(axis, np.radians(angle))

    def hand(self, S, fwd, palm, curl=(50, 70, 50), thumb=(15, 20, 20), index=None, spread=(0, 0, 0, 0), vary=(1, 1, 1, 1)):
        """Point the fingers along `fwd` with the palm facing `palm`, then close the fingers."""
        f0, n0 = self.hand_rest(S)
        self.orient_hand(S, aim_basis(f0, n0, fwd, palm))
        curls = []
        for finger, s, v in zip(FINGERS, spread, vary):
            a = index if finger == 'Index' and index else curl
            curls.append((a[0] * v, a[1] * v, a[2] * v, s))
        self.fingers(S, curls, (thumb[0], 0, 0, thumb[1], thumb[2]))

    def to_game(self):
        """Delta quaternions in glTF/three space, plus root offset."""
        D, H = self.solve()
        out = {}
        for name, R in D.items():
            out[name.replace(':', '')] = [round(float(x), 5) for x in quat(C @ R @ C.T)]
        return {'root': [round(float(x), 4) for x in C @ self.root], 'bones': out}


def quat(m):
    t = np.trace(m)
    if t > 0:
        s = np.sqrt(t + 1) * 2
        q = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4]
    else:
        i = int(np.argmax(np.diag(m)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s = np.sqrt(1 + m[i, i] - m[j, j] - m[k, k]) * 2
        q = [0.0, 0.0, 0.0, (m[k, j] - m[j, k]) / s]
        q[i] = s / 4
        q[j] = (m[j, i] + m[i, j]) / s
        q[k] = (m[k, i] + m[i, k]) / s
    return unit(q)


# ---------------------------------------------------------------- the built characters
class Body:
    """Rest skeleton and skinned meshes read back from a character GLB."""

    def __init__(self, path, joints):
        """`joints` is the rig the poses are solved on (Person.joints)."""
        raw = Path(path).read_bytes()
        n = struct.unpack('<I', raw[12:16])[0]
        js = json.loads(raw[20:20 + n])
        blob = raw[20 + n + 8:]
        nodes = js['nodes']
        self.joints = joints
        self.names = list(joints)

        def read(i):
            a = js['accessors'][i]
            v = js['bufferViews'][a['bufferView']]
            dtype = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[a['componentType']]
            width = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4}[a['type']]
            at = v.get('byteOffset', 0) + a.get('byteOffset', 0)
            size = dtype().itemsize * width
            stride = v.get('byteStride', size)
            buf = np.frombuffer(blob, np.uint8, stride * (a['count'] - 1) + size, at)
            rows = np.lib.stride_tricks.sliding_window_view(buf, size)[::stride]
            out = np.frombuffer(rows.tobytes(), dtype).reshape(a['count'], width)
            return out / np.iinfo(dtype).max if a.get('normalized') else out

        clean = lambda i: B + nodes[i]['name'].replace('mixamorig', '').lstrip(':')
        self.meshes = []  # (name, rest positions, bone ids, weights)
        for nd in nodes:
            if 'mesh' not in nd or 'skin' not in nd:
                continue
            table = np.array([self.names.index(clean(k)) for k in js['skins'][nd['skin']]['joints']])
            for prim in js['meshes'][nd['mesh']]['primitives']:
                at = prim['attributes']
                self.meshes.append((nd.get('name', ''), read(at['POSITION']) @ C, table[read(at['JOINTS_0']).astype(int)],
                                    read(at['WEIGHTS_0']).astype(float), read(prim['indices']).astype(int).reshape(-1, 3)))

    def pick(self, test):
        sel = [m for m in self.meshes if test(m[0])]
        if not sel:
            return np.zeros((0, 3)), np.zeros((0, 4), int), np.zeros((0, 4))
        return tuple(np.vstack([m[k] for m in sel]) for k in (1, 2, 3))  # positions, bone ids, weights

    def deform(self, D, H, pos, J, Wt):
        R = np.stack([D[n] for n in self.names])
        T = np.stack([H[n] - D[n] @ self.joints[n][0] for n in self.names])
        M = (R[J] * Wt[..., None, None]).sum(1)
        return np.einsum('nij,nj->ni', M, pos) + (T[J] * Wt[..., None]).sum(1)


# ---------------------------------------------------------------- the rifle as a solid
def _poly_sdf(p, poly):
    a = np.asarray(poly, float)
    e = np.roll(a, -1, 0) - a
    w = p[:, None, :] - a[None]
    t = np.clip((w * e).sum(-1) / (e * e).sum(-1), 0, 1)
    d = np.sqrt(((w - e * t[..., None]) ** 2).sum(-1).min(1))
    cross = (a[:, 1] <= p[:, 1:2]) != (a[:, 1] + e[:, 1] <= p[:, 1:2])
    with np.errstate(divide='ignore', invalid='ignore'):
        xi = a[:, 0] + (p[:, 1:2] - a[:, 1]) / e[:, 1] * e[:, 0]
    inside = (cross & (p[:, :1] < xi)).sum(1) % 2 == 1
    return np.where(inside, -d, d)


def _solid(d2, d1):
    """Combine an across-distance and an along-distance into an extruded solid's distance."""
    return np.sqrt(np.maximum(d2, 0) ** 2 + np.maximum(d1, 0) ** 2) + np.minimum(np.maximum(d2, d1), 0)


def _mag_pt(t, off):
    a = np.arctan2(0.080 * t, 0.190)
    return (0.074 + 0.040 * t ** 2 + off * np.cos(a), -0.190 * t + off * np.sin(a))


# side profiles (forward, up) and widths, as in build_rifle.py
PRISMS = [
    ([(-0.075, 0.004), (-0.046, -0.002), (-0.018, 0.004), (0.036, 0.004), (0.040, -0.040), (0.047, -0.047),
      (0.108, -0.047), (0.114, -0.040), (0.106, 0.012), (0.122, 0.020), (0.122, 0.040), (-0.075, 0.040)], 0.032),
    ([(-0.086, 0.040), (0.125, 0.040), (0.125, 0.062), (0.092, 0.086), (-0.062, 0.086), (-0.086, 0.066)], 0.042),
    ([(0.198, 0.029), (0.308, 0.029), (0.300, 0.016), (0.284, -0.004), (0.262, -0.010), (0.214, 0.018)], 0.029),
    ([(-0.014, 0.004), (-0.018, -0.012), (-0.028, -0.030), (-0.044, -0.096), (-0.048, -0.103), (-0.084, -0.095),
      (-0.086, -0.088), (-0.068, -0.030), (-0.066, -0.014), (-0.078, -0.002), (-0.070, 0.006)], 0.031),
    ([(-0.022, -0.026), (-0.004, -0.038), (0.030, -0.038), (0.040, -0.030), (0.040, 0.004), (0.035, 0.004),
      (0.035, -0.028), (0.027, -0.033), (-0.002, -0.033), (-0.018, -0.022)], 0.012),
    ([_mag_pt(t, 0.029) for t in np.linspace(0.02, 1.05, 8)] + [_mag_pt(t, -0.029) for t in np.linspace(1.05, 0.02, 8)], 0.025),
    ([(-0.190, 0.042), (-0.078, 0.042), (-0.078, 0.074), (-0.092, 0.080), (-0.190, 0.072)], 0.024),
    ([(-0.150, 0.070), (-0.165, 0.080), (-0.339, 0.076), (-0.339, -0.040), (-0.296, -0.046),
      (-0.262, -0.020), (-0.205, 0.020), (-0.158, 0.034), (-0.150, 0.044)], 0.034),
    ([(-0.070, 0.085), (0.392, 0.081), (0.392, 0.092), (-0.070, 0.096)], 0.022),
]


def rifle_sdf(p):
    """Signed distance to the carbine for points in rifle space (forward -Y, up +Z)."""
    x, f, z = p[:, 0], -p[:, 1], p[:, 2]
    r = np.sqrt(x * x + (z - 0.055) ** 2)
    d = np.minimum(_solid(r - 0.0312, np.maximum(0.126 - f, f - 0.398)),       # handguard
                   _solid(r - 0.0118, np.maximum(0.12 - f, f - 0.562)))        # barrel and brake
    for poly, width in PRISMS:
        d = np.minimum(d, _solid(_poly_sdf(np.stack([f, z], 1), poly), np.abs(x) - width / 2))
    return d


# ---------------------------------------------------------------- fitting hands to the rifle
# wrist position, finger direction and palm direction to start from, in rifle space
GRIP_START = {
    'Right': ((-0.040, 0.105, -0.050), (0.38, -0.87, -0.32), (0.92, 0.40, 0.0)),
    'Left': ((0.060, -0.215, -0.010), (-0.55, -0.80, 0.16), (-0.50, 0.10, 0.86)),
}
INDEX_SAFE = (-0.0215, -0.040, 0.020)    # trigger finger straight along the receiver
INDEX_FIRE = (-0.004, -0.006, -0.016)    # pad on the trigger
THUMB_LEFT = (0.036, -0.300, 0.042)      # support thumb laid forward along the handguard
# seen from outside (the third-person soldier) the hand goes further out and wraps up round the handguard
LEFT_WRAP = ((0.050, -0.280, 0.000), (-0.62, -0.75, 0.10), (-0.55, 0.10, 0.83))
THUMB_WRAP = (0.038, -0.380, 0.060)
# first person only: hand turned onto the side of the handguard, so the shooter sees fingers beside the thumb
# (an under-grip hides them behind the sleeve; a grip over the top hid the muzzle)
SIDE_LEFT = ((0.070, -0.165, -0.015), (-0.30, -0.80, 0.52), (-0.90, 0.05, 0.42))
SIDE_THUMB = (0.036, -0.270, 0.060)


class HandFit:
    """Search wrist and finger angles until the glove lies on the rifle without going into it."""

    def __init__(self, body, S, index_target=None, grip_start=None, thumb_to=None):
        self.body, self.S = body, S
        self.target = None if index_target is None else np.array(index_target)
        # the glove and whatever armour rides on it (knuckle guards may be merged into the kit mesh)
        pos, J, Wt = body.pick(lambda n: '_gloves' in n or '_kit' in n or n.startswith('guard'))
        names = body.names
        hand = [i for i, n in enumerate(names) if n.startswith(B + S + 'Hand')]
        own = (np.isin(J, hand) * Wt).sum(1) > 0.6
        pos, J, Wt = pos[own], J[own], Wt[own]
        main = np.array([names[j].replace(B + S + 'Hand', '') for j in J[np.arange(len(J)), Wt.argmax(1)]])
        base = Pose(body.joints)
        f0, n0 = base.hand_rest(S)
        palmar = (pos - base.rest(S + 'Hand')) @ n0
        keep = np.arange(0, len(pos), max(1, len(pos) // 900))
        self.pos, self.J, self.Wt, main, palmar = pos[keep], J[keep], Wt[keep], main[keep], palmar[keep]
        low = palmar > np.percentile(palmar[main == ''], 60)
        self.groups = [(np.flatnonzero((main == '') & low), 3.0)]   # (points that should touch, weight)
        for f in FINGERS[1 if self.target is not None else 0:]:
            self.groups += [(np.flatnonzero(main == f'{f}{k}'), w) for k, w in ((1, 0.6), (2, 1.0), (3, 1.0))]
        self.groups += [(np.flatnonzero(main == f'Thumb{k}'), w) for k, w in ((2, 1.0), (3, 1.2))]
        self.tip = np.flatnonzero(main == 'Index3')
        self.thumb_tip = np.flatnonzero(main == 'Thumb3')
        side = S == 'Left' and getattr(body, 'name', None) == 'arms'
        self.thumb_target = np.array(thumb_to or (SIDE_THUMB if side else THUMB_LEFT)) if S == 'Left' else None
        start, fwd, palm = (np.array(v, float) for v in (grip_start or (SIDE_LEFT if side else GRIP_START[S])))
        self.start = start
        self.R0 = aim_basis(f0, n0, fwd, palm)
        self.sub = {n: (h, t, par if par.startswith(B + S + 'Hand') else None)
                    for n, (h, t, par) in body.joints.items() if n.startswith(B + S + 'Hand')}
        #          wrist xyz, rotation xyz, four fingers (a1 a2 a3 spread), thumb (swing across roll b c)
        curl = [(50, 60, 40, 0)] * 4
        if self.target is not None:
            curl[0] = (15, 25, 15, 0)
        self.x0 = np.array([0] * 6 + [v for c in curl for v in c] + [10, 0, 0, 20, 20], float)
        self.scale = np.array([0.012] * 3 + [8] * 3 + [14, 16, 12, 4] * 4 + [14] * 5, float)
        self.lo = np.array([-0.035] * 3 + [-32] * 3 + [-10, 0, 0, -10] * 4 + [-45, -70, -60, -5, -10], float)
        self.hi = np.array([0.035] * 3 + [32] * 3 + [90, 105, 75, 10] * 4 + [60, 70, 60, 60, 70], float)

    def unpack(self, x):
        r = np.radians(x[3:6])
        R = (rot(r, np.linalg.norm(r)) if np.linalg.norm(r) > 1e-9 else np.eye(3)) @ self.R0
        return R, self.start + x[:3], x[6:22].reshape(4, 4), x[22:]

    def verts(self, x):
        R, wrist, curls, thumb = self.unpack(x)
        S, body = self.S, self.body
        p = Pose(self.sub)
        p.fingers(S, curls, thumb)
        p.fixed[B + S + 'Hand'] = R
        p.root = wrist - self.sub[B + S + 'Hand'][0]
        D, H = p.solve()
        Ra = np.zeros((len(body.names), 3, 3))
        T = np.zeros((len(body.names), 3))
        for i, n in enumerate(body.names):
            if n in D:
                Ra[i], T[i] = D[n], H[n] - D[n] @ body.joints[n][0]
            else:  # forearm weights near the cuff: move with the hand
                Ra[i], T[i] = R, wrist - R @ body.joints[B + S + 'Hand'][0]
        M = (Ra[self.J] * self.Wt[..., None, None]).sum(1)
        return np.einsum('nij,nj->ni', M, self.pos) + (T[self.J] * self.Wt[..., None]).sum(1)

    def cost(self, x):
        v = self.verts(x)
        d = rifle_sdf(v)
        total = (np.maximum(0.0012 - d, 0) ** 2).sum() / len(d) * 4.0e6
        total += (np.maximum(-d[np.argpartition(d, 12)[:12]], 0) ** 2).mean() * 1.5e5   # nothing buried
        for idx, w in self.groups:
            if len(idx):
                q = np.sort(d[idx])[: max(3, len(idx) // 5)]
                total += w * (np.clip(q - 0.0015, 0, 0.06) ** 2).mean() * 4.0e3
        if self.target is not None:
            total += ((v[self.tip].mean(0) - self.target) ** 2).sum() * 3.0e4
        if self.thumb_target is not None:
            total += ((v[self.thumb_tip].mean(0) - self.thumb_target) ** 2).sum() * 1.2e4
        # natural joints: tips follow middles, neighbours agree, the wrist stays near its start
        curls = x[6:22].reshape(4, 4)
        total += (((curls[:, 2] - 0.65 * curls[:, 1]) / 60) ** 2).sum() * 0.15
        total += ((np.diff(curls[1 if self.target is not None else 0:, :3], axis=0) / 60) ** 2).sum() * 0.25
        total += ((curls[:, 3] / 14) ** 2).sum() * 0.1
        total += ((x[:3] / 0.03) ** 2).sum() * 0.15 + ((x[3:6] / 30) ** 2).sum() * 0.2
        return total + ((x[22:] / 60) ** 2).sum() * 0.1

    def solve(self):
        """Search from the start pose, and again from shifted ones if the first lands badly."""
        best, x = self.search(np.clip(self.x0, self.lo, self.hi), 1)
        for seed in (2, 3, 4):
            if best < 6:
                break
            rng = np.random.default_rng(seed)
            start = self.x0.copy()
            start[:6] += rng.uniform(-1, 1, 6) * [0.01, 0.01, 0.01, 10, 10, 10]
            other, y = self.search(np.clip(start, self.lo, self.hi), seed)
            if other < best:
                best, x = other, y
        d = rifle_sdf(self.verts(x))
        print(f'  {self.S} hand: cost {best:.2f}, deepest {min(d.min(), 0) * 1000:.1f} mm, '
              f'{(d < 0.004).sum()} of {len(d)} points on the gun')
        R, wrist, curls, thumb = self.unpack(x)
        return dict(R=R, wrist=wrist, curls=curls.copy(), thumb=thumb.copy())

    def search(self, x, seed, rounds=40):
        rng = np.random.default_rng(seed)
        best = self.cost(x)
        step = 1.0
        for _ in range(rounds):
            improved = 0
            for i in rng.permutation(len(x)):
                for sign in (1, -1):
                    y = x.copy()
                    y[i] = np.clip(y[i] + sign * step * self.scale[i], self.lo[i], self.hi[i])
                    c = self.cost(y)
                    if c < best - 1e-4:
                        x, best, improved = y, c, improved + 1
                        break
            if improved < 3:
                step *= 0.65
            if step < 0.08:
                break
        return best, x


def arm(p, S, wrist, hand_R, prefer, obstacles=None, share=0.6, low=None):
    """Put the wrist where asked, choosing the elbow nearest `prefer` that neither kinks the wrist nor buries the arm.

    `low` is a height the elbow should stay under, so a resting arm hangs instead of winging out."""
    f0, _ = p.hand_rest(S)
    prefer = unit(prefer)
    # the collarbone comes forward when the arm alone will not get there
    length = sum(np.linalg.norm(p.rest(S + a) - p.rest(S + b)) for a, b in (('Arm', 'ForeArm'), ('ForeArm', 'Hand')))
    for _ in range(12):
        _, H = p.solve()
        a, root = H[B + S + 'Arm'], H[B + S + 'Shoulder']
        if np.linalg.norm(wrist - a) < 0.975 * length:
            break
        p.turn(S + 'Shoulder', np.cross(a - root, wrist - a), 3)
    _, H = p.solve()
    axis = unit(wrist - H[B + S + 'Arm'])
    best = None
    for swivel in range(-70, 71, 5):
        pole = rot(axis, np.radians(swivel)) @ prefer
        elbow, w = p.limb(S + 'Arm', S + 'ForeArm', S + 'Hand', wrist, pole)
        straight = p.fixed[B + S + 'ForeArm'] @ f0   # where the hand would point with the wrist relaxed
        bend = np.degrees(np.arccos(np.clip(np.dot(straight, hand_R @ f0), -1, 1)))
        cost = (swivel / 40) ** 2 + (max(bend - 15, 0) / 15) ** 2
        if low is not None:
            cost += (max(elbow[2] - low, 0) / 0.035) ** 2
        if obstacles is not None and len(obstacles):
            _, H = p.solve()
            for a, b, r in ((H[B + S + 'Arm'], elbow, 0.040), (elbow, w, 0.030)):
                ab = b - a
                t = np.clip((obstacles - a) @ ab / (ab @ ab), 0.15, 0.95)
                d = np.linalg.norm(obstacles - a - t[:, None] * ab, axis=1)
                cost += (np.maximum(r - d, 0) / r).sum() * 0.08
        if best is None or cost < best[0]:
            best = (cost, pole, bend)
    p.limb(S + 'Arm', S + 'ForeArm', S + 'Hand', wrist, best[1])
    p.orient_hand(S, hand_R, share)
    return best[2]


# ---------------------------------------------------------------- legs and feet
def legs(p, shoes, drop, shift=(0, 0), **sides):
    """sides: Left/Right = (dx, dy, lift, turn, knee_out, heel_up, roll). Feet are set on the road."""
    p.root = np.array((shift[0], shift[1], -drop))
    for S, sx in (('Left', 1), ('Right', -1)):
        dx, dy, lift, turn, knee, heel, roll = sides[S]
        foot = p.rest(S + 'Foot')
        R = rz(turn) @ ry(roll) @ rx(heel)
        target = foot + np.array((dx, dy, lift))
        if shoes is not None and len(shoes):
            # set the ankle so the lowest point of the shoe sits `lift` above the road
            mine = shoes[np.sign(shoes[:, 0]) == sx]
            target[2] = lift - ((mine - foot) @ R.T)[:, 2].min() - 0.004
        p.limb(S + 'UpLeg', S + 'Leg', S + 'Foot', target, np.array((sx * knee + turn * 0.012, -1, 0)))
        p.fixed[B + S + 'Foot'] = R
        p.fixed[B + S + 'ToeBase'] = rz(turn) @ ry(roll) if heel > 0 else R


# ---------------------------------------------------------------- the dead
def mirrored(p):
    """The same pose led by the other side."""
    q = Pose(p.j)
    M = np.diag([-1.0, 1, 1])
    for n, R in p.solve()[0].items():
        q.fixed[n.replace('Left', '\0').replace('Right', 'Left').replace('\0', 'Right')] = M @ R @ M
    q.root = M @ p.root
    return q


def foot_points(joints):
    """Where the soles of a standing body touch the road, when there is no shoe mesh to hand."""
    out = []
    for S in ('Left', 'Right'):
        a, toe = joints[B + S + 'Foot'][0], joints[B + S + 'ToeBase'][0]
        for x, y in ((a[0], a[1] + 0.065), (toe[0], toe[1]), (toe[0], toe[1] - 0.06)):
            out += [(x - 0.045, y, 0.0), (x + 0.045, y, 0.0)]
    return np.array(out)


def _zarm(p, S, rel, pole, fwd, palm, curl=(30, 45, 35), thumb=(10, 20, 20), spread=(6, 0, -5, -10), vary=(0.6, 1.0, 1.2, 0.9)):
    """An arm placed from its own shoulder."""
    _, H = p.solve()
    # the offset was set for a 0.55 m arm; shorter arms reach proportionally less far
    length = sum(np.linalg.norm(p.rest(S + a) - p.rest(S + b)) for a, b in (('Arm', 'ForeArm'), ('ForeArm', 'Hand')))
    rel = unit(rel) * min(np.linalg.norm(rel) / 0.55, 0.97) * length
    p.limb(S + 'Arm', S + 'ForeArm', S + 'Hand', H[B + S + 'Arm'] + rel, np.array(pole, float))
    s = 1 if S == 'Left' else -1
    p.hand(S, np.array(fwd, float), np.array(palm, float), curl=curl, thumb=thumb, spread=[a * -s for a in spread], vary=vary)


def _bend(p, rng, spec, loose=3.0):
    """spec: {bone: (pitch forward, tip to their left, twist to their left)} in degrees, never quite the same twice."""
    for bone, angles in spec.items():
        x, y, z = np.array(angles, float) + rng.uniform(-loose, loose, 3)
        p.turn(bone, (0, 0, 1), z)
        p.turn(bone, (0, 1, 0), y)
        p.turn(bone, (1, 0, 0), x)


def _lurch(p, rng, shoes):
    """A heavy falling step: the body pitches over the front leg, one arm thrown out for balance and prey."""
    _bend(p, rng, {'Hips': (9, 6, 10), 'Spine': (9, 3, -6), 'Spine1': (8, -4, -11), 'Spine2': (6, -5, -6),
                   'Neck': (3, 8, 2), 'Head': (-23, 19, 1), 'LeftShoulder': (0, 0, -16), 'RightShoulder': (0, 14, 6)})
    legs(p, shoes, 0.075, shift=(0.03, -0.09),
         Left=(-0.02, -0.34, 0, 4, 0.10, 0, 0), Right=(0.0, 0.20, 0, -34, 0.35, 26, 0))
    _zarm(p, 'Left', (0.11, -0.46, -0.04), (0.7, 0.1, -0.6), (0.05, -1, -0.1), (-0.1, 0.1, -1), (14, 32, 30), (0, 20, 20))
    _zarm(p, 'Right', (-0.15, 0.06, -0.49), (-0.8, 0.6, 0.0), (-0.1, -0.25, -0.96), (1, 0.15, 0), (28, 44, 34))


def _limp(p, rng, shoes):
    """One leg will not take weight: hip hiked, foot turned in on its edge, that side's arm dead."""
    _bend(p, rng, {'Hips': (2, -10, -8), 'Spine': (5, 9, 0), 'Spine1': (7, 8, 5), 'Spine2': (4, 5, 6),
                   'Neck': (9, 10, 0), 'Head': (-14, 13, -9), 'RightShoulder': (0, 12, 0), 'LeftShoulder': (0, -5, -6)})
    legs(p, shoes, 0.06, shift=(0.07, -0.02),
         Left=(0.0, -0.11, 0, 6, 0.18, 0, 0), Right=(0.05, 0.13, 0.008, 24, 0.30, 24, 18))
    _zarm(p, 'Left', (0.05, -0.34, -0.21), (0.9, 0.3, -0.4), (-0.25, -0.9, 0.15), (0, -0.2, -1), (20, 40, 35))
    _zarm(p, 'Right', (-0.08, -0.03, -0.52), (-0.6, 0.8, 0.0), (-0.02, -0.15, -1), (1, 0.3, 0), (30, 40, 30), vary=(0.8, 1, 1.1, 1.15))


def _drag(p, rng, shoes):
    """Hauling a useless trailing leg: deep stoop, that foot scraping on its toe, one arm clawing low."""
    _bend(p, rng, {'Hips': (14, -5, -14), 'Spine': (11, -3, 6), 'Spine1': (10, 0, 9), 'Spine2': (6, 4, 6),
                   'Neck': (-14, 0, 3), 'Head': (-26, -14, -3), 'LeftShoulder': (0, -4, -14)})
    legs(p, shoes, 0.13, shift=(0.05, -0.06),
         Left=(0.04, -0.24, 0, 10, 0.30, 0, 0), Right=(0.02, 0.40, 0, 48, 0.10, 48, 8))
    _zarm(p, 'Left', (-0.04, -0.43, -0.21), (0.8, 0.2, -0.4), (-0.1, -0.9, -0.35), (-0.25, 0, -1), (36, 55, 42), (8, 25, 25))
    _zarm(p, 'Right', (-0.11, -0.10, -0.50), (-0.9, 0.4, 0.2), (-0.05, -0.4, -0.9), (1, 0.1, 0), (45, 60, 45))


def _reach(p, rng, shoes):
    """Both hands out for you, chin forward, one heel off the road. Arms never quite level."""
    _bend(p, rng, {'Hips': (6, 3, 4), 'Spine': (8, -3, 0), 'Spine1': (7, -3, 9), 'Spine2': (6, 0, 6),
                   'Neck': (10, -6, 0), 'Head': (-27, -15, -8), 'LeftShoulder': (0, -6, -14), 'RightShoulder': (0, 4, 14)})
    legs(p, shoes, 0.07, shift=(-0.02, -0.07),
         Left=(0.01, -0.24, 0, 7, 0.14, 0, 0), Right=(-0.02, 0.24, 0, -20, 0.22, 34, 0))
    _zarm(p, 'Left', (-0.09, -0.47, -0.02), (0.8, 0, -0.6), (-0.1, -1, 0.22), (0, 0.25, -1), (16, 42, 38), (0, 15, 20),
          spread=(12, 3, -8, -16))
    _zarm(p, 'Right', (0.03, -0.40, -0.17), (-0.7, 0.2, -0.7), (0.1, -1, -0.05), (0.3, 0, -1), (34, 50, 40), (5, 25, 20))


GAITS = {'lurch': _lurch, 'limp': _limp, 'drag': _drag, 'reach': _reach}
# the gait each body shows for the two names the scenes ask for, and which side leads (-1 mirrors it)
DEAD = {
    'zombie': (('lurch', 1), ('reach', 1)),
    'zombie_b': (('reach', -1), ('limp', 1)),
    'zombie_c': (('drag', 1), ('drag', -1)),
    'zombie_d': (('limp', -1), ('lurch', -1)),
    'zombie_e': (('reach', 1), ('drag', 1)),
    'zombie_f': (('drag', -1), ('reach', -1)),
    'zombie_g': (('lurch', -1), ('limp', -1)),
    'zombie_h': (('limp', 1), ('lurch', 1)),
}


def zombie_poses(name, joints):
    """The 'lurch' and 'reach' entries of `<name>.poses.json`; each body moves its own way."""
    shoes = foot_points(joints)
    seed = sorted(DEAD).index(name) if name in DEAD else sum(map(ord, name))
    out = {}
    for i, (label, (gait, side)) in enumerate(zip(('lurch', 'reach'), DEAD.get(name, DEAD['zombie']))):
        p = Pose(joints)
        GAITS[gait](p, np.random.default_rng(seed * 10 + i), shoes)
        if side < 0:
            p = mirrored(p)
        data = p.to_game()
        data['rifle'] = {'position': [0, -5, 0], 'quaternion': [0, 0, 0, 1]}
        out[label] = data
    return out
