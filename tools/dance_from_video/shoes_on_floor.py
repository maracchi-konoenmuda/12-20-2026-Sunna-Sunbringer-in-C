"""Sets the shoes on the floor: each on the sole that is drawn, of her own body and in both outfits. While a shoe stands it does not tilt to the side, and is flat unless the heel or the toes are clearly up; with the heel up the
toes lie flat, as a foot bends; and no point of a sole is under the floor. Where the ball of the foot is on the floor from above, and all that is not legs and feet, stays as it is.

    python tools/dance_from_video/shoes_on_floor.py FROM_FOLDER TO_FOLDER FOLDER_WITH_CHARACTERS FIRST AFTER [in|out]

FROM and TO hold the movements (C.motion, L.motion, R.motion), and FIRST to AFTER are the frames. It comes in and goes out over 12 frames; not so at the beginning (in) or at the end (out) of the film, where there is nothing beside.
"""

import os

for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):  # three figures at once are enough
    os.environ[name] = "1"
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.spatial.transform import Rotation as Rot

from whole_song import CHARACTERS, outfits  # first, for it says where the other tools are

import mmd_motion as mmd
import movement
import stretches
import trio_dance as T
from soles import Shoes

IN = 0.002  # metres that a sole may be in the floor: as in the game's clips when she just stands
FLAT, CLEAR = 5.0, 14.0  # degrees: a shoe that is tipped up less than this stands flat; tipped more than that it stays as the dancer has it
fade = lambda v, a, b: 1 - stretches.eased((v - a) / (b - a))
yaw = lambda a: Rot.from_rotvec(np.outer(np.atleast_1d(a), [0, 1, 0]))
heading = lambda v: np.arctan2(v[..., 0], v[..., 2])


def shoes_of(w, D, turn_to):
    """Of each foot the points of its soles as they are when she stands flat, from the ankle and from the ball of the foot, turned so that the foot points the way it does on the skeleton of the movement."""
    out = [[], []]
    info = [None, None]
    for name, p, q in outfits(w, D):
        s = Shoes(p, q)
        idle = next(n for n in ("MC_Idle_Loop", "MainCity_Idle_Loop") if has(s.figure, n))
        pts, b = s.places_in(idle, slice(0, 1))
        at = s.figure.at
        for j, x in enumerate("LR"):
            f, t = b[at[f"{x} Foot"]][0][:, 3], b[at[f"{x} Toe0"]][0][:, 3]
            m = s.left if j == 0 else ~s.left
            tw = (s.shoe[2][m] * np.isin(s.shoe[1][m], [i for i, n in enumerate(s.names) if f"{x} Toe" in n])).sum(1)
            r = yaw(turn_to[j] - heading(t - f))
            P = pts[0][m]
            info[j] = (r.apply(t - f)[0], f[1], t[1])
            out[j].append((r.apply(P - f), r.apply(P - t), tw))
    return [[np.concatenate([o[k] for o in out[j]]) for k in range(3)] + list(info[j]) for j in (0, 1)]


def has(fig, n):
    try:
        fig.called(n)
        return True
    except Exception:
        return False


def set_down(w, m, D, a, z, free):
    """Sets both shoes of somebody down in these frames of a movement, and has the hips and the legs go along. Says what it did."""
    her = m.her
    stand = her.clip("MainCity_Idle_Loop")
    sp, sq = stand.world([0])
    n = z - a
    rows = np.arange(a, z)
    big = T.LARGER[w]
    win = (1 if free == "in" else stretches.eased(np.arange(n) / 12)) * (1 if free == "out" else stretches.eased((n - 1 - np.arange(n)) / 12)) * np.ones(n)
    P, Q = m.world(rows)
    head = [heading((sp[l[3]] - sp[l[2]])[0]) for l in her.legs]
    own = shoes_of(w, D, head)
    ank = []
    feet = []
    toes = []
    told = []
    for j, l in enumerate(her.legs):
        F0, T0 = Rot.from_quat(sq[l[2]][0]), Rot.from_quat(sq[l[3]][0])
        toe = np.array(her.bones[l[3]][2][:3], float)
        ps, pt, tw, arm, Ha, Hb = own[j]
        Hs = sp[l[3]][0, 1]
        h0 = np.array([np.sin(head[j]), 0, np.cos(head[j])])
        side = np.cross(h0, [0, 1, 0])
        F, Tt = Rot.from_quat(Q[l[2]]), Rot.from_quat(Q[l[3]])
        q, qt = F * F0.inv(), Tt * T0.inv()
        ball = P[l[3]].copy()
        f = q.apply(h0)
        Y = yaw(np.unwrap(heading(f)) - head[j])
        up = np.arcsin(np.clip(f[:, 1], -1, 1))
        lean = Rot.from_rotvec(-0 * side) * Y.inv() * q
        pit = lambda e: Rot.from_rotvec(np.outer(e, side))
        e_ = (pit(up).inv() * lean).as_rotvec()
        roll = e_ @ h0

        def lowest(q_, qt_):
            """How high the lowest point of the sole is against the ball of her own foot."""
            o = np.empty(n)
            for i in range(0, n, 400):
                s = slice(i, i + 400)
                R1, R2 = q_[s].as_matrix(), qt_[s].as_matrix()
                y1 = R1[:, 1] @ ps.T - (R1[:, 1] @ arm)[:, None]
                y2 = R2[:, 1] @ pt.T
                o[s] = (y1 * (1 - tw) + y2 * tw).min(1)
            return o

        height = lambda b_, low: (b_ - Hs) * big + Hb + low  # of the lowest point over the floor, on her own body
        h = height(ball[:, 1], lowest(q, qt))
        go = np.linalg.norm(np.gradient(gaussian_filter1d(ball, 1.2, axis=0), axis=0)[:, [0, 2]], axis=1) * 60 * big
        st = fade(h, 0.025, 0.065) * fade(go, 0.14, 0.45)
        st = gaussian_filter1d(maximum_filter1d(st, 3), 2.5) * win
        d = np.degrees(abs(up))
        keep = stretches.eased((d - FLAT) / (CLEAR - FLAT))
        up2 = up * (1 - st * (1 - keep))
        even_ = st * (1 - stretches.eased((d - 22) / 22))
        q2 = Y * pit(up2) * Rot.from_rotvec(np.outer(roll * (1 - even_), h0))
        tip = stretches.eased(np.degrees(up2) / 8)  # how much the toes are up: then they go with the foot

        def mixed(A, B, s):
            return Rot.from_rotvec((B * A.inv()).as_rotvec() * np.asarray(s)[:, None]) * A

        flat = mixed(Y, q2, tip)
        qt2 = mixed(qt, flat, st)
        low = lowest(q2, qt2)
        need = (-IN - low - Hb) / big + Hs
        cur = ball[:, 1]
        raise_ = np.where(True, st * (need - cur) + (1 - st) * np.maximum(need - cur, 0), 0) * win
        least = np.maximum(need - cur, 0) * win
        by = gaussian_filter1d(raise_, 1.8)
        for _ in range(12):
            by = np.maximum(by, least)
            by = gaussian_filter1d(by, 1.1)
        by = np.maximum(by, least - 0.001)
        ball2 = ball + np.outer(by, [0, 1, 0])
        F2 = q2 * F0
        T2 = qt2 * T0
        F2 = mixed(F, F2, win)
        T2 = mixed(Tt, T2, win)
        ank.append(ball2 - F2.apply(toe))
        feet.append(F2)
        toes.append(T2)
        h2 = height(ball2[:, 1], lowest(q2, qt2))
        told.append(
            f"   {w} {'left ' if j == 0 else 'right'} foot stands {(st > 0.5).mean():.0%} of the time | sole lowest {h.min() * 100:.1f} -> {h2.min() * 100:.1f} cm, under 7 mm deep {(h < -0.007).mean():.0%} -> {(h2 < -0.007).mean():.0%} | while it stands {np.percentile(h[st > 0.9], [2, 50, 98]).round(3) * 100} -> {np.percentile(h2[st > 0.9], [2, 50, 98]).round(3) * 100} cm | tilt to the side taken off up to {np.degrees(abs(roll * even_)).max():.0f}, raised by up to {by.max() * 100:.1f}, let down {-by.min() * 100:.1f}"
        )
    hips = P[her.hips].copy()
    offs = [P[l[0]] - hips for l in her.legs]
    new = her.within_reach(hips, lambda h_: [a_ - (h_ + o) for a_, o in zip(ank, offs)])
    new = hips + (new - hips) * win[:, None]
    told.append(f"   {w} hips come down by up to {(hips - new)[:, 1].max() * 100:.1f} cm")
    parent = her.bones[her.hips][1]
    if parent >= 0 and parent in m.places:
        raise SystemExit("the hips hang on something that moves")
    m.places[her.hips] = m.places[her.hips].copy()
    m.places[her.hips][rows] += new - hips
    for j, l in enumerate(her.legs):
        th, ca = her.bent_leg(l, Q[l[0]], new + offs[j], ank[j])
        up_ = her.bones[l[0]][1]
        R = lambda q_: Rot.from_quat(q_)
        chain = [(l[0], R(Q[up_]), R(th)), (l[1], R(th), R(ca)), (l[2], R(ca), feet[j]), (l[3], feet[j], toes[j])]
        for i, over, own_ in chain:
            v = mmd.unit((over.inv() * own_).as_quat())
            old = m.turns[i][rows]
            v = np.where((v * old).sum(1, keepdims=True) < 0, -v, v)
            m.turns[i] = m.turns[i].copy()
            m.turns[i][rows] = mmd.unit(old + (v - old) * (np.minimum(win * 12, 1))[:, None])
    return told


def one(a):
    w, src, to, D, f, l, free = a
    her = movement.Figure(CHARACTERS / "Sunna.character")
    m = movement.read(f"{src}/{w}.motion", her)
    told = set_down(w, m, D, f, l, free)
    m.write(f"{to}/{w}.motion")
    return "\n".join(told)


def main():
    if len(sys.argv) not in (6, 7):
        sys.exit(__doc__)
    source, to, characters, first, after = *sys.argv[1:4], int(sys.argv[4]), int(sys.argv[5])
    free = sys.argv[6] if len(sys.argv) > 6 else None
    with ProcessPoolExecutor(3) as those:
        print("\n".join(those.map(one, [(who, source, to, characters, first, after, free) for who in "CLR"])))


if __name__ == "__main__":
    main()
