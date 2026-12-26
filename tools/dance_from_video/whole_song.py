"""What all steps agree on that make the dance of three from the rehearsal video (docs/dance-from-video.md): the folders, the film's frames, the parts of the video and the gaps they fill.

    python tools/dance_from_video/whole_song.py          writes of what stretches the extractor joins the film: WORK/trio/stretches.txt

The video, the song, Kei's motion and all that is read from them stay in build/ and pictures/ on the owner's computer. DANCE_WORK names another folder to work in.
"""

import json
import os
import pathlib
import subprocess
import sys

TOOLS = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(1, str(TOOLS))

WORK = pathlib.Path(os.environ.get("DANCE_WORK", "build/rough-cut"))  # what is read, carried over and made
MODELS = pathlib.Path("build/reading-by-ai")  # the AI models and the environments they run in
VIDEO = pathlib.Path("build/rehearsal-video/rehearsal.mp4")
NOTES = pathlib.Path(os.environ.get("DANCE_NOTES", "../../../pictures/notes for the trio dance/the whole song"))
CAMERA, RANGES = NOTES / "the studio's camera.json", NOTES / "the ranges.json"
CHARACTERS = pathlib.Path("assets/characters")

RATE = 60
FRONT = 1944  # frames in front of the film as it was when it began a beat before hand in hand; it begins at 0.011 s of the song now
WAS = 9303  # frames that it had then
ALL = FRONT + 9500
BEAT = 3600 / 156  # frames
BAR_29 = FRONT + 647  # the frame from which beats are counted: build 1 begins there

# The parts in which the video is read: from which second of the song on, and how many pictures at most, for the video may end before. They overlap by a second or so.
PARTS = {
    "intro": (0.0, 810),
    "verse-1-first": (13.0, 810),
    "verse-1-second": (26.0, 810),
    "into-verse-2": (94.5, 240),
    "verse-2-first": (96.5, 810),
    "verse-2-second": (109.5, 810),
    "pre-chorus-2": (122.5, 810),
    "break": (135.5, 630),
    "post-chorus-2": (157.5, 960),
    "ending": (180.5, 620),
}

# Where the film takes its movement from these parts: from frame, to frame, and which parts.
GAPS = {
    "intro": (0, FRONT + 145, ("intro", "verse-1-first", "verse-1-second")),
    "verse-2": (FRONT + 3781, FRONT + 6693, ("into-verse-2", "verse-2-first", "verse-2-second", "pre-chorus-2", "break")),
    "post-chorus-2": (FRONT + 7571, FRONT + 8400, ("post-chorus-2",)),
    "ending": (FRONT + 8950, ALL, ("ending",)),
}

# What was read before the rough cut: the folder of the reading, its first second, and which frames of the film are carried over from it.
READ_BEFORE = (
    (MODELS, 36.5, FRONT + 277, FRONT + 972),
    (pathlib.Path("build/chorus-1/one"), 47.5, FRONT + 972, FRONT + 1720),
    (pathlib.Path("build/chorus-1/two"), 60.5, FRONT + 1720, FRONT + 2470),
    (pathlib.Path("build/chorus-1/three"), 73.5, FRONT + 2470, FRONT + 3215),
)

FILES = {"C": ("Sunbringer.Campus-Lead", ".form"), "L": ("Sunbringer.Lindverne", ".form"), "R": ("Sunbringer", ".character")}  # C Dracaene, L Lindverne, R Eldreda
CLIP = "Together_ReDreamingAngel"

# By how many degrees the game's animators raise a shoulder with the arm so high, 90 being level: over some 160 clips of each of the three.
RISES = ([0, 45, 60, 75, 90, 105, 120, 135, 150, 180], [2, 2, 4.5, 8, 11, 15, 20, 26, 31, 35])


def outfits(who, folder):
    """The two finished files of somebody: how it is called, the file, and that of the outfit if it is not the default one."""
    name, ending = FILES[who]
    file = pathlib.Path(folder) / (name + ending)
    return [("own", file, None), ("Moonlit", file, pathlib.Path(folder) / (name + ".Moonlit.outfit"))]


def began(frames):
    """At which second of the song a film of so many frames begins: the whole song's, or one of the tries before it."""
    import trio_dance

    return trio_dance.BEGINS - (FRONT / RATE if frames == ALL else 0)


def carried_from():
    """Of which reading each stretch of the film is, in the order of the song: the folder, the second at which its pictures begin, and from which second until which the film goes by it. The game's own dance and what is danced again are not of a reading."""
    every = [(folder, begins, began(ALL) + first / RATE, began(ALL) + after / RATE) for folder, begins, first, after in READ_BEFORE]
    for first, after, parts in GAPS.values():
        starts = [began(ALL) + first / RATE] + [PARTS[part][0] for part in parts[1:]] + [began(ALL) + after / RATE]
        every += [(WORK / part, PARTS[part][0], start, until) for part, start, until in zip(parts, starts, starts[1:])]
    return sorted(every, key=lambda one: one[2])


def lens():
    """Of the studio's camera, which stands still: how long its lens is, and the middle of its picture, in pixels of 1920 by 1080."""
    said = json.loads(CAMERA.read_text(encoding="utf-8"))
    return said["focal"], *said["middle"]


def picture(second):
    """The video's picture at a second of the song."""
    from PIL import Image

    for part, (begins, _) in PARTS.items():
        file = WORK / part / "frames" / f"{int(round((second - begins) * RATE)):05d}.jpg"
        if second >= begins - 0.5 / RATE and file.exists():
            return Image.open(file)
    file = WORK / "logs" / f"at-{second:.3f}.jpg"
    if not file.exists():
        file.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{second:.3f}", "-i", str(VIDEO), "-frames:v", "1", "-vf", "scale=960:-1", str(file)], check=True)
    return Image.open(file)


def stretches():
    """The stretches that the extractor works out one by one. Those that were finished before the rough cut keep their edges, so that what was worked out of them is taken again."""
    import trio_dance

    def bar(number):
        return round((trio_dance.bar(number) - began(ALL)) * RATE)

    begin = [
        (0, "Intro"),
        (bar(9), "Verse 1"),
        (bar(17), "Verse 1 second half"),
        (FRONT + 145, "Hand in hand"),
        (FRONT + 277, "Build 1"),
        (FRONT + 972, "Chorus piece 1"),
        (FRONT + 1720, "Chorus piece 2"),
    ]
    begin += [
        (FRONT + 2470, "Chorus piece 3"),
        (FRONT + 3215, "Drop 1"),
        (FRONT + 3781, "Verse 2"),
        (bar(73), "Verse 2 second half"),
        (bar(81), "Pre-chorus 2"),
        (bar(88), "Break"),
        (FRONT + 6693, "Chorus 2"),
    ]
    begin += [(FRONT + 7571, "Post-chorus 2"), (FRONT + 8400, "Drop 2"), (FRONT + 8950, "Ending"), (ALL, "")]
    lines = [f"dances {first} {after - first} {name}\n" for (first, name), (after, _) in zip(begin, begin[1:])]
    # The game's own dance in both drops: its cloth comes in over the first half second. The dancers take over a little before its clip is over, for there it turns away already.
    for comes, over in (((53.58, 54.08), FRONT + 3781), ((139.73, 140.23), FRONT + 8950)):
        lines.append("game " + " ".join(f"{second:.6f}" for second in (comes[0] + FRONT / RATE, comes[1] + FRONT / RATE, over / RATE, over / RATE + 0.5)) + "\n")
    return "".join(lines)


if __name__ == "__main__":
    said = stretches()
    (WORK / "trio").mkdir(parents=True, exist_ok=True)
    (WORK / "trio" / "stretches.txt").write_text(said, encoding="utf-8", newline="\n")
    print(said, end="")
