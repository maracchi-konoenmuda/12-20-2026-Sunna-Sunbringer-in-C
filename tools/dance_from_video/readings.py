"""The readings of one dancer made one: as filmed, mirrored, and with a wider crop. What only one of three has wrong becomes a third as large.

    python tools/dance_from_video/readings.py FOLDER          says how far apart they are, and how much each shakes; FOLDER is that of a part of the video, such as build/rough-cut/intro

For a rough cut each part is read once, as filmed; then that is what comes back.
"""

import pathlib
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d, median_filter

from whole_song import CAMERA, RATE, lens  # first, for it says where the other tools are

import poses

HOW = "", "mirror", "wide"
BALL = 0.03  # metres that the ball of a foot is over the floor in a shoe that stands


def file_of(folder, who, how=""):
    """The joints of one reading (joints_of_body.py)."""
    return pathlib.Path(folder) / f"{who}{'-' + how if how else ''}-joints.npz"


def one(folder, who, how=""):
    """The names of the joints, where they are for the camera (metres; x right, y down, z away) and how each is turned. A mirrored reading is turned back."""
    read = np.load(file_of(folder, who, how))
    names = [str(name) for name in read["names"]]
    places, turns = read["camera"].astype(float), read["turned"].astype(float)
    if how == "mirror":
        other = [names.index(name.replace("Left", "#").replace("Right", "Left").replace("#", "Right")) for name in names]
        places, turns = places[:, other] * [-1, 1, 1], turns[:, other] * [1, -1, -1, 1]
    return names, places, turns


def together(folder, who):
    """All readings that there are, made one: names, places, turns; and then the places and the turns of each by itself."""
    names, places, turns = one(folder, who)
    all_places, all_turns = [places], [turns]
    for how in HOW[1:]:
        if file_of(folder, who, how).exists():
            _, other, turned = one(folder, who, how)
            all_places.append(other)
            all_turns.append(turned * np.where(np.sum(turned * turns, -1, keepdims=True) < 0, -1, 1))
    each = np.array(all_places)
    root = each[:, :, 0].copy()  # the hips; the rest is taken against them, for how far away somebody is one camera sees worst
    rest = each - root[:, :, None]
    root[..., :2] /= root[..., 2:]
    root = np.median(root, 0) if len(each) > 2 else root.mean(0)
    root[:, :2] *= root[:, 2:]
    added = np.sum(all_turns, 0)
    return names, root[:, None] + rest.mean(0), added / np.linalg.norm(added, axis=-1, keepdims=True), each, np.array(all_turns)


def hidden(folder, who):
    """In which pictures somebody is hidden behind another: less than 45 % of their outline is to be seen, against the most within a second before and after. What was read there is a guess."""
    outlines = np.load(pathlib.Path(folder) / "outlines.npz")["masks"][:, "CLR".index(who)]
    area = median_filter(np.unpackbits(outlines, axis=-1).reshape(len(outlines), -1).sum(1).astype(float), 5)
    return area < 0.45 * maximum_filter1d(area, 121)


def ball_in_picture(folder, who, side):
    """Where the ball of a foot is in each picture, in pixels, and how far away the dancer is, in metres. Side: Left or Right."""
    seen, deep = [], None
    for how in HOW:
        if not file_of(folder, who, how).exists():
            continue
        read = np.load(file_of(folder, who, how))
        names = [str(name) for name in read["names"]]
        own = side if how != "mirror" else {"Left": "Right", "Right": "Left"}[side]
        ball = np.mean([read["points"][:, names.index(own + joint), :2] for joint in ("ToeBase", "ToeEnd")], 0).astype(float)
        if how == "mirror":
            ball[:, 0] = 1919 - ball[:, 0]
        seen.append(ball)
        deep = read["camera"][:, 0, 2] if deep is None else deep
    return gaussian_filter1d(median_filter(np.median(seen, 0), (5, 1)), 1.6, axis=0), deep


def shoe_speed(folder, who, side):
    """How fast the ball of a foot goes in the picture itself, in metres a second: where a foot stands the picture is surer than the joints, for the studio's camera does not move."""
    ball, deep = ball_in_picture(folder, who, side)
    goes = np.gradient(ball, axis=0) * (deep / lens()[0])[:, None] * RATE
    return np.hypot(goes[:, 0], goes[:, 1] * 1.5)


def on_the_floor(folder, who, side):
    """Where the ball of a foot is in the studio, x and z in metres, if it is on the floor: there its line of sight meets the floor. That is much surer than how far away the joints are; of a foot in the air it says nothing."""
    studio, (focal, *middle) = poses.Studio.read(CAMERA), lens()
    ball, _ = ball_in_picture(folder, who, side)
    way = np.c_[(ball - middle) / focal, np.ones(len(ball))] @ studio.turn
    return (way * ((BALL - studio.eye[1]) / way[:, 1])[:, None])[:, [0, 2]]


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    joints = "Hips", "Head", "LeftHand", "RightHand", "LeftFoot", "RightFoot"

    def shake(way):
        return np.median(np.linalg.norm(way[2:] - 2 * way[1:-1] + way[:-2], axis=-1)) * 1000

    for who in "CLR":
        names, places, _, each, _ = together(sys.argv[1], who)
        at = [names.index(joint) for joint in joints]
        print(who, len(each), "readings; apart from the first, mm on the middle / 95 of 100, against the hips:")
        rest = each - each[:, :, :1]
        for k in range(1, len(each)):
            apart = np.linalg.norm(rest[k] - rest[0], axis=-1) * 1000
            away = (each[k, :, 0, 2] - each[0, :, 0, 2]) * 1000
            print(
                "    reading",
                k + 1,
                *(f"{joint} {np.median(apart[:, i]):.0f}/{np.percentile(apart[:, i], 95):.0f}" for joint, i in zip(joints[1:], at[1:])),
                "| distance",
                *np.percentile(away, [5, 50, 95]).round(),
            )
        print("    shake from picture to picture, mm, one reading and all:", *(f"{joint} {shake(each[0][:, i]):.1f}>{shake(places[:, i]):.1f}" for joint, i in zip(joints, at)))


if __name__ == "__main__":
    main()
