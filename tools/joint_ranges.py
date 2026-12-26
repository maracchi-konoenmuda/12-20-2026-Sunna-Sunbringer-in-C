"""Learns from a character's own clips how far each of her joints goes about each axis, and says where a movement goes further. That is a warning and no wall: a dance may go where no clip of the game does.

    python tools/joint_ranges.py learn RANGES.json FILE...
    python tools/joint_ranges.py check RANGES.json FILE CLIP WHO [FROM UNTIL]
    python tools/joint_ranges.py learn "the ranges.json" assets/characters/Sunbringer.character assets/characters/Sunbringer.Lindverne.form
    python tools/joint_ranges.py check "the ranges.json" build/trio/L.motion assets/characters/Sunna.character Lindverne 28.8 30.4

RANGES is made of the game's clips, so it stays on this computer. WHO is as for motion_profiles.py: the beginning of a file's name, or Lindverne or Campus-Lead. FILE and CLIP are as for motion_faults.py. FROM and UNTIL are seconds.

An angle is counted from how she is built, as the bone sees itself: "x" is how it is turned about its own length, "z" and "y" are how it leans, and z is the axis about which a knee bends. What she does with one side she can do
with the other, so both have one range, given as the left one has it. "usual" holds 98 of 100 frames, where no clip counts for more than four seconds; "ever" is as far as any of these frames goes.
Not learnt from: dances (they are Sunna's, or made by us), clips of the face alone, clips that a form only has from another one, and those in which the game itself has a body broken.
"""

import json
import pathlib
import re
import sys

import numpy as np

import mmd_motion as mmd
import movement
from footwork import runs
from motion_profiles import CALM, who_is
from movement import Wrong

JOINTS = ["Spine", "Spine1", "Spine2", "Neck", "Head", *(f"{x} {bone}" for x in "LR" for bone in ("Clavicle", "UpperArm", "Forearm", "Hand", "Thigh", "Calf", "Foot", "Toe0"))]
AXES = "xyz"
USUAL = 0.98                 # such a share of the frames is usual
NOT_HERS = r"Danc|Together|Facial"
BROKEN = r"SL_Attack_Execute|ExSp_01_Sw_02"  # there Lindverne's knees go to the side by 160 degrees, and Sunbringer's spine folds by 120
ALMOST = 5.0                 # degrees: who goes no further than that beyond what is usual is not named
FRAMES = 8                   # and so many frames in a row it has to be: what is shorter nobody sees
SKEW = 0.1                   # how far a left bone may be from the mirror image of the right one


def other_side(joint):
    return {"L": "R", "R": "L"}[joint[0]] + joint[1:] if joint[:2] in ("L ", "R ") else joint


def signs(her, joint):
    """What the three angles of a joint are to be multiplied by, to be those that its other side has in the mirror image."""
    one, other = (np.stack([mmd.turned(her.built_turn[her.at[name]], axis) for axis in np.eye(3)], 1) for name in (joint, other_side(joint)))
    same = other.T @ np.diag([-1.0, 1, 1]) @ one
    if np.abs(np.abs(same) - np.eye(3)).max() > SKEW:
        raise Wrong(f"{her.path}: {joint} is not built as the mirror image of {other_side(joint)}.")
    return -np.sign(np.diag(same))  # an angle about an axis goes the other way round in a mirror


def angles(moving, joint):
    """How a joint is turned in each frame against how it is built, in degrees: about its own length (x), and which way and how far that leans (y and z)."""
    her = moving.her
    bone = her.at[joint]
    turn = mmd.unit(mmd.both(mmd.back(np.tile(mmd.unit(her.bones[bone][2][3:7]), (len(moving), 1))), moving.own(bone)[1]))
    turn = turn * np.where(turn[:, 3:] < 0, -1, 1)
    about = np.arctan2(turn[:, 0], turn[:, 3])
    none = np.zeros(len(turn))
    leans = mmd.both(turn, np.stack([-np.sin(about), none, none, np.cos(about)], 1))
    leans = leans * np.where(leans[:, 3:] < 0, -1, 1)
    size = np.linalg.norm(leans[:, 1:3], axis=1)
    far = 2 * np.arctan2(size, leans[:, 3]) / np.maximum(size, 1e-12)
    return np.degrees(np.stack([2 * about, far * leans[:, 1], far * leans[:, 2]], 1))


def hers(her, who):
    """The names of her own clips. What a form has from another one bears that one's name, and not hers."""
    names = [name for name in dict.fromkeys(clip["name"] for clip in her.data.clips if clip["frames"]) if not re.search(f"{NOT_HERS}|{BROKEN}", name)]
    own = [name for name in names if who.replace("-", "") in name]
    return own or names


def learnt(her, who):
    """Of each joint and axis the usual range and the whole one, and of how many clips."""
    names = hers(her, who)
    if not names:
        raise Wrong(f"{her.path} has no clips of her own to learn from.")
    seen = {joint: [] for joint in JOINTS}
    for name in names:
        moving = her.clip(name)
        rows = np.linspace(0, len(moving) - 1, min(len(moving), round(CALM * moving.rate))).round().astype(int)
        for joint in JOINTS:
            seen[joint].append(angles(moving, joint)[rows])
    out = {}
    for joint in JOINTS:
        if joint[:2] != "R ":
            those = np.concatenate([*seen[joint], *(each * signs(her, other_side(joint)) for each in seen[other_side(joint)])])
            low, high = np.quantile(those, [(1 - USUAL) / 2, (1 + USUAL) / 2], axis=0)
            out[joint.removeprefix("L ")] = {axis: {"usual": [round(float(low[k]), 1), round(float(high[k]), 1)], "ever": [round(float(those[:, k].min()), 1), round(float(those[:, k].max()), 1)]} for k, axis in enumerate(AXES)}
    return {"clips": len(names), "joints": out}


def beyond(ranges, moving):
    """Where a movement goes further than is usual: joint, axis, first and last frame, the angle where it is furthest beyond (as the left side has it), the usual range, and whether no clip of hers ever goes there."""
    out = []
    for joint in JOINTS:
        degrees = angles(moving, joint) * (signs(moving.her, joint) if joint[:2] == "R " else 1)
        for k, axis in enumerate(AXES):
            said = ranges["joints"][joint.removeprefix("L ").removeprefix("R ")][axis]
            (low, high), ever = said["usual"], said["ever"]
            over = np.maximum(low - degrees[:, k], degrees[:, k] - high)
            for a, b in runs(over > ALMOST):
                if b - a >= min(FRAMES, len(over)):
                    worst = a + int(np.argmax(over[a:b]))
                    angle = float(degrees[worst, k])
                    out.append((joint, axis, a, b - 1, angle, (low, high), not ever[0] <= angle <= ever[1]))
    return sorted(out, key=lambda one: (one[2], one[0], one[1]))


def main():
    given = sys.argv[1:]
    try:
        if given[:1] == ["learn"] and len(given) >= 3:
            out = {}
            for path in given[2:]:
                if not pathlib.Path(path).is_file():
                    raise Wrong(f"There is no file {path}.")
                out[who_is(path)] = found = learnt(movement.Figure(path), who_is(path))
                print(f"{who_is(path)}: {found['clips']} clips of her own")
            pathlib.Path(given[1]).write_text(json.dumps(out, indent=1), encoding="utf-8")
        elif given[:1] == ["check"] and len(given) in (5, 7):
            ranges = json.loads(pathlib.Path(given[1]).read_text(encoding="utf-8"))
            if given[4] not in ranges:
                raise Wrong(f"{given[1]} has no ranges of {given[4]}. It has: {', '.join(ranges)}.")
            moving, first = movement.given(given[2], given[3])[0], 0
            if len(given) == 7:
                first, last = (round(float(second) * moving.rate) for second in given[5:])
                if not 0 <= first < last <= len(moving):
                    raise Wrong(f"It goes from 0 to {len(moving) / moving.rate:.2f} seconds.")
                moving = moving.part(first, last - first)
            found = beyond(ranges[given[4]], moving)
            for joint, axis, a, b, angle, (low, high), never in found:
                print(f"{(first + a) / moving.rate:7.2f} to {(first + b) / moving.rate:.2f} s  {joint} {axis}: {angle:.0f} degrees, usual is {low:.0f} to {high:.0f}" + (", and no clip of hers goes there" if never else ""))
            print(f"{len(found)} places to look at. They are warnings: a dance may go there.")
        else:
            sys.exit(__doc__)
    except (Wrong, OSError, ValueError) as wrong:
        sys.exit(str(wrong))


if __name__ == "__main__":
    main()
