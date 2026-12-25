"""Characters made up for the tests, as files the viewer loads: what stands in such a file is written down in src/character.h.

Nothing of the game is in them: a character here is a few boxes, each of one colour."""

import math
import struct
import zlib

NO_MATERIAL = 0xFFFFFFFF
NO_BONE = 0xFFFFFFFF
SHADES_FACE = 0xFFFFFFFE  # instead of a material: what the shadow of the hair on the face has the form of
HEAD = struct.Struct("<8sIII")  # what it is, version, length, checksum of all that follows
VERSION = 26

STAND, DANCE, MOOD, EXPRESSION, OTHER = 1, 2, 3, 4, 5  # what a clip is for
POSITION, ROTATION, SCALE, SHAPE, WAY, TURN, BLINK, SEEN, CAMERA = range(9)  # what a track moves, or says of a part or of the camera

AS_PAINTED, DRAWN, FACE, EYES = 0, 1, 2, 3  # how a material is drawn

RGBA8, RGBA8_SRGB, BC6H, BC7, BC7_SRGB = 28, 29, 95, 98, 99  # as Direct3D numbers them (DXGI_FORMAT)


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


def stuff(half_shadow=(1, 1, 1), softness=0.05, shadow=(1, 1, 1), streaks=0, highlight=(0, 0, 0), reach=1, glow=(0, 0, 0),
          streak_softness=0.1, line=(1, 1, 1), spot=0.01, rim=(0, 0, 0), matcap_opacity=1, sun=(1, 1, 1), matcap_strength=1,
          matcap_tint=(1, 1, 1), matcap_blend=0):
    """What one part of a texture is like. Left as it is, it has no shadow, highlight, glow or light along its edges."""
    return struct.pack("<4f3fI4f4f4f4f4f3fI", *half_shadow, softness, *shadow, streaks, *highlight, reach, *glow, streak_softness,
                       *line, spot, *rim, matcap_opacity, *sun, matcap_strength, *matcap_tint, matcap_blend)


def material(of_texture=-1, over=0, both_sides=0, colour=(1, 1, 1, 1), piece=(1, 1, 0, 0), called="stuff", look=AS_PAINTED,
             normals=-1, made_of=-1, finish=-1, matcaps=(-1,) * 5, skin=5, glows=0, matcaps_painted=0, bumps=1, metallic=1,
             glossiness=1, highlights=0.1, line_width=1, line_back=0, stuffs=None,
             face_map=-1, eye_colours=-1, nose_line=(0.62, 0.92), fades=0, shows_through=0,
             shines_where=-1, shines=(0, 0, 0), edge=None):
    return b"".join([
        name(called), struct.pack("<i2I8f", of_texture, over, both_sides, *colour, *piece),
        struct.pack("<I8i3I6f", look, normals, made_of, finish, *matcaps, skin, glows, matcaps_painted, bumps, metallic, glossiness,
                    highlights, line_width, line_back),
        *(stuffs or [stuff()] * 5), struct.pack("<2i2f2I", face_map, eye_colours, *nose_line, fades, shows_through),
        struct.pack("<i3fI3f", shines_where, *shines, edge is not None, *(edge or (0, 0, 0))),
    ])


def vertex(position, uv=(0, 0), back_uv=None, joints=(0, 0, 0, 0), weights=(1, 0, 0, 0), normal=(0, 0, 1), tangent=(-1, 0, 0, 1),
           marks=(255, 128, 0, 0), line_normal=(0, 0)):
    return struct.pack("<7f4H4f7f4B2f", *position, *uv, *(uv if back_uv is None else back_uv), *joints, *weights, *normal, *tangent,
                       *marks, *line_normal)


def joint(of_bone=0, from_stage=(1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0)):
    return struct.pack("<I12f", of_bone, *from_stage)


def part(called, vertices, indices, sections=None, joints=None, shown=1, head=NO_BONE, faces=(0, 0, 1), top=(0, 1, 0)):
    """It is shown always (1), in a fight alone (2), as the cat in their own model (3), in a fight alone and drawn as an effect is (4), or never (0). The head is the bone its face turns with, if it has or goes with one; that faces +z if that bone is not turned."""
    joints = joints or [joint()]
    sections = sections or [(0, len(indices), 0)]
    return b"".join([
        name(called), struct.pack("<5I", shown, len(vertices), len(joints), len(indices), len(sections)),
        struct.pack("<I6f", head, *faces, *top),
        *vertices, *joints, struct.pack(f"<{len(indices)}I", *indices), *(struct.pack("<3I", *s) for s in sections),
    ])


def box(low, high, joints=(0, 0, 0, 0), weights=(1, 0, 0, 0), marks=(255, 128, 0, 0)):
    """The vertices and indices of a box, its faces seen from outside. Its outline is pushed the way its corners point."""
    vertices, indices = [], []
    for axis in range(3):
        for far in (0, 1):
            corners = []
            for a, b in ((0, 0), (0, 1), (1, 1), (1, 0)):
                at = [0, 0, 0]
                at[axis], at[(axis + 1) % 3], at[(axis + 2) % 3] = far, a, b
                corners.append([high[i] if at[i] else low[i] for i in range(3)])
            first = len(vertices)
            normal, tangent = [0, 0, 0], [0, 0, 0]
            normal[axis], tangent[(axis + 1) % 3] = 2 * far - 1, 1
            aside = 3 ** -0.5
            vertices += [vertex(corner, (a, b), None, joints, weights, normal, (*tangent, 2 * far - 1), marks,
                                (aside * (2 * a - 1), aside * (2 * b - 1)))
                         for corner, (a, b) in zip(corners, ((0, 0), (0, 1), (1, 1), (1, 0)))]
            turns = (0, 1, 2, 0, 2, 3) if not far else (0, 2, 1, 0, 3, 2)
            indices += [first + i for i in turns]
    return vertices, indices


def sealed(body, version=VERSION, kind=b"CHARACTR"):
    """The file around all that: with the right length and checksum."""
    return HEAD.pack(kind, version, HEAD.size + len(body), zlib.crc32(body)) + body


def shape(called, shifts, of_part=0):
    """What moves some vertices of a part: each by its number, and how far."""
    return name(called) + struct.pack("<2I", of_part, len(shifts)) + b"".join(struct.pack("<I3f", v, *by) for v, by in shifts)


def track(moves, target, *keys):
    """What becomes of one bone or shape: a key for each frame of the clip, or one for all. A key is a tuple of numbers."""
    return struct.pack("<3I", moves, target, len(keys)) + b"".join(struct.pack(f"<{len(key)}f", *key) for key in keys)


def camera(eye, yaw=0, pitch=0, roll=0, view=35, dark=1):
    """How the game's own camera is in one frame, seen from where whoever is on the stage stood as the clip began: where, turned to the right, up and
    over to its own right by so many degrees, and how many it sees from the lower edge to the upper: 0 once the game no longer looks through it. And whether all behind them is dark."""
    (sy, cy), (sp, cp), (sr, cr) = ((math.sin(math.radians(a) / 2), math.cos(math.radians(a) / 2)) for a in (yaw, -pitch, -roll))
    return (*eye, cy * sp * cr + sy * cp * sr, sy * cp * cr - cy * sp * sr, cy * cp * sr - sy * sp * cr, cy * cp * cr + sy * sp * sr, math.radians(view), dark)


def clip(called, use, tracks, frames, rate=10, length=None, goes_round=1, then=-1, plain=None, group="Clips", button=None, leaves_outfit=0, why="", becomes="",
         gone_at=0, fights=0, shows_cat=0):
    """Without a length it ends at its last frame, which is then to be like its first, if it goes round. The number in then is that of the
    clip that comes after it. If it says why it cannot be played, that is so in this outfit alone. One by which they change into another form says into which, and after how
    many seconds they are gone; she comes by the clip that is called the same in her file. One that
    fights is of a fight: then parts are seen that are seen in a fight alone. In one that
    shows it the cat in their own model is seen."""
    length = (frames - 1) / rate if length is None else length
    button = called if button is None else button
    return b"".join([name(called, 128), name(called if plain is None else plain), name(group), name(button), name(why, 128),
                     struct.pack("<2Ii2I2fI", use, goes_round, then, frames, len(tracks), rate, length, leaves_outfit), name(becomes), struct.pack("<f2I", gone_at, fights, shows_cat), *tracks])


def worn(of_clip, *own_tracks, leaves_outfit=0):
    """A clip in the file of an outfit, which has the rest of it from the default outfit's. It leaves the outfit if that has clips of its own, and none for
    this one."""
    return of_clip[:464] + struct.pack("<I", len(own_tracks)) + of_clip[468:476] + struct.pack("<I", leaves_outfit) + of_clip[480:556] + b"".join(own_tracks)


def with_tracks(of_clip, tracks):
    """The clip with more tracks, which are given for the number of its frames."""
    frames, count = struct.unpack_from("<2I", of_clip, 460)
    more = tracks(frames)
    return of_clip[:464] + struct.pack("<I", count + len(more)) + of_clip[468:] + b"".join(more)


def clip_not_to_be_played(called, why, use=OTHER, plain=None, group="Clips", then=-1, frames=0):
    return b"".join([name(called, 128), name(called if plain is None else plain), name(group), name(""), name(why, 128),
                     struct.pack("<2Ii2I2fI", use, 0, then, frames, 0, 0, 0, 0), name(""), struct.pack("<f2I", 0, 0, 0)])


def point(of_bone, hangs_from=-1, tip=None, facing=(0, 0, 1), radius=0.01, mass=0.3, drop=1, slowing=0.2, follows=0.5, to_pose=0.5,
          straight=0, flat=0, furthest=math.pi, turn_back=0.5):
    """A point of something that swings: a bone, or with a tip, the end of that bone, as seen from it."""
    return struct.pack("<IiI16f", of_bone, hangs_from, tip is not None, *(tip or (0, 0, 0)), *facing, radius, mass, drop, slowing, follows,
                       to_pose, straight, flat, furthest, turn_back)


def body(of_bone, a, radius_a, b, radius_b):
    """What the points stay out of: round, from one end to the other, as seen from that bone."""
    return struct.pack("<I8f", of_bone, *a, radius_a, *b, radius_b)


def spring(a, b, stretched=0.5, squeezed=0.5):
    """Holds two points of a cloth as far apart as the clip has them."""
    return struct.pack("<2I2f", a, b, stretched, squeezed)


def sway(of_point, seconds, up=(0, 0), sideways=(0, 0), starts=(0, 0)):
    """A bone of a cloth that sways by itself, from one angle to the other, in degrees."""
    return struct.pack("<I7f", of_point, seconds, *map(math.radians, (*up, *sideways)), *starts)


def cloth(called, points, bodies=(), weight=0, carried=(0, 0), carried_turn=0, springs=(), sways=()):
    return name(called) + struct.pack("<4I4f", len(points), len(bodies), len(springs), len(sways), weight, *carried, carried_turn) + \
        b"".join([*points, *bodies, *springs, *sways])


def driven(which, kind, pace, marks, state="state", seen=()):
    """A clip that somebody is driven by: its number, what they do in it and how fast; and for each of its poses which feet are down: 1 the
    left, 2 the right, 3 both. The state is what the game's controller calls it. In it some parts can be seen otherwise than the clip says: by these tracks."""
    return name(state) + struct.pack(f"<5I{len(marks)}I", which, kind, pace, len(marks), len(seen), *marks) + b"".join(seen)


def crossing(of_driven, at, when, to, start=0, last=None, played=0, exits=0, by=0, blend=0, pressed=0, only=0):
    """Where one driven clip can be left for another, for those wishes: from that pose to the last, once so many poses were played; only as
    that pose is passed, if it exits. They go so many seconds into the other, and so many more for each second they were into the one, over
    a blend of so many seconds. If a key is to be pressed for it, that is the bit of what it asks for;
    and 1 for only while the key to attack is kept down, 2 for only while it is not pressed again and again, 4 for only into the form who was there before."""
    return struct.pack("<9I3f", of_driven, at, at if last is None else last, played, when, pressed, to, exits, only, start, by, blend)


def way_out(form, state):
    """Another form into which a crossing can lead, and the state in which she is then. The crossing leads to its number, counted on after the driven clips."""
    return name(form) + name(state)


def partner(of_driven, form, clip, until, since=0, begins=0, aside=0, ahead=0):
    """Another form who is seen beside them while they are in that driven clip, by that clip of hers, for so many seconds of it; or
    from a later one on, by a clip that began at so many, so many metres to the right of where they stood and ahead of it."""
    return struct.pack("<I", of_driven) + name(form) + name(clip, 128) + struct.pack("<5f", since, until, begins, aside, ahead)


NO_ENERGY = bytes(64 + 8 + 20)


def energy(changes, most=100, a_second=10, needs=40, at_first=20, again_after=30, open_for=1, called="Zeal"):
    """What her special attacks cost: how much there can be, comes back in a second, is needed for the first EX special attack, and is there at once as a fight begins, and after how many
    seconds again. And what changes it: in which driven clip, how many seconds into it, by how much, whom it opens the second EX special attack to or shuts it, and for how many seconds."""
    return name(called) + struct.pack("<2I5f", len(changes), open_for, most, a_second, needs, at_first, again_after) + b"".join(
        struct.pack("<3I3f", driven, opens, shuts, seconds, by, opens_for) for driven, seconds, by, opens, shuts, opens_for in changes)


NOT_DRIVEN = bytes(160)


def driving(legs, clips, crossings, quickly=(12,) * 4, at_most=(8,) * 4, astray=0.05, left_behind=0.15, left_far=0.16, step_takes=0.16, lets_go=0.06,
            lowest_ball=-1, lowest_ankle=-1, ways_out=(), partners=(), energy=NO_ENERGY, body=(0.22, 0.8, 0.05, 0.09, 0.004, 0.04, 0.06, 0.05, 0.015, 0.1, 0.3, math.radians(135), math.radians(60))):
    """How somebody is driven: the bones of both legs, four each, the clips and where one can be left for another."""
    return struct.pack("<12I28f", len(clips), len(crossings), len(ways_out), len(partners), *legs[0], *legs[1], *quickly, *at_most, astray, left_behind, left_far, step_takes,
                       lets_go, *body, lowest_ball, lowest_ankle) + b"".join([*clips, *crossings, *ways_out, *partners, energy])


def gaze(neck, head, eyes, neck_share=0.3, head_share=0.3, eyes_share=0.075, clamps=(0.5, 0.5, 0.5)):
    """How she looks at something: the bones that turn to it, the share each has in that, and the last part of half a turn round in which
    each gives way again."""
    return struct.pack("<4I6f", neck, head, *eyes, neck_share, head_share, eyes_share, *clamps)


NO_GAZE = gaze(NO_BONE, NO_BONE, (NO_BONE, NO_BONE), 0, 0, 0, (0, 0, 0))


def character(called="Somebody", bones=None, textures=None, materials=None, parts=(), shapes=(), clips=(), cloths=(),
              felt=(NO_BONE, 0, 0), looks=NO_GAZE, driving=NOT_DRIVEN, outfit="Default", over=None):
    """What is felt of a bone's movement: which, and how many metres and radians of it within a thirtieth of a second. Left as it is, nobody
    looks at anything or can be driven.

    Over the bytes of the character it is a file of another outfit, for which the lists beside them say of each bone, texture, shape and clip which
    it is in the default outfit, or -1. Of those textures it has, and of the clips the tracks, only what the default outfit does not have."""
    lists = [[bone("root")] if bones is None else bones, [plain(255, 255, 255, 255)] if textures is None else textures,
             [material(0)] if materials is None else materials, parts, shapes, clips, cloths]
    everything = [b"".join(some) for some in lists]
    everything.insert(-1, struct.pack("<I2f", *felt))
    counts, checksum, those = [*map(len, lists)], 0, b""
    if over is not None:
        body, is_in_default = over
        checksum = HEAD.unpack_from(body)[3]
        counts[1] = len(is_in_default[1])
        those = b"".join(struct.pack(f"<{len(which)}i", *which) for which in is_in_default)
    return sealed(name(called) + name(outfit) + struct.pack("<8I", checksum, *counts) + those + b"".join(everything) + looks + driving)


def call(clip, does, at=0, after=None, unseen_from=None, right=0, ahead=0, turned=0, into=0):
    """What becomes of the cat in one of their clips: at that frame of it, or so many seconds after it, it comes at that place, as they face, and is so many
    seconds into that of its own states. One that is there already is not seen from that other frame on until then."""
    return name(clip, 128) + struct.pack("<I5fIf", after is not None, at if after is None else after, at if unseen_from is None else unseen_from, right, ahead,
                                         turned, does, into)


AT, WALKS, RUNS, STANDS, TOO_FAR = range(5)


def way(here, when, to, at=0, into=0, in_step=0, blend=0, beside=0):
    """Where the cat leaves one of its states for another: when it is to do that, or so many seconds into it. It is mixed over so many, and it may be with them
    from then on, wherever it was."""
    return struct.pack("<3I2fIfI", here, to, when, at, into, in_step, blend, beside)


def leave(here, at, to, blend=0, beside=0):
    return way(here, AT, to, at, blend=blend, beside=beside)


def bends(*points):
    """A curve through these, which bends there."""
    points = [*points, *points[-1:] * (4 - len(points))]
    return [x for x, _ in points] + [y for _, y in points]


# As the ticket has the game's numbers (#22), and what is ours made simple: how quickly it comes round, how far it keeps from them, how far it looks ahead for that and
# how fast it gives way.
FOLLOWS = {"aside_after": 0.25, "around_after": 0.5, "around_from": 5, "runs_from": 4.5, "stands_to": 3, "walks_from": 2, "walks_to": 5.5, "up_to": 2, "aside_runs_from": 3.5,
           "sidewards": bends((0, 1), (2, 0), (4, -1), (6, -2)), "onwards": bends((0, 1.75), (1, 1.75), (4, -1.75)), "around_least": 1, "around_most": 3, "around_to": 1.745,
           "walks_least": 1, "walks_most": 1.5, "waits_least": 1, "waits_most": 1.5, "too_far": 25, "too_far_for": 1, "not_again_for": 1, "right": -1, "ahead": -1, "fades": 0.1,
           "quickly": 10, "at_most": 6, "clear": 0.7, "looks_ahead": 0.5, "aside_at_most": 6}


def cat(of_cat, calls=(), ways=(), fades=0.5, version=2, states=None, moves=(), body=0, **follows):
    """The file of somebody's cat, as src/cat_file.h describes it, around that of the cat itself, which is a character's. Of its states each says which clip that is; left as it
    is, there is one for each clip. The moves are the states of theirs in which they get somewhere, and the body is the bone in the middle of it."""
    clips = struct.unpack_from("<I", of_cat, HEAD.size + 2 * 64 + 6 * 4)[0] if len(of_cat) > 300 else 0
    states = [(f"state {i}", i) for i in range(clips)] if states is None else states
    numbers = [x for number in {**FOLLOWS, **follows}.values() for x in (number if isinstance(number, list) else [number])]
    return sealed(struct.pack(f"<4IfI{len(numbers)}f", len(calls), len(states), len(ways), len(moves), fades, body, *numbers) + b"".join(calls) +
                  b"".join(name(called) + struct.pack("<I", of_clip) for called, of_clip in states) + b"".join(ways) + b"".join(map(name, moves)) + of_cat, version, b"CAT FILE")


def stage(picture, version=2, high=0.2):
    """The background of somebody's ultimate, as src/backdrop.h describes it. The game's camera sees half of its height so many metres high at a distance of one."""
    return sealed(struct.pack("<f", high) + picture, version, b"BACKDROP")


def speck():
    """Somebody so small and white that nobody sees them: for tests of all the rest."""
    return character(parts=[part("speck", *box((-0.001, 0, -0.001), (0.001, 0.002, 0.001)))])
