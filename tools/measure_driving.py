"""How still somebody's feet are, and how softly they move, when they are driven by keys: held against their own clips.

    python tools/measure_driving.py CHARACTER [ROWS]

CHARACTER is the name of a file in assets/characters, without its ending: a character, or one of their forms, as Sunbringer.Lindverne. The viewer (build.cmd) is run by a script for each row of random
keys, the same for the same number, and says 60 times a second where the feet are. The same is worked out here from the clips alone.

A foot stands for as long as the clip has it down and it is on the ground, and takes no quick step to get to where the clip has it. How far it shifts meanwhile is the furthest that its ball
gets from any place where it was in that time. The clips' feet shift too, as they roll off and turn.
"""

import concurrent.futures
import math
import os
import pathlib
import random
import re
import struct
import subprocess
import sys
import tempfile

import numpy

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import made_up  # noqa: E402

VIEWER = ROOT / "build" / "sunna_viewer.exe"
NUMBERS = 13  # of DrivingHead, that are searched
CROSSING, WAY_OUT, PARTNER, CLIP_HEAD = 48, 128, 216, 556  # bytes of each Crossing, WayOut, Partner and ClipHead (src/character.h)
ON_THE_GROUND = 0.045  # metres: no higher is the ball of a foot that stands in any clip
STILL = 0.3  # metres a second: a foot slower than this is down, as tools/extract_character/Driving.cs has it

# ---- What is in a character's file ----


def file_of(called):
    """A character's or a form's. The two are written alike."""
    return next((file for file in (ROOT / "assets" / "characters").glob(f"{called}.*") if file.name in (f"{called}.character", f"{called}.form")), None) or sys.exit(
        f"There is no {called} in assets/characters.")


class Data:
    """Of a character's file (src/character.h) what driving needs, and what the feet are like. An outfit's is read with that of the default outfit, which has the rest of its clips."""

    def __init__(self, path, default=None):
        data = self.data = pathlib.Path(path).read_bytes()
        counts, at = struct.unpack_from("<7I", data, 152), 180
        in_default = [[-1] * count for count in (counts[0], counts[1], counts[4], counts[5])]  # of each bone, texture, shape and clip which it is there
        for which, numbers in enumerate(in_default if default else []):
            in_default[which] = struct.unpack_from(f"<{len(numbers)}i", data, at)
            at += 4 * len(numbers)
        self.bones = []  # name, parent, how it was built
        for _ in range(counts[0]):
            self.bones.append((self.words(at, 64), struct.unpack_from("<i", data, at + 64)[0], struct.unpack_from("<10f", data, at + 68)))
            at += 108
        for _ in range(in_default[1].count(-1)):
            at += 84 + (struct.unpack_from("<I", data, at + 80)[0] + 3) // 4 * 4
        at += 876 * counts[2]
        self.parts = []  # whether it is shown, how many vertices and joints, and where they begin
        for _ in range(counts[3]):
            shown, *numbers = struct.unpack_from("<3I", data, at + 64)
            self.parts.append((shown == 1, *numbers, at + 112))  # what is seen in a fight alone is 2
            vertices, joints, indices, sections = struct.unpack_from("<4I", data, at + 68)
            at += 112 + 92 * vertices + 52 * joints + 4 * indices + 12 * sections
        self.shapes = []  # what each is called
        for _ in range(counts[4]):
            self.shapes.append(self.words(at, 64))
            at += 72 + 16 * struct.unpack_from("<I", data, at + 68)[0]
        self.clips = []
        for _ in range(counts[5]):
            at = self.read_clip(at)
        for clip, which in zip(self.clips, in_default[3]):
            clip["default"] = (default, default.clips[which], in_default[0], in_default[2]) if which >= 0 else None
        at += 12
        for _ in range(counts[6]):
            points, bodies, springs, sways = struct.unpack_from("<4I", data, at + 64)
            at += 96 + 76 * points + 36 * bodies + 16 * springs + 32 * sways
        at += 40
        driven, crossings, ways_out, partners, *legs = struct.unpack_from("<12I", data, at)
        self.legs, self.numbers = (legs[:4], legs[4:]), list(struct.unpack_from("<28f", data, at + 48))
        at += 160
        self.driven, self.states, self.seen_in_state = [], [], []  # clip, kind, pace, poses, marks; and what the controller calls each
        for _ in range(driven):
            head = struct.unpack_from("<4I", data, at + 64)  # behind the name of its state
            self.states.append(self.words(at, 64))
            self.driven.append((*head, struct.unpack_from(f"<{head[3]}I", data, at + 84)))
            tracks = struct.unpack_from("<I", data, at + 80)[0]
            at += 84 + 4 * head[3]
            seen = {}  # of each part that the state itself has seen otherwise than its clip: how much, in each frame or in all
            for _ in range(tracks):
                _, part, keys = struct.unpack_from("<3I", data, at)
                seen[part] = struct.unpack_from(f"<{keys}f", data, at + 12)
                at += 12 + 4 * keys
            self.seen_in_state.append(seen)
        self.crossings = data[at:at + CROSSING * crossings]
        self.ways_out = data[at + CROSSING * crossings:][:WAY_OUT * ways_out]  # where some of them lead: into states of other forms
        self.partners = data[at + CROSSING * crossings + WAY_OUT * ways_out:][:PARTNER * partners]  # and who of them is seen beside her in which

    def words(self, at, size):
        return self.data[at:at + size].split(b"\0")[0].decode()

    def read_clip(self, at):
        use, goes_round, _, frames, tracks, rate, length = struct.unpack_from("<2Ii2I2f", self.data, at + 448)
        clip = {"name": self.words(at, 128), "use": use, "round": goes_round, "frames": frames, "rate": rate, "length": length,
                "becomes": self.words(at + 480, 64), "gone_at": struct.unpack_from("<f", self.data, at + 544)[0],
                "fights": struct.unpack_from("<I", self.data, at + 548)[0], "tracks": {}}
        at += CLIP_HEAD
        for _ in range(tracks):
            moves, target, keys = struct.unpack_from("<3I", self.data, at)
            size = keys * 4 * (3, 4, 3, 1, 3, 4, 1, 1, 9)[moves]
            clip["tracks"][moves, target] = (at + 12, keys)
            at += 12 + size
        self.clips.append(clip)
        return at

    def carried(self):
        """Of each point that is seen, the names of the bones that carry it."""
        for shown, vertices, joints, at in self.parts:
            bones = [self.bones[struct.unpack_from("<I", self.data, at + 92 * vertices + 52 * j)[0]][0] for j in range(joints)]
            for vertex in range(at, at + 92 * vertices if shown else at, 92):
                yield {bones[j] for j, weight in zip(struct.unpack_from("<4H", self.data, vertex + 28), struct.unpack_from("<4f", self.data, vertex + 36)) if weight > 0}

    def key(self, clip, moves, target, pose, numbers):
        """What a clip has of something at one of its poses; None if it has nothing of it."""
        at, keys = clip["tracks"].get((moves, target), (0, 0))
        if not keys and clip["default"]:
            default, there, bones, shapes = clip["default"]
            which = (shapes if moves == 3 else bones)[target]
            return default.key(there, moves, which, pose, numbers) if which >= 0 else None
        return struct.unpack_from(f"<{numbers}f", self.data, at + (0 if keys == 1 else pose) * 4 * numbers) if keys else None


def both(a, b):
    """The turn that b does and then a."""
    (ax, ay, az, aw), (bx, by, bz, bw) = a, b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz)


def turned(q, v):
    return both(both(q, (*v, 0)), (-q[0], -q[1], -q[2], q[3]))[:3]


def matrix(place, turn, size):
    """The first three rows of it, one after another, as matrix_of in src/pose.c has them."""
    (px, py, pz), (x, y, z, w), (a, b, c) = place, turn, size
    return ((1 - 2 * (y * y + z * z)) * a, 2 * (x * y - z * w) * b, 2 * (x * z + y * w) * c, px, 2 * (x * y + z * w) * a, (1 - 2 * (x * x + z * z)) * b, 2 * (y * z - x * w) * c, py,
            2 * (x * z - y * w) * a, 2 * (y * z + x * w) * b, (1 - 2 * (x * x + y * y)) * c, pz)


def posed(data, clip, pose, wanted):
    """How a clip has these bones at one of its poses, by their numbers: as the viewer draws what hangs on them, which is with their sizes and with those of the bones above them (pose_place in
    src/pose.c), and how turned. Without a clip: as they were built."""
    found = {}

    def of(bone):
        if bone not in found:
            _, parent, built = data.bones[bone]
            place, turn, size = ((clip and data.key(clip, moves, bone, pose, last - first)) or built[first:last] for moves, first, last in ((0, 0, 3), (1, 3, 7), (2, 7, 10)))
            own = matrix(place, turn, size)
            if parent >= 0:
                m, turned_by = of(parent)
                own = tuple(m[row] * own[i] + m[row + 1] * own[4 + i] + m[row + 2] * own[8 + i] + (m[row + 3] if i == 3 else 0) for row in (0, 4, 8) for i in range(4))
                turn = both(turned_by, turn)
            found[bone] = own, turn
        return found[bone]
    return {bone: of(bone) for bone in wanted}


def drawn(data, clip, pose, wanted):
    """The matrix that each of these bones moves what hangs on it by."""
    return {bone: own for bone, (own, _) in posed(data, clip, pose, wanted).items()}


def stands(data, clip, pose, wanted):
    """Where a clip has these bones at one of its poses, and how turned."""
    return {bone: (own[3::4], turn) for bone, (own, turn) in posed(data, clip, pose, wanted).items()}


def places(data, clip, pose, wanted):
    """Only where they are."""
    return {bone: place for bone, (place, _) in stands(data, clip, pose, wanted).items()}


def balls(data, clip):
    """Where a clip has the balls of both feet, pose by pose: the left ones, the right ones."""
    found = ([], [])
    for pose in range(round(clip["length"] * clip["rate"]) + 1):
        for side in (0, 1):
            bone, place = data.legs[side][3], (0, 0, 0)
            while bone >= 0:
                _, parent, built = data.bones[bone]
                own = data.key(clip, 0, bone, pose, 3) or built[:3]
                place = [a + b for a, b in zip(own, turned(data.key(clip, 1, bone, pose, 4) or built[3:7], place))]
                bone = parent
            found[side].append(place)
    return found


SOLE = 0.003  # metres: what is no higher than that over the lowest of a shoe is its sole


def sole(data, side):
    """The underside of a shoe, by the pose it was built in, which has it flat on the ground: that of its heel, and that of its front from the ball of the foot to the tip. Of each point which
    bones carry it, how much each of them does, and where it is as that one sees it."""
    foot, toes = data.legs[side][2:]
    built, points = drawn(data, None, 0, (foot, toes)), []
    for shown, vertices, joints, at in data.parts:
        carried = {j: struct.unpack_from("<I12f", data.data, at + 92 * vertices + 52 * j) for j in range(joints if shown else 0)}
        carried = {j: (bone, matrix) for j, (bone, *matrix) in carried.items() if bone in (foot, toes)}
        for vertex in range(at, at + 92 * vertices if carried else at, 92):
            joined = [(joint, weight) for joint, weight in zip(struct.unpack_from("<4H", data.data, vertex + 28), struct.unpack_from("<4f", data.data, vertex + 36)) if weight > 0]
            if all(joint in carried for joint, _ in joined):
                x, y, z = struct.unpack_from("<3f", data.data, vertex)
                points.append(tuple((carried[joint][0], weight, tuple(m[i] * x + m[i + 1] * y + m[i + 2] * z + m[i + 3] for i in (0, 4, 8))) for joint, weight in joined for m in [carried[joint][1]]))
    ankle, ball = built[foot][3::4], built[toes][3::4]
    ahead = [ball[0] - ankle[0], ball[2] - ankle[2]]
    long = math.hypot(*ahead)
    places = {point: place_of(point, built) for point in points}
    lowest = min(y for _, y, _ in places.values())
    far = {point: ((x - ball[0]) * ahead[0] + (z - ball[2]) * ahead[1]) / long for point, (x, y, z) in places.items() if y < lowest + SOLE}
    return [point for point in far if far[point] < min(far.values()) + 0.04], [point for point in far if far[point] > 0]


def place_of(point, bones):
    """Where a point is that is seen, by the matrices of the bones that carry it."""
    px = py = pz = 0
    for bone, weight, (x, y, z) in point:
        m = bones[bone]
        px += weight * (m[0] * x + m[1] * y + m[2] * z + m[3])
        py += weight * (m[4] * x + m[5] * y + m[6] * z + m[7])
        pz += weight * (m[8] * x + m[9] * y + m[10] * z + m[11])
    return px, py, pz


class Thighs:
    """How far her thighs come through a cloth that hangs round them, whose bones have names of that kind. Each point of a thigh is looked for from the line between hip and knee, straight outwards:
    the cloth has to be behind it. So has the middle of each triangle and of its sides. Only what lies under the cloth as she was built is looked at: her skin, and the shorts and straps on it."""

    def __init__(self, data, cloth):
        self.data, self.cloth, self.faces, self.under = data, [], [], ([], [])
        for shown, vertices, joints, at in data.parts:
            carried = [struct.unpack_from("<I12f", data.data, at + 92 * vertices + 52 * j) for j in range(joints)]
            on, first = {}, len(self.cloth)  # of each point how much the cloth's bones do
            of_thigh = {}  # and of which thigh it is, if of any
            for i in range(vertices if shown else 0):
                vertex = at + 92 * i
                x, y, z = struct.unpack_from("<3f", data.data, vertex)
                point, names = [], []
                for j, weight in zip(struct.unpack_from("<4H", data.data, vertex + 28), struct.unpack_from("<4f", data.data, vertex + 36)):
                    if weight > 0:
                        bone, *m = carried[j]
                        point.append((bone, weight, tuple(m[k] * x + m[k + 1] * y + m[k + 2] * z + m[k + 3] for k in (0, 4, 8))))
                        names.append((data.bones[bone][0], weight))
                self.cloth.append(point)
                on[i] = sum(weight for name, weight in names if re.search(cloth, name))
                for side in (0, 1):
                    if not on[i] and sum(weight for name, weight in names if re.search(f"[ _]{'LR'[side]}[ _](Thigh|Pelvis)", name)) > 0.3:
                        of_thigh[i] = side
            indices, = struct.unpack_from("<I", data.data, at - 36)
            faces = [*zip(*[iter(struct.unpack_from(f"<{indices}I", data.data, at + 92 * vertices + 52 * joints))] * 3)] if on else []
            self.faces += [[first + i for i in face] for face in faces if max(map(on.get, face)) > 0.15]
            middles = {tuple(sorted(those)) for face in faces for those in (face, face[:2], face[1:], face[::2])}
            for those in [(i,) for i in of_thigh] + [those for those in middles if all(i in of_thigh for i in those)]:
                self.under[of_thigh[those[0]]].append([(bone, weight / len(those), seen) for i in those for bone, weight, seen in self.cloth[first + i]])
        for side in (0, 1):
            self.under[side][:] = [point for point, far in zip(self.under[side], self.over(None, 0, side)) if 0 < far < 0.15]

    def over(self, clip, pose, side):
        """How far the cloth is outside each point; less than nought where that comes through it, and a metre where there is none."""
        hip, knee = self.data.legs[side][:2]
        used = sorted({i for face in self.faces for i in face})
        bones = drawn(self.data, clip, pose, {hip, knee} | {bone for point in [*(self.cloth[i] for i in used), *self.under[side]] for bone, _, _ in point})
        from_hip = bones[hip][3::4]
        along = [b - a for a, b in zip(from_hip, bones[knee][3::4])]
        along = [x / math.hypot(*along) for x in along]
        across = [along[1], -along[0], 0]
        across = [x / math.hypot(*across) for x in across]
        third = [along[1] * across[2] - along[2] * across[1], along[2] * across[0] - along[0] * across[2], along[0] * across[1] - along[1] * across[0]]

        def seen(point):
            """How far down the thigh it is, in which direction from its line, and how far from that."""
            way = [a - b for a, b in zip(place_of(point, bones), from_hip)]
            down, x, y = (sum(a * b for a, b in zip(axis, way)) for axis in (along, across, third))
            return down, math.atan2(y, x), math.hypot(x, y)
        cloth, near = {i: seen(self.cloth[i]) for i in used}, {}
        for face in self.faces:
            corners = [cloth[i] for i in face]
            angles = [corners[0][1] + math.remainder(corner[1] - corners[0][1], math.tau) for corner in corners]
            corners = [(down, angle, far) for (down, _, far), angle in zip(corners, angles)]
            for row in range(math.floor(min(c[0] for c in corners) * 50), math.floor(max(c[0] for c in corners) * 50) + 1):
                for column in range(math.floor(min(angles) * 6), math.floor(max(angles) * 6) + 1):
                    near.setdefault((row, column), []).append(corners)
        found = []
        for down, angle, far in map(seen, self.under[side]):
            first = 1.0
            for turn in (angle - math.tau, angle, angle + math.tau):
                for (ax, ay, a), (bx, by, b), (cx, cy, c) in near.get((math.floor(down * 50), math.floor(turn * 6)), ()):
                    whole = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
                    if whole:
                        u, v = ((down - ax) * (cy - ay) - (cx - ax) * (turn - ay)) / whole, ((bx - ax) * (turn - ay) - (down - ax) * (by - ay)) / whole
                        if u >= 0 and v >= 0 and u + v <= 1:
                            first = min(first, a + u * (b - a) + v * (c - a) - far)
            found.append(first)
        return found


class Arms:
    """How deep her arms are in her, clothes and all. A point of an arm is in her if her torso goes round it. That takes long to add up: so it is only asked of points from which a line straight
    ahead comes out of her once more often than it goes in, the deepest first. How deep one is, is how far it is to the nearest spot of what is seen of her from outside."""
    TORSO, CHEST, ARM = "_Chest|Spine|Neck$|_Pelvis|Pelvis$", "_Chest_Cj_", "^Bip[0-9]+ [LR] (UpperArm|Forearm|Hand|Finger)|_[LR]_(UpArm|ForeArm|Forearm|Elbow)"
    CELL = 0.02  # metres

    def __init__(self, data):
        self.data, points, faces, seen = data, [], [], {}
        names = [name for name, _, _ in data.bones]
        of_torso, of_chest, of_arm = ([re.search(pattern, name) is not None for name in names] for pattern in (self.TORSO, self.CHEST, self.ARM))
        for shown, vertices, joints, at in data.parts:
            carried, first = [struct.unpack_from("<I12f", data.data, at + 92 * vertices + 52 * j) for j in range(joints)], len(points)
            for vertex in range(at, at + 92 * vertices if shown else at, 92):
                x, y, z = struct.unpack_from("<3f", data.data, vertex)
                points.append([(carried[j][0], weight, tuple(m[k] * x + m[k + 1] * y + m[k + 2] * z + m[k + 3] for k in (0, 4, 8)))
                               for j, weight in zip(struct.unpack_from("<4H", data.data, vertex + 28), struct.unpack_from("<4f", data.data, vertex + 36)) if weight > 0 for m in [carried[j][1:]]])
            indices, = struct.unpack_from("<I", data.data, at - 36)
            if shown:
                faces += [[first + i for i in face] for face in zip(*[iter(struct.unpack_from(f"<{indices}I", data.data, at + 92 * vertices + 52 * joints))] * 3)]

        def share(point, those):
            return sum(weight for bone, weight, _ in point if those[bone])
        self.points, self.arms = points, {}  # by the number of the point: the left or the right, and whether it is of the upper arm
        faces = [face for face in faces if all(share(points[i], of_torso) > 0.5 for i in face)]
        self.used = sorted({i for face in faces for i in face})
        built = self.places(None, 0, range(len(points)))
        for i, point in enumerate(points):
            if share(point, of_arm) > 0.98 and seen.setdefault(tuple(round(x, 5) for x in built[i]), i) == i:
                bone = names[max(point, key=lambda one: one[1])[0]]
                self.arms[i] = (re.search("[ _]([LR])[ _]", bone) or [None, bone])[1], "UpperArm" in bone or "UpArm" in bone
        spine, = (i for i, name in enumerate(names) if name.endswith(" Spine2"))
        turn = stands(data, None, 0, [spine])[spine][1]
        self.spine, self.axes = spine, [turned((-turn[0], -turn[1], -turn[2], turn[3]), axis) for axis in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
        self.faces, self.outer = faces, []
        flat, near = self.net(None, 0, built)
        for face in faces:
            a, b, c = (flat[i] for i in face)
            u, v = [y - x for x, y in zip(a, b)], [y - x for x, y in zip(a, c)]
            out = u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]
            long = math.hypot(*out)
            if long > 1e-9:
                outside, inside = ([(x + y + z) / 3 + off * n / long for x, y, z, n in zip(a, b, c, out)] for off in (0.004, -0.004))
                if self.comes_out(outside, flat, near) < 1 <= self.comes_out(inside, flat, near):
                    self.outer.append((face, sum(share(points[i], of_chest) for i in face) / 3))

    def places(self, clip, pose, wanted):
        bones = drawn(self.data, clip, pose, {bone for i in wanted for bone, _, _ in self.points[i]})
        return {i: place_of(self.points[i], bones) for i in wanted}

    def net(self, clip, pose, places):
        """Those places as she sees them, with what is ahead of her last, and which triangles are at each spot before her."""
        (mx, my, mz), turn = stands(self.data, clip, pose, [self.spine])[self.spine]
        axes = [turned(turn, axis) for axis in self.axes]
        flat = {i: tuple(a * (x - mx) + b * (y - my) + c * (z - mz) for a, b, c in axes) for i, (x, y, z) in places.items()}
        near = {}
        for face in self.faces:
            (ax, ay, _), (bx, by, _), (cx, cy, _) = (flat[i] for i in face)
            for row in range(math.floor(min(ay, by, cy) / self.CELL), math.floor(max(ay, by, cy) / self.CELL) + 1):
                for column in range(math.floor(min(ax, bx, cx) / self.CELL), math.floor(max(ax, bx, cx) / self.CELL) + 1):
                    near.setdefault((row, column), []).append(face)
        return flat, near

    def comes_out(self, place, flat, near):
        """How much more often a line straight ahead from there comes out of her than it goes in."""
        x, y, z = place
        times = 0
        for face in near.get((math.floor(y / self.CELL), math.floor(x / self.CELL)), ()):
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = (flat[i] for i in face)
            u, v, w = (bx - x) * (cy - y) - (by - y) * (cx - x), (cx - x) * (ay - y) - (cy - y) * (ax - x), (ax - x) * (by - y) - (ay - y) * (bx - x)
            if (u >= 0 and v >= 0 and w >= 0 or u <= 0 and v <= 0 and w <= 0) and u + v + w and (u * az + v * bz + w * cz) / (u + v + w) > z:
                times += 1 if u + v + w > 0 else -1
        return times

    def deepest(self, clip, pose):
        """How deep an arm is in her at that pose, by whether it is the upper arm and whether that is in her chest; and which arm."""
        arms = self.places(clip, pose, self.arms)
        flat, near = self.net(clip, pose, self.places(clip, pose, self.used))
        (mx, my, mz), turn = stands(self.data, clip, pose, [self.spine])[self.spine]
        axes = [turned(turn, axis) for axis in self.axes]
        inside = []  # the points of an arm, and where each is as she sees it
        for i, (x, y, z) in arms.items():
            place = tuple(a * (x - mx) + b * (y - my) + c * (z - mz) for a, b, c in axes)
            if self.comes_out(place, flat, near) > 0:
                inside.append((i, place))
        if not inside:
            return {}
        # How far each is from the nearest of the triangles that begin within 12 cm of it, each way; and how much of that one is of her chest: the least, where two are as near.
        outer = corners_of([face for face, _ in self.outer], flat)
        _, nearest = nearest_of_many(numpy.array([place for _, place in inside]), outer, lambda places: (numpy.abs(outer[0][None] - places[:, None]) < 0.12).all(2))
        least = {}
        for which, number in nearest.tolist():
            face, chest = self.outer[number]
            least[which] = min(least.get(which, (9, 0)), (from_triangle(inside[which][1], *(flat[i] for i in face)), chest))
        found = [(*least.get(which, (0, 0)), place, i) for which, (i, place) in enumerate(inside)]
        found = [(far, place, self.arms[i][1], chest > 0.3, self.arms[i][0]) for far, chest, place, i in found]
        every = corners_of(self.faces, flat)
        deepest = {}
        for far, place, is_upper, in_chest, side in sorted(found, reverse=True):
            if (is_upper, in_chest) not in deepest and goes_round(place, every) > 0.5:
                deepest[is_upper, in_chest] = far, side
        return deepest


LONG_HAIR = "_[BLR]_Hair_D_"  # Sunbringer's


class LongHair(Arms):
    """How deep Sunbringer's long hair is in her: in her body, her shoulders or her arms, clothes and all, but not her cape. It is told as for an arm that is in her."""
    TORSO, ARM = Arms.TORSO + "|Clavicle|(Upper|Fore)Arm|UpArm|Forearm|_Elbow_|Hand$|Finger", LONG_HAIR


class BehindCape:
    """How far Sunbringer's long hair has gone through her cape. Seen are the big pieces at her back, and of them the side that faces away from her as she was built. A point of the hair has gone
    through if the nearest spot of that side is not at its border, and the point is behind it."""
    CAPE, REACH = "Skn_[LR]_Cape_[CD]_|(Ctr|Skn)_B_Cape_0", 0.1  # metres: what is further away has nothing to do with it

    def __init__(self, data):
        self.data, self.points, faces, same = data, [], [], {}
        names = [name for name, _, _ in data.bones]
        cape, hair = ({i for i, name in enumerate(names) if re.search(pattern, name)} for pattern in (self.CAPE, LONG_HAIR))
        for shown, vertices, joints, at in data.parts:
            carried, first = [struct.unpack_from("<I12f", data.data, at + 92 * vertices + 52 * j) for j in range(joints)], len(self.points)
            for vertex in range(at, at + 92 * vertices if shown else at, 92):
                x, y, z = struct.unpack_from("<3f", data.data, vertex)
                self.points.append([(carried[j][0], weight, tuple(m[k] * x + m[k + 1] * y + m[k + 2] * z + m[k + 3] for k in (0, 4, 8)))
                                    for j, weight in zip(struct.unpack_from("<4H", data.data, vertex + 28), struct.unpack_from("<4f", data.data, vertex + 36)) if weight > 0 for m in [carried[j][1:]]])
            indices, = struct.unpack_from("<I", data.data, at - 36)
            if shown:
                faces += [[first + i for i in face] for face in zip(*[iter(struct.unpack_from(f"<{indices}I", data.data, at + 92 * vertices + 52 * joints))] * 3)]

        def share(point, those):
            return sum(weight for bone, weight, _ in point if bone in those)
        spine, = (i for i, name in enumerate(names) if name.endswith(" Spine2"))
        built = drawn(data, None, 0, range(len(names)))
        at = [place_of(point, built) for point in self.points]
        self.same = [same.setdefault(tuple(round(x, 5) for x in place), i) for i, place in enumerate(at)]  # points at one spot, which sections of the figure do not share
        self.hair = [i for i, point in enumerate(self.points) if self.same[i] == i and share(point, hair) > 0.5]
        self.faces, sides = [], {}
        for face in faces:
            if all(share(self.points[i], cape) > 0.5 for i in face):
                out = across(*(at[i] for i in face))
                away = [sum(at[i][k] for i in face) / 3 - built[spine][4 * k + 3] for k in (0, 2)]
                long = math.hypot(*away)
                if sum(a * b for a, b in zip(out, (away[0] / long, 0.3, away[1] / long))) > 0.1 * math.hypot(*out) > 1e-10:
                    self.faces.append(face)
                    for a, b in ((0, 1), (1, 2), (0, 2)):
                        side = frozenset((self.same[face[a]], self.same[face[b]]))
                        sides[side] = sides.get(side, 0) + 1
        self.border = {i for side, times in sides.items() if times == 1 for i in side}
        self.used = {i for face in self.faces for i in face}
        self.bones = {bone for i in [*self.hair, *self.used] for bone, _, _ in self.points[i]}

    def deepest(self, clip, pose):
        """How far through it is at that pose, at the point that is furthest."""
        bones = drawn(self.data, clip, pose, self.bones)
        at = {i: place_of(self.points[i], bones) for i in [*self.hair, *self.used]}
        out = {}
        for face in self.faces:
            flat = across(*(at[i] for i in face))
            for i in face:
                out[self.same[i]] = [a + b for a, b in zip(out.get(self.same[i], (0, 0, 0)), flat)]
        if not self.faces:
            return 0
        # Of each point of the hair the nearest triangle of the cape, of those that it is within reach of each way; the one that comes first, where two are as near.
        corners = corners_of(self.faces, at)
        low, high = numpy.minimum.reduce(corners) - self.REACH, numpy.maximum.reduce(corners) + self.REACH
        _, nearest = nearest_of_many(numpy.array([at[i] for i in self.hair]), corners, lambda places: ((low[None] < places[:, None]) & (places[:, None] < high[None])).all(2))
        least = {}
        for point, number in nearest.tolist():
            far, shares = nearest_on(at[self.hair[point]], *(at[i] for i in self.faces[number]))
            if far < least.get(point, (self.REACH,))[0]:
                least[point] = far, number, shares
        found = 0
        for point, (far, number, shares) in least.items():
            place, face = at[self.hair[point]], self.faces[number]
            if far > found:
                those = [(self.same[k], share, at[k]) for k, share in zip(face, shares) if share > 1e-6]
                if not all(k in self.border for k, _, _ in those):
                    way = [place[k] - sum(share * spot[k] for _, share, spot in those) for k in (0, 1, 2)]
                    faces_out = [sum(share * out[which][k] / math.hypot(*out[which]) for which, share, _ in those) for k in (0, 1, 2)]
                    if sum(a * b for a, b in zip(way, faces_out)) < 0:
                        found = far
        return found


def across(a, b, c):
    """Which way a triangle faces, as long as twice its size."""
    u, v = [y - x for x, y in zip(a, b)], [y - x for x, y in zip(a, c)]
    return u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]


def from_triangle(p, a, b, c):
    """How far a place is from a triangle."""
    return nearest_on(p, a, b, c)[0]


def far_from_each(p, a, b, c):
    """How far a place is from each of many triangles, whose corners are the rows of a, b and c; or each of many places from a triangle of its own. What nearest_on tells of one, for all
    at once: that is some hundred times quicker, and the checks of a dance ask it a quarter of a million times a frame."""
    ab, ac, ap = b - a, c - a, p - a
    aa, bb, cc, d, e = (ab * ab).sum(1), (ab * ac).sum(1), (ac * ac).sum(1), (ab * ap).sum(1), (ac * ap).sum(1)
    whole = aa * cc - bb * bb
    has_size = whole > 1e-18  # it is not squashed to a line or a spot
    v, w = (cc * d - bb * e) / numpy.where(has_size, whole, 1), (aa * e - bb * d) / numpy.where(has_size, whole, 1)
    over = has_size & (v >= 0) & (w >= 0) & (v + w <= 1)  # the nearest spot is inside it
    far = numpy.full(len(aa), 9.0)
    for start, end in ((a, b), (b, c), (c, a)):
        side, to = end - start, p - start
        long = (side * side).sum(1)
        share = numpy.clip((side * to).sum(1) / numpy.where(long == 0, 1, long), 0, 1)
        far = numpy.minimum(far, numpy.sqrt(((to - share[:, None] * side) ** 2).sum(1)))
    return numpy.where(over, numpy.sqrt(((ap - v[:, None] * ab - w[:, None] * ac) ** 2).sum(1)), far)


def corners_of(faces, at):
    """The first, the second and the third corner of each triangle, as three lists of places with a row for each."""
    return [numpy.array([at[face[k]] for face in faces], float).reshape(-1, 3) for k in (0, 1, 2)]


AT_A_TIME = 64  # places: each is held against every triangle to see which are near, and that is as much as fits in memory with ease
AS_NEAR = 1e-9  # metres: two triangles with a side between them are as near to a place beside it, but for how the sum was rounded


def nearest_of_many(places, corners, is_near):
    """Of each place how far it is from the nearest of the triangles near it, and a row for each triangle that is as near as that, to a millionth of a millimetre: the number of the place,
    and that of the triangle, in their order. Which of those few is the nearest is for nearest_on to say, one by one: so the answer is what it was when nearest_on was asked of them all.
    Where none is near a place it is endlessly far, and has no row. Which are near is told for some places at a time, with a row for each place and a column for each triangle."""
    far, rows = numpy.full(len(places), numpy.inf), [numpy.empty((0, 2), int)]
    for start in range(0, len(places), AT_A_TIME):
        some = places[start:start + AT_A_TIME]
        which, face = numpy.nonzero(is_near(some))
        if len(which):
            each = far_from_each(some[which], *(corner[face] for corner in corners))
            least = far[start:start + AT_A_TIME]
            numpy.minimum.at(least, which, each)
            as_near = each <= least[which] + AS_NEAR
            rows.append(numpy.stack((which[as_near] + start, face[as_near]), 1))
    return far, numpy.concatenate(rows)


def goes_round(place, corners):
    """How often a shape of triangles goes round a place: once inside of it, not at all outside, and something between where it is open. Its corners are the rows of three lists."""
    a, b, c = (corner - place for corner in corners)
    la, lb, lc = (numpy.sqrt((one * one).sum(1)) for one in (a, b, c))
    return float(numpy.arctan2((a * numpy.cross(b, c)).sum(1), la * lb * lc + (a * b).sum(1) * lc + (b * c).sum(1) * la + (c * a).sum(1) * lb).sum() / math.tau)


def nearest_on(p, a, b, c):
    """How far a place is from a triangle, and where on that the nearest spot is, by a share of each corner."""
    def dot(u, v):
        return u[0] * v[0] + u[1] * v[1] + u[2] * v[2]

    def way(u, v):
        return v[0] - u[0], v[1] - u[1], v[2] - u[2]
    ab, ac, ap = way(a, b), way(a, c), way(a, p)
    aa, bb, cc, d, e = dot(ab, ab), dot(ab, ac), dot(ac, ac), dot(ab, ap), dot(ac, ap)
    whole = aa * cc - bb * bb
    if whole > 1e-18:
        v, w = (cc * d - bb * e) / whole, (aa * e - bb * d) / whole
        if v >= 0 and w >= 0 and v + w <= 1:
            return math.dist(ap, [v * x + w * y for x, y in zip(ab, ac)]), (1 - v - w, v, w)
    nearest = 9, None
    for which, (start, end) in enumerate(((a, b), (b, c), (c, a))):
        side, to = way(start, end), way(start, p)
        share = max(0, min(1, dot(side, to) / (dot(side, side) or 1)))
        far = math.dist(to, [share * x for x in side])
        if far < nearest[0]:
            nearest = far, ((1 - share, share, 0), (0, 1 - share, share), (share, 0, 1 - share))[which]
    return nearest


# ---- What is measured ----


def spans(places, down):
    """How far a foot shifts each time it stands: its ball's places (x, y, z), and whether it is down at each."""
    shifts, span = [], []
    for place, is_down in [*zip(places, down), (None, False)]:
        if is_down and place[1] < ON_THE_GROUND:
            span.append((place[0], place[2]))
        elif span:
            edge = span[::max(1, len(span) // 60)] + span[-1:]
            shifts.append(max(math.dist(a, b) for a in edge for b in edge))
            span = []
    return shifts


def shifts_in_clips(data):
    """The same for the clips by which they are driven: the name of each, and its shifts."""
    found = {}
    for which, *_ in data.driven:
        clip = data.clips[which]
        both_feet = []
        for places in balls(data, clip):
            last, rate = len(places) - 1, clip["rate"]
            speeds = [math.dist(places[max(i - 1, 0)], places[min(i + 1, last)]) * rate / max(min(i + 1, last) - max(i - 1, 0), 1) for i in range(last + 1)]
            both_feet += spans(places, [speed < STILL for speed in speeds])
        found[clip["name"]] = both_feet
    return found


class Watched:
    """What the viewer wrote with "watch" (src/viewer.h)."""

    def __init__(self, text):
        rows = [line.split() for line in text.splitlines()]
        self.names = [row[1] for row in rows]
        self.times, self.seconds, self.x, self.z, self.turned = zip(*[(float(r[0]), *map(float, r[2:6])) for r in rows])
        self.balls = [[tuple(map(float, r[6 + 5 * side:9 + 5 * side])) for r in rows] for side in (0, 1)]
        self.down = [[r[10 + 5 * side] == "1" for r in rows] for side in (0, 1)]
        self.hips = [tuple(map(float, r[16:19])) for r in rows]
        self.cut_short = [r[19] == "1" for r in rows]

    def shifts(self):
        return [shift for side in (0, 1) for shift in spans(self.balls[side], self.down[side])]

    def worst(self):
        """The furthest shift, and around when it was and in which clip."""
        worst = (0, 0, "")
        for side in (0, 1):
            began = None
            for i, down in enumerate(self.down[side] + [False]):
                stands = down and self.balls[side][i][1] < ON_THE_GROUND
                if stands:
                    began = i if began is None else began
                    ball = self.balls[side]
                    far = math.hypot(ball[i][0] - ball[began][0], ball[i][2] - ball[began][2])
                    worst = max(worst, (far, self.times[i], f"{self.names[i].split('_Ani_')[-1]}, {'left' if side == 0 else 'right'}"))
                else:
                    began = None
        return worst

    def roughness(self):
        """By how many metres the hips were, at their roughest, off the middle between where they were a 60th of a second before and after."""
        return max(rough for _, rough in self.how_rough())

    def how_rough(self):
        h, t = self.hips, self.times
        for i in range(1, len(h) - 1):
            if t[i + 1] - t[i - 1] > 0.033 and abs(t[i + 1] - 2 * t[i] + t[i - 1]) < 0.0005:
                yield i, math.dist(h[i], [(x + y) / 2 for x, y in zip(h[i - 1], h[i + 1])])

    def roughness_apart(self):
        """The same twice: apart from where one crossing came before the mixing of another was over, and there."""
        apart, cut_short = [0.0], [0.0]
        for i, rough in self.how_rough():
            (cut_short if any(self.cut_short[i - 1:i + 2]) else apart).append(rough)
        return max(apart), max(cut_short)


# ---- Driving them ----


def row_of_keys(number, keys=120):
    """A script that presses keys as fast as fingers go and in no order, the same for the same number."""
    lot = random.Random(number)
    script, held = "press H\n", set()

    def have(wanted):
        nonlocal script, held
        for key in sorted(held - wanted):
            script += f"let go {key}\n"
        for key in sorted(wanted - held):
            script += f"hold {key}\n"
        held = wanted

    for _ in range(keys):
        way = lot.choice(["W", "A", "S", "D", "WA", "WD", "SA", "SD", "W", "S", "", ""])
        have({*way, *lot.choice([[], [], ["Shift"], ["Ctrl"]])})
        if lot.random() < 0.2:
            script += f"drag {lot.randrange(-3600, 3600) // 5} 0\n"  # by up to half way round
        script += f"watch {lot.choice([0.05, 0.1, 0.2, 0.3, 0.5, 0.8, 1.2, 2.5]) * lot.uniform(0.7, 1.3):.3f} watched.txt\n"
    have(set())
    return script + "watch 5 watched.txt\nreport end.txt\n"


def run(assets, script, who=None):
    """What is watched by that script, in which every "watch" goes to watched.txt, and the report it ends with. Without a name it is of whoever
    is there."""
    with tempfile.TemporaryDirectory(prefix="driving ") as folder:
        (pathlib.Path(folder) / "script.txt").write_text(script, encoding="utf-8")
        named = ["--character", who] if who else []
        done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--assets", assets, *named], cwd=folder, capture_output=True, text=True)
        if done.returncode:
            raise RuntimeError(done.stderr or f"the viewer ended with {done.returncode}")
        end = pathlib.Path(folder) / "end.txt"
        return Watched((pathlib.Path(folder) / "watched.txt").read_text()), end.read_text(encoding="utf-8") if end.exists() else ""


def look(assets, script, times, who=None):
    """The reports so many 60ths of a second one after the other, once that script is over."""
    return reports(assets, script + "report\nwait 0.0166667\n" * times, who)


def reports(assets, script, who=None):
    """What stands in the report at each line of the script that says only "report". Without a name it is of whoever is there."""
    lines, times = script.splitlines(), 0
    for i, line in enumerate(lines):
        if line == "report":
            lines[i], times = f"report {times}.txt", times + 1
    with tempfile.TemporaryDirectory(prefix="driving ") as folder:
        (pathlib.Path(folder) / "script.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        named = ["--character", who] if who else []
        done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--assets", assets, *named], cwd=folder, capture_output=True, text=True)
        if done.returncode:
            raise RuntimeError(done.stderr or f"the viewer ended with {done.returncode}")
        texts = [(pathlib.Path(folder) / f"{i}.txt").read_text(encoding="utf-8") for i in range(times)]
        return [dict(line.split(": ", 1) for line in text.splitlines() if ": " in line) for text in texts]


def look_all(assets, scripts, times):
    with concurrent.futures.ThreadPoolExecutor(max(1, (os.cpu_count() or 2) * 2 // 3)) as at_once:
        return list(at_once.map(lambda script: look(assets, script, times), scripts))


def run_all(assets, scripts):
    with concurrent.futures.ThreadPoolExecutor(max(1, (os.cpu_count() or 2) * 2 // 3)) as at_once:
        return list(at_once.map(lambda script: run(assets, script)[0], scripts))


def legs_alone(data, numbers=None):
    """A character's file with nothing but the legs and what moves them, which is driven just the same but quickly; with these numbers."""
    wanted = set()
    for bone in [*data.legs[0], *data.legs[1]]:
        while bone >= 0:
            wanted.add(bone)
            bone = data.bones[bone][1]
    number = {bone: i for i, bone in enumerate(sorted(wanted))}
    bones = [made_up.name(data.bones[b][0]) + struct.pack("<i10f", number.get(data.bones[b][1], -1), *data.bones[b][2]) for b in number]
    clips, driven = [], []
    for i, (which, kind, pace, poses, marks) in enumerate(data.driven):
        clip, tracks = data.clips[which], []
        for (moves, target), (at, keys) in clip["tracks"].items():
            if moves in (4, 5) or (moves < 3 and target in number):
                size = keys * 4 * (3, 4, 3, 1, 3, 4)[moves]
                tracks.append(struct.pack("<3I", moves, number.get(target, 0) if moves < 3 else 0, keys) + data.data[at:at + size])
        clips.append(made_up.clip(clip["name"], clip["use"], tracks, clip["frames"], clip["rate"], clip["length"], clip["round"], plain=f"{i}", fights=clip["fights"]))
        driven.append(made_up.driven(i, kind, pace, marks, data.states[i]))
    legs = [number[bone] for side in data.legs for bone in side]
    head = struct.pack("<12I28f", len(driven), len(data.crossings) // CROSSING, len(data.ways_out) // WAY_OUT, len(data.partners) // PARTNER, *legs, *(numbers or data.numbers))
    speck = [made_up.part("speck", *made_up.box((-0.001, 0, -0.001), (0.001, 0.002, 0.001)))]
    return made_up.character("Legs", bones=bones, parts=speck, clips=clips, driving=head + b"".join(driven) + data.crossings + data.ways_out + data.partners + made_up.NO_ENERGY)


def put(folder, character):
    """Folder as --assets has it, with that character in it."""
    (pathlib.Path(folder) / "characters").mkdir(parents=True, exist_ok=True)
    (pathlib.Path(folder) / "characters" / "legs.character").write_bytes(character)
    return folder


def mean(numbers):
    return sum(numbers) / len(numbers)


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    data = Data(file_of(sys.argv[1]))
    if not data.driven:
        sys.exit(f"{sys.argv[1]} cannot be driven.")
    in_clips = shifts_in_clips(data)
    print("In the clips alone, centimetres that a foot shifts each time it stands:")
    for name, shifts in in_clips.items():
        print(f"  {name.split('_Ani_')[-1]:<28}" + " ".join(f"{100 * shift:4.1f}" for shift in shifts))
    every = [shift for shifts in in_clips.values() for shift in shifts]
    print(f"  at most {100 * max(every):.1f}, on average {100 * mean(every):.2f}")
    rows = int(sys.argv[2]) if len(sys.argv) == 3 else 24
    with tempfile.TemporaryDirectory(prefix="driving ") as folder:
        put(folder, legs_alone(data))
        found = run_all(folder, [row_of_keys(number) for number in range(rows)])
    print("Driven by rows of random keys:")
    for number, watched in enumerate(found):
        shifts = watched.shifts()
        far, when, where = watched.worst()
        apart, cut_short = watched.roughness_apart()
        print(f"  row {number:<3} {len(shifts):4} times: at most {100 * max(shifts):4.1f} cm, on average {100 * mean(shifts):.2f}; "
              f"hips {1000 * apart:.1f} mm rough, {1000 * cut_short:.1f} where a mixing was cut short; the furthest at {when:.1f} s, {where}")
    every = [shift for watched in found for shift in watched.shifts()]
    print(f"  at most {100 * max(every):.1f} cm, on average {100 * mean(every):.2f}, of {len(every)} times")


if __name__ == "__main__":
    main()
