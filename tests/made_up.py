"""Characters made up for the tests, as files the viewer loads: what stands in such a file is written down in src/character.h.

Nothing of the game is in them: a character here is a few boxes, each of one colour."""

import struct
import zlib

NO_MATERIAL = 0xFFFFFFFF
HEAD = struct.Struct("<8sIII")  # what it is, version, length, checksum of all that follows
VERSION = 3

STAND, DANCE, MOOD, EXPRESSION, OTHER = 1, 2, 3, 4, 5  # what a clip is for
POSITION, ROTATION, SCALE, SHAPE, WAY, TURN, BLINK = range(7)  # what a track moves

RGBA8, RGBA8_SRGB, BC7, BC7_SRGB = 28, 29, 98, 99  # as Direct3D numbers them (DXGI_FORMAT)


def name(text, size=64):
    return text.encode("utf-8").ljust(size, b"\0")


def bone(called, parent=-1, position=(0, 0, 0), rotation=(0, 0, 0, 1), scale=(1, 1, 1)):
    return name(called) + struct.pack("<i10f", parent, *position, *rotation, *scale)


def texture(pixels, width, height, form=RGBA8_SRGB, mips=1, called="colours"):
    pixels = bytes(pixels)
    padding = bytes(-len(pixels) % 4)
    return name(called) + struct.pack("<5I", form, width, height, mips, len(pixels)) + pixels + padding


def plain(*colour, **more):
    """A texture of one colour: red, green, blue and alpha, 0 to 255 each."""
    return texture(bytes(colour), 1, 1, **more)


def material(of_texture=-1, over=0, both_sides=0, colour=(1, 1, 1, 1), piece=(1, 1, 0, 0), called="stuff"):
    return name(called) + struct.pack("<i2I8f", of_texture, over, both_sides, *colour, *piece)


def vertex(position, uv=(0, 0), back_uv=None, joints=(0, 0, 0, 0), weights=(1, 0, 0, 0)):
    return struct.pack("<7f4H4f", *position, *uv, *(uv if back_uv is None else back_uv), *joints, *weights)


def joint(of_bone=0, from_stage=(1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0)):
    return struct.pack("<I12f", of_bone, *from_stage)


def part(called, vertices, indices, sections=None, joints=None, shown=1):
    joints = joints or [joint()]
    sections = sections or [(0, len(indices), 0)]
    return b"".join([
        name(called), struct.pack("<5I", shown, len(vertices), len(joints), len(indices), len(sections)),
        *vertices, *joints, struct.pack(f"<{len(indices)}I", *indices), *(struct.pack("<3I", *s) for s in sections),
    ])


def box(low, high, joints=(0, 0, 0, 0), weights=(1, 0, 0, 0)):
    """The vertices and indices of a box, its faces seen from outside."""
    vertices, indices = [], []
    for axis in range(3):
        for far in (0, 1):
            corners = []
            for a, b in ((0, 0), (0, 1), (1, 1), (1, 0)):
                at = [0, 0, 0]
                at[axis], at[(axis + 1) % 3], at[(axis + 2) % 3] = far, a, b
                corners.append([high[i] if at[i] else low[i] for i in range(3)])
            first = len(vertices)
            vertices += [vertex(corner, (a, b), joints=joints, weights=weights)
                         for corner, (a, b) in zip(corners, ((0, 0), (0, 1), (1, 1), (1, 0)))]
            turns = (0, 1, 2, 0, 2, 3) if not far else (0, 2, 1, 0, 3, 2)
            indices += [first + i for i in turns]
    return vertices, indices


def sealed(body, version=VERSION):
    """The file around all that: with the right length and checksum."""
    return HEAD.pack(b"CHARACTR", version, HEAD.size + len(body), zlib.crc32(body)) + body


def shape(called, shifts, of_part=0):
    """What moves some vertices of a part: each by its number, and how far."""
    return name(called) + struct.pack("<2I", of_part, len(shifts)) + b"".join(struct.pack("<I3f", v, *by) for v, by in shifts)


def track(moves, target, *keys):
    """What becomes of one bone or shape: a key for each frame of the clip, or one for all. A key is a tuple of numbers."""
    return struct.pack("<3I", moves, target, len(keys)) + b"".join(struct.pack(f"<{len(key)}f", *key) for key in keys)


def clip(called, use, tracks, frames, rate=10, length=None, goes_round=1, then=-1, plain=None, group="Clips", button=None):
    """Without a length it ends at its last frame, which is then to be like its first, if it goes round. The number in then is that of the
    clip that comes after it."""
    length = (frames - 1) / rate if length is None else length
    button = called if button is None else button
    return b"".join([name(called, 128), name(called if plain is None else plain), name(group), name(button), name("", 128),
                     struct.pack("<2Ii2I2f", use, goes_round, then, frames, len(tracks), rate, length), *tracks])


def clip_not_to_be_played(called, why, use=OTHER, plain=None, group="Clips", then=-1, frames=0):
    return b"".join([name(called, 128), name(called if plain is None else plain), name(group), name(""), name(why, 128),
                     struct.pack("<2Ii2I2f", use, 0, then, frames, 0, 0, 0)])


def character(called="Somebody", bones=None, textures=None, materials=None, parts=(), shapes=(), clips=()):
    lists = [[bone("root")] if bones is None else bones, [plain(255, 255, 255, 255)] if textures is None else textures,
             [material(0)] if materials is None else materials, parts, shapes, clips]
    return sealed(name(called) + struct.pack("<6I", *map(len, lists)) + b"".join(item for some in lists for item in some))


def speck():
    """Somebody so small and white that nobody sees them: for tests of all the rest."""
    return character(parts=[part("speck", *box((-0.001, 0, -0.001), (0.001, 0.002, 0.001)))])
