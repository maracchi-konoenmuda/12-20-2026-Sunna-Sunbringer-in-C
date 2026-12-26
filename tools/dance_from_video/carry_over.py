"""Carries the dance that was read from the rehearsal video over onto the three figures, for one gap of the film: every joint is turned as the dancer's is, and the feet stand where theirs stand.

    python tools/dance_from_video/carry_over.py GAP          intro, verse-2, post-chorus-2 or ending; lay_in.py does this and all that follows

It takes the readings of the gap's parts (WORK/PART) and the film round the gap (WORK/before), and writes WORK/gaps/GAP-WHO.motion.

Ours, not the video's: where the three stand on our stage and how near they come to one another; how far a shoulder goes up with its arm, which is as in the game's own clips; and all that the video does not show, which
stays as the film has it (fingers, eyes, faces). A dancer hidden behind another goes on the smooth way from where they were last seen to where they are seen again: there are no steps in that, and check.py says where it is.
"""

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter
from scipy.spatial.transform import Rotation as Rot

from whole_song import BAR_29, BEAT, CAMERA, CHARACTERS, FRONT, GAPS, PARTS as ALL_PARTS, RANGES, RATE, RISES, WORK  # first, for it says where the other tools are

import footwork
import joint_ranges
import mmd_motion as mmd
import motion_faults
import movement
import poses
import readings
import stretches
import trio_dance as T

GAP = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in GAPS else None
if GAP is None:
    sys.exit(__doc__)
T.BEGINS -= FRONT / RATE  # the film begins with the song, not a beat before hand in hand
T.EARLIER += FRONT
A0, E0, those = GAPS[GAP]
PARTS = tuple((part, ALL_PARTS[part][0]) for part in those)
FIRST, LAST_ = PARTS[0][1], PARTS[-1][1] + len(list((WORK / those[-1] / "frames").iterdir())) / RATE  # seconds of the song that were read; the video may end before the part does
FREE_IN, FREE_OUT = GAP == "intro", GAP == "ending"  # nothing is there before the first frame of the song, nor after the last
N, F0 = E0 - A0, BAR_29
beats = (np.arange(A0, E0) - F0) / BEAT
WHO = {"C": "Campus-Lead", "L": "Lindverne", "R": "Sunbringer"}

SOLE = 0.965  # metres from the hips of the body model to the floor, as it stands
# How high the joints of its foot are over the floor then.
RISE = {"ToeEnd": SOLE - 0.946, "ToeBase": SOLE - 0.930, "Foot": SOLE - 0.882}
MIRROR = np.diag([-1.0, 1, 1])
SHIN = 0.415 + 0.385  # metres from its hip to its ankle
# Which joint of the reading turns which bone.
BY_ = {"Pelvis": "Hips", "Spine": "Spine1", "Spine1": "Spine2", "Spine2": "Chest", "Neck": "Neck2", "Head": "Head"}
for x_, s_ in (("L", "Left"), ("R", "Right")):
    BY_ |= {
        f"{x_} Clavicle": s_ + "Shoulder",
        f"{x_} UpperArm": s_ + "Arm",
        f"{x_} Forearm": s_ + "ForeArm",
        f"{x_} Hand": s_ + "Hand",
        f"{x_} Thigh": s_ + "Leg",
        f"{x_} Foot": s_ + "Foot",
        f"{x_} Toe0": s_ + "ToeBase",
    }
# Frames over which each turn is evened out.
SOFT = {"Pelvis": 2.6, "Spine": 2.6, "Spine1": 2.6, "Spine2": 2.4, "Neck": 2.8, "Head": 2.8, "Clavicle": 2.0, "UpperArm": 1.8, "Forearm": 1.8, "Hand": 2.4, "Thigh": 1.8, "Foot": 1.6, "Toe0": 2.0}


def even(q):
    """The same turns, none of them the long way round from the one before."""
    return q * np.cumprod(np.where(np.r_[1, np.sum(q[1:] * q[:-1], 1)] < 0, -1, 1))[:, None]


def elbows(her, world, told):
    """Her elbow is a hinge: the upper arm is turned round itself until bending alone brings the forearm where it is; what the forearm is twisted goes into the hand, as in the game's clips. Where the arm is nearly straight the reading says which way it would bend."""
    for x in "LR":
        U, F_ = world[f"{x} UpperArm"], world[f"{x} Forearm"]
        du = mmd.unit(np.array(her.bones[her.at[f"{x} Forearm"]][2][:3], float))
        df = mmd.unit(np.array(her.bones[her.at[f"{x} Hand"]][2][:3], float))
        z = np.array([0, 0, 1.0])
        u, f = U.apply(du), F_.apply(df)
        c = np.cross(u, f)
        bend = np.degrees(np.arctan2(np.linalg.norm(c, axis=1), np.sum(u * f, 1)))
        s = np.sign(np.cross(du, Rot.from_rotvec([0, 0, 0.5]).apply(df))[2])
        true = mmd.unit(c + 1e-9) * s
        hint = U.apply(z)
        hint = mmd.unit(hint - u * np.sum(hint * u, 1)[:, None])
        side = np.cross(u, hint)
        ang = np.arctan2(np.sum(true * side, 1), np.sum(true * hint, 1))
        w = bend > 38
        d = np.angle(np.mean(np.exp(1j * ang[w]))) if w.any() else 0.0
        rest = np.angle(np.exp(1j * (ang - d)))
        told.append(
            f"{x} elbow: hinge {np.degrees(d):.0f} degrees from the reading's, spread {np.degrees(np.std(rest[w])) if w.any() else 0:.0f}; bent {np.percentile(bend, 5):.0f} to {np.percentile(bend, 95):.0f}"
        )
        share = stretches.eased((bend - 14) / 26)
        use = d + gaussian_filter1d(gaussian_filter1d(rest * share, 2.0) / np.maximum(gaussian_filter1d(share, 2.0), 0.35), 1.5)
        h = hint * np.cos(use)[:, None] + side * np.sin(use)[:, None]
        frame = lambda a, b_: Rot.from_matrix(np.stack([a, b_, np.cross(a, b_)], -1))
        U2 = frame(u, h) * frame(du[None], z[None]).inv()
        inn = U2.inv().apply(f)
        base = np.arctan2(df[1], df[0])
        th = np.arctan2(inn[:, 1], inn[:, 0]) - base
        th = s * np.maximum(s * ((th + np.pi) % (2 * np.pi) - np.pi), 0.035)
        F2 = U2 * Rot.from_rotvec(np.outer(np.unwrap(th), z))
        world[f"{x} UpperArm"], world[f"{x} Forearm"] = U2, F2
        told.append(f"   forearm off by {np.degrees(np.arccos(np.clip(np.sum(F2.apply(df) * f, 1), -1, 1))).max():.0f} degrees at most")


# So many degrees lower a shoulder comes out on her own body than on the one that the movement is written on.
ON_HER = {"C": 0.0, "L": 3.1, "R": 3.0}


def shoulders_up(who, her, world, win, built):
    """The shoulder goes up with the arm, as in the game's own clips, and on top of it as the dancer moves it. The reading alone has it too low, for it measures from arms held out to the sides, with the shoulders up already. The arms keep their directions."""
    at = her.at
    n = len(win)
    names = [k for k, _, _ in her.bones]
    ids = [at[k] for k in ("Neck", "Spine1", "L UpperArm", "R UpperArm", "L Forearm", "R Forearm")]
    b = lambda k: her.built_place[at[k]][None]
    un = lambda v: v / np.linalg.norm(v, axis=-1, keepdims=True)

    def now():
        tr = {i: np.tile(mmd.unit(np.array(q[2][3:7], float)), (n, 1)) for i, q in enumerate(her.bones)}
        all_ = {"Bip": world["Pelvis"] * built("Pelvis").inv() * built("Bip")} | world
        for bone, q in all_.items():
            i = at[bone]
            p = names[her.bones[i][1]] if her.bones[i][1] >= 0 else None
            tr[i] = (all_[p].inv() * q).as_quat() if p in all_ else q.as_quat()
        return her.world({her.hips: np.zeros((n, 3))}, tr, n, ids)[0]

    lies = lambda f, x: np.degrees(np.arcsin(np.clip(np.sum((f(f"{x} UpperArm") - f("Neck")) * un(f("Neck") - f("Spine1")), 1) / np.linalg.norm(f(f"{x} UpperArm") - f("Neck"), axis=1), -1, 1)))
    P = now()
    g = lambda k: P[at[k]]
    y = un(g("Neck") - g("Spine1"))
    high = {x: np.degrees(np.arccos(np.clip(-np.sum(un(g(f"{x} Forearm") - g(f"{x} UpperArm")) * y, 1), -1, 1))) for x in "LR"}
    read = {x: lies(g, x) - lies(b, x) for x in "LR"}
    a_, u_ = np.concatenate(list(high.values())), np.concatenate(list(read.values()))
    k = np.arange(15, 166, 15)
    mid = np.array([np.median(u_[abs(a_ - v) < 11]) if (abs(a_ - v) < 11).sum() > 12 else np.nan for v in k])
    ok = np.isfinite(mid)
    usual = lambda a: np.interp(a, k[ok], gaussian_filter1d(mid[ok], 1, mode="nearest"))
    goal = {}
    for x in "LR":
        goal[x] = gaussian_filter1d(np.interp(high[x], *RISES) + ON_HER[who] + np.clip(read[x] - usual(high[x]), -12, 12), 2)
        over = goal[x] - ON_HER[who] - 26
        goal[x] = np.where(over > 0, ON_HER[who] + 26 + 7 * np.tanh(over / 7), goal[x])
    for _ in range(4):
        P = now()
        g = lambda k: P[at[k]]
        y = un(g("Neck") - g("Spine1"))
        for x in "LR":
            miss = (goal[x] - (lies(g, x) - lies(b, x))) * win
            v = un(g(f"{x} UpperArm") - g("Neck"))
            ax = un(np.cross(v, y))
            world[f"{x} Clavicle"] = Rot.from_rotvec(np.radians(miss * 1.15)[:, None] * ax) * world[f"{x} Clavicle"]
        if _ == 0:
            print(
                who,
                "shoulders go up more than read, degrees, on the middle and at most:",
                *[f"{x} {np.median((goal[x] - read[x])[win > 0.9]):.0f}/{(goal[x] - read[x])[win > 0.9].max():.0f}" for x in "LR"],
            )


def out_of_the_clothes(who, her, turns, hips, path):
    """Has shoulder, elbow and wrist give way as arms_give_way.py found it, so that no forearm or hand is in clothes or body. The elbow still bends as a hinge."""
    if not path.exists() or os.environ.get("CLEAR") == "0":
        return
    found = np.load(path)
    at = her.at
    n = len(hips)
    for x in "LR":
        v = found[who + x][A0:E0].astype(float)
        ids = [at[f"{x} {k}"] for k in ("UpperArm", "Forearm", "Hand")]
        above = her.bones[ids[0]][1]
        _, q = her.world({her.hips: hips}, turns, n, [above] + ids)
        g = lambda i: Rot.from_quat(q[i])
        U, F, Hn = [g(i) for i in ids]
        Rs, Rw = Rot.from_rotvec(v[:, :3]), Rot.from_rotvec(v[:, 4:])
        Ra = U * Rot.from_rotvec(np.outer(v[:, 3], [0, 0, 1.0])) * U.inv()
        U2, F2, H2 = Rs * U, Rs * Ra * F, Rs * Ra * Rw * Hn
        was_ = np.array(her.world({her.hips: hips}, turns, n, [ids[2]])[0][ids[2]])
        for i, new in zip(ids, (g(above).inv() * U2, U2.inv() * F2, F2.inv() * H2)):
            turns[i] = even(new.as_quat())
        w = her.world({her.hips: hips}, turns, n, [ids[2]])[0][ids[2]]
        print(
            who,
            x,
            f"arm gives way for the clothes: wrist by up to {100 * np.linalg.norm(w - was_, axis=1).max():.0f} cm, shoulder {np.degrees(np.linalg.norm(v[:, :3], axis=1)).max():.0f}, elbow {np.degrees(np.abs(v[:, 3])).max():.0f} degrees",
        )


COMES = (-90, -50) if FREE_IN else (2, 36)  # frames in which what is there before gives way to the reading
GOES_ = -90 if FREE_OUT else 42  # and in which the reading gives way to what is there after
TIMES, AT_, LEAVES = 1.262, np.array([-0.12, 3.53]), 200  # how the studio's floor lies on our stage, fitted to the finished pre-chorus and chorus; and in how many frames they go over to that
NEAR = lambda a, b: 0.80 * (T.LARGER[a] + T.LARGER[b]) / 2  # metres from hips to hips, by how large the two are
near_ = lambda q, a: np.where(np.sum(a * q, 1, keepdims=True) < 0, -a, a)


# From which second until which one cannot be seen at all, for they stand in one line behind another: how far away they are is taken from before and after.
LOST = {("C", "verse-2-second"): ((115.7, 117.0),), ("R", "verse-2-second"): ((115.7, 117.1),)}


def behind_another(who, part, room, hips):
    """Where another dancer hides her, how far away she is cannot be read: there she goes on the smooth way from where she was last seen to where she is seen again. Hidden: less than 45 % of her outline is to be seen."""
    hid = np.flatnonzero(readings.hidden(WORK / part, who))
    room = room.copy()
    for q in np.split(hid, np.flatnonzero(np.diff(hid) > 8) + 1) if len(hid) else []:
        a, z = max(q[0] - 6, 4), min(q[-1] + 6, len(room) - 5)
        way = room[:, hips][:, [0, 2]]
        way = gaussian_filter1d(way, 2, axis=0)
        va, vz = (way[a] - way[a - 4]) / 4, (way[z + 4] - way[z]) / 4
        s = np.arange(z - a + 1)[:, None] / (z - a)
        L_ = z - a
        new = (2 * s**3 - 3 * s**2 + 1) * way[a] + (s**3 - 2 * s**2 + s) * va * L_ + (3 * s**2 - 2 * s**3) * way[z] + (s**3 - s**2) * vz * L_
        by = new - way[a : z + 1]
        room[a : z + 1, :, 0] += by[:, None, 0]
        room[a : z + 1, :, 2] += by[:, None, 1]
        print(
            f"   {who} hidden at beats {((PARTS[[k for k, _ in PARTS].index(part)][1] + a / 60 - T.BEGINS) * 60 - F0) / BEAT:.1f} to {((PARTS[[k for k, _ in PARTS].index(part)][1] + z / 60 - T.BEGINS) * 60 - F0) / BEAT:.1f}: moved onto the smooth way by up to {100 * np.linalg.norm(by, axis=1).max():.0f} cm"
        )
    return room


def part_of(who, part):
    """One part of the reading, on our stage: how each joint is turned, and where the joints are in the studio, in metres; and how large the dancer is."""
    n, cam, turned, _, _ = readings.together(WORK / part, who)
    at = n.index
    S = poses.Studio.read(CAMERA)
    eye = S.eye[1]
    c = cam
    root = c[:, 0].copy()
    rest = c - root[:, None]
    root[:, :2] /= root[:, 2:]
    for f, l in LOST.get((who, part), ()):
        i0, i1 = (int(round((v - dict(PARTS)[part]) * 60)) for v in (f, l))
        q = stretches.eased(np.arange(i1 - i0 + 1) / (i1 - i0))
        root[i0 : i1 + 1, 2] = np.median(root[i0 - 6 : i0 + 1, 2]) * (1 - q) + np.median(root[i1 : i1 + 7, 2]) * q
    root = np.stack([gaussian_filter1d(root[:, 0], 1.8), gaussian_filter1d(root[:, 1], 1.8), gaussian_filter1d(median_filter(root[:, 2], 7), 5)], 1)
    root[:, :2] *= root[:, 2:]
    c = root[:, None] + gaussian_filter1d(rest, 1.6, axis=0)
    room = S.eye + c @ S.turn
    low = np.min([room[:, at(s + k), 1] - v for s in ("Left", "Right") for k, v in RISE.items()], 0)
    size = float(np.median(eye / (eye - low)))
    room = S.eye + (room - S.eye) * size
    off = np.min([room[:, at(s + k), 1] - v * size for s in ("Left", "Right") for k, v in RISE.items()], 0)
    off = gaussian_filter1d(median_filter(off, 41), 14)
    ray = room[:, at("LeftFoot")] / 2 + room[:, at("RightFoot")] / 2 - S.eye
    room = room + (ray * (-off / ray[:, 1])[:, None])[:, None]
    room = behind_another(who, part, room, at("Hips"))
    M = np.diag([-1.0, 1, -1]) @ S.turn.T
    G = {}
    legs = (
        np.mean([np.linalg.norm(room[:, at(s + a)] - room[:, at(s + b)], axis=1) for s in ("Left", "Right") for a, b in (("Leg", "Shin"), ("Shin", "Foot"))]) * 2 / SHIN
    )  # how long the dancer's own legs are
    for bone, by in BY_.items():
        g = even(Rot.from_matrix(M @ Rot.from_quat(turned[:, at(by)]).as_matrix() @ MIRROR).as_quat())
        G[bone] = mmd.unit(gaussian_filter1d(g, SOFT[bone.split(" ")[-1]], axis=0))
    return G, {k: room[:, at(k)] * [-1, 1, -1] for k in ("Hips", "LeftLeg", "RightLeg", "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase", "LeftToeEnd", "RightToeEnd")}, legs, size


def spread(v, part, many):
    """A part's rows at their place in the whole, and how much each counts: the parts overlap by a second."""
    k = [p for p, _ in PARTS].index(part)
    at = int(round((PARTS[k][1] - FIRST) * 60))
    w = np.zeros(many)
    i = np.arange(len(v))
    up = np.ones(len(v)) if k == 0 else stretches.eased((i - 3) / 24)
    down = np.ones(len(v))
    if k < len(PARTS) - 1:
        end = int(round((PARTS[k + 1][1] - PARTS[k][1]) * 60))
        down = 1 - stretches.eased((i - end - 3) / 24)
    w[at : at + len(v)] = up * down
    o = np.zeros((many,) + v.shape[1:])
    o[at : at + len(v)] = v
    return o, w


def taken(who):
    """The three parts made one, in our frames: turns, and joints in lengths of the dancer's own body."""
    many = int(round((LAST_ - FIRST) * 60))
    got = {p: part_of(who, p) for p, _ in PARTS}
    size = float(np.mean([g[2] for g in got.values()]))
    feet = float(np.mean([g[3] for g in got.values()]))
    G = {}
    P = {}
    for bone in BY_:
        whole = None
        for p, _ in PARTS:
            q, w = spread(got[p][0][bone], p, many)
            whole = q * w[:, None] if whole is None else whole + near_(np.where(np.abs(whole).sum(1, keepdims=True) > 0, whole, q), q) * w[:, None]
        G[bone] = even(mmd.unit(whole))
    for k in got[PARTS[0][0]][1]:
        total = 0
        for p, _ in PARTS:
            _, J, z, _ = got[p]
            v = J["Hips"] * [1, 0, 1] / size + (J[k] - J["Hips"] * [1, 0, 1]) / z
            a, w = spread(v, p, many)
            total = total + a * w[:, None]
        P[k] = total
    when = ((T.BEGINS + np.arange(A0, E0) / RATE) - FIRST) * 60
    i = when.astype(int)
    w = (when - i)[:, None]
    take = lambda v: v[i] * (1 - w) + v[i + 1] * w
    return {b: mmd.unit(take(q)) for b, q in G.items()}, {k: take(v) for k, v in P.items()}, [round(float(v), 3) for g in got.values() for v in g[2:]], feet / size


def seen_feet(who):
    """Which foot stands from when until when, as the pictures have it: how fast the ball of the foot goes in the picture itself, in metres a second, where the camera stands still. In our frames."""
    many = int(round((LAST_ - FIRST) * 60))
    out = []
    for side in ("Left", "Right"):
        fast = 0
        for p, _ in PARTS:
            a, w = spread(readings.shoe_speed(WORK / p, who, side), p, many)
            fast = fast + a * w
        when = ((T.BEGINS + np.arange(A0, E0) / RATE) - FIRST) * 60
        out.append(np.interp(when, np.arange(many), fast))
    return out


SLOW_, QUICK = 0.26, 0.48  # metres a second in the picture: slower than the first a foot stands, and it goes on standing until it is faster than the second


# Where a leg was hidden, looked up in the pictures: from beat, to beat, whether it stands (True) or is in the air (False).
LOOKED_UP = {}

LIFTED = {}  # and how high the ball of the foot is there, in metres, against the length of the other shoe


def stands_of(who, P, k_):
    """The stands of each foot, from the pictures and the height that the reading has: runs of (from, to)."""
    rows = []
    for j, (s, v) in enumerate(zip(("Left", "Right"), seen_feet(who))):
        ball = P[s + "ToeBase"] * k_
        high = ball[:, 1] - np.percentile(ball[:, 1], 8)
        move = np.linalg.norm(np.gradient(gaussian_filter1d(ball, 1.5, axis=0), axis=0), axis=1) * 60
        ok = high < 0.085
        on = np.zeros(N, bool)
        state = False
        for f in range(N):
            state = ok[f] and (v[f] < (QUICK if state else SLOW_)) and move[f] < 1.5
            on[f] = state
        runs = [list(r) for r in footwork.runs(on)]
        out = []
        for a, z in runs:  # a hole in which the foot neither goes anywhere nor up is none
            if out and a - out[-1][1] < 14 and np.linalg.norm((ball[a + 1] - ball[out[-1][1] - 1])[[0, 2]]) < 0.05 and high[out[-1][1] : a + 1].max() < 0.055:
                out[-1][1] = z
            else:
                out.append([a, z])
        for f, l, stands in LOOKED_UP.get((who, s[0]), []):
            f, l = (int(round(F0 + v * BEAT)) - A0 for v in (f, l))
            out = [[a, z] for q, r in out for a, z in ([q, min(r, f)], [max(q, l), r]) if z - a >= 6]
            if stands:
                out = sorted(out + [[f, l]])
        near = []  # what was looked up goes on in the stand beside it, if the foot is in the same spot
        for a, z in out:
            if near and a - near[-1][1] <= 3:
                near[-1][1] = z
            else:
                near.append([a, z])
        rows.append([(a, z - 1) for a, z in near if z - a >= 6])
    return rows


def ways_of_all():
    """Where each of the three goes: the dancer's own way, and what is added, slowly, so that on the whole each is where Kei has her on our stage, and never too near to another. In metres on the stage."""
    her = movement.Figure(CHARACTERS / "Sunna.character")
    base = {}
    more = {}
    got = {}
    is_ = {}
    f = np.arange(N)
    there = {}
    for w in "CLR":
        G, P, sizes, _ = got[w] = taken(w)
        film = movement.read(f"{WORK}/before/{w}.motion", her)
        large = her.long[0] / SHIN * T.LARGER[w]
        base[w] = P["Hips"][:, [0, 2]] * large
        to = P["Hips"][:, [0, 2]] * np.mean(sizes[::2]) * TIMES + AT_
        there[w] = to.copy()
        at_ = lambda k: film.places[her.hips][k][[0, 2]] * T.LARGER[w] + T.STAGE[w]
        if not FREE_IN:
            to = to + (at_(A0) - to[0]) * (1 - stretches.eased(f / LEAVES))[:, None]
        if not FREE_OUT:
            to = to + (at_(E0) - there[w][-1]) * stretches.eased((f - (N - LEAVES)) / LEAVES)[:, None]
        is_[w] = to
        gap = to - base[w]
        more[w] = gaussian_filter1d(gap, 60, axis=0, mode="nearest")
        print(
            w,
            "sizes",
            sizes,
            f"steps times {large:.2f}; off the studio's place at the ends, m:",
            "" if FREE_IN else np.round(at_(A0) - there[w][0], 2),
            "" if FREE_OUT else np.round(at_(E0) - there[w][-1], 2),
            "; added goes by up to",
            (np.linalg.norm(np.diff(more[w], axis=0), axis=1).max() * 60).round(2),
            "m/s",
        )
    wide = np.exp(-0.5 * (np.arange(-60, 61) / 20) ** 2)
    wide /= wide.sum()
    for _ in range(120):
        push = {w: np.zeros((N, 2)) for w in "CLR"}
        for a, b in ("CL", "CR", "LR"):
            v = base[a] + more[a] - base[b] - more[b]
            far = np.linalg.norm(v, axis=1, keepdims=True)
            need = np.maximum(NEAR(a, b) - far, 0) / 2 * v / np.maximum(far, 1e-6)
            push[a] += need
            push[b] -= need
        for w in more:
            more[w] = more[w] + np.stack([np.convolve(np.pad(push[w][:, k], 60, "edge"), wide, "valid") for k in range(2)], 1)
    for a, b in ("CL", "CR", "LR"):
        far = np.linalg.norm(base[a] + more[a] - base[b] - more[b], axis=1)
        was = np.linalg.norm(is_[a] - is_[b], axis=1)
        print(a + b, f"nearest {far.min():.2f} m at beat {beats[far.argmin()]:.1f}; until now {was.min():.2f} m at beat {beats[was.argmin()]:.1f}")
    return more


def pinned(who, her, ank, hips, world, rows, first, last, high_):
    """Sets the ball of each foot down where it stands, and keeps it there; between two stands the foot goes as the dancer's does. The hips go along with the foot that carries them."""
    n = N
    C = []
    on = []
    told = []
    for j, l in enumerate(her.legs):
        toe = np.array(her.bones[l[3]][2][:3], float)
        ball = ank[j] + world[f"{'LR'[j]} Foot"].apply(toe)
        c = np.zeros((n, 3))
        st = np.zeros(n)
        R_ = list(rows[j])
        if FREE_IN:
            R_[0] = (0, R_[0][1]) if R_[0][0] < 30 else R_[0]
        elif R_[0][0] > 30:
            R_.insert(0, (0, 8))
        else:
            R_[0] = (0, R_[0][1])
        if FREE_OUT:
            R_[-1] = (R_[-1][0], n - 1) if R_[-1][1] > n - 30 else R_[-1]
        elif R_[-1][1] < n - 30:
            R_.append((n - 9, n - 1))
        else:
            R_[-1] = (R_[-1][0], n - 1)
        # what is there before or after may have that foot in the air: then it stands until just before, and goes there only at the end
        if not FREE_OUT and last[j][1] > high_ + 0.04 and R_[-1][1] - R_[-1][0] > 40:
            print(f"   {who} {'LR'[j]} foot is in the air where this ends")
            R_[-1] = (R_[-1][0], n - 24)
            R_.append((n - 4, n - 1))
        if not FREE_IN and first[j][1] > high_ + 0.04 and R_[0][1] - R_[0][0] > 40:
            print(f"   {who} {'LR'[j]} foot is in the air where this begins")
            R_[0] = (24, R_[0][1])
            R_.insert(0, (0, 4))
        for q, (u, v) in enumerate(R_):
            m = (v - u) // 5
            s = ball[u + m : v - m + 1].mean(0)
            s = first[j] if q == 0 and not FREE_IN else last[j] if q == len(R_) - 1 and not FREE_OUT else np.array([s[0], high_, s[2]])
            c[u : v + 1] = s - ball[u : v + 1]
            st[u : v + 1] = 1
            if q:
                w = R_[q - 1][1]
                x = (np.arange(w, u + 1) - w) / max(u - w, 1)
                c[w : u + 1] = c[w] + (c[u] - c[w]) * stretches.eased(x)[:, None]
                far = np.linalg.norm((ball + c)[u] - (ball + c)[w])
                up = ((ball + c)[w : u + 1, 1] - high_).max()
                need = 0.012 + 0.09 * min(far, 0.6) if far > 0.04 else 0
                if up < need:
                    c[w : u + 1, 1] += (need - max(up, 0)) * np.sin(np.pi * x) ** 2
                told.append((round(float(beats[w]), 1), "LR"[j], round(far * 100), round(max(up, need) * 100), u - w))
        for f, l, up_ in LIFTED.get((who, "LR"[j]), []):
            f, l = (int(round(F0 + v * BEAT)) - A0 for v in (f, l))
            x = np.arange(l - f + 1) / (l - f)
            goal = high_ + up_ * np.sin(np.pi * x) ** 1.2
            c[f : l + 1, 1] += np.maximum(goal - (ball + c)[f : l + 1, 1], 0)
        c[: R_[0][0]] = c[R_[0][0]]
        c[R_[-1][1] :] = c[R_[-1][1]]
        C.append(gaussian_filter1d(c, 1.3, axis=0))
        on.append(gaussian_filter1d(st, 4) + 0.04)
    ch = (on[0][:, None] * C[0] + on[1][:, None] * C[1]) / (on[0] + on[1])[:, None]
    ch = gaussian_filter1d(ch, 7, axis=0)
    told.sort()
    print(
        who,
        len(told),
        "steps; longest",
        max(t[2] for t in told),
        "cm;",
        "a foot that stands was moved against the reading by up to",
        (100 * max(np.linalg.norm((x - ch)[:, [0, 2]], axis=1).max() for x in C)).round(),
        "cm",
    )
    return [a + c for a, c in zip(ank, C)], hips + ch, told


def over_the_feet(her, hips, offs, ank):
    """Where a leg would be too long, her hips go over towards that foot first, evenly over time, and only what is still missing do they go down."""
    long_ = [np.linalg.norm(her.bones[l[1]][2][:3]) + np.linalg.norm(her.bones[l[2]][2][:3]) for l in her.legs]
    go = np.zeros_like(hips)
    for _ in range(90):
        push = np.zeros_like(hips)
        for o, a, g in zip(offs, ank, long_):
            v = a - (hips + go + o)
            d = np.linalg.norm(v, axis=1)
            push += (np.maximum(d - g * 0.996, 0) / d)[:, None] * v * [0.9, 0.25, 0.9]
        go = go + gaussian_filter1d(push, 4, axis=0)
    go = gaussian_filter1d(go, 3, axis=0)
    d = np.linalg.norm(go, axis=1)
    print("   hips go over to a foot by up to", (100 * d.max()).round(), "cm at beat", beats[d.argmax()].round(1), "; over 3 cm in", f"{(d > 0.03).mean():.0%}")
    return hips + go


def carried(who, more):
    P_ = CHARACTERS
    her = movement.Figure(P_ / "Sunna.character")
    stand0 = her.clip("MainCity_Idle_Loop")
    still = stand0.world()[0]
    lift = np.mean([still[f][0, 1] - her.built_place[f][1] for _, _, f, _ in her.legs])
    high = her.built_place[her.at["L Foot"]][1] + lift
    follow = T.alongside(her, [her.clip(n) for n in (T.DANCE, "MainCity_Stand_Dancing02_Loop")] + [stand0])
    film = movement.read(f"{WORK}/before/{who}.motion", her)
    stand = T.stand_of(who, her, stand0, P_)
    s = T.LARGER[who]
    at = her.at
    names = [n for n, _, _ in her.bones]
    ranges = json.loads(RANGES.read_text(encoding="utf-8"))[WHO[who]]
    n = N
    b = beats
    k = her.long[0] / SHIN
    G, P, _, foot_ = taken(who)
    rows = stands_of(who, P, k)
    up_ = G["Spine2"] * np.where(np.sum(G["Spine2"] * G["Head"], 1) < 0, -1, 1)[:, None]
    G["Neck"] = mmd.between(up_, G["Head"], np.full((n, 1), 0.5))
    built = lambda bone: Rot.from_quat(her.built_turn[at[bone]])
    world = {}

    def flat(bone, nxt):
        d = mmd.unit(her.built_place[at[nxt]] - her.built_place[at[bone]])
        to = np.array([1.0 if bone[0] == "R" else -1.0, 0, 0])
        ax = np.cross(d, to)
        g = np.linalg.norm(ax)
        return Rot.from_rotvec(ax / g * np.arctan2(g, d @ to))

    for bone in BY_:
        x = bone[0]
        part = bone.split(" ")[-1]
        a = {"UpperArm": lambda: flat(bone, f"{x} Forearm"), "Forearm": lambda: flat(bone, f"{x} Hand"), "Hand": lambda: flat(bone, f"{x} Finger2")}.get(part, Rot.identity)()
        world[bone] = Rot.from_quat(G[bone]) * a * built(bone)
    # Kei's held pose gives way to the reading, hips first; and at the end the reading to the first frame of the game's clip
    keip, keiq = film.world(np.clip(np.arange(A0, E0), 0, len(film) - 1))
    f = np.arange(n)
    order = {"Pelvis": 0, "Spine": 1, "Spine1": 2, "Spine2": 3, "Clavicle": 4, "UpperArm": 5, "Forearm": 7, "Hand": 9, "Neck": 5, "Head": 7}

    def shares(part):
        o = order.get(part, 0)
        return stretches.eased((f - COMES[0] - o) / (COMES[1] - COMES[0])) * (1 if FREE_OUT else 1 - stretches.eased((f - (n - GOES_) - o * 0.6) / (GOES_ - 8)))

    for bone in list(world):
        q = even(world[bone].as_quat())
        a = even(np.array(keiq[at[bone]]))
        w = shares(bone.split(" ")[-1])[:, None]
        a = np.where(np.sum(a * q, 1, keepdims=True) < 0, -a, a)
        world[bone] = Rot.from_quat(mmd.between(a, q, w))
    shoulders_up(who, her, world, shares("Clavicle"), built)
    for x in "LR":  # the collarbone turns about its own length no further than in the game's clips; the arm keeps its direction, for it is held in the room
        i = her.at[f"{x} Clavicle"]
        over_it = her.bones[her.bones[i][1]][0]
        if over_it in world:
            own = world[over_it] * Rot.from_quat(mmd.unit(np.array(her.bones[i][2][3:7], float)))
            e = (own.inv() * world[f"{x} Clavicle"]).as_rotvec(degrees=True)
            lo, hi = (-15, 2) if x == "L" else (-2, 15)
            mid, half = (lo + hi) / 2, (hi - lo) / 2
            u = e[:, 0] - mid
            e[:, 0] = mid + np.where(abs(u) > half - 3, np.sign(u) * (half - 3 + 3 * np.tanh((abs(u) - half + 3) / 3)), u)
            world[f"{x} Clavicle"] = own * Rot.from_rotvec(e, degrees=True)
        else:
            print("   not found over the collarbone:", over_it)
    hinge = []
    elbows(her, world, hinge)
    # hips and ankles: as large as her own legs, on the floor
    up = RISE["Foot"] * foot_
    own = lambda v: np.stack([v[:, 0] * k, high + k * (v[:, 1] - up), v[:, 2] * k], 1)
    add = np.insert((more - T.STAGE[who]) / s, 1, 0, axis=1)
    ank = [own(P[e + "Foot"]) + add for e in ("Left", "Right")]
    hipj = [own(P[e + "Leg"]) + add for e in ("Left", "Right")]
    pel = world["Pelvis"] * built("Pelvis").inv()
    offs = [pel.apply(her.built_place[l[0]] - her.built_place[at["Pelvis"]]) for l in her.legs]
    hips = np.mean([h - o for h, o in zip(hipj, offs)], 0)
    kh = np.array(keip[at["Pelvis"]])
    toes = [keip[l[2]] + Rot.from_quat(keiq[l[2]]).apply(np.array(her.bones[l[3]][2][:3], float)) for l in her.legs]
    ball_high = float(np.median(np.r_[toes[0][:4, 1], toes[1][:4, 1]]))
    ank, hips, told = pinned(who, her, ank, hips, world, rows, [t[0] for t in toes], [t[-1] for t in toes], ball_high)
    e_ = np.zeros(n) if FREE_IN else 1 - stretches.eased((f - COMES[0]) / (COMES[1] - COMES[0]))
    z_ = np.zeros(n) if FREE_OUT else stretches.eased((f - (n - GOES_)) / (GOES_ - 8))
    hips = hips * (1 - e_ - z_)[:, None] + kh * (e_ + z_)[:, None]
    ank = [a * (1 - z_)[:, None] + np.array(keip[l[2]]) * z_[:, None] for a, l in zip(ank, her.legs)]
    hips = over_the_feet(her, hips, offs, ank)
    hips = her.within_reach(hips, lambda h: [a - (h + o) for o, a in zip(offs, ank)])
    for j, (x, l) in enumerate(zip("LR", her.legs)):
        a, c = her.bent_leg(l, world[f"{x} Thigh"].as_quat(), hips + offs[j], ank[j])
        world[f"{x} Thigh"], world[f"{x} Calf"] = Rot.from_quat(a), Rot.from_quat(c)
    # what the reading does not have stays as it is in the film: fingers, eyes, faces
    turns = {i: np.array(film.turns[i][A0:E0], float) if i in film.turns else np.tile(mmd.unit(np.array(q[2][3:7], float)), (n, 1)) for i, q in enumerate(her.bones)}
    world = {"Bip": world["Pelvis"] * built("Pelvis").inv() * built("Bip")} | world
    for bone, q in world.items():
        i = at[bone]
        p = names[her.bones[i][1]] if her.bones[i][1] >= 0 else None
        turns[i] = even((world[p].inv() * q).as_quat() if p in world else q.as_quat())
    for x in "LR":
        for part in ("UpperArm", "Forearm", "Hand"):
            i = at[f"{x} {part}"]
            turns[i] = T.calmed(turns[i], T.CALM if part != "UpperArm" else T.CALM / 2)
    print(who, *hinge, sep="\n   ")
    hips = T.on_their_feet(f"{who} as read", her, turns, hips, np.zeros((n, 3)), stand, np.zeros(n), None)
    for file in ("clear.npz", "clear-rest.npz"):
        out_of_the_clothes(who, her, turns, hips, WORK / file)
    beside = follow(turns)
    mine = {at[b_] for b_ in world} | set(beside)
    for i in mine:
        if i in film.turns and i not in beside:
            turns[i] = even(turns[i])
            if not FREE_OUT:
                turns[i] = stretches.turns_from(film.turns[i][E0], film.turns[i][E0 + 1], turns[i][::-1], 10)[::-1]
            if not FREE_IN:
                turns[i] = stretches.turns_from(film.turns[i][A0 - 1], film.turns[i][A0 - 2], turns[i], 12)
    q = film.places[her.hips]
    if not FREE_OUT:
        hips = stretches.places_from(q[E0], q[E0 + 1], hips[::-1], 10)[::-1]
    if not FREE_IN:
        hips = stretches.places_from(q[A0 - 1], q[A0 - 2], hips, 12)
    beside = follow(turns)
    own_ = {her.hips: hips} | {i: p for i, (p, _) in beside.items()}
    turns |= {i: t for i, (_, t) in beside.items()}
    cut = lambda v: np.array(v[A0:E0], float)
    ours = movement.Movement(her, {i: own_[i] if i in own_ else cut(film.places[i]) for i in film.places}, {i: turns[i] for i in film.turns}, {q: cut(v) for q, v in film.shapes.items()})
    whole = movement.joined(([] if FREE_IN else [film.part(0, A0)]) + [ours] + ([] if FREE_OUT else [film.part(E0, len(film) - E0)]))
    assert len(whole) == len(film)
    os.makedirs(f"{WORK}/gaps", exist_ok=True)
    ours.write(f"{WORK}/gaps/{GAP}-{who}.motion")
    say = [f"   steps (beat, foot, cm, cm up, frames): {told}"]
    c_ = {}
    for o in motion_faults.faults(motion_faults.Moves(whole.part(max(A0 - 60, 0), min(N + 120, len(whole) - max(A0 - 60, 0)))), motion_faults.Moves(stand0))[0]:
        c_.setdefault(o[0], []).append((round((o[2] * 60 + max(A0 - 60, 0) - F0) / BEAT, 1), o[1], round(float(o[3]), 1)))
    say.append("   read: " + "; ".join(f"{a} {len(v)}" for a, v in c_.items()))
    say += [f"      {a}: {[(float(x), y, z) for x, y, z in v[:14]]}" for a, v in c_.items()]
    for j, ax, a_, b_, ang, (lo, hi), never in joint_ranges.beyond(ranges, ours.part(0, len(ours))):
        if "Toe" not in j and never:
            say.append(f"   {j} {ax}: beat {b[a_]:.1f} to {b[min(b_, n - 1)]:.1f}, {ang:.0f} (usual {lo:.0f} to {hi:.0f}) NEVER")
    return who, whole.places[her.hips][A0:E0][:, [0, 2]] * s + T.STAGE[who], say


if __name__ == "__main__":
    more = ways_of_all()
    them = os.environ.get("WHO", "CLR")
    with ProcessPoolExecutor(3) as ex:
        done = list(ex.map(carried, them, [more[w] for w in them]))
    for w, _, t in done:
        print(w)
        print("\n".join(t))
    p = {w: x for w, x, _ in done}
    for a, b in ("CL", "CR", "LR"):
        if a in p and b in p:
            d = np.linalg.norm(p[a] - p[b], axis=1)
            print(a + b, "nearest", d.min().round(2), "at beat", beats[d.argmin()].round(2))
