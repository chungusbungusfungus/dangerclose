"""Soldier and first-person arm poses, with the rifle in both hands.

The hands are fitted to the rifle's surface point by point (pose.HandFit), so this needs
the character's exported GLB, which the build writes just before calling `write_poses`.
"""
import copy, json
import numpy as np
from pose import Pose, Body, HandFit, INDEX_SAFE, INDEX_FIRE, LEFT_WRAP, THUMB_WRAP, arm, legs, rifle_sdf, rz, rx, ry, quat, C, B


def rifle_placement(origin, yaw=0.0, pitch=0.0, roll=0.0):
    return np.asarray(origin, float), rz(yaw) @ rx(pitch) @ ry(roll)


def elbow_line(p, S):
    """At the ready an elbow hangs: keep it this far under its own shoulder."""
    return p.solve()[1][B + S + 'Arm'][2] - (0.17 if S == 'Right' else 0.19)


def hold(p, place, grip, trigger, right, left, obstacles=None, label='', relaxed=False):
    """Both hands on the rifle, from fitted grips."""
    o, R = place
    for S, g, prefer in (('Right', grip[trigger], right), ('Left', grip['left'], left)):
        want = o + R @ g['wrist']
        bend = arm(p, S, want, R @ g['R'], prefer, obstacles, low=elbow_line(p, S) if relaxed else None)
        p.fingers(S, g['curls'], g['thumb'])
        _, H = p.solve()
        short = np.linalg.norm(H[B + S + 'Hand'] - want)
        print(f'  {label} {S}: wrist bend {bend:.0f} deg, off the grip {short * 1000:.0f} mm')


KIT_SKIP = ('gloves', 'uniform', 'cuff', 'guard', 'cornea', 'eye', 'hair', 'teeth', 'tongue', 'watch', '_body', 'boots')


def kit_points(p, body):
    pos, J, Wt = body.pick(lambda n: not any(k in n for k in KIT_SKIP))
    if len(pos):   # armour on the gloves is the hand fit's business, not a clash with the kit
        hands = [i for i, n in enumerate(body.names) if 'Hand' in n]
        keep = (np.isin(J, hands) * Wt).sum(1) < 0.5
        pos, J, Wt = pos[keep], J[keep], Wt[keep]
    return body.deform(*p.solve(), pos, J, Wt) if len(pos) else pos


def clear_of_kit(p, body, place, limit=6):
    """Carry the rifle forward until it no longer sinks into pouches and straps."""
    o, R = place
    kit = kit_points(p, body)
    for _ in range(16):
        if not len(kit) or (rifle_sdf((kit - o) @ R) < -0.005).sum() <= limit:
            break
        o = o + (0, -0.005, 0)
    return o, R


def report_clip(p, body, place, label):
    """Kit and clothing that ended up inside the rifle."""
    o, R = place
    for what, pts in (('kit', kit_points(p, body)),
                      ('cloth', body.deform(*p.solve(), *body.pick(lambda n: 'uniform' in n)))):
        if len(pts):
            d = rifle_sdf((pts - o) @ R)
            print(f'  {label}: {what} inside the rifle: {(d < -0.005).sum()} points (deepest {min(d.min(), 0) * 1000:.0f} mm)')


def settle_ready(p, body, grip, st, dz):
    """Nudge the low-ready until neither wrist is cranked over and nothing sinks into the rifle.

    Starts from the soldier's own style and stays close to it: rifle angle and place, and where
    the two elbows like to sit, are searched one at a time with shrinking steps.
    """
    r = st['ready']
    #          yaw, pitch, roll, origin xyz, left elbow xyz, right elbow xyz
    start = np.array([r['yaw'], r['pitch'], r['roll'], *r['origin'], *r['elbows']], float)
    step = np.array([5, 4, 5, 0.03, 0.025, 0.025, 0.3, 0.3, 0.3, 0.3, 0.3, 0.3])
    free = np.array([8, 5, 7, 0.04, 0.04, 0.04, 0.6, 0.6, 0.6, 0.6, 0.6, 0.6])   # how far from the style is "a little"
    shirt = body.pick(lambda n: 'uniform' in n)

    def trial(x):
        q = copy.deepcopy(p)
        place = rifle_placement(x[3:6] + (0, 0, dz), yaw=x[0], pitch=x[1], roll=x[2])
        o, R = clear_of_kit(q, body, place)
        kit = kit_points(q, body)
        cost = (((x - start) / free) ** 2).sum() * 0.5
        for S, g, prefer in (('Right', grip['safe'], x[9:12]), ('Left', grip['wrap'], x[6:9])):
            want = o + R @ g['wrist']
            low = elbow_line(q, S)
            bend = arm(q, S, want, R @ g['R'], prefer, kit, low=low)
            q.fingers(S, g['curls'], g['thumb'])
            _, H = q.solve()
            cost += (max(bend - 30, 0) / 8) ** 2
            cost += (max(q.solve()[1][B + S + 'ForeArm'][2] - low, 0) / 0.03) ** 2
            cost += (np.linalg.norm(want - H[B + S + 'Hand']) * 1000 / 4) ** 2
        for pts in (kit_points(q, body), body.deform(*q.solve(), *shirt)):
            if len(pts):
                d = rifle_sdf((pts - o) @ R)
                cost += (max(-d.min() * 1000 - 5, 0) / 2.5) ** 2 + (d < -0.005).sum() * 0.05
        return cost, q, (o, R)

    x, best = start.copy(), trial(start)
    for shrink in (1.0, 1.0, 0.5, 0.25):
        for i in range(len(x)):
            for sign in (1, -1):
                y = x.copy()
                y[i] += sign * step[i] * shrink
                got = trial(y)
                if got[0] < best[0] - 0.05:
                    x, best = y, got
                    break
    print(f'  ready settled: cost {best[0]:.1f}, moved {np.round(x - start, 3).tolist()}')
    return x, best[1], best[2]


# How each soldier stands. Two people never hold themselves the same way.
STYLE = {
    'soldier': dict(tilt=1.0, ready=dict(yaw=62, pitch=9, roll=4, origin=(0.02, -0.265, 1.31),
                    elbows=(0.6, 0.0, -0.8, -0.55, 0.45, -0.7)), lean=13, crouch=0.085,
                    blade=-32, stagger=0.20, width=0.175, cant=-9, right=(-1.0, 0.25, -0.45), left=(0.45, 0.05, -1.0)),
    'soldier_b': dict(tilt=-0.7, ready=dict(yaw=64, pitch=23, roll=3, origin=(0.01, -0.27, 1.25),
                      elbows=(0.7, 0.0, -0.7, -0.6, 0.35, -0.7)), lean=20, crouch=0.145,
                      blade=-23, stagger=0.27, width=0.215, cant=-5, right=(-1.0, 0.2, -0.3), left=(0.8, 0.1, -0.75)),
}


def soldier(out, keep, body, eye):
    st = STYLE.get(body.name, STYLE['soldier'])
    grip = dict(safe=HandFit(body, 'Right', INDEX_SAFE).solve(), fire=HandFit(body, 'Right', INDEX_FIRE).solve(),
                left=HandFit(body, 'Left').solve(),
                wrap=HandFit(body, 'Left', grip_start=LEFT_WRAP, thumb_to=THUMB_WRAP).solve())
    shoes = body.pick(lambda n: 'boots' in n)[0]
    dz = eye[2] - 1.66

    # low ready, at ease but awake: weight on the back (right) leg, left knee soft, chest quartered
    s = st['tilt']
    p = Pose(body.joints)
    p.turn('Hips', (0, 1, 0), 4.5 * s)
    p.turn('Hips', (0, 0, 1), -13)
    p.turn('Spine', (0, 1, 0), -3.5 * s)
    p.turn('Spine', (1, 0, 0), 2)
    p.turn('Spine1', (0, 1, 0), -3.0 * s)
    p.turn('Spine1', (0, 0, 1), -5)
    p.turn('Spine1', (1, 0, 0), 4)
    p.turn('Spine2', (0, 0, 1), -4)
    p.turn('Spine2', (1, 0, 0), -2)
    p.turn('Neck', (0, 0, 1), 6)
    p.turn('Neck', (1, 0, 0), 4)
    p.turn('Head', (0, 0, 1), 1)
    p.turn('Head', (1, 0, 0), 1)
    p.turn('Head', (0, 1, 0), 1.5 * s)
    p.turn('LeftShoulder', (0, 1, 0), 4)    # shoulders settle under the weight
    p.turn('RightShoulder', (0, 1, 0), -5)
    p.turn('LeftShoulder', (0, 0, 1), -5)
    legs(p, shoes, 0.028, shift=(-0.028 * s, 0.01),
         Left=(0.055, -0.13, 0, 16, 0.22, 0, 0), Right=(-0.025, 0.04, 0, -22, 0.28, 0, 0))
    x, q, place = settle_ready(p, body, grip, st, dz)
    # the same arms again from the standing pose, to report what was settled on
    hold(p, place, dict(grip, left=grip['wrap']), 'safe', x[9:12], x[6:9], kit_points(p, body), 'ready', relaxed=True)
    report_clip(p, body, place, 'ready')
    keep('ready', p, place)

    # braced to fire: bladed, left foot forward, knees bent, weight over the front foot, cheek down on the stock
    p = Pose(body.joints)
    blade, lean = st['blade'], st['lean']
    p.turn('Hips', (0, 0, 1), blade * 0.55)
    p.turn('Hips', (1, 0, 0), lean * 0.25)
    p.turn('Spine', (1, 0, 0), lean * 0.3)
    p.turn('Spine', (0, 0, 1), blade * 0.2)
    p.turn('Spine1', (1, 0, 0), lean * 0.3)
    p.turn('Spine1', (0, 0, 1), blade * 0.2)
    p.turn('Spine2', (1, 0, 0), lean * 0.2)
    p.turn('Neck', (0, 0, 1), -blade * 0.45)
    p.turn('Neck', (1, 0, 0), 9)
    p.turn('Head', (0, 0, 1), -blade * 0.4)
    p.turn('Head', (0, 1, 0), st['cant'])
    p.turn('Head', (1, 0, 0), -lean * 0.45)
    p.turn('LeftShoulder', (0, 0, 1), -20)
    p.turn('LeftShoulder', (0, 1, 0), -4)
    p.turn('RightShoulder', (0, 0, 1), 6)
    p.turn('RightShoulder', (0, 1, 0), 9)
    g, w = st['stagger'], st['width']
    legs(p, shoes, 0.03 + st['crouch'], shift=(0.01, -0.045),
         Left=(w - 0.09, -g, 0, 2, 0.16, 0, 0), Right=(-w + 0.09, g * 0.95, 0, -36, 0.42, 14, 0))
    e = p.point('Head', eye)
    place = rifle_placement((e[0] - 0.036, e[1] - 0.245, e[2] - 0.130), pitch=-0.5)
    place = clear_of_kit(p, body, place)
    hold(p, place, grip, 'fire', st['right'], st['left'], kit_points(p, body), 'aim')
    report_clip(p, body, place, 'aim')
    keep('aim', p, place)

    keep('rest', Pose(body.joints), rifle_placement((0, -1, 1)))


def arms(out, keep, body, eye):
    """First person: placed relative to the eye; the game puts the camera at `eye`."""
    grip = dict(safe=HandFit(body, 'Right', INDEX_SAFE).solve(), fire=HandFit(body, 'Right', INDEX_FIRE).solve(),
                left=HandFit(body, 'Left').solve())
    for label, off, yaw, pitch, trigger in (('hip', (-0.125, -0.315, -0.215), -2.5, -1.0, 'safe'),
                                            ('fire', (-0.122, -0.310, -0.208), -2.5, -3.0, 'fire')):
        p = Pose(body.joints)
        p.turn('Spine1', (0, 0, 1), -16)
        p.turn('Spine2', (0, 0, 1), -10)
        p.turn('LeftShoulder', (0, 0, 1), -40)
        p.turn('LeftShoulder', (0, 1, 0), 8)
        p.turn('RightShoulder', (0, 0, 1), -4)
        place = rifle_placement(eye + np.array(off), yaw=yaw, pitch=pitch)
        hold(p, place, grip, trigger, (-1.0, 0.3, -0.45), (1.0, 0.15, -0.5), None, label)
        keep(label, p, place)
    for v in out.values():
        v['eye'] = [round(float(x), 4) for x in C @ eye]


def write_poses(name, person, eye, out_dir):
    body = Body(out_dir / 'characters' / f'{name}.glb', person.joints)
    body.name = name
    out = {}

    def keep(label, p, place):
        data = p.to_game()
        data['rifle'] = {'position': [round(float(x), 4) for x in C @ place[0]],
                         'quaternion': [round(float(x), 5) for x in quat(C @ place[1] @ C.T)]}
        out[label] = data

    (soldier if name.startswith('soldier') else arms)(out, keep, body, eye)
    (out_dir / 'characters' / f'{name}.poses.json').write_text(json.dumps(out))
