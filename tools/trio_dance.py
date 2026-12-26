"""Makes the dance that three perform together out of a motion for MikuMikuDance and the game's own clip, for tools/extract_character to carry over onto each of them.

    python tools/trio_dance.py DANCE_C.vmd DANCE_L.vmd DANCE_R.vmd Sunna.character OUT_FOLDER

Beside Sunna.character are the files of the three, for how each of them stands and walks in the game.

The motion is Kei's, and is not in this repository: it may not be passed on, nor may what is made of it. It was made on the game's own figure of Sunna, so each bone of the body turns as the bone of
hers does that lies there. What is ours:
  - Hands and forearms go more smoothly from one pose to the next; the poses themselves, and the moment of each, stay.
  - From 38.13 s on the game's own clip is played, as that is what Kei's dance goes over into, and at 48 s Kei's last pose is taken.
  - What rounds knees, elbows and shoulders goes along as in her own clips.
  - Two parts of it come again 56 bars later (AGAIN), and between what is danced they stand (tools/stretches.py).
  - Before it they stand hand in hand, in a key pose (tools/hand_in_hand.py). That is read from "key poses.json" in OUT_FOLDER, which is not in this repository either.

Each file it writes is a movement file (tools/movement.py), whose first frame is where the dance begins in the song. "stretches.txt" beside them says of what they are joined, in frames, so that each can be
worked out by itself, and in seconds from when to when the game's own clip comes and from when to when it goes again. At the end it says how many faults tools/motion_faults.py finds in each stretch.
"""

import pathlib
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d

import footwork
import hand_in_hand
import mmd_motion as mmd
import motion_faults
import movement
import steps
import stretches
from movement import ROOT, Figure, Movement
from stretches import eased, line_of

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
KEI_BEGINS = 48.111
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
# Hand in hand: from which bar and beat they go there, when their hands meet, and until when they hold them. In the video the hands go up 0.35 s after they have met, and then all three bow; until that is made too they
# stand so until the next part of the song.
HAND_IN_HAND = "Hand in hand"
SETS_OFF, HOLDS, LETS_GO = (22, 1), (23, 3), (25, 1)
KEY_POSES = "key poses.json"
OURS = "ours"          # what a stretch begins with that is not taken from the first 50 seconds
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


EARLIER = round((KEI_BEGINS - bar(*SETS_OFF)) * RATE)  # frames that are before Kei's
BEGINS = KEI_BEGINS - EARLIER / RATE  # where in the song the first frame is


def frame(seconds):
    """Which one is nearest to that moment of the song."""
    return round((seconds - BEGINS) * RATE)


def score():
    """Of each stretch what it is called, its first frame, how many it has, and which one of the first 50 seconds it begins with; None for one in which they stand, and OURS for one that is made of key poses."""
    finished = round(LAST * RATE) + 1
    later = round(AGAIN_AFTER * BAR * RATE)
    ours = frame(bar(*LETS_GO))
    those = [(HAND_IN_HAND, 0, ours, OURS), ("Before chorus 1", ours, EARLIER - ours, None), ("Chorus 1 to drop 1", EARLIER, finished, 0)]
    for name, begins, ends in AGAIN:
        first = frame(bar(*begins))
        last = frame(bar(*ends)) if ends else EARLIER + finished - 1 + later
        over = those[-1][1] + those[-1][2]
        those += [(f"Before {name.lower()}", over, first - over, None), (name, first, last - first + 1, first - later - EARLIER)]
    return those + [("After the last", those[-1][1] + those[-1][2], round(GOES_BACK * BAR * RATE), None)]


def said_of(those):
    """What tools/extract_character is told of the stretches (Together.cs)."""
    lines = [f"{'stands' if begins is None else 'dances'} {first} {count} {name}" for name, first, count, begins in those]
    for _, first, count, begins in those:
        if begins not in (None, OURS):
            moments = [moment + (first - begins) / RATE for moment in (OWN_FROM - GOES_OVER / 2, OWN_FROM + GOES_OVER / 2, OWN_UNTIL, OWN_UNTIL + GOES_OVER)]
            if moments[0] * RATE < first + count and moments[3] * RATE > first:
                lines.append("game " + " ".join(f"{moment:.6f}" for moment in moments))
    return "".join(line + "\n" for line in lines)


def together(names):
    """What the viewer is told of the performance (read_dancers in src/somebody.c): who stands where, the one in the middle first, where in the song they dance, and its parts."""
    lines = [f"{right} {forwards} {name}" for name, (right, forwards) in zip(names, STAGE.values())]
    lines += [f"song {BEGINS} {bar(BARS + 1):.6f}"] + [f"part {bar(number):.6f} {name}" for name, number in PARTS.items()]
    return "".join(line + "\n" for line in lines)


def about(x, y, z):
    line = np.radians([x, y, z])
    far = np.linalg.norm(line)
    return np.array([*(line * (np.sin(far / 2) / far if far else 0)), np.cos(far / 2)])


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
    # Each leg goes from her hips to where the foot is to be, and where she stands so wide that it does not reach her hips come down for it.
    pelvis = mmd.both(turns["Pelvis"], mmd.back(her.built_turn[her.at["Pelvis"]])[None])
    offs = [mmd.turned(pelvis, np.tile(her.built_place[leg[0]] - her.built_place[her.at["Pelvis"]], (len(seconds), 1))) for leg in her.legs]
    ankles = [her.built_place[leg[2]] + gone[e + "足ＩＫ"] * LARGE + [0, lift, 0] for leg, e in zip(her.legs, "左右")]
    hips = her.within_reach(hips, lambda hips: [ankle - (hips + off) for off, ankle in zip(offs, ankles)])  # summed up in this order the finished dance stays as it is to the last digit
    short = []
    for x, leg, off, ankle, long in zip("LR", her.legs, offs, ankles, her.long):
        short.append(np.maximum(np.linalg.norm(ankle - (hips + off), axis=1) - long * 0.9995, 0))
        turns[f"{x} Thigh"], turns[f"{x} Calf"] = her.bent_leg(leg, turns[f"{x} Thigh"], hips + off, ankle)
    return turns, hips, np.max(short, axis=0)


def on_their_feet(called, her, turns, hips, shift, stand, by_the_game, walk):
    """Has her stand on her feet (footwork.py), and bends her legs for it. Changes the turns of her legs, and gives where her hips are then."""
    count = len(hips)
    legs, (still, still_rounds) = her.legs, stand.world()
    at, rounds = her.world({her.hips: hips}, turns, count)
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
    hips, ankles, feet = steps.walked(called, np.arange(count) / RATE, hips, ankles, [rounds[leg[2]] for leg in legs], [her.bones[leg[3]][2][:3] for leg in legs], her.long[0], walk)
    names, parents = [name for name, _, _ in her.bones], [parent for _, parent, _ in her.bones]
    steps.recovers(called, np.arange(count) / RATE, turns, names)
    _, rounds = her.world({}, turns, count)
    steps.idles(called, np.arange(count) / RATE, hips, turns, rounds, names, parents)
    at, rounds = her.world({her.hips: hips}, turns, count)
    steps.arcs(called, np.arange(count) / RATE, at, turns, rounds, names, parents)
    steps.arms_answer(called, np.arange(count) / RATE, at, turns, rounds, names, parents)
    _, rounds = her.world({}, turns, count)
    pelvis = rounds[her.at["Pelvis"]]
    offs = [mmd.turned(pelvis, np.tile(mmd.turned(mmd.back(her.built_turn[her.at["Pelvis"]])[None], (her.built_place[leg[0]] - her.built_place[her.at["Pelvis"]])[None])[0], (count, 1))) for leg in legs]
    before = hips
    hips = her.within_reach(hips, lambda hips: [ankle - hips - off for off, ankle in zip(offs, ankles)])
    deep = np.argsort(hips[:, 1] - before[:, 1])[0]
    print(f"   her hips come down by up to {(before - hips)[deep, 1] * 100:.1f} cm for a leg to reach, at {deep / RATE:.2f} s; by over 3 cm in {np.mean((before - hips)[:, 1] > .03):.1%} of the frames: " + ", ".join(f"{a / RATE:.1f}-{b / RATE:.1f}" for a, b in footwork.runs((before - hips)[:, 1] > .03)))
    for k, (thigh, calf, foot, toe) in enumerate(legs):
        kept = feet[k]
        ankle, nearer = unsnapped(hips + offs[k], ankles[k], *(np.linalg.norm(her.bones[bone][2][:3]) for bone in (calf, foot)))
        print(f"   {'left' if k == 0 else 'right'} knee: {len(footwork.runs(nearer > 0.001))} times her foot goes more softly, by up to {nearer.max() * 100:.1f} cm, at {nearer.argmax() / RATE:.2f} s")
        upper, lower = her.bent_leg(legs[k], rounds[thigh], hips + offs[k], ankle)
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
    at, _ = own.clip(clip).world(only=[i for leg in own.legs for i in leg])
    return [at[toe] for _, _, _, toe in own.legs], [at[foot] for _, _, foot, _ in own.legs], own.long[0]


def stand_of(called, her, stand, folder):
    """How that one stands in the game, on her: turned alike, and her hips as high as her own legs are long."""
    file, clip = STANDS_BY[called]
    own = Figure(folder / file)
    theirs = own.clip(clip)
    on_her = {i: theirs.turns[own.at[name]] for name, i in her.at.items() if name in own.at and not name.startswith(("Skn", "Ctr"))}
    for x in "LR":  # an eye goes as far from how it was built
        eye, its = her.at[f"Skn_{x}_Eye"], own.at[f"Skn_{x}_Eye"]
        gone = mmd.both(mmd.unit(theirs.turns[its]), mmd.back(mmd.unit(own.bones[its][2][3:7]))[None])
        on_her[eye] = mmd.unit(mmd.both(gone, mmd.unit(her.bones[eye][2][3:7])[None]))
    hips = theirs.places[own.hips] / LARGER[called]
    at, _ = her.world({her.hips: hips}, on_her, len(theirs))
    still, _ = stand.world()
    high = np.mean([still[foot][0, 1] - at[foot][0, 1] for _, _, foot, _ in her.legs])
    return Movement(her, {her.hips: hips + [0, high, 0]}, on_her, theirs.shapes)


def hand_in_hand_of(her, films, stands, folder, pose, follow):
    """How each goes to where they hold hands, and stands there so: worked out for all of them at once, on their own bones. Films: of each her first 50 seconds; stands: how each stands, on her."""
    held = frame(bar(*LETS_GO)) - frame(bar(*HOLDS))
    own, out = {}, {}
    for called, (file, clip) in STANDS_BY.items():
        theirs = Figure(folder / file).clip(clip)
        rows = np.arange(-held, 0) % (len(theirs) - 1)  # so that it goes on from here as she stands afterwards
        own[called] = Movement(theirs.her, {i: way[rows] for i, way in theirs.places.items()}, {i: turn[rows] for i, turn in theirs.turns.items()}, {}, theirs.rate)
    print(f"{HAND_IN_HAND}:")
    for called, arms in hand_in_hand.standing_so(pose, own).items():
        film, stand, there = films[called], stands[called], own[called].her
        rows = np.arange(-held, 0) % (len(stand) - 1)
        turns = {i: turn[rows] for i, turn in stand.turns.items()} | {her.at[there.bones[i][0]]: turn for i, turn in arms.items()}
        moved = np.subtract(pose[called]["stands"], STAGE[called]) / LARGER[called]
        still, feet = stand.world([0])
        hips, turns = stretches.fitted(her, stand.places[her.hips][rows], turns, *([np.tile(those[foot][0], (held, 1)) for _, _, foot, _ in her.legs] for those in (still, feet)), between=False)
        beside = follow(turns)
        places = {i: np.tile(np.array(her.bones[i][2][:3]), (held, 1)) for i in film.places} | {i: place for i, (place, _) in beside.items()} | {her.hips: hips + [moved[0], 0, moved[1]]}
        turns |= {i: turn for i, (_, turn) in beside.items()}
        holds = Movement(her, places, {i: turns[i] if i in turns else np.tile(mmd.unit(her.bones[i][2][3:7]), (held, 1)) for i in film.turns},
                         {name: stand.shapes[name][rows] if name in stand.shapes else np.zeros(held) for name in film.shapes})
        # She goes there as if she came from there, backwards.
        goes = stretches.standing(her, stand.backwards(), holds.backwards(), None, frame(bar(*HOLDS)), BAR / 4 * RATE, follow, aside(her, pose[called])).backwards()
        out[called] = movement.joined([goes, holds])
    return out


def aside(her, pose):
    """What the arms do beside a stretch in which they hold hands, from its edge on."""
    return lambda turns: hand_in_hand.aside(her, pose["arms"], turns, np.arange(1, len(next(iter(turns.values()))) + 1))


def all_of_it(called, her, first, ours, stand, follow, pose):
    """The first 50 seconds, what is before them, what comes again of them, and how she stands in between. Ours: how she goes to the key pose and holds it."""
    those, films = score(), []
    for name, _, count, begins in those:
        forwards = FORWARDS.get(name, {}).get(called, 0) / LARGER[called]
        films.append(None if begins is None else ours if begins == OURS else first.part(begins, count, (0, 0, forwards)))
    for k, (_, _, count, begins) in enumerate(those):
        if begins is None:
            films[k] = stretches.standing(her, stand, films[k - 1], films[k + 1] if k + 1 < len(films) else None, count, BAR / 4 * RATE, follow,
                                          aside(her, pose) if those[k - 1][3] == OURS else None)
    return movement.joined(films)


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
        arm = her.at[f"{x} UpperArm"]
        above = her.bones[arm][1]
        round_it = film.world(only=[above])[1][above]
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
        x = np.concatenate([bent(film.turns, side) for film in films])
        inverse = np.linalg.solve(x.T @ x + np.eye(x.shape[1]) * 0.02 * len(x) * 0.05, x.T)
        place = np.concatenate([film.places[i] for film in films])
        line = np.concatenate([line_of(mmd.both(mmd.back(mmd.unit(built[3:7]))[None], film.turns[i])) for film in films])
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


def main():
    *dances, character, out = map(pathlib.Path, sys.argv[1:])
    her = Figure(character)
    own = her.clip(DANCE)
    places, turns, shapes = own.places, own.turns, own.shapes
    stand = her.clip("MainCity_Idle_Loop")
    lift = np.mean([stand.world()[0][foot][0, 1] - her.built_place[foot][1] for _, _, foot, _ in her.legs])
    follow = alongside(her, [her.clip(name) for name in (DANCE, "MainCity_Stand_Dancing02_Loop")] + [stand])
    try:
        pose = hand_in_hand.read(out / KEY_POSES, HAND_IN_HAND)
    except movement.Wrong as why:
        sys.exit(str(why))
    seconds = np.arange(round(LAST * RATE) + 1) / RATE
    frames = np.clip((seconds - OWN_FROM) * own.rate, 0, len(own) - 1)
    whole, part = np.minimum(frames.astype(int), len(own) - 2), (frames - np.minimum(frames.astype(int), len(own) - 2))[:, None]
    by_the_game = eased((seconds - OWN_FROM + GOES_OVER / 2) / GOES_OVER) * (1 - eased((seconds - OWN_UNTIL) / GOES_OVER))
    out.mkdir(parents=True, exist_ok=True)
    made = {}
    for path, called in zip(dances, "CLR"):
        motion = mmd.Motion(path)
        rounds, hips, short = body_of(motion, her, seconds, lift)
        kei = {}
        steps.look_there(called, rounds, seconds, lambda bone: her.built_turn[her.at[bone]])
        rounds[ROOT] = mmd.unit(mmd.both(rounds["Pelvis"], mmd.back(mmd.unit(her.bones[her.at["Pelvis"]][2][3:7]))[None]))
        for bone, turn in rounds.items():
            i = her.at[bone]
            parent = her.bones[her.bones[i][1]][0]
            kei[i] = turn if parent not in rounds else mmd.unit(mmd.both(mmd.back(rounds[parent]), turn))
        for side in "LR":
            for bone in ("UpperArm", "Forearm", "Hand"):
                i = her.at[f"{side} {bone}"]
                kei[i] = calmed(kei[i], CALM if bone != "UpperArm" else CALM / 2)
        # Where the game's clip begins she is where Kei has her; and Kei's last pose is where the clip has taken her.
        game_hips = places[her.hips][whole] * (1 - part) + places[her.hips][whole + 1] * part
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
    firsts, stands, paths, danced = {}, {}, {}, {}
    for called, (hips, short, kei, final, into, share, motion) in made.items():
        shift = np.insert(shifts[called] / LARGER[called], 1, 0, axis=1)
        hips = on_their_feet(called, her, final, hips, shift, stand, by_the_game, walk_of(called, character.parent))
        beside = follow(final)
        spots = {i: np.tile(b[2][:3], (len(seconds), 1)) for i, b in enumerate(her.bones)}
        spots[her.hips] = hips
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
        moved = [i for i in range(len(her.bones)) if i in kei or i in beside or i == her.hips]
        firsts[called] = Movement(her, {i: spots[i] for i in moved}, {i: final[i] for i in moved}, face, RATE)
        stands[called] = stand_of(called, her, stand, character.parent)
        at, _ = her.world(spots, final, len(seconds), only=[leg[2] for leg in her.legs])
        ankles = [at[leg[2]][:, 1] for leg in her.legs]
        print(f"{called}: {len(seconds)} frames, {len(moved)} bones, {len(face)} shapes; hips {hips[:, 1].min():.3f} to {hips[:, 1].max():.3f} m high, lowest ankle {np.min(ankles):.3f} m (built {her.built_place[her.at['L Foot']][1] + lift:.3f}), a leg too short by {short.max() * 100:.1f} cm at most, "
              f"over 1 cm in {np.mean(short > .01):.1%} of the frames; goes from {hips[:, [0, 2]].min(0).round(2)} to {hips[:, [0, 2]].max(0).round(2)}")
    try:
        ours = hand_in_hand_of(her, firsts, stands, character.parent, pose, follow)
    except movement.Wrong as why:
        sys.exit(str(why))
    for called, first in firsts.items():
        film = all_of_it(called, her, first, ours[called], stands[called], follow, pose[called])
        arms_out(called, her, film, out / OVER_THE_SKIRT)
        paths[called] = film.places[her.hips][:, [0, 2]] * LARGER[called] + STAGE[called]
        film.write(out / f"{called}{movement.ENDING}")
        danced[called] = film

    (out / "stretches.txt").write_text(said_of(score()), encoding="utf-8", newline="\n")
    far = {a + b: np.linalg.norm(paths[a] - paths[b], axis=1) for a, b in ("CL", "CR", "LR")}
    print("on their feet they are nearest to one another:", ", ".join(f"{pair} {one.min():.2f} m at {one.argmin() / RATE:.1f} s" for pair, one in far.items()))
    print("\nPlaces to look at, by tools/motion_faults.py, which says of each when it is:")
    for called, film in danced.items():
        print("\n".join(motion_faults.counted(called, film, stand, [(name, first, count) for name, first, count, _ in score()])))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
