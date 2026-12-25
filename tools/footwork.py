"""Where the feet and the hips of a dancer are to be, so that a foot that stands neither slides nor floats: the best fit over the whole dance at once.

What is looked for is how far each foot and the hips are moved at each frame: three long vectors for each axis. All that is asked of them is linear, so it is one sparse matrix A and one vector b,
and the answer is the one x for which |Ax - b| is least. Nothing is mended frame by frame, so nothing snaps.

    a foot that stands            what of its sole is on the floor does not move from one frame to the next, and is on the floor        very much
    a foot in the air             does not go into the floor, and where it goes fast it clears it by a little                           much
    wherever it is                it is moved as that dancer is to be (room for the others, or nothing)                                 a little
    every way                     is as smooth as it was: what is added has no sudden changes of speed                                  by how sudden they are
    both feet                     are moved alike, or a stride gets longer than her legs                                               a little
    the hips                      go with the feet that carry them, and are smoother still                                              in between

What is not known beforehand is which feet stand. A foot does if its sole is low and slow. Where both are a little above the floor and she does not fall as whoever leaps does, the lower one is meant to.
"""

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve

LOW, SLOW = 0.022, 0.35      # metres, and metres a second: so low and so slow a sole stands
HOVERS, FALLS = 0.06, -4.5   # metres: so high both may be without a leap; metres a second squared: hips that come down faster are in one
TURNS = 0.10                 # metres a second: where the heel goes round the ball faster, the foot turns on that
SHORTEST, GAP = 5, 4         # frames: no shorter does a foot stand, and no shorter is it lifted
CLEARS, FAST = 0.022, 0.8    # metres that a foot in the air clears the floor by where it is faster than so many metres a second


def runs(there):
    edges = np.flatnonzero(np.diff(np.r_[0, there.astype(int), 0]))
    return list(zip(edges[::2], edges[1::2]))


def tidy(there):
    there = there.copy()
    for a, b in runs(~there):
        if b - a < GAP and a > 0 and b < len(there):
            there[a:b] = True
    for a, b in runs(there):
        if b - a < SHORTEST:
            there[a:b] = False
    return there


def speed(way, rate):
    v = np.zeros(len(way))
    v[1:-1] = np.linalg.norm((way[2:] - way[:-2])[:, [0, 2]], axis=1) * rate / 2
    v[0], v[-1] = v[1], v[-2]
    return v


def stands(soles, hips, rate, hurried):
    """Of each foot and each of the two spots of its sole, toe and heel, whether it is on the floor. Soles: foot, spot, frame, axis. While hurried a foot is taken from one motion into another."""
    high = soles[..., 1].min(1)
    slow = np.where(hurried, 1.2, SLOW)
    smooth = np.convolve(np.pad(hips[:, 1], 6, "edge"), np.hanning(15)[1:-1] / np.hanning(15).sum(), "valid")
    falls = np.r_[0, np.diff(smooth, 2), 0] * rate * rate < FALLS
    falls = np.convolve(falls, np.ones(9), "same") > 0
    both_up = (high.min(0) > LOW) & (high.min(0) < HOVERS) & ~falls
    found = np.zeros(soles.shape[:3], bool)
    for foot in range(2):
        carries = both_up & (high[foot] <= high[1 - foot] + 0.004)
        for spot in range(2):
            way = soles[foot, spot]
            low = way[:, 1] < np.where(carries, high[foot] + 0.012, LOW)
            found[foot, spot] = tidy(low & (speed(way, rate) < np.where(carries, 0.6, slow)))
        turns = speed(soles[foot, 1] - soles[foot, 0], rate) > TURNS
        found[foot, 1] = tidy(found[foot, 1] & ~(turns & found[foot, 0]))
    return found, both_up


def solve(soles, hips, shift, rate, hurried):
    """How far each foot and the hips are to be moved: foot (left, right, hips), frame, axis."""
    count = len(hips)
    on, _ = stands(soles, hips, rate, hurried)
    moved = np.zeros((3, count, 3))
    one = sparse.identity(count, format="csr")
    step = sparse.diags([-1.0, 1.0], [0, 1], (count - 1, count), format="csr") * rate
    bend = sparse.diags([1.0, -2.0, 1.0], [0, 1, 2], (count - 2, count), format="csr") * rate * rate
    nothing = sparse.csr_matrix((count, count))

    def for_foot(foot, block):
        parts = [sparse.csr_matrix(block.shape)] * 3
        parts[foot] = block
        return sparse.hstack(parts, format="csr")
    air = [~on[foot].any(0) for foot in range(2)]
    fast = [np.max([speed(soles[foot, spot], rate) for spot in range(2)], 0) > FAST for foot in range(2)]
    for axis in (0, 2, 1):
        rows, wanted = [], []

        def ask(block, value, weight):
            weight = np.broadcast_to(np.asarray(weight, float), block.shape[0])
            rows.append(sparse.diags(weight) @ block)
            wanted.append(weight * value)
        for foot in range(2):
            ask(for_foot(foot, one), shift[:, axis], 0.6)
            ask(for_foot(foot, bend), 0, 0.012)
            for spot in range(2):
                way, down = soles[foot, spot, :, axis], on[foot, spot]
                if axis == 1:
                    ask(for_foot(foot, one), -way, 60.0 * down)
                else:
                    stays = down[1:] & down[:-1]
                    ask(for_foot(foot, step), -np.diff(way) * rate, 60.0 * stays)
        ask(sparse.hstack([one, -one, nothing], format="csr"), 0, 1.2 if axis != 1 else 0.0)  # or her stride gets longer than her legs
        lean = np.stack([0.5 + 0.5 * (on[0].any(0) * 1.0 - on[1].any(0)), 0.5 - 0.5 * (on[0].any(0) * 1.0 - on[1].any(0))])
        lean = np.stack([np.convolve(np.pad(row, 15, "edge"), np.hanning(33)[1:-1] / np.hanning(33).sum(), "valid") for row in lean])
        ask(sparse.hstack([-sparse.diags(lean[0]), -sparse.diags(lean[1]), one], format="csr"), 0, 2.0 if axis != 1 else 0.5)
        ask(sparse.hstack([nothing, nothing, one], format="csr"), shift[:, axis], 0.3)
        ask(for_foot(2, bend), 0, 0.03)
        pushed = np.zeros((2, 2, count))
        for _ in range(6 if axis == 1 else 1):
            more, asked = list(rows), list(wanted)
            if axis == 1:
                for foot in range(2):
                    for spot in range(2):
                        least = np.where(air[foot] & fast[foot], CLEARS, 0.0)
                        weight = 40.0 * pushed[foot, spot]
                        more.append(sparse.diags(weight) @ for_foot(foot, one))
                        asked.append(weight * (least - soles[foot, spot, :, 1]))
            a, b = sparse.vstack(more, format="csr"), np.concatenate([np.broadcast_to(w, r.shape[0]) for w, r in zip(asked, more)])
            x = spsolve((a.T @ a).tocsc(), a.T @ b).reshape(3, count)
            if axis == 1:
                for foot in range(2):
                    for spot in range(2):
                        least = np.where(air[foot] & fast[foot], CLEARS, 0.0)
                        pushed[foot, spot] = np.maximum(pushed[foot, spot], soles[foot, spot, :, 1] + x[foot] < least - 0.0015)
        moved[:, :, axis] = x
    return moved, on


def told(name, soles, moved, on, rate):
    """What came of it, in words."""
    before, after = [], []
    for foot in range(2):
        for spot in range(2):
            down = on[foot, spot]
            before.append(speed(soles[foot, spot], rate)[down])
            after.append(speed(soles[foot, spot] + moved[foot], rate)[down])
    before, after = np.concatenate(before), np.concatenate(after)
    lowest = (soles[..., 1] + moved[:2, None, :, 1]).min()
    print(f"{name}: a sole that stands went {before.mean() * 100:.1f} cm/s on the mean and {np.quantile(before, .95) * 100:.0f} at 95 of 100, now {after.mean() * 100:.2f} and {np.quantile(after, .95) * 100:.1f}; "
          f"some foot stands in {on.any((0, 1)).mean():.0%} of the frames; lowest sole {lowest * 100:.1f} cm; feet moved by up to {np.linalg.norm(moved[:2], axis=2).max() * 100:.0f} cm, hips {np.linalg.norm(moved[2], axis=1).max() * 100:.0f}")
