"""Makes the finished files of the three from the movement in WORK/trio: works stretches out, several side by side, and puts them together with faces and seams. WORK/assets is what the viewer opens then.

    python tools/dance_from_video/figures.py work STRETCH [STRETCH ...] [at-once=3]          one of these after the other; the stretches are named in WORK/trio/stretches.txt
    python tools/dance_from_video/figures.py join DANCE_C.vmd DANCE_L.vmd DANCE_R.vmd         once every changed stretch is worked out

It takes what tools/extract_character.cmd takes: GAME_DATA, GAME_INDEX, GAME_MAP and EXTRACT_KEEPS (README.md, "Game data"). An unchanged stretch is taken from what is kept, so only what has changed is named. Working one out grows
to some gigabytes: a new one begins only while enough memory is free, as the owner may be playing.
"""

import os
import pathlib
import random
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from whole_song import WORK

HERE = pathlib.Path(__file__).resolve().parent
EXTRACTOR = pathlib.Path("build/extract_character/extract_character.exe")
ROOM = 20  # gigabytes that have to be free before another one begins
FIGURES = "Sunbringer", "Lindverne", "CampusLead"


def settings(**more):
    missing = [name for name in ("GAME_DATA", "GAME_INDEX", "GAME_MAP", "EXTRACT_KEEPS") if not os.environ.get(name)]
    if missing:
        sys.exit(f"{', '.join(missing)}: not set. README.md says what they are, under Game data.")
    return {**os.environ, "TOGETHER": str((WORK / "trio").resolve()), "EXTRACT_EFFECTS": "0", **more}


def extract(name, **more):
    """One run of the extractor. Gives how it ended, and says it."""
    environment, began = settings(**more), time.time()
    (WORK / "next").mkdir(parents=True, exist_ok=True)
    (WORK / "logs").mkdir(parents=True, exist_ok=True)
    command = [EXTRACTOR, "Sunbringer", "Sunbringer", (WORK / "next" / "Sunbringer.character").resolve(), environment["GAME_DATA"], environment["GAME_INDEX"], environment["GAME_MAP"]]
    with (WORK / "logs" / f"{name}.txt").open("w", encoding="utf-8") as said:
        ended = subprocess.run([str(word) for word in command], stdout=said, stderr=subprocess.STDOUT, env=environment).returncode
    print(f"{name}: ended with {ended} after {time.time() - began:.0f} s", flush=True)
    return ended


def free():
    """Gigabytes of memory that are free."""
    said = subprocess.run(["powershell", "-NoProfile", "-Command", "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB)"], capture_output=True, text=True, check=True)
    return int(said.stdout)


def when_there_is_room(job):
    figure, stretch = job
    time.sleep(random.uniform(0, 9))  # so that not all of them look at the same moment
    while free() < ROOM:
        time.sleep(random.uniform(8, 16))
    return extract(f"{figure}.{stretch}", EXTRACT_ONLY=figure, EXTRACT_STRETCH=stretch)


def step(name, *words):
    subprocess.run([sys.executable, HERE / name, *words], check=True)


def join(dances):
    """All stretches put together, then faces and seams. Cats, songs, stages and effects are those of assets/, linked."""
    if extract("all"):
        sys.exit(f"{WORK / 'logs' / 'all.txt'} says why.")
    assets = WORK / "assets"
    for folder in ("cats", "songs", "stages", "characters"):
        (assets / folder).mkdir(parents=True, exist_ok=True)
        for file in pathlib.Path("assets", folder).glob("*" if folder != "characters" else "Sunbringer.effects"):
            if not (assets / folder / file.name).exists():
                try:
                    os.link(file, assets / folder / file.name)
                except OSError:
                    shutil.copy2(file, assets / folder / file.name)
    step("faces.py", *dances, WORK / "next", assets / "characters")
    step("seams.py", assets / "characters")


def main():
    what, *words = sys.argv[1:] or [""]
    if what == "work" and words:
        at_once = int(next((word[8:] for word in words if word.startswith("at-once=")), 3))
        jobs = [(figure, word) for word in words if not word.startswith("at-once=") for figure in FIGURES]
        settings()
        with ThreadPoolExecutor(at_once) as those:
            sys.exit(any(list(those.map(when_there_is_room, jobs))))
    if what != "join" or len(words) != 3:
        sys.exit(__doc__)
    join(words)


if __name__ == "__main__":
    main()
