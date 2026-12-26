"""The three as stick figures from the front, under the video at the same moments: a look at the movement before anything is worked out.

python tools/dance_from_video/sticks.py OUT.jpg FROM_SECOND TO_SECOND STEP [COLUMNS]          seconds of the song; it takes WORK/trio
"""

import sys

import numpy as np
from PIL import Image, ImageDraw

from whole_song import ALL, CHARACTERS, RATE, WORK, began, picture  # first, for it says where the other tools are

import movement
import trio_dance as T

if len(sys.argv) not in (5, 6):
    sys.exit(__doc__)
out, a, b, s = sys.argv[1], *map(float, sys.argv[2:5])
c = int(sys.argv[5]) if len(sys.argv) > 5 else 8
N = np.arange(a, b + 1e-6, s)
fr = np.clip(np.round((N - began(ALL)) * RATE).astype(int), 0, ALL - 1)
W, H = 320, 180
CH = (
    [("Pelvis", "Spine2", "Neck", "Head")]
    + [("Spine2",) + tuple(f"{x} {k}" for k in ("Clavicle", "UpperArm", "Forearm", "Hand")) for x in "LR"]
    + [("Pelvis",) + tuple(f"{x} {k}" for k in ("Thigh", "Calf", "Foot", "Toe0")) for x in "LR"]
)
J = sorted({k for q in CH for k in q})
P = {}
her = movement.Figure(CHARACTERS / "Sunna.character")
at = her.at
for w in "CLR":
    m = movement.read(WORK / "trio" / f"{w}.motion", her)
    p, _ = her.world({i: v[fr] for i, v in m.places.items()}, {i: v[fr] for i, v in m.turns.items()}, len(fr), [at[k] for k in J])
    P[w] = {k: p[at[k]] * T.LARGER[w] + [T.STAGE[w][0], 0, T.STAGE[w][1]] for k in J}
COL = {"C": (40, 80, 230), "L": (230, 40, 170), "R": (210, 150, 0)}
eye = np.array([0, 1.0, 5.6])
foc = 330


def at_(v):
    z = eye[2] - v[2]
    return W / 2 - (v[0] - eye[0]) / z * foc, H * 0.52 - (v[1] - eye[1]) / z * foc


o = Image.new("RGB", (c * W, -(-len(N) // c) * 2 * H), "white")
for q, t in enumerate(N):
    x, y = q % c * W, q // c * 2 * H
    o.paste(picture(t).convert("RGB").resize((W, H)), (x, y))
    i = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(i)
    for zz in (-2, -1, 0, 1):
        d.line([at_((-3, 0, zz)), at_((3, 0, zz))], fill=(225, 225, 225))
    for w in sorted("CLR", key=lambda w: P[w]["Pelvis"][q][2]):
        for k, ch in enumerate(CH):
            d.line([at_(P[w][j][q]) for j in ch], fill=COL[w] if k in (0, 1, 3) else tuple(int(v * 0.6) for v in COL[w]), width=3)
        u, v = at_(P[w]["Head"][q])
        r = 7
        d.ellipse((u - r, v - r - 6, u + r, v + r - 6), outline=COL[w], width=2)
    d.text((4, 3), f"{t:.1f} s", fill="red")
    o.paste(i, (x, y + H))
o.save(out, quality=88)
