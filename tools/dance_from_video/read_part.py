"""Reads parts of the rehearsal video on this computer: the pictures, who is where in them, and how the bodies of the three move.

    python tools/dance_from_video/read_part.py PART [PART ...] [how=plain|mirror|wide]          the parts are in whole_song.py

Of each part it makes in WORK/PART: frames/ (all 60 pictures a second), outlines.npz (outlines.py, by SAM 3.1) and WHO-joints.npz (read_body.py and joints_of_body.py, by GEM-X). WORK/who.txt has to say once in each part who is who.
What is there already is not made again. A rough cut is read once, as filmed; the same part read mirrored and with a wider crop as well is taken into the average by itself (readings.py).

Nothing goes out: the models are in build/reading-by-ai, each in its own environment. One model at a time is on the graphics card.
"""

import os
import pathlib
import subprocess
import sys

from whole_song import MODELS, PARTS, VIDEO, WORK

HERE = pathlib.Path(__file__).resolve().parent
OUTLINES, BODIES = MODELS / "env-sam3" / "Scripts" / "python.exe", MODELS / "env" / "Scripts" / "python.exe"


def run(log, *command):
    """One step; what it says goes into a file, and its end is told if it fails."""
    with log.open("a", encoding="utf-8") as said:
        ended = subprocess.run([str(word) for word in command], stdout=said, stderr=subprocess.STDOUT, env={**os.environ, "PYTHONIOENCODING": "utf-8", "OMP_NUM_THREADS": "2"}).returncode
    if ended:
        sys.exit("\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-6:]) + f"\n{log} has all of it.")


def read(part, how):
    begins, many = PARTS[part]
    folder, logs = WORK / part, WORK / "logs"
    pictures = folder / "frames"
    logs.mkdir(parents=True, exist_ok=True)
    if not pictures.exists():
        pictures.mkdir(parents=True)
        run(logs / f"{part}-pictures.txt", "ffmpeg", "-v", "error", "-y", "-ss", begins, "-threads", 3, "-i", VIDEO, "-frames:v", many, "-q:v", 2, "-start_number", 0, pictures / "%05d.jpg")
    if not (folder / "outlines.npz").exists():
        run(logs / f"{part}-outlines.txt", OUTLINES, HERE / "outlines.py", part)
    for who in "CLR":
        name = who if how == "plain" else f"{who}-{how}"
        if not (folder / f"{name}-joints.npz").exists():
            run(logs / f"{part}-{name}.txt", BODIES, HERE / "read_body.py", who, how, part)
            run(logs / f"{part}-{name}.txt", BODIES, HERE / "joints_of_body.py", folder, name)
        print(f"{part}: {name} is read")


def main():
    parts = [word for word in sys.argv[1:] if not word.startswith("how=")]
    how = next((word[4:] for word in sys.argv[1:] if word.startswith("how=")), "plain")
    if not parts or any(part not in PARTS for part in parts) or how not in ("plain", "mirror", "wide"):
        sys.exit(__doc__)
    for part in parts:
        read(part, how)


if __name__ == "__main__":
    main()
