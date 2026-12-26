"""Hair, cape and skirt go on from one stretch into the next. The extractor has whoever dances begin a stretch with everything hanging still, so at its first frame they would jump from flying to hanging.

    python tools/dance_from_video/seams.py FOLDER_WITH_CHARACTERS

Here, in the finished files, a stretch begins where everything was and as fast as it was, and gives way to its own in 45 frames, as the extractor does it where they stand between two stretches. No bone of the body is touched.
"""

import pathlib
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.spatial.transform import Rotation as R

from whole_song import WORK  # first, for it says where the other tools are

import measure_driving as M
import trio_faces as F

GIVES = 45  # frames


def mended(data, frame, told):
    """The bytes of a file in which nothing jumps at this frame. Told: how far each bone had jumped."""
    whole = bytearray(data.data)
    clip = next((c for c in data.clips if c["name"].endswith(F.NAME)), None)
    if clip is None:
        return bytes(whole)
    f = np.arange(GIVES)
    x = (f + 1) / GIVES
    y = np.minimum((f + 1) / 18, 1)
    left = ((1 - x) ** 2 * (1 + 2 * x))[:, None]
    goes = (f * (1 - y) ** 2)[:, None]
    for (moves, bone), (at, keys) in clip["tracks"].items():
        if moves > 2 or keys != clip["frames"] or data.bones[bone][0].startswith("Bip"):
            continue
        n = (3, 4, 3)[moves]
        k = np.frombuffer(bytes(whole[at : at + keys * n * 4]), "<f4").reshape(-1, n).astype(float)
        a, b, c, d = k[frame - 2], k[frame - 1], k[frame], k[frame + 1]
        rows = slice(frame, frame + GIVES)
        if moves == 1:
            q = lambda v: R.from_quat(v)
            fast = q(b) * q(a).inv()
            gap = (fast * q(b) * q(c).inv()).as_rotvec()
            more = fast.as_rotvec() - (q(d) * q(c).inv()).as_rotvec()
            size = np.degrees(np.linalg.norm(gap))
            new = (R.from_rotvec(gap * left + more * goes) * q(k[rows])).as_quat()
            new *= np.where(np.sum(new * k[rows], 1) < 0, -1, 1)[:, None]
            if size < 0.05:
                continue
        else:
            gap = 2 * b - a - c
            more = (b - a) - (d - c)
            size = np.linalg.norm(gap) * 1000
            new = k[rows] + gap * left + more * goes
            if size < 0.05:
                continue
        told.append((size, "degrees" if moves == 1 else "mm", data.bones[bone][0]))
        at_ = at + frame * n * 4
        whole[at_ : at_ + GIVES * n * 4] = new.astype("<f4").tobytes()
    return bytes(whole)


class Again:
    """The same file with other bytes."""

    def __init__(self, d, b):
        self.data = b
        self.clips = d.clips
        self.bones = d.bones
        self.shapes = d.shapes


def one(a):
    called, folder, joins = a
    file, outfit = F.FILES[called]
    d = M.Data(folder / file)
    w = M.Data(folder / outfit, d)
    worst = []
    for f in joins:
        told = []
        d = Again(d, mended(d, f, told))
        w = Again(w, mended(w, f, told))
        told.sort(reverse=True)
        worst.append((f, told[0] if told else None))
    of = 20 + 128
    made = F.sealed(d.data)
    own = w.data
    own = F.sealed(own[:of] + made[16:20] + own[of + 4 :])
    for name, what in ((file, made), (outfit, own)):
        (folder / (name + ".new")).write_bytes(what)
        (folder / (name + ".new")).replace(folder / name)
    return called + ": " + " | ".join(f"{f}: {t[2]} {t[0]:.0f} {t[1]}" for f, t in worst if t)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    lines = [line.split() for line in (WORK / "trio" / "stretches.txt").read_text(encoding="utf-8").splitlines()]
    joins = [int(first) for kind, first, *_ in lines if kind == "dances"][1:]
    with ProcessPoolExecutor(3) as those:
        print("\n".join(those.map(one, [(called, pathlib.Path(sys.argv[1]), joins) for called in F.FILES])))


if __name__ == "__main__":
    main()
