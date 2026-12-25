"""Finds where a forearm or a hand is in a skirt in the dance of three, and how far that arm has to go outwards for it, from files that are finished already.

    python tools/over_the_skirt.py ARMS CLIP [--by FOLDER] FILE...
    python tools/over_the_skirt.py "build/trio/over the skirt.npz" Together_ReDreamingAngel assets/characters/Sunbringer.Lindverne.form

ARMS is read by tools/trio_dance.py if it lies where that writes the movement: with it the movement is made once more, and the files from that. An outfit is given behind its default one, as FILE+OUTFIT.
FOLDER has newer movements than the files are made from, written by trio_dance.py without ARMS: then the arms are taken from there, and only the skirts from the files.

Kei's figure wears no such skirt: forearms and hands went up to 14 cm into Lindverne's, where in the clips that the game has for her it is 3 at most. How deep a point is, is by how much nearer it is to the
middle of her than the skirt at that height and on that side. An arm is turned at its shoulder alone, straight away from her, no more than it takes, and that comes and goes over some frames.
"""

import pathlib
import re
import struct
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import measure_driving as measured
import mmd_motion as mmd
import trio_dance

CLOTH, ARM = r"Skirt|Dress", r"^Bip\d+ [LR] (Forearm|Hand|Finger)|_[LR]_(ForeArm|Forearm)|_(ForeArm|Forearm)_"
LEFT_IN = 0.03        # metres that an arm may be in it: as in the clips that the game has for the three
FURTHEST = 24.0       # degrees that an arm goes outwards at most
WIDE, EVENED = 5, 15  # frames over which that is held, and over which it comes and goes
ROUND, HIGH = 60, 0.02  # how many ways round her a skirt is looked at in, and metres from one height to the next
SHARE = 0.97          # of the points of an arm so many are to be out
TOGETHER, APART = 0.12, 0.2  # metres from wrist to wrist: hands that are together, and hands that are not
TRIES = 7
WHO = {"Lindverne": "L", "Campus-Lead": "C"}  # as tools/trio_dance.py calls them; Sunbringer herself is R


class Skin:
    """The points of somebody's skirt and arms, as they are drawn."""

    def __init__(self, path, outfit=None):
        self.figure = trio_dance.Figure(pathlib.Path(path))
        if outfit:
            self.figure.data = measured.Data(outfit, self.figure.data)
            self.figure.bones = [(name.replace("Bip001 ", ""), parent, np.array(built)) for name, parent, built in self.figure.data.bones]
        data, arms, cloth, self.taken = self.figure.data, [], [], {}
        names = np.array([bone[0] for bone in data.bones])
        for shown, count, joints, at in data.parts:
            if not shown:
                continue
            raw = np.frombuffer(data.data, np.uint8, 92 * count, at).reshape(count, 92)
            place, joint, weight = (raw[:, a:b].copy().view(kind) for a, b, kind in ((0, 12, "<f4"), (28, 36, "<u2"), (36, 52, "<f4")))
            carried = [struct.unpack_from("<I12f", data.data, at + 92 * count + 52 * k) for k in range(joints)]
            bones, binds = np.array([one[0] for one in carried]), np.array([one[1:] for one in carried]).reshape(-1, 3, 4)
            seen = np.einsum("vkij,vj->vki", binds[joint], np.c_[place, np.ones(count)])
            mostly = names[bones[joint][np.arange(count), weight.argmax(1)]]
            for pattern, out, each in ((ARM, arms, 5), (CLOTH, cloth, 1)):
                those = np.flatnonzero([re.search(pattern, name) is not None for name in mostly])
                if len(those):
                    those = those[np.unique(np.round(place[those], 3), axis=0, return_index=True)[1]][::each]
                    out.append((seen[those], bones[joint][those], weight[those].astype(float), mostly[those]))
        self.arms, self.cloth = ([np.concatenate([one[k] for one in those]) for k in range(4)] if those else None for those in (arms, cloth))
        self.pelvis = next(i for i, name in enumerate(names) if re.match(r"Bip\d+ Pelvis$", name))
        self.shoulders, self.hands = ([next(i for i, name in enumerate(names) if re.match(rf"Bip\d+ {x} {bone}$", name)) for x in "LR"] for bone in ("UpperArm", "Hand"))
        self.left = np.array([re.search("[ _]L[ _]", name) is not None for name in self.arms[3]])

    def take(self, path):
        """Has the arms of a movement that trio_dance.py wrote."""
        raw = pathlib.Path(path).read_bytes()
        count, _, bones, _ = struct.unpack_from("<IfII", raw, 8)
        own = {re.sub(r"^Bip\d+ ", "", bone[0]): i for i, bone in enumerate(self.figure.data.bones) if bone[0].startswith("Bip")}
        for k in range(bones):
            at = 24 + k * (64 + 28 * count)
            name = re.sub(r"^Bip\d+ ", "", raw[at:at + 64].split(b"\0")[0].decode())
            if re.match("[LR] (Clavicle|UpperArm|Forearm|Hand|Finger)", name) and name in own:
                self.taken[own[name]] = np.frombuffer(raw, "<f4", 7 * count, at + 64).reshape(count, 7)[:, 3:].astype(float)

    def keys(self, clip, moves, bone, numbers, still):
        """What a clip has for a bone, in each frame or once for all. What an outfit does not have otherwise is with the default one."""
        if moves == 1 and bone in self.taken:
            return self.taken[bone]
        data, own = self.figure.data, clip
        at, keys = own["tracks"].get((moves, bone), (0, 0))
        if not keys and clip.get("default"):
            data, own, bones, _ = clip["default"]
            at, keys = own["tracks"].get((moves, bones[bone]), (0, 0))
        return np.frombuffer(data.data, "<f4", keys * numbers, at).reshape(keys, numbers).astype(float) if keys else np.array(still, float)[None]

    def moved(self, name):
        """Of each bone that is needed the matrix in each frame, with its size."""
        clip = next(c for c in self.figure.data.clips if c["name"].endswith(name) and c["frames"])
        wanted, out = set(np.unique(np.r_[self.arms[1].ravel(), self.cloth[1].ravel(), self.shoulders, self.hands, self.pelvis])), {}
        for i in list(wanted):
            while i >= 0:
                wanted.add(i)
                i = self.figure.bones[i][1]
        count = clip["frames"]
        for i in sorted(wanted):
            built = self.figure.bones[i][2]
            place, turn, size = (np.broadcast_to(self.keys(clip, moves, i, last - first, built[first:last]), (count, last - first)) for moves, first, last in ((0, 0, 3), (1, 3, 7), (2, 7, 10)))
            turn = mmd.unit(turn)
            own = np.concatenate([np.stack([mmd.turned(turn, np.tile(axis, (count, 1))) for axis in np.eye(3)], 2) * size[:, None], place[:, :, None]], 2)
            above = out.get(self.figure.bones[i][1])
            out[i] = own if above is None else np.concatenate([above[:, :, :3] @ own[:, :, :3], above[:, :, :3] @ own[:, :, 3:] + above[:, :, 3:]], 2)
        return out

    @staticmethod
    def places(bones, those, rows):
        seen, joint, weight, _ = those
        out = np.zeros((rows.stop - rows.start, len(seen), 3))
        for i in np.unique(joint):
            m = bones[i][rows]
            for k in range(4):
                on = np.flatnonzero((joint[:, k] == i) & (weight[:, k] > 0))
                if len(on):
                    out[:, on] += weight[on, k][None, :, None] * (np.einsum("fij,vj->fvi", m[:, :, :3], seen[on, k]) + m[:, None, :, 3])
        return out


def spots(points, low, rows):
    """At which height and on which side of her they are."""
    return np.clip(((points[..., 1] - low) / HIGH).astype(int) + 1, 0, rows + 1), ((np.arctan2(points[..., 0], points[..., 2]) / (2 * np.pi) + 0.5) * ROUND).astype(int) % ROUND


class Skirt:
    """How far out it is at each height and on each side of her, in one frame. Points are as seen from her pelvis."""

    def __init__(self, cloth):
        self.low, self.top = cloth[:, 1].min(), cloth[:, 1].max()
        self.rows = int((self.top - self.low) / HIGH) + 1
        self.out = np.zeros((self.rows + 2, ROUND))
        np.maximum.at(self.out, spots(cloth, self.low, self.rows), np.hypot(cloth[:, 0], cloth[:, 2]))
        self.out = np.max([self.out, np.roll(self.out, 1, 1), np.roll(self.out, -1, 1)], 0)

    def deep(self, points):
        inside = (points[:, 1] > self.low) & (points[:, 1] < self.top)
        return np.where(inside, np.maximum(self.out[spots(points, self.low, self.rows)] - np.hypot(points[:, 0], points[:, 2]), 0), 0)


def about(lines):
    """The matrices that turn by those: an axis times radians."""
    q = trio_dance.stretches.turn_of(lines)
    return np.stack([mmd.turned(q, np.tile(axis, (len(q), 1))) for axis in np.eye(3)], 2)


def evened(lines):
    """Held for some frames at what is most there, and going there and back softly."""
    size, frames = np.linalg.norm(lines, axis=1), np.arange(len(lines))
    near = np.clip(frames[:, None] + np.arange(-WIDE, WIDE + 1), 0, len(lines) - 1)
    held = lines[near[frames, size[near].argmax(1)]]
    ease = np.hanning(EVENED + 2)[1:-1]
    return np.stack([np.convolve(np.pad(one, EVENED // 2, "edge"), ease / ease.sum(), "valid") for one in held.T], 1)


def outwards(given):
    """For a file and some frames of a clip: how deep each arm is in the skirt, how it is to be turned, as an axis times radians in the world, and how deep it is then."""
    path, outfit, by, clip, first, last = given
    skin = Skin(path, outfit)
    if by:
        skin.take(by)
    bones = skin.moved(clip)
    last = min(last, len(bones[skin.pelvis]))
    rows = slice(max(first - 30, 0), min(last + 30, len(bones[skin.pelvis])))
    arms, cloth, hips = Skin.places(bones, skin.arms, rows), Skin.places(bones, skin.cloth, rows), bones[skin.pelvis][rows][:, None, :, 3]
    arms, skirts, own = arms - hips, [Skirt(one) for one in cloth - hips], slice(first - rows.start, last - rows.start)
    both = [(those, bones[skin.shoulders[k]][rows][:, None, :, 3] - hips) for k, those in enumerate((skin.left, ~skin.left))]
    hands = [bones[hand][rows][:, :, 3] - hips[:, 0] for hand in skin.hands]
    together = np.clip((APART - np.linalg.norm(hands[0] - hands[1], axis=1)) / (APART - TOGETHER), 0, 1)
    needs, before = [np.zeros((len(arms), 3)) for _ in both], None
    for _ in range(TRIES + 1):
        lines = [evened(need) for need in needs]
        now = [shoulder + np.einsum("fij,fvj->fvi", about(line), arms[:, those] - shoulder) for (those, shoulder), line in zip(both, lines)]
        deep = [np.stack([skirt.deep(points) for skirt, points in zip(skirts, one)]) for one in now]
        most = np.stack([np.quantile(one, SHARE, axis=1) for one in deep])
        before = most if before is None else before
        for f in np.flatnonzero(most.max(0) > LEFT_IN):
            points = [one[f][far[f] >= max(far[f].max() * 0.8, 1e-6)].mean(0) if far[f].max() > 0 else one[f].mean(0) for one, far in zip(now, deep)]
            ways = [point * [1, 0, 1] / max(np.hypot(point[0], point[2]), 1e-6) for point in points]
            middle = sum(ways) / max(np.linalg.norm(sum(ways)), 1e-6)
            for k in (0, 1):
                # Hands that are together go the same way, and as far.
                much = max(most[k, f], together[f] * most[1 - k, f])
                if much <= LEFT_IN:
                    continue
                away = ways[k] * (1 - together[f]) + middle * together[f]
                arm = points[k] - both[k][1][f, 0]
                more = lines[k][f] + np.cross(arm, away / np.linalg.norm(away)) / (arm @ arm) * (much - LEFT_IN * 0.7)
                needs[k][f] = more * min(1, np.radians(FURTHEST) / max(np.linalg.norm(more), 1e-9))
    return [(before[k][own], lines[k][own], most[k][own]) for k in (0, 1)]


def who(path):
    return WHO.get(pathlib.Path(path).name.split(".")[1], "R")


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    out, clip, *files = sys.argv[1:]
    by = pathlib.Path(files[1]) if files[0] == "--by" else None
    files = [one.split("+") for one in files[2 if by else 0:]]
    frames = {one[0]: next(c["frames"] for c in measured.Data(one[0]).clips if c["name"].endswith(clip) and c["frames"]) for one in files}
    parts = [(one[0], one[1] if len(one) > 1 else None, by and by / f"{who(one[0])}.motion", clip, first, first + 600) for one in files for first in range(0, frames[one[0]], 600)]
    turns = {}
    with ProcessPoolExecutor(min(len(parts), 6)) as those:
        done = dict(zip(parts, those.map(outwards, parts)))
    for one in files:
        mine = [done[part] for part in parts if part[0] == one[0] and part[1] == (one[1] if len(one) > 1 else None)]
        for k, x in enumerate("LR"):
            before, line, after = (np.concatenate([part[k][n] for part in mine]) for n in range(3))
            print(f"{pathlib.Path(one[-1]).name} {x}: in the skirt by over 3 cm in {np.mean(before > 0.03):.1%} of the frames, {before.max() * 100:.1f} cm at most; turned outwards by up to {np.degrees(np.linalg.norm(line, axis=1)).max():.0f} degrees, "
                  f"{np.mean(after > 0.03):.1%} and {after.max() * 100:.1f} cm, at frame {after.argmax()}")
            called = f"{who(one[0])} {x}"
            had = turns.get(called, np.zeros_like(line))
            turns[called] = np.where((np.linalg.norm(line, axis=1) > np.linalg.norm(had, axis=1))[:, None], line, had)
    ease = np.hanning(9)[1:-1] / np.hanning(9).sum()  # from what one outfit asks for to what the other does
    np.savez(out, **{called: np.stack([np.convolve(np.pad(one, 3, "edge"), ease, "valid") for one in line.T], 1) for called, line in turns.items()})


if __name__ == "__main__":
    main()
