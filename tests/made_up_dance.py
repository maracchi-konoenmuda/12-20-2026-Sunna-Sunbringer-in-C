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
              ("Bip001 Neck", "Bip001 Spine2", (0, 0.1, 0), none), ("Bip001 Head", "Bip001 Neck", (0, 0.06, 0), none),
              ("Skn_L_Eye", "Bip001 Head", (-0.03, 0.05, 0.04), about("y", 90)), ("Skn_R_Eye", "Bip001 Head", (0.03, 0.05, 0.04), about("y", 90))]
    for x, side in (("L", -1), ("R", 1)):
        those += [(f"Bip001 {x} Clavicle", "Bip001 Spine2", (0.02 * side, 0.08, 0), none), (f"Bip001 {x} UpperArm", f"Bip001 {x} Clavicle", (0.07 * side, 0, 0), none),
                  (f"Bip001 {x} Forearm", f"Bip001 {x} UpperArm", (0.2 * side, 0, 0), none), (f"Bip001 {x} Hand", f"Bip001 {x} Forearm", (0.17 * side, 0, 0), none),
                  (f"Skn_{x}_ForeArm_Twist02", f"Bip001 {x} Forearm", (0.08 * side, 0, 0), none)]
        for finger in range(5):
            those += [(f"Bip001 {x} Finger{finger}{end}", f"Bip001 {x} {on}", (0.03 * side, 0, 0.01 * (2 - finger) * (end == "")), none) for end, on in (("", "Hand"), ("1", f"Finger{finger}"), ("2", f"Finger{finger}1"))]
    return [(called, parent, tuple(large * way for way in place), turn) for called, parent, place, turn in those]


def step(share):
    """How thigh, calf and foot are turned at that share of a round of walking on the spot: for half of it the foot is on the ground, and its heel comes up before the toes leave it, and is highest soon after."""
    heel = 80 * math.exp(-((share - 0.55) / 0.08) ** 2)  # degrees
    air = max(share - 0.5, 0) * 2
    ball = 0.1 * max(math.sin(math.tau * air), 0) + 0.04 * max(-math.sin(math.tau * air), 0) + 0.014 * math.sin(math.pi * air)  # low as it goes by the other one, as in the game
    down = math.radians(heel)
    raised = max(ball + 0.1 * math.sin(down) + 0.08 * math.cos(down) - 0.08, 0) + 0.01  # by so much the ankle is higher than with a straight leg
    low, high = 0.0, 1.5
    for _ in range(30):
        thigh = (low + high) / 2
        calf = math.asin(0.33 / 0.35 * math.sin(thigh))
        low, high = (thigh, high) if 0.33 * (1 - math.cos(thigh)) + 0.35 * (1 - math.cos(calf)) < raised else (low, thigh)
    leg, knee = both(about("x", -math.degrees(thigh)), DOWN), about("z", math.degrees(thigh + calf))
    x, y, z, w = both(leg, knee)
    return leg, knee, both((-x, -y, -z, w), about("x", heel))


SHAPES = "Fac_Mth_AaTalk", "Fac_Eye_Close"


def figure(large=1.0, bip="Bip001", arms_as_they_stand=70, clips=("MainCity_Idle_Loop", "MainCity_Stand_Dancing01_Loop", "MainCity_Stand_Dancing02_Loop"), mark=""):
    """Who stands with the arms down by so many degrees, breathes and turns head and eyes a little; and dances with arms, body and eyes, but for the feet. Mark: what stands in the names of their eyes."""
    those = bones(large)
    at = {one[0]: i for i, one in enumerate(those)}
    built = {called: turn for called, _, _, turn in those}

    def turning(called, frames, axis, degrees):
        return made_up.track(ROTATION, at[called], *(both(about(axis, degrees(f / frames * math.tau)), built[called]) for f in range(frames + 1)))
    stands = [track for x, side in (("L", 1), ("R", -1)) for track in [turning(f"Bip001 {x} UpperArm", 240, "z", lambda t, side=side: side * arms_as_they_stand)]]
    stands += [turning(f"Skn_{x}_Eye", 240, "y", lambda t: 3 * math.sin(t)) for x in "LR"]
    stands += [turning("Bip001 Head", 240, "y", lambda t: 5 * math.sin(t)), made_up.track(POSITION, at["Bip001"], *((0, large * (0.795 + 0.003 * math.cos(f / 240 * math.tau)), 0) for f in range(241)))]
    dances = [turning("Bip001 L UpperArm", 739, "z", lambda t: 40 * math.sin(12 * t)), turning("Bip001 R UpperArm", 739, "z", lambda t: 50 * math.sin(6 * t)),
              turning("Bip001 L Forearm", 739, "y", lambda t: 30 + 25 * math.sin(6 * t)), turning("Bip001 Spine", 739, "x", lambda t: 10 * math.sin(6 * t)),
              made_up.track(POSITION, at["Bip001"], *((0.05 * math.sin(f / 739 * 3 * math.tau), 0.78, 0) for f in range(740)))]
    dances += [turning(f"Skn_{x}_Eye", 739, "y", lambda t: 6 * math.sin(6 * t)) for x in "LR"]
    walks = [made_up.track(POSITION, at["Bip001"], (0, 0.78 * large, 0))]
    for x, late in (("L", 0), ("R", 0.5)):
        keys = [step((f / 71 + late) % 1) for f in range(72)]
        walks += [made_up.track(ROTATION, at[f"Bip001 {x} {bone}"], *(key[k] for key in keys)) for k, bone in enumerate(("Thigh", "Calf", "Foot"))]
    kinds = {"Idle": (STAND, stands, 241), "Danc": (DANCE, dances, 740), "Walk": (OTHER, walks, 72)}
    return made_up.character(bones=[made_up.bone(called.replace("Bip001", bip).replace("Skn_", f"Skn_{mark}") if "Eye" in called else called.replace("Bip001", bip), at.get(parent, -1), place, turn) for called, parent, place, turn in those],
                             parts=[made_up.part("body", *made_up.box((-0.1, 0, -0.1), (0.1, 1, 0.1)))], shapes=[made_up.shape(called, [(0, (0, 0.01, 0))]) for called in SHAPES],
                             clips=[made_up.clip(called, use, tracks, frames, rate=60) for called in clips for kind, (use, tracks, frames) in kinds.items() if f"_{kind}" in called])


def motion(late=0.0, crosses=False, kicks=False):
    """As long as Kei's. They step from side to side, wave, nod and look aside, with a key each half second; between two of them everything is on its way. Who crosses goes a metre to the side within 26.5 and
    29 s, then towards the audience, and back within 32.5 and 34.5. Who kicks has a foot go out as far as the leg reaches at 10.25 s, and at once back again."""
    keys, soft = [], bytes((64, 64, 64, 64, 0, 0, 0, 0, 127 - 64, 127 - 64, 127 - 64, 127 - 64, 127, 127, 127, 127)) * 4
    even = bytes((20,) * 8 + (107,) * 8) * 4

    def key(called, frame, place=(0, 0, 0), turn=(0, 0, 0, 1), goes=soft):
        keys.append(called.encode("cp932").ljust(15, b"\0") + struct.pack("<I7f", frame, *place, *turn) + goes)
    for n in range(102):
        frame, side = n * 15, (n // 2 % 2) * 2 - 1
        there, back = min(max((n - 53) / 5, 0), 1) * crosses, min(max((n - 65) / 4, 0), 1) * crosses
        aside, ahead = 0.6 * side + late - 11 * (there - back), 8 * (back - min(max((n - 58) / 6, 0), 1) * crosses)  # as MikuMikuDance has it, where they look the other way
        key("センター", frame, (aside, -0.35, ahead))
        lifted = n % 2  # one foot goes while the other stands: the left one while they go to its side
        for called, foot in (("左足ＩＫ", 1), ("右足ＩＫ", -1)):
            goes = lifted and foot == side
            key(called, frame, (aside if not goes else aside - 0.6 * side, 0.6 if goes else 0, ahead))
        key("上半身", frame, turn=about("y", 15 * side))
        key("頭", frame, turn=about("x", 8 * (-1) ** n))
        key("両目", frame, turn=about("y", 10 * (-1) ** n))
        key("左腕", frame, turn=about("z", 30 + 25 * (-1) ** n))
        key("右腕", frame, turn=about("z", -30 + 25 * (-1) ** n))
        key("左ひじ", frame, turn=about("y", 20 + 15 * side))
    if kicks:
        for frame, out in ((301, 0), (308, 1), (315, 0)):
            key("左足ＩＫ", frame, (-0.6 + late, 1.0, -7 * out), goes=even)
    mouth = [("あ".encode("cp932").ljust(15, b"\0") + struct.pack("<If", n * 9, n % 2 * 0.8)) for n in range(168)]
    return b"Vocaloid Motion Data 0002".ljust(50, b"\0") + struct.pack("<I", len(keys)) + b"".join(keys) + struct.pack("<I", len(mouth)) + b"".join(mouth)
