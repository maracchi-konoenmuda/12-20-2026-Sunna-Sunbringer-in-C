"""What a movement is, for all tools of the dance: how somebody's body and eyes go, frame by frame, wherever that comes from (GLOSSARY.md).

    her = movement.Figure("assets/characters/Sunna.character")
    dance = her.clip("MainCity_Stand_Dancing01_Loop")    a clip of the game
    dance = movement.read("build/trio/C.motion", her)    or a movement file, as tools/trio_dance.py writes it; those are all on Sunna's figure
    at, rounds = dance.world()                           where each bone is in the world and how it is turned, by its number: at[her.at["L Hand"]]
    dance.part(0, 600).write("ten seconds.motion")

A bone has the same name whoever has it (name_of), and L is always her own left. Places are in metres and turns are (x, y, z, w). As she is built she looks along z, at the audience; y is up, and x is to her right.

A movement file: "MOTION01", how many frames, how many a second, how many bones and shapes; of each bone its name in full (64 letters), and in each frame where it is and how it is turned as its parent sees
it (7 numbers); of each shape of the face its name and how much of it there is. The face is no part of a movement, but goes along with it here, so that it is cut and joined at the same frames.
"""

import dataclasses
import pathlib
import re
import struct

import numpy as np

import measure_driving as measured
import mmd_motion as mmd

ROOT = "Bip"           # what the bone is called that carries all others of her body, at her hips
ENDING = ".motion"
STANDS = "MainCity_Idle_Loop", "MC_Idle_Loop"  # how the names of the clips end in which somebody stands in town


class Wrong(Exception):
    """Something asked for is not there, in words for whoever asked."""


def name_of(bone):
    """What a bone is called whoever has it: L Thigh for Bip001 L Thigh and for Bip002 L Thigh, and Skn_L_Eye for Skn_Wis_L_Eye."""
    return re.sub("^Skn_(?:Cpl|Wis)_", "Skn_", re.sub("^Bip[0-9]+(?: |$)", "", bone)) or ROOT


def to_the_left(way):
    """Which way over the floor (x and z) is to the left of whoever goes that way."""
    return np.stack([-way[..., 1], way[..., 0]], -1)


def shortest(a, b):
    """The turn that has one way go over into another."""
    a, b = mmd.unit(a), mmd.unit(b)
    return mmd.unit(np.concatenate([np.cross(a, b), 1 + np.sum(a * b, -1, keepdims=True)], -1))


class Figure:
    """Somebody's bones: what each is called, on which it hangs and how it was built, by its number. The file of an outfit is read with that of the default one."""

    def __init__(self, path, outfit=None):
        self.path, self.data = outfit or path, measured.Data(path)
        if outfit:
            self.data = measured.Data(outfit, self.data)
        self.bones = [(name_of(name), parent, np.array(built)) for name, parent, built in self.data.bones]
        self.at = {name: i for i, (name, _, _) in enumerate(self.bones)}
        if len(self.at) < len(self.bones):
            raise Wrong(f"{self.path} has two bones of one name.")
        self.hips = self.at[ROOT]
        self.legs = [[self.at[f"{x} {bone}"] for bone in ("Thigh", "Calf", "Foot", "Toe0")] for x in "LR"]
        self.long = [np.linalg.norm(self.bones[calf][2][:3]) + np.linalg.norm(self.bones[foot][2][:3]) for _, calf, foot, _ in self.legs]  # from hip to ankle
        place, turn = self.world({}, {})
        self.built_place, self.built_turn = ([those[i][0] for i in range(len(self.bones))] for those in (place, turn))

    def and_above(self, bones):
        """These and all on which they hang, each behind the one that carries it."""
        those = set()
        for i in bones:
            while i >= 0 and i not in those:
                those.add(i)
                i = self.bones[i][1]
        return sorted(those)

    def world(self, places, turns, count=1, only=None):
        """Where each bone is in the world in so many frames, and how it is turned. Given is how its parent sees it; what is not given is as it was built. Only: the bones that are wanted, if not all."""
        at, rounds = {}, {}
        for i in range(len(self.bones)) if only is None else self.and_above(only):
            _, parent, built = self.bones[i]
            place = places[i] if i in places else np.tile(built[:3], (count, 1))
            turn = turns[i] if i in turns else np.tile(mmd.unit(built[3:7]), (count, 1))
            at[i] = place if parent < 0 else at[parent] + mmd.turned(rounds[parent], place)
            rounds[i] = turn if parent < 0 else mmd.unit(mmd.both(rounds[parent], turn))
        return at, rounds

    def keys(self, clip, moves, target, numbers, still):
        """What a clip has of something (src/character.h), in each frame or once for all; still if it has nothing. What an outfit does not have otherwise is with the default one."""
        data, (at, keys) = self.data, clip["tracks"].get((moves, target), (0, 0))
        if not keys and clip.get("default"):
            data, there, bones, shapes = clip["default"]
            at, keys = there["tracks"].get((moves, (shapes if moves == 3 else bones)[target]), (0, 0))
        return np.frombuffer(data.data, "<f4", keys * numbers, at).reshape(keys, numbers).astype(float) if keys else np.array(still, float)[None]

    def called(self, ending):
        """The first clip whose name ends so."""
        clip = next((clip for clip in self.data.clips if clip["name"].endswith(ending) and clip["frames"]), None)
        if clip is None:
            raise Wrong(f"{self.path} has no clip whose name ends with {ending}.")
        return clip

    def clip(self, ending):
        """How she goes in that clip, with all her bones."""
        clip = self.called(ending)

        def film(moves, target, numbers, still):
            keys = self.keys(clip, moves, target, numbers, still)
            return np.tile(keys, (clip["frames"], 1)) if len(keys) == 1 else keys
        return Movement(self, {i: film(0, i, 3, built[:3]) for i, (_, _, built) in enumerate(self.bones)}, {i: mmd.unit(film(1, i, 4, built[3:7])) for i, (_, _, built) in enumerate(self.bones)},
                        {shape: film(3, i, 1, [0])[:, 0] for i, shape in enumerate(self.data.shapes)}, clip["rate"])

    def stands(self):
        """How she stands in town, by the game."""
        ending = next((ending for ending in STANDS if any(clip["name"].endswith(ending) and clip["frames"] for clip in self.data.clips)), STANDS[-1])
        return self.clip(ending)

    def within_reach(self, hips, ways):
        """Where a leg does not reach its ankle her hips come down for it, over a few frames. Ways: for where her hips are, the way of each leg from there to its ankle."""
        ease = np.hanning(15)[1:-1] / np.hanning(15).sum()
        for _ in range(6):
            short = np.zeros(len(hips))
            for way, long in zip(ways(hips), self.long):
                most = long * 0.998
                short = np.maximum(short, -way[:, 1] - np.sqrt(np.maximum(most ** 2 - way[:, 0] ** 2 - way[:, 2] ** 2, 0)))
            widest = np.max([np.roll(np.pad(short, 8), k)[8:-8] for k in range(-6, 7)], 0)
            hips = hips - np.stack([np.zeros(len(hips)), np.convolve(np.pad(widest, 6, "edge"), ease, "valid"), np.zeros(len(hips))], 1)
        return hips

    def bent_leg(self, leg, thigh, begins, ends):
        """How thigh and calf are turned in the world so that the ankle comes there, or as near as it reaches. The knee bends about its own axis, which is its z, and the thigh is turned no further from how it was
        than that takes. Leg: one of her legs."""
        _, calf, foot, _ = leg
        upper, lower = self.bones[calf][2][:3], self.bones[foot][2][:3]
        a, b = np.linalg.norm(upper), np.linalg.norm(lower)
        far = np.minimum(np.linalg.norm(ends - begins, axis=1), (a + b) * 0.9995)
        bend = np.pi - np.arccos(np.clip((a * a + b * b - far * far) / (2 * a * b), -1, 1))
        way = np.stack([np.zeros_like(bend), np.zeros_like(bend), np.sin(bend / 2), np.cos(bend / 2)], 1)
        ankle = upper + mmd.turned(way, np.tile(lower, (len(bend), 1)))
        thigh = mmd.unit(mmd.both(shortest(mmd.turned(thigh, ankle), ends - begins), thigh))
        return thigh, mmd.unit(mmd.both(thigh, way))


@dataclasses.dataclass
class Movement:
    """Of each bone that moves, by its number, where it is and how it is turned in each frame, as its parent sees it: one that is not in it stays as it was built. And of each shape of the face how much there is of it."""
    her: Figure
    places: dict
    turns: dict
    shapes: dict
    rate: float = 60

    def __len__(self):
        return len(next(iter((self.turns or self.places).values())))

    def part(self, first, count, moved=(0, 0, 0)):
        """So many frames of it, and all of her so far from where she was."""
        rows, hips = slice(first, first + count), self.her.hips
        places = {i: way[rows] for i, way in self.places.items()}
        places[hips] = self.own(hips)[0][rows] + moved
        return dataclasses.replace(self, places=places, turns={i: turn[rows] for i, turn in self.turns.items()}, shapes={name: much[rows] for name, much in self.shapes.items()})

    def backwards(self):
        return dataclasses.replace(self, **{what: {key: rows[::-1] for key, rows in getattr(self, what).items()} for what in ("places", "turns", "shapes")})

    def world(self, rows=slice(None), only=None):
        """Where the bones are in the world in these frames, and how they are turned."""
        return self.her.world({i: way[rows] for i, way in self.places.items()}, {i: turn[rows] for i, turn in self.turns.items()}, len(np.arange(len(self))[rows]), only)

    def own(self, bone):
        """Where that bone is in each frame and how it is turned, as its parent sees it, also if it does not move."""
        built = self.her.bones[bone][2]
        return tuple(those[bone] if bone in those else np.tile(still, (len(self), 1)) for those, still in ((self.places, built[:3]), (self.turns, mmd.unit(built[3:7]))))

    def write(self, path):
        moves = sorted({*self.places, *self.turns})
        with open(path, "wb") as file:
            file.write(b"MOTION01" + struct.pack("<IfII", len(self), self.rate, len(moves), len(self.shapes)))
            for i in moves:
                file.write(self.her.data.bones[i][0].encode().ljust(64, b"\0") + np.concatenate(self.own(i), 1).astype("<f4").tobytes())
            for shape, much in self.shapes.items():
                file.write(shape.encode().ljust(64, b"\0") + np.asarray(much, "<f4").tobytes())


def joined(movements):
    """One after the other, of the same bones."""
    return dataclasses.replace(movements[0], **{what: {key: np.concatenate([getattr(one, what)[key] for one in movements]) for key in getattr(movements[0], what)} for what in ("places", "turns", "shapes")})


def read(path, her, only=""):
    """What a movement file has. It is to be on her figure. Only: a pattern for the beginning of the names of those bones that are wanted, for where a few of them are laid upon another form."""
    data = pathlib.Path(path).read_bytes()
    if data[:8] != b"MOTION01":
        raise Wrong(f"{path} is no movement file.")
    (count, rate, bones, shapes), at, places, turns, much = struct.unpack_from("<IfII", data, 8), 24, {}, {}, {}
    for _ in range(bones):
        name, keys = name_of(data[at:at + 64].split(b"\0")[0].decode()), np.frombuffer(data, "<f4", 7 * count, at + 64).reshape(count, 7).astype(float)
        at += 64 + 28 * count
        if re.match(only, name):
            if name not in her.at:
                raise Wrong(f"{path} is of another figure than {her.path}, which has no bone {name}.")
            places[her.at[name]], turns[her.at[name]] = keys[:, :3], mmd.unit(keys[:, 3:])
    for _ in range(shapes):
        much[data[at:at + 64].split(b"\0")[0].decode()] = np.frombuffer(data, "<f4", count, at + 64).astype(float)
        at += 64 + 4 * count
    return Movement(her, places, turns, much, rate)


def given(file, what):
    """The movement that a tool was asked about, and how she stands: of a character's file and the end of a clip's name, or of a movement file and the file of the character on whose figure it is."""
    made = pathlib.Path(file).suffix == ENDING
    for path, whose in ((file, "movement" if made else "character"), *([(what, "character on whose figure the movement is")] if made else [])):
        if not pathlib.Path(path).is_file():
            raise Wrong(f"There is no file {path} of a {whose}.")
    her = Figure(what if made else file)
    stands = her.stands()
    return (read(file, her) if made else her.clip(what)), stands
