"""Reads how somebody stands in space from where her joints are in the picture of one camera, for a phrase of a dance at once.

    studio = poses.Studio.read("the studio's camera.json")
    body = poses.Body(movement.Figure("assets/characters/Sunna.character"), large=1.06)
    reading = poses.read(studio, body, marks, stands=stands, stays=stays)
    reading.places[beat, poses.AT["L Hand"]], reading.ways()[beat, poses.limb("L forearm")], reading.doubts

Marks are pixels, one for each beat and each of JOINTS, and nan where a joint is not seen. One camera does not say how far away something is. That follows from how long each limb is, which leaves two
answers for each: its far end is nearer to the camera, or further away. What settles it:

    how she can bend     a pose that is far from all in her own clips is unlikely (Body)
    the floor            a foot that stands is on it, stays where it is to the next beat, and nothing is below it (stands, stays)
    the mirror           what is seen there is seen from a second side (reflected)
    from beat to beat    a limb goes no further than it needs to
    who looks at it      says for a limb whether it comes nearer or goes away (told)

All beats are solved at once: for each many poses are settled by least squares, the best way through all beats is taken, and that is settled once more as a whole. Where the other answer for a limb would do
almost as well, the limb is named with both (Doubt): somebody has to look at the picture, and what they say goes in with the next reading. No model from elsewhere is used, only the lengths and the clips of the figure (docs/adr/0009-we-make-moves-of-our-own.md).
"""

import copy
import dataclasses
import json
import pathlib
import re

import numpy as np
from scipy.spatial import cKDTree

import mmd_motion as mmd
from movement import Wrong, shortest

JOINTS = [f"{x} {bone}" for bone in ("Thigh", "Calf", "Foot", "Toe0", "UpperArm", "Forearm", "Hand", "Finger2") for x in "LR"] + ["Neck", "Head", "Nose"]
AT = {joint: i for i, joint in enumerate(JOINTS)}
NOSE = np.array([0, 0.06, 0.13])  # where the tip of her nose is from the joint of her head, as she is built, for a leg that is one long. It has no bone of its own
LIMBS = {"hips": ("L Thigh", "R Thigh"), "trunk": ("hips", "Neck"), "shoulders": ("L UpperArm", "R UpperArm"), "neck": ("Neck", "Head"), "head": ("Head", "Nose")}
LIMBS |= {f"{x} {limb}": (f"{x} {a}", f"{x} {b}") for x in "LR" for limb, a, b in (("thigh", "Thigh", "Calf"), ("shin", "Calf", "Foot"), ("foot", "Foot", "Toe0"),
                                                                                    ("upper arm", "UpperArm", "Forearm"), ("forearm", "Forearm", "Hand"), ("hand", "Hand", "Finger2"))}
HIPS, TRUNK, SHOULDERS, NECK, HEAD = range(5)
TIES = [ends for ends in LIMBS.values() if ends[0] != "hips"] + [("Neck", "L UpperArm"), ("Neck", "R UpperArm"), ("Neck", "L Thigh"), ("Neck", "R Thigh")]  # what is about as long whatever she does

PIXELS = 4.0          # by so much a mark is thought to be off
FLOOR = 0.01          # metres: so exactly a foot that stands is on it,
STAYS = 0.015         # and so exactly it stays there
STIFF = 0.004, 0.01   # metres, and of its length: by so much a bone is thought to be another length than it is said to be
ALIKE, FAR = 0.35, 4.0  # how far a pose may be from one in her clips (1 is 60 degrees for one limb), and how much is held against it at the most
GOES = dict(zip(LIMBS, (0.6, 0.4, 0.6, 0.6, 0.8, *(0.6, 0.8, 0.8, 1.0, 1.2, 1.4) * 2)))  # how far a limb goes from one beat to the next, in the same measure
SURE = 3.0            # by so much the other answer is worse: 20 to 1
LEAST = 0.2           # of its length: so deep a limb is taken to go, when both answers are tried or somebody has seen which one it is,
TOLD = 0.05           # and so exactly that is kept to
EITHER = np.array([[(c >> k & 1) * 2 - 1 for k in range(3)] for c in range(8)], float)  # all ways that three limbs can come nearer (-1) or go away (1)


def limb(name):
    return list(LIMBS).index(name)


def _spans():
    """How the way along each limb comes from the places of the joints."""
    rows = np.zeros((len(LIMBS), len(JOINTS)))
    for row, (a, b) in zip(rows, LIMBS.values()):
        row[AT[b]] += 1
        for joint in ("L Thigh", "R Thigh") if a == "hips" else (a,):
            row[AT[joint]] -= 0.5 if a == "hips" else 1
    return rows


SPANS = _spans()


def ways_of(places):
    """Which way each limb goes, one long."""
    return mmd.unit(SPANS @ places)


def joints(moving, rows=slice(None)):
    """Where JOINTS are in these frames of a movement."""
    her = moving.her
    at, rounds = moving.world(rows, [her.at[joint] for joint in JOINTS[:-1]])
    head = her.at["Head"]
    turned = mmd.both(rounds[head], mmd.back(mmd.unit(her.built_turn[head]))[None])
    nose = at[head] + mmd.turned(turned, np.tile(NOSE * her.long[0], (len(turned), 1)))
    return np.stack([*(at[her.at[joint]] for joint in JOINTS[:-1]), nose], 1)


class Studio:
    """The camera of a video and the mirror beside it. In the room x is to the right of the picture, y is up from the floor and z goes away from the camera, which is over 0, 0; all in metres."""

    def __init__(self, said):
        if not isinstance(said, dict):
            raise Wrong("There is nothing said of one.")
        self.said = said
        try:
            focal, middle, self.size, high = said["focal"], said["middle"], said["size"], said["height"]
            pitch, roll, along, left = *np.radians([said["pitch"], said["roll"], said["mirror"]["along"]]), said["mirror"]["left"]
        except KeyError as missing:
            raise Wrong(f"The studio has no {missing.args[0]}.") from None
        self.eye = np.array([0, high, 0.0])
        nod = np.array([[1, 0, 0], [0, np.cos(pitch), -np.sin(pitch)], [0, np.sin(pitch), np.cos(pitch)]])
        lean = np.array([[np.cos(roll), np.sin(roll), 0], [-np.sin(roll), np.cos(roll), 0], [0, 0, 1]])
        self.focal, self.turn = focal, lean @ nod @ np.diag([1, -1, 1])  # y of a picture goes down
        self.lens = np.array([[focal, 0, middle[0]], [0, focal, middle[1]], [0, 0, 1.0]])
        self.itself = self.lens @ np.column_stack([self.turn, -self.turn @ self.eye])
        behind = np.array([-np.cos(along), 0, np.sin(along)])
        self.mirror = np.eye(4)
        self.mirror[:3, :3] -= 2 * np.outer(behind, behind)
        self.mirror[:3, 3] = 2 * left * behind
        self.reflected = self.itself @ self.mirror

    def moved(self, way):
        """The same studio with its camera pushed so far, in metres to the right, up and away; it looks the same way."""
        return self._from(self.eye + way)

    def _from(self, eye):
        other = copy.copy(self)
        other.eye = eye
        other.itself = self.lens @ np.concatenate([np.broadcast_to(self.turn, (*eye.shape[:-1], 3, 3)), -(eye @ self.turn.T)[..., None]], -1)
        other.reflected = other.itself @ self.mirror
        return other

    @classmethod
    def by_beat(cls, studios):
        """One for many beats, each with a camera of its own. They differ by where the camera is alone."""
        first = studios[0]
        if any(np.abs(one.lens - first.lens).max() > 1e-9 or np.abs(one.turn - first.turn).max() > 1e-9 or np.abs(one.mirror - first.mirror).max() > 1e-9 for one in studios):
            raise Wrong("The cameras of a phrase are to have the same lens, look the same way and have the same mirror.")
        return first._from(np.array([one.eye for one in studios]))

    def at(self, beats):
        """What it is at these beats, if each has a camera of its own."""
        return self if self.eye.ndim == 1 else self._from(self.eye[beats])

    def eyes(self, places):
        """Where the camera is, for places that are given by beat first."""
        return self.eye if self.eye.ndim == 1 else self.eye.reshape(len(places), *[1] * (places.ndim - 2), 3)

    @classmethod
    def read(cls, path):
        """Its file: focal, middle [x, y] and size [width, height] in pixels; height over the floor; pitch, less than 0 as it looks up, and roll in degrees; mirror {left: how far, along: how many degrees it goes to the right}."""
        try:
            return cls(json.loads(pathlib.Path(path).read_text(encoding="utf-8")))
        except (OSError, ValueError, Wrong) as wrong:
            raise Wrong(f"{path} says of no studio: {wrong}") from None

    def see(self, places, mirrored=False):
        """Where in the picture these places are, or where they are seen in the mirror."""
        camera = self.reflected if mirrored else self.itself
        seen = places @ camera[:, :3].T + camera[:, 3]
        return seen[..., :2] / seen[..., 2:]

    def ways(self, marks):
        """Which way from the camera something lies that is there in the picture; each way goes one metre deep."""
        return np.concatenate([marks, np.ones((*marks.shape[:-1], 1))], -1) @ np.linalg.inv(self.lens @ self.turn).T

    def deep(self, places):
        """How many metres deep something is in the picture."""
        return (places - self.eyes(places)) @ self.turn[2]

    def on_the_floor(self, marks, high=0.0):
        """Where something is that is seen there and is so high over the floor."""
        ways = self.ways(marks)
        eyes = self.eyes(ways)
        return eyes + ways * ((high - eyes[..., 1]) / ways[..., 1])[..., None]


# The parts of the body of which her clips say how they go together: from which frame they are seen, the pelvis' (0) or the chest's (1), which limbs, how much each counts, and whether left is seen as right.
_LEG, _ARM = ("thigh", "shin", "foot"), ("upper arm", "forearm", "hand")
PARTS = [(0, [limb(f"{x} {name}") for name in _LEG], np.array([1, 1, 0.8]), x == "L") for x in "LR"] + [(1, [limb(f"{x} {name}") for name in _ARM], np.array([1, 1, 0.6]), x == "L") for x in "LR"]
PARTS += [(1, [NECK, HEAD], np.array([0.7, 0.7]), False), (0, [SHOULDERS], np.array([1.0]), False)]
KINDS = 0, 0, 1, 1, 2, 3  # which of them have the same clips to go by


def _seen_from(ways):
    """Right, up and ahead of pelvis and chest: what is across, and up along the trunk."""
    frames = []
    for across in (HIPS, SHOULDERS):
        right = ways[..., across, :]
        up = mmd.unit(ways[..., TRUNK, :] - np.sum(ways[..., TRUNK, :] * right, -1, keepdims=True) * right)
        frames.append(np.stack([right, up, np.cross(right, up)], -2))
    return frames


def _said_of(ways, frames):
    """Each part of a pose in numbers, as the pelvis or the chest sees it; the shoulders with how the pelvis leans."""
    said = []
    for which, limbs, counts, left in PARTS:
        those = np.einsum("...ij,...lj->...li", frames[which], ways[..., limbs, :]) * counts[:, None]
        said.append((those * ([-1, 1, 1] if left else [1, 1, 1])).reshape(*ways.shape[:-2], -1))
    said[-1] = np.concatenate([said[-1], frames[0][..., 1]], -1)
    return said


def rays_to(studio, places):
    """Which way from the camera the middle of each limb is seen."""
    return mmd.unit(np.abs(SPANS) @ places / 2 - studio.eyes(places))


def deep_of(studio, places):
    """How much further from the camera the far end of each limb is than its near one, for a limb that is one long: less than 0 is nearer."""
    return np.sum(ways_of(places) * rays_to(studio, places), -1)


class Body:
    """How long her limbs are, and in which poses her own clips have her. Large: how many times as large as she is built. Leave_out: a pattern for the clips that are not to be learnt from."""

    def __init__(self, her, large=1.0, leave_out="Danc|Together"):
        names = [name for name in dict.fromkeys(clip["name"] for clip in her.data.clips if clip["frames"]) if not re.search(leave_out, name)]
        if not names:
            raise Wrong(f"{her.path} has no clips to learn from how she can bend.")
        there = np.concatenate([joints(her.clip(name), slice(None, None, 10)) for name in names]) * large
        self.ball = float(np.median(joints(her.stands())[:, [AT["L Toe0"], AT["R Toe0"]], 1])) * large
        self.long = np.linalg.norm(SPANS @ there, axis=-1).mean(0)
        self.ties = np.array([[AT[a], AT[b]] for a, b in TIES])
        far = np.linalg.norm(there[:, self.ties[:, 0]] - there[:, self.ties[:, 1]], axis=-1)
        self.tied, self.gives = far.mean(0), far.std(0) + STIFF[0] + STIFF[1] * far.mean(0)
        ways = ways_of(there)
        said = _said_of(ways, _seen_from(ways))
        same = lambda one, turned: np.concatenate([one, one * turned])  # she can do to the other side what she does to one
        pools = [np.concatenate(said[:2]), np.concatenate(said[2:4]), same(said[4], [-1, 1, 1] * 2), same(said[5], [1, -1, -1, -1, 1, 1])]
        self.examples = [cKDTree(pool[np.unique(np.round(pool / 0.15), axis=0, return_index=True)[1]]) for pool in pools]

    def measured(self, long):
        """The same with other lengths, in metres, by the names of LIMBS or without L and R for both sides: she bends as she does, and is built like a dancer who was measured."""
        other = copy.copy(self)
        other.long, other.tied, other.gives = self.long.copy(), self.tied.copy(), self.gives.copy()
        for name, metres in long.items():
            those = [k for k, limb in enumerate(LIMBS) if name in (limb, limb[2:])]
            if not those:
                raise Wrong(f"There is no limb {name} that could be measured.")
            other.long[those] = metres
        for k, (a, b) in enumerate(TIES):
            if (a, b) in LIMBS.values():
                other.tied[k] = other.long[list(LIMBS.values()).index((a, b))]
            else:  # from the neck to a hip or a shoulder
                wide, was = (HIPS, self.long[TRUNK]) if "Thigh" in b else (SHOULDERS, 0)
                along = np.sqrt(max(self.tied[k] ** 2 - (self.long[wide] / 2) ** 2, 0))
                other.tied[k] = np.hypot(along * (other.long[TRUNK] / was if was else 1), other.long[wide] / 2)
        return other

    def likely(self, ways):
        """How much is held against each part of these poses, and which way her clips would rather have each limb, and how much that counts."""
        frames = _seen_from(ways)
        against, rather, counts = [], np.zeros_like(ways), np.zeros(ways.shape[:-1])
        for (which, limbs, weights, left), kind, said in zip(PARTS, KINDS, _said_of(ways, frames)):
            far, i = self.examples[kind].query(said)
            against.append(np.minimum(far ** 2 / (2 * ALIKE ** 2), FAR))
            those = self.examples[kind].data[i][..., :3 * len(limbs)].reshape(*said.shape[:-1], len(limbs), 3) / weights[:, None] * ([-1, 1, 1] if left else [1, 1, 1])
            rather[..., limbs, :] = np.einsum("...ji,...lj->...li", frames[which], those)
            counts[..., limbs] = weights / ALIKE * (far ** 2 / (2 * ALIKE ** 2) < FAR)[..., None]
        # The last part is the shoulders and which way is up, both as the pelvis sees them. So the pelvis can be what gives way: hips and trunk are turned until it sees them as it does in the clip.
        near = self.examples[KINDS[-1]].data[i]
        for row, a, b in ((HIPS, said[..., :3], near[..., :3]), (TRUNK, said[..., 3:], near[..., 3:])):
            back = mmd.turned(mmd.back(shortest(a, b)), np.einsum("...ij,...j->...i", frames[0], ways[..., row, :]))
            rather[..., row, :], counts[..., row] = np.einsum("...ji,...j->...i", frames[0], back), counts[..., SHOULDERS]
        return np.stack(against, -1), rather, counts


@dataclasses.dataclass
class Doubt:
    """A limb of which the marks do not say whether its far end is nearer to the camera or further away, and both ways it can go, one long. Across: it lies across the view, where a few pixels are many degrees.
    By how much the one taken is better than the other: 0 is not at all, and from SURE on it is no doubt."""
    beat: int
    limb: str
    nearer: np.ndarray
    further: np.ndarray
    across: bool
    better: float


@dataclasses.dataclass
class Reading:
    """Where each of JOINTS is at each beat, in metres in the studio, and of which limbs that is not sure."""
    places: np.ndarray
    doubts: list

    def ways(self):
        return ways_of(self.places)


def _square(matrix):
    """The same matrix by joint and joint with three numbers each way, as rows and columns."""
    return matrix.transpose(0, 1, 3, 2, 4).reshape(len(matrix), 3 * matrix.shape[1], -1)


class _Phrase:
    """All that is known of a phrase, and how badly poses go with it."""

    def __init__(self, studio, body, marks, reflected, stands, stays, told, every):
        self.studio, self.body, self.stands, self.stays, self.told = studio, body, stands, stays, told
        self.seen = [(camera, np.nan_to_num(those), ~np.isnan(those[..., 0])) for camera, those in ((studio.itself, marks), (studio.reflected, reflected)) if those is not None]
        self.balls = [AT["L Toe0"], AT["R Toe0"]]
        self.goes = np.array(list(GOES.values())) * every
        self.outer = np.einsum("la,lb->lab", SPANS, SPANS)

    def terms(self, places, beats, rather, counts):
        """For many poses, each of one beat: how badly they go with the marks, the lengths, the floor and what somebody has seen, with what would lessen that (the matrix and the right side of the least squares)."""
        many, n = len(places), len(JOINTS)
        matrix, side, bad = np.zeros((many, n, n, 3, 3)), np.zeros((many, n, 3)), np.zeros(many)
        each = np.arange(n)
        for camera, marks, there in self.seen:
            camera = camera if camera.ndim == 2 else camera[beats]
            seen = places @ np.swapaxes(camera[..., :3], -1, -2) + camera[..., None, :, 3]
            deep = np.maximum(seen[..., 2:], 0.1)
            at = seen[..., :2] / deep
            slope = (camera[..., None, :2, :3] - at[..., None] * camera[..., None, 2:, :3]) / deep[..., None] / PIXELS * there[beats][..., None, None]
            off = (marks[beats] - at) / PIXELS * there[beats][..., None]
            matrix[:, each, each] += np.einsum("bjka,bjkc->bjac", slope, slope)
            side += np.einsum("bjka,bjk->bja", slope, off)
            bad += np.sum(off ** 2, (1, 2)) / 2
        a, b = self.body.ties.T
        way = places[:, b] - places[:, a]
        far = np.maximum(np.linalg.norm(way, axis=-1), 1e-6)
        way /= far[..., None]
        off = (self.body.tied - far) / self.body.gives
        square, pull = np.einsum("bti,btj->btij", way, way) / self.body.gives[:, None, None] ** 2, way * (off / self.body.gives)[..., None]
        bad += np.sum(off ** 2, 1) / 2
        for k, (i, j) in enumerate(self.body.ties):
            matrix[:, i, i] += square[:, k]
            matrix[:, j, j] += square[:, k]
            matrix[:, i, j] -= square[:, k]
            matrix[:, j, i] -= square[:, k]
            side[:, i] -= pull[:, k]
            side[:, j] += pull[:, k]
        if self.stands is not None:
            under = np.maximum(self.body.ball - FLOOR - places[..., 1], 0)
            under[:, self.balls] = np.where(self.stands[beats], self.body.ball - places[:, self.balls, 1], under[:, self.balls])
            holds = under > 0
            holds[:, self.balls] |= self.stands[beats]
            matrix[:, each, each, 1, 1] += holds / FLOOR ** 2
            side[..., 1] += under / FLOOR ** 2
            bad += np.sum((under / FLOOR) ** 2, 1) / 2
        if self.told is not None:
            told, rays = self.told[beats], rays_to(self.studio.at(beats), places)
            lacks = np.where(told != 0, np.maximum(LEAST - np.sum(SPANS @ places * rays, -1) / self.body.long * told, 0), 0) / TOLD
            bad += np.sum(lacks ** 2, 1) / 2
            for k in np.flatnonzero(lacks.any(0)):
                slope = rays[:, k] * (told[:, k] * (lacks[:, k] > 0) / self.body.long[k] / TOLD)[:, None]
                square, those = np.einsum("bi,bj->bij", slope, slope), np.flatnonzero(SPANS[k])
                for i in those:
                    side[:, i] += SPANS[k, i] * slope * lacks[:, k, None]
                    for j in those:
                        matrix[:, i, j] += SPANS[k, i] * SPANS[k, j] * square
        if rather is not None:
            counts = counts / self.body.long
            springs = np.einsum("bl,lac->bac", counts ** 2, self.outer)
            matrix += springs[..., None, None] * np.eye(3)
            side += np.einsum("la,bli->bai", SPANS, (rather * self.body.long[:, None] - SPANS @ places) * counts[..., None] ** 2)
        return matrix, side, bad

    def settled(self, places, beats, rounds):
        """Each of these poses, moved to where it goes best with what is known of its beat, and how badly it still goes."""
        n = len(JOINTS)
        for step in range(rounds):
            if step % 2 == 0:
                _, rather, counts = self.body.likely(ways_of(places))
            matrix, side, _ = self.terms(places, beats, rather, counts)
            whole = _square(matrix) + np.eye(3 * n)
            places = places + np.clip(np.linalg.solve(whole, side.reshape(len(places), 3 * n, 1)).reshape(places.shape), -0.25, 0.25)
        return places, self.terms(places, beats, None, None)[2] + self.body.likely(ways_of(places))[0].sum(-1)

    def settled_together(self, places, rounds=12):
        """The whole phrase at once: with what goes from beat to beat."""
        beats, n = np.arange(len(places)), len(JOINTS)
        steps = SPANS / (self.body.long * self.goes)[:, None]
        links = np.kron(steps.T @ steps, np.eye(3))
        for step in range(rounds):
            if step % 3 == 0:
                _, rather, counts = self.body.likely(ways_of(places))
            matrix, side, _ = self.terms(places, beats, rather, counts)
            matrix, side = _square(matrix) + np.eye(3 * n) * 0.1, side.reshape(len(places), 3 * n)
            between = []
            for f in beats[:-1]:
                link = links.copy()
                if self.stays is not None:
                    held = np.zeros(n)
                    held[self.balls] = self.stays[f] / STAYS ** 2
                    link += np.kron(np.diag(held), np.eye(3))
                pull = link @ (places[f + 1] - places[f]).ravel()
                side[f] += pull
                side[f + 1] -= pull
                matrix[f] += link
                matrix[f + 1] += link
                between.append(link)
            # Each beat hangs only on those beside it: what it says of the next one is handed on, and at the end all is taken back.
            handed = []
            for f in beats[:-1]:
                handed.append(np.linalg.solve(matrix[f], np.column_stack([between[f], side[f]])))
                matrix[f + 1] -= between[f] @ handed[f][:, :-1]
                side[f + 1] += between[f] @ handed[f][:, -1]
            goes = [np.linalg.solve(matrix[-1], side[-1])]
            for link in reversed(handed):
                goes.append(link[:, -1] + link[:, :-1] @ goes[-1])
            places = places + np.clip(np.array(goes[::-1]).reshape(places.shape), -0.25, 0.25)
        return places

    def begun(self):
        """For each beat all joints as deep as she is, where they are marked; one that is not is put where it could be."""
        marks, there = self.seen[0][1:]
        out = []
        for f in range(len(marks)):
            if there[f].sum() < 6:
                raise Wrong(f"At beat {f} only {there[f].sum()} joints are marked, which is too few.")
            deep = None
            if self.stands is not None:
                down = [ball for k, ball in enumerate(self.balls) if self.stands[f, k] and there[f, ball]]
                if down:
                    here = self.studio.at(f)
                    deep = np.mean(here.deep(here.on_the_floor(marks[f, down], self.body.ball)))
            if deep is None:  # no limb looks longer than it is
                (a, b), long = self.body.ties.T, self.body.tied
                both = there[f, a] & there[f, b] & (long > 0.25 * self.body.long[TRUNK])
                deep = np.min(self.studio.focal * long[both] / np.linalg.norm(marks[f, a[both]] - marks[f, b[both]], axis=-1)) if both.any() else 3.0
            here = self.studio.at(f).eye + self.studio.ways(marks[f]) * deep
            out.append(self._filled(here, there[f].copy()))
        return np.array(out)

    def _filled(self, here, there):
        long = dict(zip(LIMBS, self.body.long))

        def put(joint, place):
            if not there[AT[joint]]:
                here[AT[joint]], there[AT[joint]] = place, True
        known = lambda *names: [here[AT[name]] for name in names if there[AT[name]]]
        down = np.array([0, -1.0, 0])
        put("Neck", np.mean(known("L UpperArm", "R UpperArm", "Head") or known(*JOINTS), 0))
        across = mmd.unit(here[AT["R UpperArm"]] - here[AT["L UpperArm"]]) if there[AT["L UpperArm"]] and there[AT["R UpperArm"]] else np.array([-1.0, 0, 0])
        for name, wide, middle in (("UpperArm", long["shoulders"], here[AT["Neck"]]), ("Thigh", long["hips"], here[AT["Neck"]] + down * long["trunk"])):
            for x, side in (("L", -0.5), ("R", 0.5)):
                put(f"{x} {name}", middle + across * wide * side)
        put("Head", here[AT["Neck"]] - down * 0.15 * long["trunk"])
        put("Nose", here[AT["Head"]])
        for x in "LR":
            if not there[AT[f"{x} Calf"]] and there[AT[f"{x} Foot"]]:
                put(f"{x} Calf", (here[AT[f"{x} Thigh"]] + here[AT[f"{x} Foot"]]) / 2)
            for name in ("thigh", "shin", "foot", "upper arm", "forearm", "hand"):
                a, b = LIMBS[f"{x} {name}"]
                put(b, here[AT[a]] + down * long[f"{x} {name}"])
        return here

    def chained(self, base, signs):
        """These poses with each limb as long as it is, and its far end nearer (-1) or further away (1) as it is told."""
        ways, ray = SPANS @ base, rays_to(self.studio, base)
        across = ways - np.sum(ways * ray, -1, keepdims=True) * ray
        wide, long = np.linalg.norm(across, axis=-1, keepdims=True), self.body.long[:, None]
        ways = across * np.minimum(1, long / np.maximum(wide, 1e-6)) + ray * signs[..., None] * np.sqrt(np.maximum(long ** 2 - wide ** 2, (LEAST * long) ** 2))
        out = np.empty_like(base)
        hips = (base[..., AT["L Thigh"], :] + base[..., AT["R Thigh"], :]) / 2
        neck = hips + ways[..., TRUNK, :]
        shoulders = neck + (base[..., AT["L UpperArm"], :] + base[..., AT["R UpperArm"], :]) / 2 - base[..., AT["Neck"], :]
        for x, side in (("L", -0.5), ("R", 0.5)):
            out[..., AT[f"{x} Thigh"], :], out[..., AT[f"{x} UpperArm"], :] = hips + side * ways[..., HIPS, :], shoulders + side * ways[..., SHOULDERS, :]
        out[..., AT["Neck"], :], out[..., AT["Head"], :] = neck, neck + base[..., AT["Head"], :] - base[..., AT["Neck"], :]
        for k, (a, b) in enumerate(LIMBS.values()):
            if k > SHOULDERS:
                out[..., AT[b], :] = out[..., AT[a], :] + ways[..., k, :]
        return out

    def tried(self, base):
        """For each beat a list of which limbs come nearer and which go away: for each way to have hips, trunk and shoulders the best for legs, arms and head, and each other way for one of them.
        Fewer would do for the best pose, but then many a limb is thought to be sure that is not: the other answer for it was never tried."""
        signs = np.zeros((len(base), len(EITHER), len(EITHER), len(LIMBS)))
        signs[..., :3] = EITHER[:, None]
        for _, limbs, _, _ in PARTS[:5]:
            signs[..., limbs] = EITHER[:, :len(limbs)]
        there = self.chained(np.broadcast_to(base[:, None, None], (*signs.shape[:3], *base.shape[1:])), signs)
        against, _, _ = self.body.likely(ways_of(there))
        if self.stands is not None:
            for k, ball in enumerate(self.balls):  # a leg that leads to the floor
                off = there[..., ball, 1] - self.body.ball
                against[..., k] += np.where(self.stands[:, None, None, k], np.minimum(np.abs(off), 0.4), np.maximum(-off, 0)) / 0.1
        first, choices = signs[:, :, 0].copy(), []
        for part, (_, limbs, _, _) in enumerate(PARTS[:5]):
            order = np.argsort(against[:, :, :2 ** len(limbs), part], -1)
            choices.append(np.take_along_axis(signs[..., limbs], order[..., None], 2))
            first[..., limbs] = choices[-1][:, :, 0]
        rows = [first]
        for (_, limbs, _, _), choice in zip(PARTS[:5], choices):
            for c in range(1, choice.shape[2]):
                rows.append(first.copy())
                rows[-1][..., limbs] = choice[:, :, c]
        return np.stack(rows, 2).reshape(len(base), -1, len(LIMBS))

    def best_way(self, base, signs, rounds):
        """Through all beats: the best pose for each, and for each pose that was tried how badly the whole phrase goes with it in the best case."""
        beats, many = signs.shape[:2]
        those = self.chained(np.broadcast_to(base[:, None], (beats, many, *base.shape[1:])), signs)
        there, bad = np.empty_like(those), np.empty((beats, many))
        for f in range(beats):
            there[f], bad[f] = self.settled(those[f], np.full(many, f), rounds)
        ways = ways_of(there)
        marks = (ways / self.goes[:, None] / np.sqrt(2)).reshape(beats, many, -1)
        steps = []
        for f in range(beats - 1):
            one, other = marks[f], marks[f + 1]
            if self.stays is not None and self.stays[f].any():
                held = [ball for ball, stays in zip(self.balls, self.stays[f]) if stays]
                one, other = (np.concatenate([those, there[g][:, held].reshape(many, -1) / (4 * STAYS)], 1) for those, g in ((one, f), (other, f + 1)))
            steps.append(np.sum(one ** 2, 1)[:, None] + np.sum(other ** 2, 1)[None] - 2 * one @ other.T)
        ahead, behind = np.zeros((beats, many)), np.zeros((beats, many))
        for f in range(1, beats):
            ahead[f] = np.min(steps[f - 1] + (ahead[f - 1] + bad[f - 1])[:, None], 0)
        for f in range(beats - 2, -1, -1):
            behind[f] = np.min(steps[f] + (behind[f + 1] + bad[f + 1])[None], 1)
        whole = ahead + bad + behind
        path = [int(np.argmin(whole[0]))]
        for f in range(1, beats):
            path.append(int(np.argmin(steps[f - 1][path[-1]] + bad[f] + behind[f])))
        return there, ways, whole, np.array(path)

    def doubts(self, places, tried, ways, whole):
        """Of which limbs it is not sure whether they come nearer or go away. Tried: other poses for each beat, with the ways of their limbs and how badly the whole phrase goes with each."""
        beats, taken = np.arange(len(places)), ways_of(places)
        deep, rays, others = deep_of(self.studio, places), rays_to(self.studio, places), deep_of(self.studio, tried)
        # How well the marks, the lengths and the floor say how deep a limb goes. For one across the view its length says next to nothing: then it is as far as nobody would see it in the picture.
        matrix, n = self.terms(places, beats, None, None)[0], len(JOINTS)
        known = np.linalg.inv(_square(matrix) + np.eye(3 * n))
        along = (SPANS[..., None] * rays[:, :, None] / self.body.long[:, None, None]).reshape(len(places), len(LIMBS), 3 * n)
        spread = np.sqrt(np.einsum("fla,fab,flb->fl", along, known, along))
        unseen = np.sqrt(2) * PIXELS * self.studio.deep(places[:, AT["Neck"]])[:, None] / self.studio.focal / self.body.long
        spread = np.minimum(spread, np.sqrt(1 - np.maximum(1 - unseen, 0) ** 2))
        found = []
        for f in beats:
            for k, name in enumerate(LIMBS):
                if self.told is not None and self.told[f, k] * deep[f, k] > 0:
                    continue
                if abs(deep[f, k]) < spread[f, k]:
                    across, much = mmd.unit(taken[f, k] - deep[f, k] * rays[f, k]), min(spread[f, k], 1)
                    found.append(Doubt(int(f), name, *(across * np.sqrt(1 - much ** 2) + rays[f, k] * much * side for side in (-1, 1)), True, 0.0))
                    continue
                other = others[f, :, k] * deep[f, k] <= 0
                if other.any():
                    i = np.where(other, whole[f], np.inf).argmin()
                    better = whole[f, i] - np.where(other, np.inf, whole[f]).min()
                    if better < SURE:
                        both = taken[f, k], ways[f, i, k]
                        found.append(Doubt(int(f), name, *(both if deep[f, k] < 0 else both[::-1]), False, float(max(better, 0))))
        return found


def read(studio, body, marks, reflected=None, stands=None, stays=None, told=None, every=1.0):
    """How she stands at each beat of a phrase. Marks: pixels, by beat and joint, nan where there is none. Reflected: the same as seen in the mirror, each under the name of her own joint. Stands: by beat whether the
    balls of her left and right foot are on the floor. Stays: whether each is still in that place at the next beat. Without stands nothing is known of a floor. Told: by beat and limb what somebody has seen
    in the picture: -1 that its far end comes nearer to the camera, 1 that it goes away, 0 nothing. Every: how many beats it is from one of the marks to the next, 0.5 for half a beat. Studio: one, or a list with one for each beat, where the camera was pushed."""
    marks = np.array(marks, float)
    if marks.ndim != 3 or marks.shape[1:] != (len(JOINTS), 2):
        raise Wrong(f"The marks are to be of {len(JOINTS)} joints at each beat, and are {marks.shape}.")
    if told is not None and np.shape(told) != (len(marks), len(LIMBS)):
        raise Wrong(f"What is told is to be of {len(LIMBS)} limbs at each of the {len(marks)} beats, and is {np.shape(told)}.")
    if not isinstance(studio, Studio):
        if len(studio) != len(marks):
            raise Wrong(f"There are {len(studio)} cameras for {len(marks)} beats.")
        studio = Studio.by_beat(studio)
    phrase = _Phrase(studio, body, marks, None if reflected is None else np.array(reflected, float), stands, stays, told, every)
    base, beats = phrase.begun(), np.arange(len(marks))
    for rounds in (3, 5):  # the second time around the best of the first
        there, ways, whole, path = phrase.best_way(base, phrase.tried(base), rounds)
        base = there[beats, path]
    places = phrase.settled_together(base)
    return Reading(places, phrase.doubts(places, there, ways, whole))
