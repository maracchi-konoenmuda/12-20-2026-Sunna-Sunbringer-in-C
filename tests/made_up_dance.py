"""A made-up figure with the bones that carry a dance, and a made-up motion for MikuMikuDance: what tools/trio_dance.py makes the dance of three of, without the game's data and without Kei's motion."""

import math
import struct

import made_up
from made_up import DANCE, OTHER, POSITION, ROTATION, SHAPE, STAND

FINGERS = "親指", "人指", "中指", "薬指", "小指"
DOWN = -0.5, 0.5, -0.5, 0.5  # how a leg is built: along its x to the ground, and the knee bends about its z, which goes to the side


def both(a, b):
    (ax, ay, az, aw), (bx, by, bz, bw) = a, b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def about(axis, degrees):
    half = math.radians(degrees) / 2
    return tuple(math.sin(half) * (axis == other) for other in "xyz") + (math.cos(half),)


def bones(large=1.0):
    """Name, parent, where it is as its parent sees it, and how it is turned."""
    none, back = (0, 0, 0, 1), (-DOWN[0], -DOWN[1], -DOWN[2], DOWN[3])
    those = [("Bone_Root", "", (0, 0, 0), none), ("Bip001", "Bone_Root", (0, 0.8, 0), none), ("Bip001 Pelvis", "Bip001", (0, 0, 0), none)]
    for x, side in (("L", -1), ("R", 1)):
        those += [(f"Bip001 {x} Thigh", "Bip001 Pelvis", (0.08 * side, -0.03, 0), DOWN), (f"Bip001 {x} Calf", f"Bip001 {x} Thigh", (0.33, 0, 0), none),
                  (f"Bip001 {x} Foot", f"Bip001 {x} Calf", (0.35, 0, 0), back), (f"Bip001 {x} Toe0", f"Bip001 {x} Foot", (0, -0.08, 0.1), none)]
    those += [("Bip001 Spine", "Bip001 Pelvis", (0, 0.08, 0), none), ("Bip001 Spine1", "Bip001 Spine", (0, 0.08, 0), none), ("Bip001 Spine2", "Bip001 Spine1", (0, 0.08, 0), none),
              ("Bip001 Neck", "Bip001 Spine2", (0, 0.1, 0), none), ("Bip001 Head", "Bip001 Neck", (0, 0.06, 0), none)]
    for x, side in (("L", -1), ("R", 1)):
        those += [(f"Bip001 {x} Clavicle", "Bip001 Spine2", (0.02 * side, 0.08, 0), none), (f"Bip001 {x} UpperArm", f"Bip001 {x} Clavicle", (0.07 * side, 0, 0), none),
                  (f"Bip001 {x} Forearm", f"Bip001 {x} UpperArm", (0.2 * side, 0, 0), none), (f"Bip001 {x} Hand", f"Bip001 {x} Forearm", (0.17 * side, 0, 0), none),
                  (f"Skn_{x}_ForeArm_Twist02", f"Bip001 {x} Forearm", (0.08 * side, 0, 0), none)]
        for finger in range(5):
            those += [(f"Bip001 {x} Finger{finger}{end}", f"Bip001 {x} {on}", (0.03 * side, 0, 0.01 * (2 - finger) * (end == "")), none) for end, on in (("", "Hand"), ("1", f"Finger{finger}"), ("2", f"Finger{finger}1"))]
    return [(called, parent, tuple(large * way for way in place), turn) for called, parent, place, turn in those]


SHAPES = "Fac_Mth_AaTalk", "Fac_Eye_Close"


def figure(large=1.0, bip="Bip001", arms_as_they_stand=70, clips=("MainCity_Idle_Loop", "MainCity_Stand_Dancing01_Loop", "MainCity_Stand_Dancing02_Loop")):
    """Who stands with the arms down by so many degrees, breathes and turns the head a little; and dances with arms and body, but for the feet."""
    those = bones(large)
    at = {one[0]: i for i, one in enumerate(those)}
    built = {called: turn for called, _, _, turn in those}

    def turning(called, frames, axis, degrees):
        return made_up.track(ROTATION, at[called], *(both(about(axis, degrees(f / frames * math.tau)), built[called]) for f in range(frames + 1)))
    stands = [track for x, side in (("L", 1), ("R", -1)) for track in [turning(f"Bip001 {x} UpperArm", 240, "z", lambda t, side=side: side * arms_as_they_stand)]]
    stands += [turning("Bip001 Head", 240, "y", lambda t: 5 * math.sin(t)), made_up.track(POSITION, at["Bip001"], *((0, large * (0.795 + 0.003 * math.cos(f / 240 * math.tau)), 0) for f in range(241)))]
    dances = [turning("Bip001 L UpperArm", 739, "z", lambda t: 40 * math.sin(12 * t)), turning("Bip001 R UpperArm", 739, "z", lambda t: 50 * math.sin(6 * t)),
              turning("Bip001 L Forearm", 739, "y", lambda t: 30 + 25 * math.sin(6 * t)), turning("Bip001 Spine", 739, "x", lambda t: 10 * math.sin(6 * t)),
              made_up.track(POSITION, at["Bip001"], *((0.05 * math.sin(f / 739 * 3 * math.tau), 0.78, 0) for f in range(740)))]
    walks = [made_up.track(POSITION, at["Bip001"], (0, 0.78 * large, 0))]
    for x, late in (("L", 0), ("R", math.pi)):
        walks += [turning(f"Bip001 {x} Thigh", 71, "x", lambda t, late=late: 20 * math.sin(t + late) - 25 * max(math.cos(t + late), 0)),
                  made_up.track(ROTATION, at[f"Bip001 {x} Calf"], *(about("z", 10 + 50 * max(math.cos(f / 71 * math.tau + late), 0)) for f in range(72)))]
    kinds = {"Idle": (STAND, stands, 241), "Danc": (DANCE, dances, 740), "Walk": (OTHER, walks, 72)}
    return made_up.character(bones=[made_up.bone(called.replace("Bip001", bip), at.get(parent, -1), place, turn) for called, parent, place, turn in those],
                             parts=[made_up.part("body", *made_up.box((-0.1, 0, -0.1), (0.1, 1, 0.1)))], shapes=[made_up.shape(called, [(0, (0, 0.01, 0))]) for called in SHAPES],
                             clips=[made_up.clip(called, use, tracks, frames, rate=60) for called in clips for kind, (use, tracks, frames) in kinds.items() if f"_{kind}" in called])


def motion(late=0.0):
    """As long as Kei's. They step from side to side, wave and nod, with a key each half second; between two of them everything is on its way."""
    keys, soft = [], bytes((64, 64, 64, 64, 0, 0, 0, 0, 127 - 64, 127 - 64, 127 - 64, 127 - 64, 127, 127, 127, 127)) * 4

    def key(called, frame, place=(0, 0, 0), turn=(0, 0, 0, 1)):
        keys.append(called.encode("cp932").ljust(15, b"\0") + struct.pack("<I7f", frame, *place, *turn) + soft)
    for n in range(102):
        frame, side = n * 15, (n // 2 % 2) * 2 - 1
        aside = 0.6 * side + late
        key("センター", frame, (aside, -0.35, 0))
        lifted = n % 2  # one foot goes while the other stands: the left one while they go to its side
        for called, foot in (("左足ＩＫ", 1), ("右足ＩＫ", -1)):
            goes = lifted and foot == side
            key(called, frame, (aside if not goes else 0.0, 0.6 if goes else 0, 0))
        key("上半身", frame, turn=about("y", 15 * side))
        key("頭", frame, turn=about("x", 8 * (-1) ** n))
        key("左腕", frame, turn=about("z", 30 + 25 * (-1) ** n))
        key("右腕", frame, turn=about("z", -30 + 25 * (-1) ** n))
        key("左ひじ", frame, turn=about("y", 20 + 15 * side))
    mouth = [("あ".encode("cp932").ljust(15, b"\0") + struct.pack("<If", n * 9, n % 2 * 0.8)) for n in range(168)]
    return b"Vocaloid Motion Data 0002".ljust(50, b"\0") + struct.pack("<I", len(keys)) + b"".join(keys) + struct.pack("<I", len(mouth)) + b"".join(mouth)
