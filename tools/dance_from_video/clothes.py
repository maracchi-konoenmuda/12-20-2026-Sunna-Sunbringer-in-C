"""Where forearms, hands and clothes are in the finished files, in both outfits, and how deep the arms are in.

    python tools/dance_from_video/clothes.py FOLDER_WITH_CHARACTERS FIRST AFTER          writes WORK/clothes, from which arms_give_way.py finds how the arms have to go

Clothes and body are kept as how far out they are from the middle of her, at each height and on each side, as tools/over_the_skirt.py does it. FIRST to AFTER are the film's frames.
"""

import os

for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):  # three figures at once are enough
    os.environ[name] = "1"
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.spatial.transform import Rotation as Rot

from whole_song import CHARACTERS, CLIP, WORK, outfits  # first, for it says where the other tools are

import movement
import over_the_skirt as O

ROUND, HIGH, LOW, ROWS = 72, 0.02, -0.75, 60  # ways round her, metres from one height to the next: from .75 m under her hips up to .45 over them
BODY_TOO = r"Skirt|Dress|Pelvis|Thigh_Twist|^Bip\d+ (Pelvis|Spine)$"
LEFT_IN = 0.03  # metres that an arm may be in them: as in the clips that the game has for the three (tools/over_the_skirt.py)


AT_ONCE = 600  # frames: of a whole song at once the points of a skirt would take all of the memory


def seen(file, outfit, rows):
    """In the frames of a slice: how far out her clothes and body are (map), and of each arm (L, R) points of forearm and hand, which of them are the hand's, and where shoulder, elbow and wrist are; all from the hips."""
    usual, O.CLOTH = O.CLOTH, BODY_TOO
    try:
        s = O.Skin(file, outfit)
    finally:
        O.CLOTH = usual
    moved = s.moved(CLIP)
    pieces = [piece(s, moved, slice(first, min(first + AT_ONCE, rows.stop))) for first in range(rows.start, rows.stop, AT_ONCE)]
    return {name: pieces[0][name] if name.endswith("hand") else np.concatenate([one[name] for one in pieces]) for name in pieces[0]}


def piece(s, b, r):
    hips = b[s.pelvis][r][:, None, :, 3]
    arms, cloth = O.Skin.places(b, s.arms, r) - hips, O.Skin.places(b, s.cloth, r) - hips
    n = len(arms)
    at = s.figure.at
    map_ = np.zeros((n, ROWS, ROUND), np.float32)
    row = np.clip(((cloth[..., 1] - LOW) / HIGH).round().astype(int), 0, ROWS - 1)
    side = ((np.arctan2(cloth[..., 0], cloth[..., 2]) / (2 * np.pi) + 0.5) * ROUND).round().astype(int) % ROUND
    f = np.repeat(np.arange(n), cloth.shape[1])
    np.maximum.at(map_, (f, row.ravel(), side.ravel()), np.hypot(cloth[..., 0], cloth[..., 2]).ravel().astype(np.float32))
    map_ = np.max([map_, np.roll(map_, 1, 2), np.roll(map_, -1, 2)], 0)
    up = np.pad(map_, ((0, 0), (1, 1), (0, 0)), "edge")
    full = np.maximum(map_, np.where(map_ == 0, np.minimum(up[:, 2:], up[:, :-2]), 0))
    names = s.arms[3]
    hand = np.array([re.search(r"Hand|Finger", k) is not None for k in names])
    out = {"map": full}
    j = lambda k: b[at[k]][r][:, :, 3] - hips[:, 0]
    for x, m in (("L", s.left), ("R", ~s.left)):
        ids = np.flatnonzero(m)
        ids = ids[np.linspace(0, len(ids) - 1, min(500, len(ids))).astype(int)]
        out[x] = arms[:, ids].astype(np.float32)
        out[x + "hand"] = hand[ids]
        for q, k in (("S", "UpperArm"), ("E", "Forearm"), ("W", "Hand")):
            if at.get(f"{x} {k}") is not None and at[f"{x} {k}"] in b:
                out[x + q] = j(f"{x} {k}").astype(np.float32)
    return out


def depth(m, p):
    """How deep each point is inside that, in metres."""
    h = (p[..., 1] - LOW) / HIGH
    k = (np.arctan2(p[..., 0], p[..., 2]) / (2 * np.pi) + 0.5) * ROUND
    h0 = np.clip(np.floor(h).astype(int), 0, ROWS - 2)
    k0 = np.floor(k).astype(int)
    u, v = np.clip(h - h0, 0, 1), k - k0
    f = np.arange(len(p))[:, None]
    g = lambda a, c: m[f, a, c % ROUND]
    R = (g(h0, k0) * (1 - v) + g(h0, k0 + 1) * v) * (1 - u) + (g(h0 + 1, k0) * (1 - v) + g(h0 + 1, k0 + 1) * v) * u
    return np.where((h >= 0) & (h <= ROWS - 1), np.maximum(R - np.hypot(p[..., 0], p[..., 2]), 0), 0)


def deep(there):
    """How deep each arm is in, in metres in each frame: so that 97 of 100 of its points are no deeper."""
    return {x: np.quantile(depth(there["map"], there[x]), 0.97, axis=1) for x in "LR"}


def kept(job):
    who, name, file, outfit, first, after = job
    there = seen(file, outfit, slice(first, after))
    np.savez(WORK / "clothes" / f"{who}-{name}.npz", **there)
    return f"{who} {name:8}" + " | ".join(f" {x} arm over {100 * LEFT_IN:.0f} cm in {(d > LEFT_IN).mean():.0%} of the time, at most {100 * d.max():.0f} cm" for x, d in deep(there).items())


def hinges(first, after):
    """Which way each elbow bends, and how far, from the movement that the files are made of."""
    her, out = movement.Figure(CHARACTERS / "Sunna.character"), {"first": first, "after": after}
    for who in "CLR":
        dance = movement.read(WORK / "trio" / f"{who}.motion", her)
        out["frames"] = len(dance)
        _, turns = dance.world(slice(first, after), [her.at[f"{x} {bone}"] for x in "LR" for bone in ("UpperArm", "Forearm")])
        for x in "LR":
            upper, fore = (Rot.from_quat(turns[her.at[f"{x} {bone}"]]) for bone in ("UpperArm", "Forearm"))
            out[who + x], out[who + x + "bend"] = upper.apply([0, 0, 1.0]), (upper.inv() * fore).as_rotvec()[:, 2]
    np.savez(WORK / "clothes" / "hinges.npz", **out)


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    characters, first, after = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    (WORK / "clothes").mkdir(parents=True, exist_ok=True)
    hinges(first, after)
    with ProcessPoolExecutor(3) as those:
        print("\n".join(those.map(kept, [(who, *files, first, after) for who in "LCR" for files in outfits(who, characters)])))


if __name__ == "__main__":
    main()
