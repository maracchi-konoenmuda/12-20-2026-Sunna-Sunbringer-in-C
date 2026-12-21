"""Searches the numbers of driving that no clip gives: how quickly somebody comes round, and when a foot steps of its own.

    python tools/search_driving.py CHARACTER [TRIES]

CHARACTER is the name of a file in assets/characters, without its ending. Each try changes a few of the numbers and drives them through
the viewer by 24 rows of random keys, and by turns of a known size. What counts against it, in points:

    for each centimetre     that a foot shifts at most in a row, as a mean over the rows
    5 for each centimetre   by which the furthest shift of all is beyond the furthest in their own clips
    for each 5 mm           that the hips are rough at most, as a mean over the rows
    for each 0.05 s         that they take to come round by the known turns, on average

Quicker turns cost little else, so the numbers for those end at what they are bounded by: no faster than the fastest turn in their own clips.

The best is proved on 24 rows that the search has never seen: it is only worth having if it is better there too. It then goes into
found, in tools/extract_character/Driving.cs.
"""

import math
import random
import sys
import tempfile

from measure_driving import ROOT, Data, legs_alone, mean, put, row_of_keys, run_all, shifts_in_clips

ROWS = 24
NAMES = ["comes round from standing", "walking", "running", "sprinting", "at most from standing", "walking", "running", "sprinting",
         "astray", "left behind", "left far behind", "a step takes", "lets go within"]
LEAST = [10, 6, 7, 6, 8, 4, 5, 4, 0.02, 0.06, 0.07, 0.10, 0.03]
MOST = [26, 18, 18, 16, 18, 11, 13, 10, 0.09, 0.155, 0.16, 0.24, 0.12]
PACES = {"walk": "Ctrl", "run": None, "sprint": "Shift"}


def fastest_turn(data):
    """Of all in the clips they are driven by, in radians to the second."""
    fastest = 0
    for which, *_ in data.driven:
        clip = data.clips[which]
        keys = [data.key(clip, 5, 0, pose, 4) for pose in range(clip["frames"])] if (5, 0) in clip["tracks"] else []
        ways = [2 * math.atan2(key[1], key[3]) for key in keys]
        fastest = max([fastest, *(abs(math.remainder(b - a, 2 * math.pi)) * clip["rate"] for a, b in zip(ways, ways[1:]))])
    return fastest


def turns():
    """Going ahead at each pace, and then an eighth and a quarter of the way round; and from standing."""
    scripts = []
    for held in PACES.values():
        pace = f"hold {held}\n" if held else ""
        for before, after in (("A", "let go A\nhold S\n"), ("A", "hold S\n")):
            scripts.append(f"press H\n{pace}hold {before}\nwait 3\n{after}watch 1.5 watched.txt\n")
    return scripts + ["press H\nhold A\nwatch 1.5 watched.txt\n", "press H\nhold D\nwatch 1.5 watched.txt\n"]


def takes(watched):
    """Seconds until somebody is round to within a tenth of the turn."""
    last = watched.turned[-1]
    off = [abs((turned - last + 180) % 360 - 180) for turned in watched.turned]
    late = [time for time, far in zip(watched.times, off) if far > off[0] / 10]
    return (late[-1] if late else watched.times[0]) - watched.times[0]


def judge(data, numbers, rows, most):
    with tempfile.TemporaryDirectory(prefix="driving ") as folder:
        put(folder, legs_alone(data, [*numbers, *data.numbers[len(numbers):]]))
        found = run_all(folder, [row_of_keys(row) for row in rows] + turns())
    driven, turned = found[:len(rows)], found[len(rows):]
    furthest = [max(watched.shifts()) for watched in driven]
    points = (100 * mean(furthest), 500 * max(0, max(furthest) - most), 200 * mean([w.roughness() for w in driven]),
              20 * mean([takes(watched) for watched in turned]))
    return sum(points), points, max(furthest)


def told(points, parts, furthest):
    return (f"{points:.2f} points: feet {parts[0]:.2f}, beyond the clips {parts[1]:.2f}, hips {parts[2]:.2f}, turns {parts[3]:.2f}; "
            f"the furthest shift {100 * furthest:.1f} cm")


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    data = Data(ROOT / "assets" / "characters" / f"{sys.argv[1]}.character")
    if not data.driven:
        sys.exit(f"{sys.argv[1]} cannot be driven.")
    most = max(shift for shifts in shifts_in_clips(data).values() for shift in shifts)
    at_most = [*MOST[:4], *(min(x, fastest_turn(data)) for x in MOST[4:8]), *MOST[8:]]
    began = data.numbers[:len(NAMES)]
    best = [min(x, high) for x, high in zip(began, at_most)]
    rows, unseen = range(1000, 1000 + ROWS), range(2000, 2000 + ROWS)
    least = judge(data, best, rows, most)
    print("as it is:", told(*least), flush=True)
    lot = random.Random(12)
    tries = int(sys.argv[2]) if len(sys.argv) == 3 else 400
    for number in range(tries):
        far = 0.35 * (1 - number / tries) + 0.03  # of what there is between the least and the most
        numbers = [min(max(x + lot.gauss(0, far) * (high - low), low), high) if lot.random() < 0.35 else x
                   for x, low, high in zip(best, LEAST, at_most)]
        numbers[10] = max(numbers[9:11])
        if numbers == best:
            continue
        judged = judge(data, numbers, rows, most)
        if judged[0] < least[0]:
            best, least = numbers, judged
            print(f"try {number}:", told(*least), flush=True)
    print("on rows it has not seen:")
    print("  as it was:", told(*judge(data, began, unseen, most)))
    print("  the best: ", told(*judge(data, best, unseen, most)))
    for name, was, now in zip(NAMES, began, best):
        print(f"  {name:<28}{was:8.3f} {now:8.3f}")
    numbers = [f"{x:.4g}f" for x in best]
    print(f"for Driving.cs: new(new[] {{ {', '.join(numbers[:4])} }}, new[] {{ {', '.join(numbers[4:8])} }}, {', '.join(numbers[8:])})")


if __name__ == "__main__":
    main()
