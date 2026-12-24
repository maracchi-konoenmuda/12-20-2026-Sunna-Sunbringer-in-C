"""Effects made up for the tests, as files the viewer loads beside a character: what stands in such a file is written down in src/effects_file.h.

An effect here is a few plain sheets or boxes. Its programs are compiled from made_up_effect.hlsl as the game's own were."""

import functools
import pathlib
import struct
import subprocess
import tempfile

import made_up
from made_up import name

VERSION = 7
ROOT = pathlib.Path(__file__).resolve().parent.parent

LIGHT, BENDS = 0, 1  # what a pass does
ZERO, ONE, SOURCE_ALPHA, REST_OF_ALPHA = 1, 2, 5, 6  # how it is laid over, as Direct3D numbers it
TO_WHO_LOOKS, TO_PICTURE, SIZE, DEPTH, WAY_UP, SECONDS, SHOWS, GONE = 0, 2, 5, 7, 8, 9, 10, 11  # what moves
POINT, BALL, HALF_BALL, CONE, BOX, WHOLE_CONE, EDGE = 100, 0, 2, 4, 5, 8, 12  # where particles are born
FACING, STRETCHED, LYING, UPRIGHT, AS_MESH, NOT_DRAWN = range(6)
TO_VIEW, TO_STAGE, WITH_NODE, TO_EYE, ITS_WAY = range(5)
PLACE, TURN = 0, 2  # what moves of a node
STAYS, ALONG, BETWEEN_CURVES, BETWEEN = range(4)  # how a number changes

NUMBERS = ["after", "lasts", "speed", "size", "size_y", "size_z", "turn_x", "turn_y", "turn", "a_second", "a_metre", "round", "along", "falls", "grows", "grows_y",
           "grows_z", "turns_x", "turns_y", "turns", "push", "push_y", "push_z", "orbit", "orbit_y", "orbit_z", "away", "times", "fastest", "noise",
           "noise_flows", "noise_moves", "noise_sizes", "picture", "first_picture", "ribbon", "ribbon_width", *[f"extra_{i}" for i in range(8)]]
TINTS = ["colour", "fades", "extra_colour", "extra_colour_2", "ribbon_fades", "ribbon_colour"]
USUAL = {"lasts": 1, "size": 1, "grows": 1, "grows_y": 1, "grows_z": 1, "times": 1, "fastest": 1000, "ribbon_width": 1}
COLOUR, UV = 3, 4  # what a program is given of each corner


@functools.cache
def program(function):
    with tempfile.TemporaryDirectory(prefix="sunna effect ") as folder:
        out = pathlib.Path(folder) / "program"
        subprocess.run([ROOT / "build/objects/compile_shader.exe", ROOT / "tests/made_up_effect.hlsl", function, out], check=True, capture_output=True)
        return out.read_bytes()


class Effects:
    """The file as it grows. All that is added gets the next number of its kind, which is given back."""

    def __init__(self, figure="Somebody"):
        self.figure = figure
        self.lists = {kind: [] for kind in ("keys", "colour_keys", "alpha_keys", "textures", "meshes", "programs", "passes", "materials", "nodes", "moves",
                                            "bursts", "sources", "effects", "clips", "stays", "beginnings", "after_images", "worn", "left_out")}

    def add(self, kind, *things):
        self.lists[kind] += things
        return len(self.lists[kind]) - len(things)

    def file(self, version=VERSION):
        body = struct.pack("<19I", *map(len, self.lists.values())) + b"".join(b"".join(things) for things in self.lists.values())
        return made_up.sealed(body, version, b"EFFECTS!")

    # ---- What changes ----

    def curve(self, *keys):
        """Straight from one (time, value) to the next."""
        slopes = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(keys, keys[1:])]
        packed = [struct.pack("<4fI2f", *key, before, after, 0, 0, 0) for key, before, after in zip(keys, [0, *slopes], [*slopes, 0])]
        return self.add("keys", *packed), len(keys)

    def changing(self, value):
        """A number; or a list of (time, value) for a curve; or a pair for any number between those."""
        if isinstance(value, list):
            return struct.pack("<I2f4I", ALONG, 1, 1, *self.curve(*value), 0, 0)
        least, most = value if isinstance(value, tuple) else (value, value)
        return struct.pack("<I2f4I", BETWEEN if least != most else STAYS, most, least, 0, 0, 0, 0)

    def tint(self, colour):
        """Red, green, blue and alpha; or a list of (time, colour) for a gradient."""
        if not isinstance(colour, list):
            return struct.pack("<I8f10I", 0, *colour, *colour, *[0] * 10)
        first = self.add("colour_keys", *[struct.pack("<4f", at, *of[:3]) for at, of in colour])
        first_alpha = self.add("alpha_keys", *[struct.pack("<2f", at, of[3]) for at, of in colour])
        return struct.pack("<I8f10I", 1, *[1] * 8, 0, first, len(colour), first_alpha, len(colour), *[0] * 5)

    # ---- What they are drawn with ----

    def material(self, function="flat_ps", kind=LIGHT, own=SOURCE_ALPHA, there=REST_OF_ALPHA, nearer=4, sides=1, queue=3000, painting=None,
                 called="stuff", hides=0, corners="flat_vs"):
        """Nearer is how its depth is compared: 4 where it is not behind what is there, 0 always. Sides 1 is both."""
        moving = [(TO_PICTURE, 0, 16), (SHOWS, 64, 1), (SECONDS, 68, 1), (WAY_UP, 72, 1), (GONE, 76, 1), (DEPTH, 80, 4), (SIZE, 96, 4),
                  (TO_WHO_LOOKS, 112, 16)]
        numbers = struct.pack("<3I", 0, 176, len(moving)) + bytes(176) + b"".join(struct.pack("<3I", *one) for one in moving)
        textures = [(0, 0, -1)] if function in ("far_from_all_ps", "far_by_its_place_ps", "bends_ps") else []
        if painting is not None:
            textures.append((1, 1, self.add("textures", struct.pack("<3I", 1, 1, 0) + painting)))
        programs = [self.program(program(corners)), self.program(program(function))]
        head = struct.pack("<7I2fI6I", kind, own, there, 1, 15, nearer, hides, 0, 0, sides, programs[0], 1, 0, programs[1], 1, len(textures))
        first = self.add("passes", head + numbers + numbers + b"".join(struct.pack("<2Ii", *use) for use in textures))
        return self.add("materials", name(called) + struct.pack("<i2I", queue, first, 1))

    def program(self, code):
        packed = struct.pack("<I", len(code)) + code + bytes(-len(code) % 4)
        return self.lists["programs"].index(packed) if packed in self.lists["programs"] else self.add("programs", packed)

    def box(self, low, high, colour=(1, 1, 1, 1)):
        vertices, indices = made_up.box(low, high)
        corners = []
        for vertex in vertices:
            x, y, z, u, v = struct.unpack_from("<5f", vertex)
            corners.append(struct.pack("<18f", x, y, z, 0, 0, 1, 1, 0, 0, 1, *colour, u, v, u, v))
        size = [b - a for a, b in zip(low, high)]
        return self.add("meshes", name("box") + struct.pack("<2I3f", len(corners), len(indices), *size) + b"".join(corners) +
                         struct.pack(f"<{len(indices)}I", *indices))

    # ---- What they are made of ----

    def source(self, material, *bursts, called="source", node=0, seconds=1, loops=0, on_stage=0, scaled=0, most=100, sized_apart=0, turned_apart=0, shape=POINT,
               angle=0, length=1, radius=1, thick=1, arc=360, round_by=0, along_by=0, shape_place=(0, 0, 0), shape_turned=(0, 0, 0), shape_scale=(1, 1, 1),
               carried=0, damp=0, octaves=0, often=1, across=1, down=1, rounds=1, has_ribbon=0, ribbon_as_wide=1, ribbon_on_stage=0, ribbon_tiled=0, ribbon_least=0.05, extras=(0, 0), drawn=FACING,
               furthest_first=0, faces=TO_VIEW, as_seen=0, order=0, by_speed=0, by_length=1, further=0, pivot=(0, 0, 0), streams=(0, COLOUR, UV), meshes=(),
               ribbon_material=-1, tints=None, **numbers):
        """What bears particles: a burst is (when, how many), and without any there is a single particle at its beginning."""
        first = self.add("bursts", *[struct.pack("<f", at) + self.changing(count) + struct.pack("<I2f", 1, 0, 1) for at, count in bursts or [(0, 1)]])
        tints = {"colour": (1, 1, 1, 1), **(tints or {})}
        return b"".join([
            name(called), struct.pack("<If9I", node, seconds, loops, on_stage, scaled, most, sized_apart, turned_apart, first, len(bursts) or 1, shape),
            struct.pack("<5f2I10f", angle, length, radius, thick, arc, round_by, along_by, *shape_place, *shape_turned, *shape_scale, carried),
            struct.pack("<fI3f2If4If2I", damp, octaves, often, 0.5, 2, across, down, rounds, has_ribbon, ribbon_as_wide, ribbon_on_stage, ribbon_tiled, ribbon_least, *extras),
            struct.pack("<4Ii6f", drawn, furthest_first, faces, as_seen, order, by_speed, by_length, further, *pivot),
            struct.pack("<17I", len(streams), *streams, *[0] * (16 - len(streams))),
            struct.pack("<5I2i", len(meshes), *meshes, *[0] * (4 - len(meshes)), material, ribbon_material),
            *[self.changing(numbers.get(one, USUAL.get(one, 0))) for one in NUMBERS], *[self.tint(tints.get(one, (1, 1, 1, 1))) for one in TINTS]])

    def effect(self, called, *sources, seconds=1, comes=0, goes=0, with_place=0, with_turn=0, as_bone=0, nodes=None, moves=()):
        """Nodes are made_up.bone; what moves one is (which, what of it, which axis, the curve's keys by the effect's seconds)."""
        nodes = [made_up.bone("root")] if nodes is None else nodes
        first_node, first_source = self.add("nodes", *nodes), self.add("sources", *sources)
        first_move = self.add("moves", *[struct.pack("<5I", node, what, axis, *self.curve(*keys)) for node, what, axis, keys in moves])
        return self.add("effects", name(called) + struct.pack("<3f4I9I", seconds, comes, goes, 0, 0, 0, 0, with_place, with_turn, as_bone, first_node, len(nodes),
                                                              first_move, len(moves), first_source, len(sources)))

    def clip(self, called):
        packed = name(called, 128)
        return self.lists["clips"].index(packed) if packed in self.lists["clips"] else self.add("clips", packed)

    def begin(self, effect, clip, seconds=0.0, stays=(), from_there=(0, 0, 0), flies=0, slows=0, flight=0, figure=None, on_bone="", on_camera=0, outfit="", state="", without_state=0):
        """It begins at that time of the clip, where they stand, on that bone or on the camera; it is let go in any clip that is none of those it stays in,
        if there are any. Figure is whose clip it is, if not hers; and it may begin in one outfit alone, or
        in one state of several that play the clip, and then also without any."""
        first = self.add("stays", *[struct.pack("<I", self.clip(one)) for one in stays])
        self.add("beginnings", name(figure or self.figure) + name(outfit) + name(on_bone) + name(state) + struct.pack("<2If2I6f2I", without_state, self.clip(clip), seconds, effect, on_camera,
                                                                         *from_there, flies, slows, flight, first, len(stays)))

    def leave_images(self, clip, start, until, every, lasts, shows, most=10, figure=None):
        """After-images: shows is a list of (share of its life, how much of it there is)."""
        self.add("after_images", name(figure or self.figure) + struct.pack("<I4f3I", self.clip(clip), start, until, every, lasts, most, *self.curve(*shows)))

    def wear(self, part, mesh, *materials, outfit="Default", figure=None):
        """A part of theirs is drawn with these, one over the other. The mesh has a corner for each of its vertices."""
        self.add("worn", name(figure or self.figure) + name(outfit) + name(part) + struct.pack("<6I", mesh, len(materials), *materials, *[0] * (4 - len(materials))))

    def leave_out(self, what, why):
        self.add("left_out", name(what) + name(why, 128))
