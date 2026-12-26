"""Looks for faults in how somebody moves in a clip, and says of each at which second it is and in which part of the body.

    python tools/motion_faults.py FILE CLIP [FROM UNTIL]
    python tools/motion_faults.py assets/characters/Sunbringer.Lindverne.form Together_ReDreamingAngel 0 50
    python tools/motion_faults.py build/trio/L.motion assets/characters/Sunna.character 0 50

FILE is a character or a form in its default outfit, CLIP the end of the clip's name, FROM and UNTIL seconds in it. The clip is taken as it is in the file; what the viewer lets swing on top of it is not looked at.
FILE can also be a movement file, as tools/trio_dance.py writes it; then the character on whose figure it is comes in place of the CLIP. So a movement is judged as soon as it is made. Of the places that are
found in the finished files of the three most are found there already, but of the feet that slide only few: those come of carrying it over onto each of them. So the finished file is looked at as well.

    legs cross       going somewhere with her toes ahead, she sets a foot down on the wrong side of the other one
    toes elsewhere   going somewhere, she stands on a foot that points away from there
    slides           a foot that is down goes on
    snaps            a joint changes its speed within one moment, as a knee that was straight does
    arm leaps        an upper arm turns in a single moment, and not in those beside it: also about itself, with its elbow where it was
    turns on a foot  a foot turns while it alone carries her
    weight is late   a foot is lifted before her weight has gone towards the other one
    dead eyes        her eyes never turn

These are places to look at, and not all of them are wrong: a dance slides and crosses its legs on purpose, and the game's own has some of each. So hold what it says against the clip of the game that is most
like it, and then look at the film. That none is found does not make a movement good. The limits are from the owner's guide to moving characters; that for snaps is what the game's dance for Sunna goes up to.
"""

import collections
import re
import sys

import numpy as np

import mmd_motion as mmd
import movement
from footwork import runs
from movement import to_the_left

LEG = 0.70            # metres: how long Sunna's is. All lengths are said of somebody as large as her
DOWN = 0.005          # metres: no higher over where it is as she stands is the ball of a foot that is down
SLIDES = 0.02         # metres that it goes on
SNAPS = 2.3           # metres a second within a sixtieth of a second
TURNS = 30            # degrees
LEAPS, BESIDE = 8, 3  # degrees within a sixtieth of a second, and how many times as far as in the moments beside that
TOWARDS, CARRIED = 0.005, 0.85  # metres that her weight comes nearer to the other foot before one is lifted, or so much of it is there already
GOES, AT_ONCE = 0.45, 0.35      # metres a second and seconds: so fast for so long she is going somewhere
ELSEWHERE = 60        # degrees between a foot and her way
CROSSES = 0.03        # metres
EYES = 1.0            # degrees
# How much of the weight each part has, and how far along it that lies (after Dempster).
PARTS = [("Pelvis", "Spine", .142, .5), ("Spine", "Spine2", .139, .5), ("Spine2", "Neck", .216, .5), ("Neck", "Head", .081, 1.0)]
PARTS += [(f"{x} {a}", f"{x} {b}", share, at) for x in "LR" for a, b, share, at in (("UpperArm", "Forearm", .028, .44), ("Forearm", "Hand", .022, .6), ("Thigh", "Calf", .1, .43), ("Calf", "Foot", .0465, .43), ("Foot", "Toe0", .0145, .5))]
KINDS = "legs cross", "toes elsewhere", "dead eyes", "snaps", "arm leaps", "slides", "turns on a foot", "weight is late"
JOINTS = ["Pelvis", "Spine2", "Head"] + [f"{x} {bone}" for x in "LR" for bone in ("Forearm", "Hand", "Calf", "Foot")]


class Moves:
    """Where the bones of the body are in a movement, and how they are turned, as if she were as large as Sunna."""

    def __init__(self, moving, first=0.0, last=None):
        her, self.rate, self.first = moving.her, round(moving.rate), first
        rows = slice(round(first * self.rate), None if last is None else round(last * self.rate) + 1)
        at, rounds = moving.world(rows, [i for i, bone in enumerate(her.data.bones) if bone[0].startswith("Bip") or re.search("_[LR]_Eye$", bone[0])])
        names = {her.bones[i][0]: i for i in at}
        self.at = {name: at[i] / her.long[0] * LEG for name, i in names.items()}
        self.round = {name: rounds[i] for name, i in names.items()}
        self.own = {name: moving.own(i)[1][rows] for name, i in names.items()}

    def second(self, frame):
        return self.first + frame / self.rate


def weight_of(at):
    """Where on the floor her center of mass is over, in each frame."""
    return sum(share * (at[a] * (1 - along) + at[b] * along) for a, b, share, along in PARTS)[:, [0, 2]] / sum(share for _, _, share, _ in PARTS)


def faults(moves, stands):
    """All that are found, one after another: what it is, in which part, at which second, how bad, in which measure; and out of how many. Stands: how she stands in the game, for how high her feet are then."""
    at, rate, found, looked = moves.at, moves.rate, [], collections.Counter()

    def add(what, part, frame, much, measure):
        found.append((what, part, moves.second(frame), much, measure))
    ball = {x: at[f"{x} Toe0"] for x in "LR"}
    down = {x: ball[x][:, 1] < stands.at[f"{x} Toe0"][0, 1] + DOWN for x in "LR"}
    other = {"L": "R", "R": "L"}
    flat = [0, 2]
    heading = {x: at[f"{x} Toe0"][:, flat] - at[f"{x} Foot"][:, flat] for x in "LR"}
    stood = {x: [(a, b) for a, b in runs(down[x]) if b - a >= 0.08 * rate] for x in "LR"}

    # Where she goes, over a third of a second.
    half, hips = round(rate / 6), at["Pelvis"][:, flat]
    ahead = np.zeros_like(hips)
    ahead[half:-half] = (hips[2 * half:] - hips[:-2 * half]) * rate / (2 * half)
    fast = np.linalg.norm(ahead, axis=1)
    for a, b in runs(fast > GOES):
        if b - a < AT_ONCE * rate:
            continue
        way = hips[b - 1] - hips[a]
        way /= max(np.linalg.norm(way), 1e-6)
        left = to_the_left(way)
        lands = {x: [max(p, a) for p, q in stood[x] if a <= p < b or p < a < q and q - a > 0.15 * rate] for x in "LR"}
        for x in "LR":
            for f in lands[x]:
                looked["toes elsewhere"] += 1
                along = heading[x][min(f + 2, len(hips) - 1)]
                off = np.degrees(np.arccos(np.clip(along @ way / max(np.linalg.norm(along), 1e-6), -1, 1)))
                if off > ELSEWHERE:
                    add("toes elsewhere", f"{x} foot", f, off, "degrees")
                    continue
                looked["legs cross"] += 1
                before = [p for p, q in stood[other[x]] if p < f]
                if before:
                    where = ball[other[x]][max(before[-1], f - rate)][flat]
                    wrong = (ball[x][min(f + 2, len(hips) - 1)][flat] - where) @ left * (-1 if x == "L" else 1)
                    if wrong > CROSSES:
                        add("legs cross", f"{x} foot", f, wrong * 100, "cm")

    for x in "LR":
        looked["slides"] += len(stood[x])
        for a, b in stood[x]:
            far = np.linalg.norm(ball[x][a:b][:, flat] - ball[x][a][flat], axis=1)
            if far.max() > SLIDES:
                add("slides", f"{x} foot", a + far.argmax(), far.max() * 100, "cm")
        lies = np.linalg.norm(heading[x], axis=1) > 0.8 * np.quantile(np.linalg.norm(heading[x], axis=1), 0.9)  # where it stands on its tip it has no way to point
        for a, b in runs(down[x] & ~down[other[x]] & lies):
            if b - a >= 4:
                looked["turns on a foot"] += 1
                turned = np.degrees(np.unwrap(np.arctan2(heading[x][a:b, 0], heading[x][a:b, 1])))
                if np.ptp(turned) > TURNS:
                    add("turns on a foot", f"{x} foot", a, np.ptp(turned), "degrees")

    for name in JOINTS:
        sudden = np.r_[0, np.linalg.norm(np.diff(at[name], 2, axis=0), axis=1), 0] * rate * (rate / 60)
        for a, b in runs(np.convolve(sudden > SNAPS, np.ones(5), "same") > 0):
            add("snaps", name, a + sudden[a:b].argmax(), sudden[a:b].max(), "m/s")

    for x in "LR":
        arm = moves.own[f"{x} UpperArm"]
        far = np.r_[0, mmd.far_apart(arm[1:], arm[:-1]), 0] * rate / 60
        for f in range(1, len(far) - 1):
            if far[f] > LEAPS and far[f] > BESIDE * max(far[f - 1], far[f + 1]):
                add("arm leaps", f"{x} UpperArm", f, far[f], "degrees")

    weight = weight_of(at)
    before = round(rate / 3)
    for x in "LR":
        sole = {side: (ball[side] + at[f"{side} Foot"])[:, flat] / 2 for side in "LR"}
        for a, b in runs(~down[x]):
            if b - a < 0.1 * rate or a < before or not down[other[x]][a]:
                continue
            looked["weight is late"] += 1
            mine, others = sole[x][a], sole[other[x]][a]
            comes = np.linalg.norm(weight[a - before] - others) - np.linalg.norm(weight[a] - others)
            there = (weight[a] - mine) @ (others - mine) / max((others - mine) @ (others - mine), 1e-6)
            if comes < TOWARDS and there < CARRIED:
                add("weight is late", f"{x} foot", a, there * 100, "% of it there")

    return found + dead_eyes(moves), looked


def dead_eyes(moves):
    found = []
    for x in "LR":
        eye = moves.own.get(f"Skn_{x}_Eye")
        if eye is not None and len(eye) > moves.rate:
            far = mmd.far_apart(eye, eye[:1]).max()
            if far < EYES:
                found.append(("dead eyes", f"{x} eye", moves.second(0), far, "degrees at most"))
    return found


def said_of(file, what, *part):
    moving, stands = movement.given(file, what)
    found, looked = faults(Moves(moving, *part), Moves(stands))
    lines = []
    for kind in KINDS:
        those = sorted((one for one in found if one[0] == kind), key=lambda one: one[2])
        lines.append(f"{kind}: {len(those) or 'none'}" + (f" of {looked[kind]}" if looked[kind] else ""))
        lines += [f"    {second:7.2f} s  {part_of_her:10}  {much:.{0 if much >= 10 else 1}f} {measure}" for _, part_of_her, second, much, measure in those]
    return "\n".join(lines)


def counted(called, moving, stands, stretches):
    """Of each stretch (its name, its first frame, and how many it has) a line that says how many of each are in it. The movement is looked at as a whole, so that what is wrong where two meet is found too;
    but eyes are to move in each."""
    found = [one for one in faults(Moves(moving), Moves(stands))[0] if one[0] != "dead eyes"]
    lines = []
    for name, first, count in stretches:
        begins, ends = first / moving.rate, (first + count) / moving.rate
        here = collections.Counter(one[0] for one in found if begins <= one[2] < ends)
        here["dead eyes"] = len(dead_eyes(Moves(moving.part(first, count))))
        lines.append(f"{called}, {name} ({begins:.1f} to {ends:.1f} s): " + (", ".join(f"{kind} {here[kind]}" for kind in KINDS if here[kind]) or "none"))
    return lines


def main():
    if len(sys.argv) not in (3, 5):
        sys.exit(__doc__)
    try:
        print(said_of(sys.argv[1], sys.argv[2], *map(float, sys.argv[3:])))
    except movement.Wrong as wrong:
        sys.exit(str(wrong))


if __name__ == "__main__":
    main()
