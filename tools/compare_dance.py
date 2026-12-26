"""Holds the dance of three as one checkout of the project has it against that of another, by the time in the song: what is finished is to stay as it is.

    python tools/compare_dance.py BEFORE NOW [FROM UNTIL [EVERY]]

BEFORE and NOW are the folders of two checkouts, each with its viewer built and its own game data in assets. Without FROM and UNTIL, in seconds of the song, it is all that BEFORE dances; EVERY is 1.7.
At each of these moments the hidden viewers say where each bone of the three is, and how much there is of each shape of her in the middle. It names what is furthest apart, and ends with 0 only if
everything is the same to the last digit of the reports: a tenth of a millimetre.
"""

import concurrent.futures
import pathlib
import re
import subprocess
import sys
import tempfile

import numpy as np

import trio_dance

WHO = "Sunbringer"


def begins(folder, who):
    """When in the song F6 begins, and when they begin to dance. Before the song was whole (#69) both were as Kei's motion begins."""
    said = (folder / "assets/characters" / f"{who}.together").read_text(encoding="utf-8")
    song = re.search(r"^song (\S+) ", said, re.MULTILINE)
    return (0, float(song[1])) if song else (trio_dance.KEI_BEGINS, trio_dance.KEI_BEGINS)


def reports(folder, who, script, count):
    """What the viewer of that checkout says at each moment, by the names of the lines."""
    with tempfile.TemporaryDirectory(prefix="sunna dance ") as own:
        own = pathlib.Path(own)
        (own / "script.txt").write_text(script, encoding="utf-8")
        done = subprocess.run([folder / "build/sunna_viewer.exe", "--script", "script.txt", "--choices", "choices.txt", "--assets", folder / "assets", "--character", who],
                              cwd=own, capture_output=True, text=True, encoding="utf-8")
        if done.returncode:
            sys.exit(f"The viewer of {folder} ended with {done.returncode}: {done.stderr}")
        return [dict(line.split(": ", 1) for line in (own / f"{i}.txt").read_text(encoding="utf-8").splitlines() if ": " in line) for i in range(count)]


def film(folder, who, times):
    script, now = "press F6\n", begins(folder, who)[0]
    for i, time in enumerate(times):
        script += f"wait {time - now:.6f}\nreport {i}.txt\n"
        now = time
    return reports(folder, who, script, len(times))


def body(report):
    return {name: [float(x) for x in value.split()] for name, value in report.items() if re.search(r"(^|\s)bone ", name) or name.startswith("shape ")}


def furthest(before, now):
    """How far the two are apart where they are so the most, and by what; infinitely if one of them has not the other's bones or shapes."""
    if before.keys() != now.keys():
        return float("inf"), f"{min(before.keys() ^ now.keys())}, which only one of them has"
    return max(((max(abs(a - b) for a, b in zip(before[name], now[name])), name) for name in before), default=(0, ""))


def main():
    given = sys.argv[1:]
    who = given.pop(0).removeprefix("--of=") if given[:1] and given[0].startswith("--of=") else WHO  # for its test
    if len(given) not in (2, 4, 5):
        sys.exit(__doc__)
    before, now = (pathlib.Path(folder).resolve() for folder in given[:2])
    every = float(given[4]) if len(given) > 4 else 1.7
    if len(given) > 2:
        first, last = float(given[2]), float(given[3])
    else:
        first = begins(before, who)[1]
        there, = film(before, who, [first])
        last = first + float(there["moment"].split()[2]) - 0.01
    times = [round(float(time), 6) for time in np.arange(first, last, every)] + [last]
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        one, other = pool.map(lambda folder: film(folder, who, times), (before, now))
    worst = 0
    for time, a, b in zip(times, one, other):
        a, b = body(a), body(b)
        if sum(" bone " in f" {name}" for name in a) < 3:
            sys.exit(f"At {time} s {before} has not all three on the stage.")
        apart, by = furthest(a, b)
        worst = max(worst, apart)
        print(f"{time:8.3f} s: " + (f"{apart:.4f} apart, {by}" if apart else f"the same, all {len(a)}"))
    print(f"Furthest apart: {worst:.4f}" if worst else "They are the same.")
    return 1 if worst else 0


if __name__ == "__main__":
    sys.exit(main())
