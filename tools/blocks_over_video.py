"""Lays blocks in the poses that were read over the dancers in the pictures of the video, to be looked at: whether joints, lengths and camera go together.

    python tools/blocks_over_video.py MARKS.json BEATS PROFILES.json OUT_FOLDER WHO=CHARACTER... [BEAT...]
    python tools/blocks_over_video.py "the marks.json" build/rehearsal-video/beats "the profiles.json" "blocks over the dancers" Lindverne=assets/characters/Sunbringer.Lindverne.form 083.1 085.1

For each of these dancers and beats (without any: all beats at which they are marked) one picture: at the left what the video shows, and beside it the same with the blocks, in the picture and in the mirror. Her left is blue, her right
orange, trunk and head green; a yellow dot is a mark. A beat is read by itself, from its own marks, with the lengths of the profile and with how the form who dances after her bends in her clips. It prints how many pixels the joints
that came out are from the marks. All pictures are made of the video and stay on this computer.
"""

import json
import pathlib
import re
import sys

import numpy as np

import marks
import movement
import poses
import studio_camera
from movement import Wrong
from try_poses import blocks, outline

COLOURS = {"L ": (214, 111, 31), "R ": (26, 116, 217)}  # blue, green, red, as OpenCV has them
MIDDLE, MARK = (99, 143, 44), (0, 230, 255)
AROUND, TALL = 45, 900       # pixels around her in the picture, and how tall the picture gets


def body_of(her, limbs):
    """Built like the dancer and bent like the form."""
    if "thigh" not in limbs or "shin" not in limbs:
        raise Wrong("The profile has no length for thigh and shin; tools/dancer_lengths.py measures them.")
    large = (limbs["thigh"]["long"] + limbs["shin"]["long"]) / float(np.mean(her.long))
    return poses.Body(her, large).measured({name: one["long"] for name, one in limbs.items()})


def off_by(studio, places, marked, mirrored):
    """How many pixels each joint that came out is from its mark; nan where there is none."""
    return np.linalg.norm(studio.see(places, mirrored) - marked, axis=-1)


def drawn(picture, studio, places, marked):
    """The picture with the blocks over it. Marked: her marks in the picture and in the mirror."""
    import cv2
    out = picture.copy()
    for mirrored, those in enumerate(marked):
        if np.isnan(those).all():
            continue
        shapes = [(COLOURS.get(name[:2], MIDDLE), np.array([one.split(",") for one in outline(studio.see(corners, bool(mirrored))).split()], float).round().astype(np.int32)) for name, corners in blocks(places)]
        flat = out.copy()
        for colour, shape in shapes:
            cv2.fillPoly(flat, [shape], colour, cv2.LINE_AA)
        out = cv2.addWeighted(flat, 0.35, out, 0.65, 0)
        for colour, shape in shapes:
            cv2.polylines(out, [shape], True, colour, 1, cv2.LINE_AA)
        for x, y in those[~np.isnan(those[:, 0])]:
            cv2.circle(out, (round(x), round(y)), 2, MARK, -1, cv2.LINE_AA)
    return out


def part(picture, studio, places, marked, mirrored):
    """Which rows and columns of the picture she is in."""
    corners = np.concatenate([studio.see(np.concatenate([each for _, each in blocks(places)]), mirrored), marked[~np.isnan(marked[:, 0])]])
    low, high = np.maximum(corners.min(0) - AROUND, 0).astype(int), np.minimum(corners.max(0) + AROUND, studio.size).astype(int)
    return slice(low[1], high[1]), slice(low[0], high[0])


def side_by_side(picture, over, studio, places, marked):
    """Without and with blocks, in the picture and, where she is marked there, in the mirror."""
    import cv2
    tiles = []
    for mirrored, those in enumerate(marked):
        if not np.isnan(those).all():
            there = part(picture, studio, places, those, bool(mirrored))
            for each in (picture, over):
                tile = each[there]
                tiles.append(cv2.resize(tile, (max(1, round(tile.shape[1] * TALL / tile.shape[0])), TALL), interpolation=cv2.INTER_CUBIC))
    return np.hstack(tiles)


def main():
    given = sys.argv[1:]
    forms = dict(one.split("=", 1) for one in given[4:] if "=" in one)
    wanted = [one for one in given[4:] if "=" not in one]
    if not forms or any(not re.fullmatch(r"\d{3}\.\d", one) for one in wanted):
        sys.exit(__doc__)
    try:
        import cv2
        there, beats, out = marks.Marks(given[0]), pathlib.Path(given[1]), pathlib.Path(given[3])
        studio, cameras = poses.Studio.read(beats / "studio.json"), json.loads((beats / studio_camera.CAMERAS).read_text(encoding="utf-8"))
        profiles = json.loads(pathlib.Path(given[2]).read_text(encoding="utf-8"))
        out.mkdir(parents=True, exist_ok=True)
        for who, path in forms.items():
            if who not in profiles:
                raise Wrong(f"{given[2]} has no profile of {who}.")
            body = body_of(movement.Figure(path), profiles[who]["limbs"])
            for beat in sorted(set(wanted) - set(there.beats(who))):
                print(f"{who} is not marked at {beat}")
            for beat in [one for one in there.beats(who) if not wanted or one in wanted]:
                camera = studio_camera.studios(studio, cameras, [beat])[0]
                reading = there.read(camera, body, who, [beat])
                places, marked = reading.places[0], [there.pixels(who, [beat], mirrored)[0] for mirrored in (False, True)]
                off = np.concatenate([off_by(camera, places, those, bool(mirrored)) for mirrored, those in enumerate(marked)])
                off = off[~np.isnan(off)]
                picture = studio_camera.picture_at(beats / f"{beat}.jpg")
                bar, count = beat.split(".")
                name = f"{who}, bar {int(bar)}, beat {count}.jpg"
                cv2.imencode(".jpg", side_by_side(picture, drawn(picture, camera, places, marked), camera, places, marked), [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tofile(out / name)
                unsure = sorted({doubt.limb for doubt in reading.doubts if not doubt.across})
                print(f"{name}: {np.median(off):.1f} pixels from the marks, {off.max():.1f} at most" + (f"; near or far not sure: {', '.join(unsure)}" if unsure else ""))
    except (Wrong, OSError) as wrong:
        sys.exit(str(wrong))


if __name__ == "__main__":
    main()
