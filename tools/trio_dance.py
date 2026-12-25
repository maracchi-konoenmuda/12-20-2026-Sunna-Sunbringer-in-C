"""Makes the dance that three perform together out of a motion for MikuMikuDance and the game's own clip, for tools/extract_character to carry over onto each of them.

    python tools/trio_dance.py DANCE_C.vmd DANCE_L.vmd DANCE_R.vmd Sunna.character OUT_FOLDER

Beside Sunna.character are the files of the three, for how each of them stands and walks in the game.

The motion is Kei's, and is not in this repository: it may not be passed on, nor may what is made of it. It was made on the game's own figure of Sunna, so each bone of the body turns as the bone of
hers does that lies there. What is ours:
  - Hands and forearms go more smoothly from one pose to the next; the poses themselves, and the moment of each, stay.
  - From 38.13 s on the game's own clip is played, as that is what Kei's dance goes over into, and at 48 s Kei's last pose is taken.
  - What rounds knees, elbows and shoulders goes along as in her own clips.
  - Two parts of it come again 56 bars later (AGAIN), and between what is danced they stand (tools/stretches.py).

Each file it writes: "MOTION01", how many frames, how many a second, how many bones and shapes; of each bone its name (64 letters), and in each frame where it is and how it is turned as its parent
sees it (7 numbers); of each shape its name and how much of it there is. The first frame is where the dance begins in the song. "stretches.txt" beside them says of what they are joined, in frames, so
that each can be worked out by itself, and in seconds from when to when the game's own clip comes and from when to when it goes again.
"""

import pathlib
import re
import struct
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d

import footwork
import steps
import stretches
import measure_driving as measured
import mmd_motion as mmd
from stretches import line_of

RATE = 60
LARGE = 0.09          # metres for each unit of the motion: by how far her hips and feet go in the dance that both have
# Where Kei has each of them stand most of the time, in metres, along the game's x and z: the viewer says where that is on the stage, and she goes from there.
STANDS = {"C": (0, 0), "L": (-0.75, -0.74), "R": (0.75, -0.74)}
# Where they stand on the viewer's stage (tools/trio_faces.py writes it beside their files), where they would stand for the change of places, and when that is: it begins, takes so long to get there, ends, and so long back.
STAGE = {"C": (0, 0), "L": (-1.0, -0.85), "R": (1.0, -0.85)}
AS_THEY_TRADE = {"C": (0, 0), "L": (-0.8, -0.8), "R": (0.9, -0.9)}
TRADES = 25.0, 3.4, 33.0, 3.6
LARGER = {"C": 1.0, "L": 1.146, "R": 1.246}  # than Sunna, by their legs: their steps are as much larger
APART = 1.15          # metres from hips to hips
OWN_FROM, OWN_UNTIL = 38.13, 48.0  # seconds: from when until when the game's own clip is played
GOES_OVER = 0.5       # seconds that it takes to get into it, and out of it
OVER_THE_SKIRT = "over the skirt.npz"  # where the movement is written, if it is there
SNAPS = 12             # degrees that a knee may go the other way from one frame to the next: as much as in the game's dance
EYES_GO = 0.66        # of how far Kei turns the eyes: by that they go as far as the game's do in the dance that both have
CALM = 0.035          # seconds over which a hand is calmed on its way
LAST = 50.1
# The song, as the rehearsal video has it, in seconds. Kei begins 75 ms before beat 2 of bar 32, and not on a beat.
BAR_ONE, BAR, BARS = 0.1095, 4 * 60 / 156, 124
BEGINS = 48.111
# The parts of the song from which the performance can be begun, by the bar with which each begins.
PARTS = {"Intro": 1, "Verse 1": 9, "Verse 1, second half": 17, "Pre-chorus 1": 25, "Build 1": 29, "Chorus 1": 33, "Post-chorus 1": 49, "Drop 1": 57, "Verse 2": 65, "Verse 2, second half": 73,
         "Pre-chorus 2": 81, "Build 2": 85, "Break": 88, "Chorus 2": 93, "Post-chorus 2": 105, "Drop 2": 113, "Ending": 121}
# What comes again so many bars later: from which bar and beat until which, or until the last pose. The choreography goes on otherwise from bar 119 on, but Kei's last pose is only reached after a turn.
AGAIN_AFTER = 56
AGAIN = [("Chorus 2", (94, 3), (104, 1)), ("Drop 2", (113, 1), None)]
# How much further forwards each stands then than the first time, in metres on the stage: as the dancers of the rehearsal video do, by how long her legs are. In chorus 2, and sideways, it is no more than
# can be measured there, some 10 cm. Found from the foot on which each of them stands at 62.0 and 148.15 s, and at 88.0 and 174.15.
FORWARDS = {"Drop 2": {"C": -0.73, "L": -0.41, "R": -0.70}}
GOES_BACK = 2  # bars after that until they are again where the viewer has them stand
# Between the two they stand as each does in the game.
STANDS_BY = {"C": ("Sunbringer.Campus-Lead.form", "MC_Idle_Loop"), "L": ("Sunbringer.Lindverne.form", "MC_Idle_Loop"), "R": ("Sunbringer.character", "MC_Idle_Loop")}
DANCE = "MainCity_Stand_Dancing01_Loop"
# Degrees about the axes of the world by which a bone is to be turned all the time (x: forwards, y: to her left, z: to her right side). Kei's idle, which is that dance made after it, has head and
# hips 5 to 9 degrees further forwards than the animators; taken out, she looked over those who watch, which she does not in Kei's own video. So nothing is.
HABIT = {}
# Degrees by which the arms of the model that the motion was made on are built higher than those of the game's figure; all else of it is built the same. Found by laying the arms over a video of that
# model, and by the dance that both have: each by itself gives 9 to 12.
ARMS_HIGHER = 11.7
BY = {"Pelvis": "下半身", "Spine": "上半身", "Spine1": "上半身", "Spine2": "上半身2", "Neck": "首", "Head": "頭", "Skn_L_Eye": "両目", "Skn_R_Eye": "両目"}
for _x, _e in (("L", "左"), ("R", "右")):
    BY |= {f"{_x} Clavicle": _e + "肩", f"{_x} UpperArm": _e + "腕捩", f"{_x} Forearm": _e + "ひじ", f"{_x} Hand": _e + "手首", f"{_x} Thigh": _e + "足", f"{_x} Calf": _e + "ひざ",
           f"{_x} Foot": _e + "足ＩＫ", f"{_x} Toe0": _e + "足ＩＫ"}
    for _k, _finger in enumerate(("親指", "人指", "中指", "薬指", "小指")):
        BY |= {f"{_x} Finger{_k}{end}": _e + _finger + of for end, of in zip(("", "1", "2"), "０１２" if _k == 0 else "１２３")}
# Which shapes of her face those of the motion are, and how much of each.
MOUTH = {"あ": {"Fac_Mth_AaTalk": 1}, "い": {"Fac_Mth_Ii": 1}, "う": {"Fac_Mth_Uu": 1}, "え": {"Fac_Mth_Ee": 1}, "お": {"Fac_Mth_UuOo": 1}, "口角上げ": {"Fac_Mth_L_Up": 1, "Fac_Mth_R_Up": 1},
         "口横狭め": {"Fac_Mth_L_In": 1, "Fac_Mth_R_In": 1}, "口上": {"Fac_Mth_Up": 1}}
EYES = {"まばたき": {"Fac_Eye_Close": 1}, "笑い": {"Fac_Eye_Close": 1, "Fac_Eye_LowlidUp": 0.5}, "ウィンク右": {"Fac_Eye_R_Wink": 1}, "ウィンク２右": {"Fac_Eye_R_Wink": 1}, "ウィンク": {"Fac_Eye_L_Wink": 1},
        "じと目": {"Fac_Eye_HalfClose": 1}, "困る": {"Fac_Ebr_L_Sad": 1, "Fac_Ebr_R_Sad": 1}, "にこり": {"Fac_Ebr_L_Relax": 1, "Fac_Ebr_R_Relax": 1}}


def bar(number, beat=1):
    """When it begins in the song, or one of its beats. Both are counted from 1."""
    return BAR_ONE + BAR * (number - 1) + BAR / 4 * (beat - 1)


def frame(seconds):
    """Which one is nearest to that moment of the song."""
    return round((seconds - BEGINS) * RATE)


def score():
    """Of each stretch what it is called, its first frame, how many it has, and which one of the first 50 seconds it begins with; None for one in which they stand."""
    finished = round(LAST * RATE) + 1
    later = round(AGAIN_AFTER * BAR * RATE)
    those = [("Chorus 1 to drop 1", 0, finished, 0)]
    for name, begins, ends in AGAIN:
        first = frame(bar(*begins))
        last = frame(bar(*ends)) if ends else finished - 1 + later
        over = those[-1][1] + those[-1][2]
        those += [(f"Before {name.lower()}", over, first - over, None), (name, first, last - first + 1, first - later)]
    return those + [("After the last", those[-1][1] + those[-1][2], round(GOES_BACK * BAR * RATE), None)]


def said_of(those):
    """What tools/extract_character is told of the stretches (Together.cs)."""
    lines = [f"{'stands' if begins is None else 'dances'} {first} {count} {name}" for name, first, count, begins in those]
    for _, first, count, begins in those:
        if begins is not None:
            moments = [moment + (first - begins) / RATE for moment in (OWN_FROM - GOES_OVER / 2, OWN_FROM + GOES_OVER / 2, OWN_UNTIL, OWN_UNTIL + GOES_OVER)]
            if moments[0] * RATE < first + count and moments[3] * RATE > first:
                lines.append("game " + " ".join(f"{moment:.6f}" for moment in moments))
    return "".join(line + "\n" for line in lines)


def together(names):
    """What the viewer is told of the performance (read_dancers in src/somebody.c): who stands where, the one in the middle first, where in the song they dance, and its parts."""
    lines = [f"{right} {forwards} {name}" for name, (right, forwards) in zip(names, STAGE.values())]
    lines += [f"song {BEGINS} {bar(BARS + 1):.6f}"] + [f"part {bar(number):.6f} {name}" for name, number in PARTS.items()]
    return "".join(line + "\n" for line in lines)


class Figure:
    """The bones that carry her, and how she is in a clip."""

    def __init__(self, path):
        self.data = measured.Data(path)
        self.bones = [(name.replace("Bip001 ", ""), parent, np.array(built)) for name, parent, built in self.data.bones]
        self.at = {name: i for i, (name, _, _) in enumerate(self.bones)}
        place, turn = self.world([np.array(b[2][:3])[None] for b in self.bones], [mmd.unit(np.array(b[2][3:7]))[None] for b in self.bones])
        self.built_place, self.built_turn = [p[0] for p in place], [q[0] for q in turn]

    def world(self, places, turns):
        at, rounds = [], []
        for i, (_, parent, _) in enumerate(self.bones):
            at.append(places[i] if parent < 0 else at[parent] + mmd.turned(rounds[parent], places[i]))
            rounds.append(turns[i] if parent < 0 else mmd.unit(mmd.both(rounds[parent], turns[i])))
        return at, rounds

    def clip(self, name):
        """Of each bone where it is, how it is turned and how large it is in each frame, as its parent sees it; and how much of each shape there is."""
        clip = next(c for c in self.data.clips if c["name"].endswith(name) and c["frames"])
        frames = clip["frames"]

        def film(moves, target, numbers, still):
            at, keys = clip["tracks"].get((moves, target), (0, 0))
            if not keys:
                return np.tile(np.asarray(still, float), (frames, 1))
            own = np.frombuffer(self.data.data, "<f4", keys * numbers, at).reshape(keys, numbers).astype(float)
            return np.tile(own, (frames, 1)) if keys == 1 else own
        return (clip, [film(0, i, 3, b[2][:3]) for i, b in enumerate(self.bones)], [mmd.unit(film(1, i, 4, b[2][3:7])) for i, b in enumerate(self.bones)],
                {shape: film(3, i, 1, [0])[:, 0] for i, shape in enumerate(self.data.shapes)})


def about(x, y, z):
    line = np.radians([x, y, z])
    far = np.linalg.norm(line)
    return np.array([*(line * (np.sin(far / 2) / far if far else 0)), np.cos(far / 2)])


def shortest(a, b):
    """The turn that has one way go over into another."""
    a, b = mmd.unit(a), mmd.unit(b)
    return mmd.unit(np.concatenate([np.cross(a, b), 1 + np.sum(a * b, -1, keepdims=True)], -1))


def calmed(turns, seconds):
    """A bone's way from pose to pose without its small jerks. Where it rests or turns round it is left as it is: those are the poses, and the hits."""
    q = turns.copy()
    q[1:] *= np.cumprod(np.where(np.sum(q[1:] * q[:-1], -1) < 0, -1, 1))[:, None]
    wide = int(seconds * RATE * 2)
    weights = np.exp(-0.5 * (np.arange(-wide, wide + 1) / (seconds * RATE)) ** 2)
    weights /= weights.sum()
    padded = np.pad(q, ((wide, wide), (0, 0)), "edge")
    smooth = mmd.unit(np.stack([np.convolve(padded[:, k], weights, "valid") for k in range(4)], 1))
    speed = np.r_[0, mmd.far_apart(q[1:], q[:-1])] * RATE
    speed = np.convolve(np.pad(speed, 3, "edge"), np.ones(7) / 7, "valid")
    share = np.clip((speed - 40) / 160, 0, 1)
    share = np.convolve(np.pad(share, 6, "edge"), np.hanning(15)[1:-1] / np.hanning(15).sum(), "valid")
    return mmd.between(q, smooth, share[:, None])


def body_of(motion, her, seconds, lift):
    """How each bone of her body is turned in the world by that motion, and where her hips are."""
    rounds, gone = motion.at(seconds)
    rounds["両目"] = mmd.between(rounds["頭"], rounds["両目"], EYES_GO)
    turns = {}
    for bone, by in BY.items():
        higher = about(0, 0, 0 if not any(part in bone for part in ("UpperArm", "Forearm", "Hand", "Finger")) else -ARMS_HIGHER if bone.startswith("L ") else ARMS_HIGHER)
        turns[bone] = mmd.unit(mmd.both(rounds[by], mmd.both(higher, her.built_turn[her.at[bone]])))
    for bone, habit in HABIT.items():
        if habit != (0, 0, 0):  # as she faces then
            facing = line_of(rounds["下半身"]) * [0, 1, 0]
            facing = np.stack([about(*np.degrees(row)) for row in facing])
            turns[bone] = mmd.unit(mmd.both(mmd.both(facing, mmd.both(np.tile(about(*habit), (len(seconds), 1)), mmd.back(facing))), turns[bone]))
    # Her model has a bone between those two that Kei leaves alone; in the game's clip it turns by half of what the next one does.
    gone_round = lambda bone: mmd.both(turns[bone], mmd.back(her.built_turn[her.at[bone]])[None])
    turns["Spine1"] = mmd.unit(mmd.both(mmd.between(gone_round("Spine"), gone_round("Spine2"), 0.5), her.built_turn[her.at["Spine1"]][None]))
    hips = her.built_place[her.at["Pelvis"]] + gone["下半身"] * LARGE + [0, lift, 0]
    # Each leg goes from her hips to where the foot is to be: the knee bends about its own axis, and the thigh is turned no further than that takes.
    pelvis = mmd.both(turns["Pelvis"], mmd.back(her.built_turn[her.at["Pelvis"]])[None])
    # Where she stands so wide that a leg does not reach, her hips come down for it, over a few frames.
    for _ in range(6):
        short = np.zeros(len(seconds))
        for x, e in (("L", "左"), ("R", "右")):
            thigh, calf, foot = (her.at[f"{x} {bone}"] for bone in ("Thigh", "Calf", "Foot"))
            begins = hips + mmd.turned(pelvis, np.tile(her.built_place[thigh] - her.built_place[her.at["Pelvis"]], (len(seconds), 1)))
            way = her.built_place[foot] + gone[e + "足ＩＫ"] * LARGE + [0, lift, 0] - begins
            most = (np.linalg.norm(her.bones[calf][2][:3]) + np.linalg.norm(her.bones[foot][2][:3])) * 0.998
            down = -way[:, 1] - np.sqrt(np.maximum(most ** 2 - way[:, 0] ** 2 - way[:, 2] ** 2, 0))
            short = np.maximum(short, down)
        widest = np.max([np.roll(np.pad(short, 8), k)[8:-8] for k in range(-6, 7)], 0)
        ease = np.hanning(15)[1:-1] / np.hanning(15).sum()
        hips = hips - np.stack([np.zeros(len(seconds)), np.convolve(np.pad(widest, 6, "edge"), ease, "valid"), np.zeros(len(seconds))], 1)
    short = []
    for x, e in (("L", "左"), ("R", "右")):
        thigh, calf, foot = (her.at[f"{x} {bone}"] for bone in ("Thigh", "Calf", "Foot"))
        begins = hips + mmd.turned(pelvis, np.tile(her.built_place[thigh] - her.built_place[her.at["Pelvis"]], (len(seconds), 1)))
        ends = her.built_place[foot] + gone[e + "足ＩＫ"] * LARGE + [0, lift, 0]
        upper, lower = her.bones[calf][2][:3], her.bones[foot][2][:3]
        a, b = np.linalg.norm(upper), np.linalg.norm(lower)
        far = np.linalg.norm(ends - begins, axis=1)
        most = (a + b) * 0.9995
        short.append(np.maximum(far - most, 0))
        far = np.minimum(far, most)
        bend = np.pi - np.arccos(np.clip((a * a + b * b - far * far) / (2 * a * b), -1, 1))
        # A knee of these figures bends about its z.
        way = np.stack([np.zeros_like(bend), np.zeros_like(bend), np.sin(bend / 2), np.cos(bend / 2)], 1)
        ankle = upper + mmd.turned(way, np.tile(lower, (len(seconds), 1)))
        turns[f"{x} Thigh"] = mmd.unit(mmd.both(shortest(mmd.turned(turns[f"{x} Thigh"], ankle), ends - begins), turns[f"{x} Thigh"]))
        turns[f"{x} Calf"] = mmd.unit(mmd.both(turns[f"{x} Thigh"], way))
    return turns, hips, np.max(short, axis=0)


def on_their_feet(called, her, turns, hips, shift, stand, by_the_game, walk):
    """Has her stand on her feet (footwork.py), and bends her legs for it. Changes the turns of her legs, and gives where her hips are then."""
    count = len(hips)
    places = [np.tile(b[2][:3], (count, 1)) for b in her.bones]
    places[1] = hips
    at, rounds = her.world(places, [turns[i] for i in range(len(her.bones))])
    still, still_rounds = her.world(stand[1], stand[2])
    legs = [[her.at[f"{x} {bone}"] for bone in ("Thigh", "Calf", "Foot", "Toe0")] for x in "LR"]
    spots = []  # as she stands, of each foot what of its sole is under the ball and under the heel, as the foot sees it
    for thigh, calf, foot, toe in legs:
        ankle, ahead = still[foot][0], (still[toe][0] - still[foot][0]) * [1, 0, 1]
        under = [still[toe][0] * [1, 0, 1], (ankle - ahead * 0.35) * [1, 0, 1]]
        spots.append([mmd.turned(mmd.back(still_rounds[foot][0])[None], (spot - ankle)[None])[0] for spot in under])
    soles = np.stack([[at[leg[2]] + mmd.turned(rounds[leg[2]], np.tile(spot, (count, 1))) for spot in spots[k]] for k, leg in enumerate(legs)])
    goes_over = (by_the_game > 0.001) & (by_the_game < 0.999)
    moved, on = footwork.solve(soles, hips, shift, RATE, goes_over)
    footwork.told(called, soles, moved, on, RATE)
    hips = hips + moved[2]
    ankles = [at[leg[2]] + moved[k] for k, leg in enumerate(legs)]
    long = [np.linalg.norm(her.bones[leg[1]][2][:3]) + np.linalg.norm(her.bones[leg[2]][2][:3]) for leg in legs]
    hips, ankles, feet = steps.walked(called, np.arange(count) / RATE, hips, ankles, [rounds[leg[2]] for leg in legs], [her.bones[leg[3]][2][:3] for leg in legs], long[0], walk)
    names, parents = [name for name, _, _ in her.bones], [parent for _, parent, _ in her.bones]
    steps.recovers(called, np.arange(count) / RATE, turns, names)
    _, rounds = her.world(places, [turns[i] for i in range(len(her.bones))])
    steps.idles(called, np.arange(count) / RATE, hips, turns, rounds, names, parents)
    places[1] = hips
    at, rounds = her.world(places, [turns[i] for i in range(len(her.bones))])
    steps.arcs(called, np.arange(count) / RATE, at, turns, rounds, names, parents)
    steps.arms_answer(called, np.arange(count) / RATE, at, turns, rounds, names, parents)
    _, rounds = her.world(places, [turns[i] for i in range(len(her.bones))])
    pelvis = rounds[her.at["Pelvis"]]
    offs = [mmd.turned(pelvis, np.tile(mmd.turned(mmd.back(her.built_turn[her.at["Pelvis"]])[None], (her.built_place[leg[0]] - her.built_place[her.at["Pelvis"]])[None])[0], (count, 1))) for leg in legs]
    before = hips
    hips = within_reach(hips, offs, ankles, long)
    deep = np.argsort(hips[:, 1] - before[:, 1])[0]
    print(f"   her hips come down by up to {(before - hips)[deep, 1] * 100:.1f} cm for a leg to reach, at {deep / RATE:.2f} s; by over 3 cm in {np.mean((before - hips)[:, 1] > .03):.1%} of the frames: " + ", ".join(f"{a / RATE:.1f}-{b / RATE:.1f}" for a, b in footwork.runs((before - hips)[:, 1] > .03)))
    for k, (thigh, calf, foot, toe) in enumerate(legs):
        kept = feet[k]
        ankle, nearer = unsnapped(hips + offs[k], ankles[k], *(np.linalg.norm(her.bones[bone][2][:3]) for bone in (calf, foot)))
        print(f"   {'left' if k == 0 else 'right'} knee: {len(footwork.runs(nearer > 0.001))} times her foot goes more softly, by up to {nearer.max() * 100:.1f} cm, at {nearer.argmax() / RATE:.2f} s")
        upper, lower = bent_leg(her, rounds[thigh], hips + offs[k], ankle, calf, foot)
        turns[thigh] = mmd.unit(mmd.both(mmd.back(pelvis), upper))
        turns[calf] = mmd.unit(mmd.both(mmd.back(upper), lower))
        turns[foot] = mmd.unit(mmd.both(mmd.back(lower), kept))
    return hips


def walk_of(called, folder):
    """How that one walks in the game: where the balls of the feet and the ankles are, and how long a leg is. Nothing for who takes no steps of ours."""
    if called not in steps.WALKS:
        return None
    file, clip = steps.WALKS[called]
    own = Figure(folder / file)
    _, places, turns, _ = own.clip(clip)
    at, _ = own.world(places, turns)
    bone = {name: next(i for whole, i in own.at.items() if whole.endswith(name) and "Bip" in whole) for name in ("L Calf", "L Foot", "R Foot", "L Toe0", "R Toe0")}
    leg = sum(np.linalg.norm(own.bones[bone[name]][2][:3]) for name in ("L Calf", "L Foot"))
    return [at[bone[f"{x} Toe0"]] for x in "LR"], [at[bone[f"{x} Foot"]] for x in "LR"], leg


def stand_of(called, her, stand, folder):
    """How that one stands in the game, on her: turned alike, and her hips as high as her own legs are long."""
    file, clip = STANDS_BY[called]
    own = Figure(folder / file)
    _, places, turns, shapes = own.clip(clip)
    there = {re.sub("^Bip[0-9]+ ?", "", name): i for name, i in own.at.items()}
    count = len(places[1])
    on_her = {i: turns[there[name]] for name, i in her.at.items() if name in there and name and not name.startswith(("Skn", "Ctr"))}
    on_her[her.at["Bip001"]] = turns[there[""]]
    for x in "LR":  # an eye goes as far from how it was built
        eye, theirs = her.at[f"Skn_{x}_Eye"], next(i for name, i in own.at.items() if re.fullmatch(f"Skn_(...?_)?{x}_Eye", name))
        gone = mmd.both(mmd.unit(turns[theirs]), mmd.back(mmd.unit(own.bones[theirs][2][3:7]))[None])
        on_her[eye] = mmd.unit(mmd.both(gone, mmd.unit(her.bones[eye][2][3:7])[None]))
    hips = places[there[""]] / LARGER[called]
    at, _ = her.world([np.tile(b[2][:3], (count, 1)) if i != 1 else hips for i, b in enumerate(her.bones)], [on_her[i] if i in on_her else np.tile(mmd.unit(b[2][3:7]), (count, 1)) for i, b in enumerate(her.bones)])
    still, _ = her.world(stand[1], stand[2])
    high = np.mean([still[her.at[f"{x} Foot"]][0, 1] - at[her.at[f"{x} Foot"]][0, 1] for x in "LR"])
    return stretches.Film({1: hips + [0, high, 0]}, on_her, shapes)


def fitted_legs(her, legs):
    """For tools/stretches.py: has her legs reach where the ankles are to be, with the feet turned as they are to be."""
    long = [np.linalg.norm(her.bones[leg[1]][2][:3]) + np.linalg.norm(her.bones[leg[2]][2][:3]) for leg in legs]

    def fitted(hips, turns, ankles, feet):
        count, turns = len(hips), dict(turns)
        _, rounds = her.world([np.zeros((count, 3))] * len(her.bones), [turns[i] if i in turns else np.tile(mmd.unit(b[2][3:7]), (count, 1)) for i, b in enumerate(her.bones)])
        pelvis = rounds[her.at["Pelvis"]]
        offs = [mmd.turned(pelvis, np.tile(np.array(her.bones[leg[0]][2][:3]), (count, 1))) for leg in legs]
        # At both ends her hips are where the dance has them.
        ends = eased(np.minimum(np.arange(1, count + 1), np.arange(count, 0, -1)) / 12)[:, None]
        hips = hips + (within_reach(hips, offs, ankles, long) - hips) * ends
        for (thigh, calf, foot, _), off, ankle, kept in zip(legs, offs, ankles, feet):
            upper, lower = bent_leg(her, rounds[thigh], hips + off, ankle, calf, foot)
            turns[thigh], turns[calf], turns[foot] = (mmd.unit(mmd.both(mmd.back(above), below)) for above, below in ((pelvis, upper), (upper, lower), (lower, kept)))
        return hips, turns
    return fitted


def all_of_it(called, her, first, stand, follow, legs):
    """The first 50 seconds, what comes again of them, and how she stands in between."""
    those, films = score(), []
    for name, _, count, begins in those:
        forwards = FORWARDS.get(name, {}).get(called, 0) / LARGER[called]
        films.append(None if begins is None else first.part(begins, count, (0, 0, forwards)))
    for k, (_, _, count, begins) in enumerate(those):
        if begins is None:
            films[k] = stretches.standing(her, stand, films[k - 1], films[k + 1] if k + 1 < len(films) else None, count, BAR / 4 * RATE, legs, follow, fitted_legs(her, legs))
    return stretches.joined(films)


def within_reach(hips, offs, ankles, long):
    """Where she stands so wide that a leg does not reach, her hips come down for it, over a few frames."""
    ease = np.hanning(15)[1:-1] / np.hanning(15).sum()
    for _ in range(6):
        short = np.zeros(len(hips))
        for off, ankle, most in zip(offs, ankles, long):
            way, most = ankle - hips - off, most * 0.998
            short = np.maximum(short, -way[:, 1] - np.sqrt(np.maximum(most ** 2 - way[:, 0] ** 2 - way[:, 2] ** 2, 0)))
        widest = np.max([np.roll(np.pad(short, 8), k)[8:-8] for k in range(-6, 7)], 0)
        hips = hips - np.stack([np.zeros(len(hips)), np.convolve(np.pad(widest, 6, "edge"), ease, "valid"), np.zeros(len(hips))], 1)
    return hips


def knee(far, upper, lower):
    """By how many degrees it is bent where hip and ankle are so far apart."""
    return np.degrees(np.pi - np.arccos(np.clip((upper ** 2 + lower ** 2 - far ** 2) / (2 * upper * lower), -1, 1)))


def snapped(bend):
    """By how many degrees more than before a knee goes the other way from one frame to the next, where it was nearly straight between them."""
    return np.r_[0, np.maximum(np.diff(bend, 2), 0), 0]


def unsnapped(hip, ankle, upper, lower):
    """Where a leg is stretched and drawn in again within one frame the foot goes there more softly: for a few frames the ankle is a little nearer to the hip. Only as much as brings it down to what the game's dance has."""
    way = ankle - hip
    far = np.minimum(np.linalg.norm(way, axis=1), (upper + lower) * 0.9995)
    now, frames = far.copy(), np.arange(len(far))
    for _ in range(4):
        found = footwork.runs(np.convolve(snapped(knee(now, upper, lower)) > SNAPS, np.ones(3), "same") > 0)
        for a, b in found:
            at = a + int(snapped(knee(now, upper, lower))[a:b].argmax())
            rows = slice(max(at - 20, 0), at + 21)
            shows = np.clip((9 - np.abs(frames[rows] - at)) / 6, 0, 1)
            for wide in (0.6, 0.8, 1.0, 1.3, 1.6, 2.0, 2.5, 3.0):
                softer = now[rows] - shows * np.maximum(now[rows] - gaussian_filter1d(now[rows], wide, mode="nearest"), 0)
                if snapped(knee(softer, upper, lower))[at - rows.start - 3:at - rows.start + 4].max() <= SNAPS:
                    break
            now[rows] = softer
        if not found:
            break
    return ankle + way / np.linalg.norm(way, axis=1, keepdims=True) * (now - far)[:, None], far - now


def bent_leg(her, thigh, begins, ends, calf, foot):
    """How thigh and calf are turned so that the ankle comes there. The knee bends about its own axis, and the thigh is turned no further from how it was than that takes."""
    upper, lower = her.bones[calf][2][:3], her.bones[foot][2][:3]
    a, b = np.linalg.norm(upper), np.linalg.norm(lower)
    far = np.minimum(np.linalg.norm(ends - begins, axis=1), (a + b) * 0.9995)
    bend = np.pi - np.arccos(np.clip((a * a + b * b - far * far) / (2 * a * b), -1, 1))
    way = np.stack([np.zeros_like(bend), np.zeros_like(bend), np.sin(bend / 2), np.cos(bend / 2)], 1)
    ankle = upper + mmd.turned(way, np.tile(lower, (len(bend), 1)))
    thigh = mmd.unit(mmd.both(shortest(mmd.turned(thigh, ankle), ends - begins), thigh))
    return thigh, mmd.unit(mmd.both(thigh, way))


def arms_out(called, her, film, path):
    """Has the arms go outwards where they would be in her skirt, by what tools/over_the_skirt.py found in files made before. Without that they stay as they are."""
    if not path.exists():
        return
    with np.load(path) as found:
        lines = {x: found[f"{called} {x}"] for x in "LR" if f"{called} {x}" in found}
    count = len(film)
    if any(len(line) != count for line in lines.values()):
        sys.exit(f"{path} is of another dance: it has {[len(line) for line in lines.values()]} frames, and this one {count}.")
    for x, line in lines.items():
        arm = above = her.at[f"{x} UpperArm"]
        chain = []
        while above >= 0:
            chain.append(above)
            above = her.bones[above][1]
        round_it = np.tile([0, 0, 0, 1.0], (count, 1))
        for i in reversed(chain[1:]):
            round_it = mmd.unit(mmd.both(round_it, film.turns.get(i, np.tile(mmd.unit(her.bones[i][2][3:7]), (count, 1)))))
        film.turns[arm] = mmd.unit(mmd.both(mmd.back(round_it), mmd.both(stretches.turn_of(line), mmd.both(round_it, film.turns[arm]))))
        print(f"   {called} {x}: her arm goes outwards for her skirt in {np.mean(np.linalg.norm(line, axis=1) > 0.02):.1%} of the frames, by up to {np.degrees(np.linalg.norm(line, axis=1)).max():.0f} degrees")


def alongside(her, films):
    """What rounds her joints, as a matter of how those are bent: found from her own clips. For each such bone, of its place and its turn."""
    groups = {side: [f"{side} {b}" for b in ("Clavicle", "UpperArm", "Forearm", "Hand", "Thigh", "Calf", "Foot")] for side in "LR"}

    def bent(turns, side):
        lines = [line_of(mmd.both(mmd.back(mmd.unit(her.bones[her.at[b]][2][3:7]))[None], turns[her.at[b]])) for b in groups[side]]
        x = np.concatenate(lines, 1)
        return np.concatenate([np.ones((len(x), 1)), x, x * x, x[:, 6:9] * x[:, 9:12], x[:, 12:15] * x[:, 15:18]], 1)
    learned = {}
    for i, (name, parent, built) in enumerate(her.bones):
        side = next((s for s in "LR" if name.startswith(f"Skn_{s}_") and any(w in name for w in ("Fix", "Adv", "Twist", "Shake", "Elbow", "Clavicle", "RouTui", "Pelvis", "Finesse"))), None)
        if not side:
            continue
        x = np.concatenate([bent(turns, side) for _, _, turns, _ in films])
        inverse = np.linalg.solve(x.T @ x + np.eye(x.shape[1]) * 0.02 * len(x) * 0.05, x.T)
        place = np.concatenate([places[i] for _, places, _, _ in films])
        line = np.concatenate([line_of(mmd.both(mmd.back(mmd.unit(built[3:7]))[None], turns[i])) for _, _, turns, _ in films])
        learned[i] = (side, inverse @ place, inverse @ line, place.min(0), place.max(0), line.min(0), line.max(0))

    def follow(turns):
        x = {side: bent(turns, side) for side in "LR"}
        out = {}
        for i, (side, by_place, by_line, low, high, low_line, high_line) in learned.items():
            line = np.clip(x[side] @ by_line, low_line, high_line)
            far = np.linalg.norm(line, axis=1, keepdims=True)
            turn = np.concatenate([line * np.where(far < 1e-6, 0.5, np.sin(far / 2) / np.maximum(far, 1e-6)), np.cos(far / 2)], 1)
            out[i] = (np.clip(x[side] @ by_place, low, high), mmd.unit(mmd.both(mmd.unit(her.bones[i][2][3:7])[None], turn)))
        return out
    return follow


def room(paths):
    """How far each of them has to be somewhere else at each moment, in metres on the stage, so that they do not run into one another. As they dance on the spot they stand further apart than in the
    motion, as they are larger; as they change places they are as far from one another as there, and where that is too near each goes out of the way."""
    count = len(next(iter(paths.values())))
    seconds = np.arange(count) / RATE
    near = eased((seconds - TRADES[0]) / TRADES[1]) * (1 - eased((seconds - TRADES[2]) / TRADES[3]))
    moved = {who: np.outer(near, np.subtract(AS_THEY_TRADE[who], STAGE[who])) for who in paths}
    wide = np.exp(-0.5 * (np.arange(-60, 61) / 18) ** 2)
    wide /= wide.sum()
    for _ in range(60):
        push = {who: np.zeros((count, 2)) for who in paths}
        for a, b in ("CL", "CR", "LR"):
            way = paths[a] + STAGE[a] + moved[a] - paths[b] - STAGE[b] - moved[b]
            far = np.linalg.norm(way, axis=1, keepdims=True)
            need = np.maximum(APART - far, 0) / 2 * way / np.maximum(far, 1e-6)
            push[a], push[b] = push[a] + need, push[b] - need
        for who in paths:
            moved[who] = moved[who] + np.stack([np.convolve(np.pad(push[who][:, k], 60, "edge"), wide, "valid") for k in range(2)], 1)
    ends = eased((seconds - LAST + 2.2) / 1.8)[:, None]  # and in the last turn each comes to where she stands afterwards
    for who in paths:
        moved[who] = moved[who] - ends * (paths[who][-1:] + moved[who][-1:])
    least = {a + b: np.linalg.norm(paths[a] + STAGE[a] + moved[a] - paths[b] - STAGE[b] - moved[b], axis=1) for a, b in ("CL", "CR", "LR")}
    print("nearest to one another:", ", ".join(f"{pair} {far.min():.2f} m at {far.argmin() / RATE:.1f} s" for pair, far in least.items()),
          "; moved by up to", ", ".join(f"{who} {np.linalg.norm(m, axis=1).max():.2f} m, {np.linalg.norm(np.diff(m, axis=0), axis=1).max() * RATE:.2f} m/s" for who, m in moved.items()))
    return moved


def eased(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def main():
    *dances, character, out = map(pathlib.Path, sys.argv[1:])
    her = Figure(character)
    own, places, turns, shapes = her.clip(DANCE)
    stand = her.clip("MainCity_Idle_Loop")
    lift = np.mean([her.world(stand[1], stand[2])[0][her.at[f"{x} Foot"]][0, 1] - her.built_place[her.at[f"{x} Foot"]][1] for x in "LR"])
    films = [her.clip(name) for name in (DANCE, "MainCity_Stand_Dancing02_Loop")] + [stand]
    follow = alongside(her, films)
    seconds = np.arange(round(LAST * RATE) + 1) / RATE
    frames = np.clip((seconds - OWN_FROM) * own["rate"], 0, own["frames"] - 1)
    whole, part = np.minimum(frames.astype(int), own["frames"] - 2), (frames - np.minimum(frames.astype(int), own["frames"] - 2))[:, None]
    by_the_game = eased((seconds - OWN_FROM + GOES_OVER / 2) / GOES_OVER) * (1 - eased((seconds - OWN_UNTIL) / GOES_OVER))
    out.mkdir(parents=True, exist_ok=True)
    made = {}
    for path, called in zip(dances, "CLR"):
        motion = mmd.Motion(path)
        rounds, hips, short = body_of(motion, her, seconds, lift)
        kei = {}
        steps.look_there(called, rounds, seconds, lambda bone: her.built_turn[her.at[bone]])
        rounds["Bip001"] = mmd.unit(mmd.both(rounds["Pelvis"], mmd.back(mmd.unit(her.bones[her.at["Pelvis"]][2][3:7]))[None]))
        for bone, turn in rounds.items():
            i = her.at[bone]
            parent = her.bones[her.bones[i][1]][0]
            kei[i] = turn if parent not in rounds else mmd.unit(mmd.both(mmd.back(rounds[parent]), turn))
        for side in "LR":
            for bone in ("UpperArm", "Forearm", "Hand"):
                i = her.at[f"{side} {bone}"]
                kei[i] = calmed(kei[i], CALM if bone != "UpperArm" else CALM / 2)
        # Where the game's clip begins she is where Kei has her; and Kei's last pose is where the clip has taken her.
        game_hips = places[1][whole] * (1 - part) + places[1][whole + 1] * part
        near = lambda moment: np.abs(seconds - moment) < 0.1
        flat = np.array([1, 0, 1])
        into = (hips[near(OWN_FROM)].mean(0) - game_hips[near(OWN_FROM)].mean(0)) * flat
        later = (game_hips[near(OWN_UNTIL)].mean(0) + into - hips[near(OWN_UNTIL)].mean(0)) * flat
        share = by_the_game[:, None]
        hips = (hips + later * (seconds > (OWN_FROM + OWN_UNTIL) / 2)[:, None]) * (1 - share) + (game_hips + into) * share
        final = {i: np.tile(mmd.unit(b[2][3:7]), (len(seconds), 1)) for i, b in enumerate(her.bones)}
        for i, turn in kei.items():
            final[i] = mmd.between(turn, mmd.between(turns[i][whole], turns[i][whole + 1], part), share)
        hips = hips - [STANDS[called][0], 0, STANDS[called][1]]
        made[called] = hips, short, kei, final, into, share, motion
    shifts = room({who: one[0][:, [0, 2]] * LARGER[who] for who, one in made.items()})
    paths = {}
    for called, (hips, short, kei, final, into, share, motion) in made.items():
        shift = np.insert(shifts[called] / LARGER[called], 1, 0, axis=1)
        hips = on_their_feet(called, her, final, hips, shift, stand, by_the_game, walk_of(called, character.parent))
        beside = follow(final)
        spots = {i: np.tile(b[2][:3], (len(seconds), 1)) for i, b in enumerate(her.bones)}
        spots[1] = hips
        for i, (place, turn) in beside.items():
            spots[i] = place * (1 - share) + (places[i][whole] * (1 - part) + places[i][whole + 1] * part) * share
            final[i] = mmd.between(turn, mmd.between(turns[i][whole], turns[i][whole + 1], part), share)
        face = {}
        for table, goes in ((MOUTH, 0), (EYES, 1)):
            for name, those in table.items():
                much = motion.shape(name, seconds) * (1 - by_the_game * goes)
                for shape, share_of in those.items():
                    face[shape] = np.clip(face.get(shape, 0) + much * share_of, 0, 1)
        for shape, much in shapes.items():
            if shape.startswith(("Fac_Eye", "Fac_Ebr")):
                face[shape] = np.clip(face.get(shape, 0) + (much[whole] * (1 - part[:, 0]) + much[whole + 1] * part[:, 0]) * by_the_game, 0, 1)
        moved = [i for i in range(len(her.bones)) if i in kei or i in beside or i == 1]
        legs = [[her.at[f"{x} {bone}"] for bone in ("Thigh", "Calf", "Foot", "Toe0")] for x in "LR"]
        film = all_of_it(called, her, stretches.Film({i: spots[i] for i in moved}, {i: final[i] for i in moved}, face), stand_of(called, her, stand, character.parent), follow, legs)
        arms_out(called, her, film, out / OVER_THE_SKIRT)
        paths[called] = film.places[1][:, [0, 2]] * LARGER[called] + STAGE[called]
        with open(out / f"{called}.motion", "wb") as file:
            file.write(b"MOTION01" + struct.pack("<IfII", len(film), RATE, len(moved), len(face)))
            for i in moved:
                file.write(her.data.bones[i][0].encode().ljust(64, b"\0") + np.concatenate([film.places[i], film.turns[i]], 1).astype("<f4").tobytes())
            for shape, much in film.shapes.items():
                file.write(shape.encode().ljust(64, b"\0") + np.asarray(much, "<f4").tobytes())
        at, _ = her.world([spots[i] for i in range(len(her.bones))], [final[i] for i in range(len(her.bones))])
        ankles = [at[her.at[f"{x} Foot"]][:, 1] for x in "LR"]
        print(f"{called}: {len(film)} frames, {len(moved)} bones, {len(face)} shapes; hips {hips[:, 1].min():.3f} to {hips[:, 1].max():.3f} m high, lowest ankle {np.min(ankles):.3f} m (built {her.built_place[her.at['L Foot']][1] + lift:.3f}), a leg too short by {short.max() * 100:.1f} cm at most, "
              f"over 1 cm in {np.mean(short > .01):.1%} of the frames; goes from {hips[:, [0, 2]].min(0).round(2)} to {hips[:, [0, 2]].max(0).round(2)}")

    (out / "stretches.txt").write_text(said_of(score()), encoding="utf-8", newline="\n")
    far = {a + b: np.linalg.norm(paths[a] - paths[b], axis=1) for a, b in ("CL", "CR", "LR")}
    print("on their feet they are nearest to one another:", ", ".join(f"{pair} {one.min():.2f} m at {one.argmin() / RATE:.1f} s" for pair, one in far.items()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
