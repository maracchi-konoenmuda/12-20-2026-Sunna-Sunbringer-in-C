"""Reads a motion made for MikuMikuDance (.vmd): how each bone of the body is turned and where it is at any moment, in the axes of the game's figures.

Such a file has keys of each bone at 30 frames a second, and curves for the way between two. A bone's turn is how far it goes from how the model was built, about axes that lie still in the
world; so the turns of all the bones above it and its own, one after the other, say how it is turned in the world. The game's figures face the other way: half a turn about the upright line.
"""

import collections
import struct

import numpy as np

# Which bone hangs on which, as far as a dance needs it. What a file has not stays still.
HANGS_ON = {"全ての親": None, "センター": "全ての親", "グルーブ": "センター", "腰": "グルーブ", "下半身": "腰", "上半身": "腰", "上半身2": "上半身", "首": "上半身2", "頭": "首", "両目": "頭",
            "左足IK親": "全ての親", "右足IK親": "全ての親", "左足ＩＫ": "左足IK親", "右足ＩＫ": "右足IK親"}
for _x in "左右":
    HANGS_ON |= {_x + bone: _x + on if on not in ("上半身2", "下半身") else on for bone, on in (
        ("肩P", "上半身2"), ("肩", "肩P"), ("肩C", "肩"), ("腕", "肩C"), ("腕捩", "腕"), ("ひじ", "腕捩"), ("手捩", "ひじ"), ("手首", "手捩"), ("足", "下半身"), ("ひざ", "足"), ("足首", "ひざ"),
        ("親指０", "手首"), ("親指１", "親指０"), ("親指２", "親指１"), *((f"{finger}指{k}", f"{finger}指{on}" if on else "手首") for finger in "人中薬小" for k, on in (("１", ""), ("２", "１"), ("３", "２"))))}


def both(a, b):
    """The turn that b does and then a; of each row."""
    ax, ay, az, aw = np.moveaxis(np.asarray(a), -1, 0)
    bx, by, bz, bw = np.moveaxis(np.asarray(b), -1, 0)
    return np.stack([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz], -1)


def back(q):
    return np.asarray(q) * [-1, -1, -1, 1]


def turned(q, v):
    u, w = q[..., :3], q[..., 3:]
    t = 2 * np.cross(u, v)
    return v + w * t + np.cross(u, t)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def between(a, b, share):
    """From one turn to another by that share, the short way."""
    d = np.sum(a * b, -1, keepdims=True)
    b, d = np.where(d < 0, -b, b), np.clip(np.abs(d), 0, 1)
    far = np.arccos(d)
    near = far < 1e-5
    sine = np.where(near, 1, np.sin(far))
    return unit(np.where(near, a * (1 - share) + b * share, (a * np.sin((1 - share) * far) + b * np.sin(share * far)) / sine))


def mean_turn(q, weights=None):
    """The one that is nearest to all of them."""
    q = q if weights is None else q * np.sqrt(weights)[:, None]
    return np.linalg.eigh(q.T @ q)[1][:, -1]


def far_apart(a, b):
    """Degrees between two turns."""
    return np.degrees(2 * np.arccos(np.clip(np.abs(np.sum(a * b, -1)), 0, 1)))


def _eased(curve, u):
    """A curve of the file from corner to corner, at that share of the time."""
    ax, ay, bx, by = (c / 127 for c in curve)
    low, high = np.zeros_like(u), np.ones_like(u)
    for _ in range(24):
        t = (low + high) / 2
        x = 3 * (1 - t) ** 2 * t * ax + 3 * (1 - t) * t * t * bx + t ** 3
        low, high = np.where(x < u, t, low), np.where(x < u, high, t)
    t = (low + high) / 2
    return 3 * (1 - t) ** 2 * t * ay + 3 * (1 - t) * t * t * by + t ** 3


class Motion:
    def __init__(self, path):
        data = open(path, "rb").read()
        text = lambda raw: raw.split(b"\0")[0].decode("cp932", "replace")
        at = 50
        self.bones, self.shapes = collections.defaultdict(dict), collections.defaultdict(dict)
        count, = struct.unpack_from("<I", data, at)
        at += 4
        for _ in range(count):
            frame, *key = struct.unpack_from("<I7f", data, at + 15)
            self.bones[text(data[at:at + 15])][frame] = (np.array(key[:3]), np.array(key[3:]), data[at + 47:at + 111])
            at += 111
        count, = struct.unpack_from("<I", data, at)
        at += 4
        for _ in range(count):
            frame, weight = struct.unpack_from("<If", data, at + 15)
            self.shapes[text(data[at:at + 15])][frame] = weight
            at += 23
        self.length = max(max(keys) for keys in self.bones.values()) / 30

    def own(self, bone, seconds):
        """Where a bone is from where it was built, and how it is turned, as seen by the one it hangs on."""
        time = np.asarray(seconds) * 30
        keys = self.bones.get(bone)
        if not keys:
            return np.zeros((len(time), 3)), np.tile([0, 0, 0, 1.0], (len(time), 1))
        frames = np.array(sorted(keys))
        places, turns = np.array([keys[f][0] for f in frames]), unit(np.array([keys[f][1] for f in frames]))
        after = np.clip(np.searchsorted(frames, time, "right"), 1, max(len(frames) - 1, 1))
        if len(frames) == 1:
            return np.tile(places[0], (len(time), 1)), np.tile(turns[0], (len(time), 1))
        u = np.clip((time - frames[after - 1]) / (frames[after] - frames[after - 1]), 0, 1)
        place, turn = np.empty((len(time), 3)), np.empty((len(time), 4))
        for which in np.unique(after):
            rows = after == which
            curve = keys[frames[which]][2]
            for axis, corners in enumerate(((0, 4, 8, 12), (1, 5, 9, 13), (17, 6, 10, 14))):
                place[rows, axis] = places[which - 1, axis] + (places[which, axis] - places[which - 1, axis]) * _eased([curve[c] for c in corners], u[rows])
            turn[rows] = between(turns[which - 1], turns[which], _eased([curve[c] for c in (18, 7, 11, 15)], u[rows])[:, None])
        return place, turn

    def at(self, seconds):
        """Of all bones how each is turned in the world, and how far it has gone from where it was built, but for what the turns of those above it do to that; in the game's axes."""
        half = np.array([-1, 1, -1])
        rounds, gone = {}, {}
        for bone, on in HANGS_ON.items():
            place, turn = self.own(bone, seconds)
            if bone[1:] == "肩C":  # a shoulder can be raised by the bone before it without the arm: this one takes that back
                turn = both(turn, back(self.own(bone[0] + "肩P", seconds)[1]))
            place, turn = place * half, turn * [-1, 1, -1, 1]
            rounds[bone] = turn if on is None else unit(both(rounds[on], turn))
            gone[bone] = place if on is None else gone[on] + turned(rounds[on], place)
        return rounds, gone

    def shape(self, name, seconds):
        keys = self.shapes.get(name) or {0: 0.0}
        frames = sorted(keys)
        return np.interp(np.asarray(seconds) * 30, frames, [keys[f] for f in frames])
