"""Posing: world-space delta rotations per bone, with two-bone IK and hand orientation.

Blender space (metres, Z up, person faces -Y, person's left is +X).
The game applies the same deltas to the exported rest skeleton, so one rig serves every pose.
"""
import numpy as np

B = 'mixamorig:'


def unit(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v) or 1)


def rot(axis, angle):
    a = unit(axis)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(angle) * K + (1 - np.cos(angle)) * K @ K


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
            D[name] = self.fixed.get(name, self.extra.get(name, np.eye(3)) @ pD)
        return D, H

    def rest(self, bone):
        return self.j[B + bone][0]

    def limb(self, upper, lower, end, target, pole):
        """Two-bone IK: put `end`'s head on target, elbow/knee toward `pole`."""
        _, H = self.solve()
        a = H[B + upper]
        l1 = np.linalg.norm(self.rest(lower) - self.rest(upper))
        l2 = np.linalg.norm(self.rest(end) - self.rest(lower))
        v = np.asarray(target, float) - a
        d = np.linalg.norm(v)
        if d > (l1 + l2) * 0.999:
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
        leg = 'Leg' in upper
        if leg:
            rest_n = np.array([1.0, 0, 0])
            if np.dot(new_n, rest_n) < 0:
                new_n = -new_n
        self.fixed[B + upper] = aim_basis(self.rest(lower) - self.rest(upper), rest_n, elbow - a, new_n)
        self.fixed[B + lower] = aim_basis(self.rest(end) - self.rest(lower), rest_n, wrist - elbow, new_n)

    def hand_rest(self, S):
        h = self.rest(S + 'Hand')
        fwd = unit(self.rest(S + 'HandMiddle1') - h)
        across = self.rest(S + 'HandIndex1') - self.rest(S + 'HandPinky1')
        n = unit(np.cross(across, fwd))
        if n[2] > 0:
            n = -n
        return fwd, n

    def hand(self, S, fwd, palm, curl=(50, 70, 50), thumb=(15, 20, 20), index=None):
        """Point the fingers along `fwd` with the palm facing `palm`, then close the fingers."""
        f0, n0 = self.hand_rest(S)
        R = aim_basis(f0, n0, fwd, palm)
        self.fixed[B + S + 'Hand'] = R
        # share the wrist twist with the forearm so the sleeve does not pinch
        fore = B + S + 'ForeArm'
        if fore in self.fixed:
            axis = unit(self.fixed[fore] @ (self.rest(S + 'Hand') - self.rest(S + 'ForeArm')))
            hand_n = R @ n0
            fore_n = self.fixed[fore] @ n0
            a = fore_n - axis * np.dot(fore_n, axis)
            b = hand_n - axis * np.dot(hand_n, axis)
            ang = np.arctan2(np.dot(np.cross(unit(a), unit(b)), axis), np.dot(unit(a), unit(b)))
            self.fixed[fore] = rot(axis, ang * 0.6) @ self.fixed[fore]
        for finger in ('Index', 'Middle', 'Ring', 'Pinky', 'Thumb'):
            angles = thumb if finger == 'Thumb' else (index if finger == 'Index' and index else curl)
            total = R
            for k in (1, 2, 3):
                name = f'{S}Hand{finger}{k}'
                tail = self.j[B + name][1]
                d = unit(tail - self.rest(name))
                axis = unit(np.cross(d, n0))
                total = total @ rot(axis, np.radians(angles[k - 1]))
                self.fixed[B + name] = total

    def to_game(self):
        """Delta quaternions in glTF/three space, plus root offset."""
        D, H = self.solve()
        C = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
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
