"""Measures how long the limbs of a dancer are, from joints marked on the pictures of a video where a mirror shows her too.

    python tools/dancer_lengths.py MARKS.json BEATS PROFILES.json [WHO=CHARACTER...]
    python tools/dancer_lengths.py "the marks.json" build/rehearsal-video/beats "the profiles.json" Lindverne=assets/characters/Sunbringer.Lindverne.form

A joint that is marked in the picture and in the mirror (tools/mark_joints.py) is where two lines of sight meet. How far they pass by one another says how well both marks go together. So a limb with both ends marked twice has a
length at each such beat, on both sides; what is taken is the middle one of them all. Where only one side is seen of a joint nothing is measured, as the depth would be a guess.

PROFILES.json gets for each dancer and limb: "long" in metres; "sure", by how much that may be off; "times", how often it was measured; and "each". With the file of the form who dances after her, also "steps": how much longer
her steps are than the dancer's, by how high both have their hips. All of it is made of the video and stays on this computer.
"""

import json
import pathlib
import sys

import numpy as np

import marks
import movement
import poses
import studio_camera
from movement import Wrong

MISS = 0.06           # metres: lines of sight that pass by one another further than this were not marked at the same joint
SAME = 0.01           # metres, by which a length may be off however often it is measured: where a joint is under clothes is a matter of opinion, and always the same one,
HIDDEN = 0.03         # and a hip or knee under loose trousers even more so. What is too short in the thigh for that is too long in the trunk or in the shin
LIMBS = ["thigh", "shin", "foot", "trunk", "upper arm", "forearm", "hips", "shoulders", "neck"]
WIDE = 0.18           # metres between the hips, until they are measured
LEAST = 3             # so often a limb has to be measured


def meet(studio, marks, reflected):
    """Where the two lines of sight to each joint come closest to one another, and how far apart they are there. Studio: with a camera for each beat, or one."""
    eye = np.broadcast_to(studio.eyes(marks), (*marks.shape[:-1], 3))
    turn, by = studio.mirror[:3, :3], studio.mirror[:3, 3]
    one, other = (ways / np.linalg.norm(ways, axis=-1, keepdims=True) for ways in (studio.ways(marks), studio.ways(reflected) @ turn.T))
    behind = eye @ turn.T + by  # as if the camera stood behind the mirror
    between, along = behind - eye, np.sum(one * other, -1)
    a, b = np.sum(between * one, -1), np.sum(between * other, -1)
    much = 1 - along ** 2
    first, second = eye + one * ((a - along * b) / much)[..., None], behind + other * ((along * a - b) / much)[..., None]
    return (first + second) / 2, np.linalg.norm(first - second, axis=-1)


def measured(places):
    """How long each limb is at each beat; nan where an end is not known. L and R are two measurements of one limb."""
    long = np.linalg.norm(poses.SPANS @ np.nan_to_num(places), axis=-1)
    unknown = (np.abs(poses.SPANS) @ np.isnan(places[..., 0]).T.astype(float)).T > 0
    long[unknown] = np.nan
    # Where one hip is hidden the trunk goes to the middle of both all the same: half of how wide they are to the side of the other one.
    half, neck = np.nanmedian(np.r_[long[:, poses.HIPS], WIDE]) / 2, places[:, poses.AT["Neck"]]
    for hip in ("L Thigh", "R Thigh"):
        far = np.linalg.norm(neck - places[:, poses.AT[hip]], axis=-1)
        long[:, poses.TRUNK] = np.where(np.isnan(long[:, poses.TRUNK]), np.sqrt(np.maximum(far ** 2 - half ** 2, 0)), long[:, poses.TRUNK])
    out = {}
    for name in LIMBS:
        those = [k for k, limb in enumerate(poses.LIMBS) if name in (limb, limb[2:])]
        out[name] = long[:, those].ravel()
    return out


def profile(those, same=SAME):
    """Of many measurements the middle one, and how sure that is: by how much they differ from one another, and never surer than that a joint is found where it is."""
    those = those[~np.isnan(those)]
    if len(those) < LEAST:
        return None
    long = np.median(those)
    spread = 1.4826 * np.median(np.abs(those - long))
    return {"long": round(float(long), 3), "sure": round(float(np.hypot(1.2533 * spread / np.sqrt(len(those)), same)), 3), "times": len(those), "each": np.round(np.sort(those), 3).tolist()}


def lengths(there, studio, cameras, who):
    """The lengths of one dancer, and which marks do not go together: beat, joint and by how many metres."""
    beats = [beat for beat in there.beats(who) if there.of(who, beat).get("mirror")]
    if not beats:
        return {}, []
    those = poses.Studio.by_beat(studio_camera.studios(studio, cameras, beats))
    places, apart = meet(those, there.pixels(who, beats), there.pixels(who, beats, True))
    wrong = apart > MISS
    places[wrong] = np.nan
    limbs = {name: found for name, each in measured(places).items() if (found := profile(each, HIDDEN if name in ("thigh", "shin", "trunk") else SAME))}
    return limbs, [(beats[f], poses.JOINTS[j], float(apart[f, j])) for f, j in np.argwhere(wrong)]


def steps(her, limbs):
    """How much longer the steps of a figure are than those of a dancer: thigh and shin together."""
    if "thigh" not in limbs or "shin" not in limbs:
        return None
    return round(float(np.mean(her.long)) / (limbs["thigh"]["long"] + limbs["shin"]["long"]), 3)


def main():
    if len(sys.argv) < 4 or any("=" not in one for one in sys.argv[4:]):
        sys.exit(__doc__)
    try:
        there, beats = marks.Marks(sys.argv[1]), pathlib.Path(sys.argv[2])
        studio, cameras = poses.Studio.read(beats / "studio.json"), json.loads((beats / studio_camera.CAMERAS).read_text(encoding="utf-8"))
        forms, out = dict(one.split("=", 1) for one in sys.argv[4:]), {}
        for who in marks.DANCERS:
            limbs, wrong = lengths(there, studio, cameras, who)
            for beat, joint, far in wrong:
                print(f"{who} at {beat}: {joint} is not in the same place in the mirror, by {far * 100:.0f} cm; it is left out")
            if not limbs:
                continue
            out[who] = {"limbs": limbs}
            if who in forms and (longer := steps(movement.Figure(forms[who]), limbs)):
                out[who]["steps"] = longer
            print(f"{who}: " + ", ".join(f"{name} {one['long'] * 100:.1f} cm (give or take {one['sure'] * 100:.1f}, {one['times']} times)" for name, one in limbs.items()) + (f"; steps x {out[who]['steps']}" if "steps" in out[who] else ""))
        pathlib.Path(sys.argv[3]).write_text(json.dumps(out, indent=1), encoding="utf-8")
    except (Wrong, OSError) as wrong:
        sys.exit(str(wrong))


if __name__ == "__main__":
    main()
