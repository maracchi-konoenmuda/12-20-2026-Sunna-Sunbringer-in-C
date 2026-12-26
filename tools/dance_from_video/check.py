"""Looks over a piece of the finished dance of three before anybody is shown it: one command for all that has come back as a fault once and can be measured.

    python tools/dance_from_video/check.py FROM TO [FOLDER]          seconds of the song; FOLDER has assets/characters in it, as WORK has

It takes the finished files, each on its own body and in both outfits, and holds them against the dancers in the video where the film goes by them. Of each check it says the limit, the most that there is, every moment over the
limit, and where it could not look: where a dancer is hidden behind another, and where the film does not go by the video. It ends with 1 if anything is over its limit, and also if a check fell over or had nothing to look at,
for a check that is silent has seen nothing.

What it does not see: whether a movement is the dancer's, whether it is lively, the faces, and arms in the chest. That is for the eyes: beside_video.py.
"""

import os

for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):  # three figures at once are enough
    os.environ[name] = "1"
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter

from whole_song import ALL, CAMERA, CLIP, FRONT, RATE, RISES, WORK, began, carried_from, outfits  # first, for it says where the other tools are

import clothes
import footwork
import mmd_motion as mmd
import poses
import readings
import trio_dance
from soles import Shoes

NAMES = {"C": "Dracaene", "L": "Lindverne", "R": "Eldreda"}
SIDES = {"L": "Left", "R": "Right"}
ON_FLOOR, NEAR_FLOOR = 0.010, 0.030  # metres from the lowest point of a sole to the floor: the shoe is on it, or as good as on it
SLOW, QUICK = 0.26, 0.48  # metres a second in the picture: slower than the first a dancer's foot stands, and it goes on standing until it is faster than the second
JOINTS = ["Pelvis", "Spine1", "Spine2", "Neck", "Head"] + [f"{x} {bone}" for x in "LR" for bone in ("Thigh", "Calf", "Foot", "Toe0", "UpperArm", "Forearm", "Hand", "Finger2")]
TRUNK, LEGS = (("Pelvis", "Spine2"), ("Spine2", "Neck"), ("Neck", "Head")), tuple((f"{x} {a}", f"{x} {b}") for x in "LR" for a, b in (("Thigh", "Calf"), ("Calf", "Foot")))
ARMS = tuple((f"{x} {a}", f"{x} {b}") for x in "LR" for a, b in (("UpperArm", "Forearm"), ("Forearm", "Hand")))


JUMP = 50.0  # degrees by which a bone of hair or cloth may turn faster from one frame to the next: the most that there is in what the owner has found good
HOLD_HANDS = began(ALL) + (FRONT + 130) / RATE, began(ALL) + (FRONT + 290) / RATE  # seconds in which their hands touch because they are to


class Found:
    """What one check has found. Over: all that is over the limit, or under it if there is to be at least so much; as (how much, who, from which second, until which)."""

    def __init__(self, what, limit, unit, times=1, at_least=False):
        self.what, self.limit, self.unit, self.times, self.way = what, limit, unit, times, -1 if at_least else 1
        self.over, self.looked, self.most, self.blind = [], 0, None, []

    def add(self, much, who, since, until):
        if self.most is None or much * self.way > self.most[0] * self.way:
            self.most = much, who, since, until
        if much * self.way > self.limit * self.way:
            self.over.append((much, who, since, until))

    def along(self, much, who, seconds, least=1):
        """Takes something that there is in every frame: each stretch over the limit, with the most of it, or else the most of all."""
        self.looked += len(much)
        worse = np.asarray(much) * self.way
        those = [(a, b) for a, b in footwork.runs(worse > self.limit * self.way) if b - a >= least]
        for a, b in those:
            self.add(float(much[a + worse[a:b].argmax()]), who, seconds[a], seconds[b - 1])
        if not those:
            f = int(np.argmax(worse))
            self.add(min(float(worse[f]), self.limit * self.way) * self.way, who, seconds[f], seconds[f])

    def failed(self):
        return bool(self.over) or not self.looked

    def said(self):
        def one(those):
            much, who, since, until = those
            return f"{much * self.times:.1f} {self.unit}  {who}, {since:.1f}" + (f" to {until:.1f} s" if until - since >= 0.1 else " s")

        name, most = ("at least", "the least") if self.way < 0 else ("at most", "the most")
        lines = [
            f"{'OVER' if self.over else 'ok' if self.looked else 'NOT LOOKED AT':14}{self.what}: {name} {self.limit * self.times:g} {self.unit}; "
            + (f"{most} is {one(self.most)}" if self.most else "there is none")
        ]
        worst = sorted(self.over, key=lambda those: -those[0] * self.way)
        lines += [f"{'':16}{one(those)}" for those in worst[:12]] + ([f"{'':16}and {len(worst) - 12} more"] if len(worst) > 12 else [])
        those = {}
        for who, since, until, why in self.blind:
            if until - since >= 0.1:
                those.setdefault(why, []).append(f"{who} {since:.1f} to {until:.1f}")
        return "\n".join(lines + [f"{'':16}not looked at, {why}: {', '.join(when)} s" for why, when in those.items()])


# What is measured, on plain arrays: a row is a frame, and places are x, y, z in metres with y up from the floor.


def stands(speed, slow=SLOW, quick=QUICK, least=6):
    """From when until when a foot stands, by how fast it goes."""
    on, now = np.zeros(len(speed), bool), False
    for f, v in enumerate(speed):
        now = v < (quick if now else slow)
        on[f] = now
    return [(a, b) for a, b in footwork.runs(on) if b - a >= least]


def extent(spots):
    """How far something gets about on the floor. Spots: x and z."""
    return float(np.hypot(*np.ptp(spots, axis=0))) if len(spots) else 0.0


def goes(ball, evened=1.5):
    """How fast a foot goes over the floor from frame to frame, in metres a second."""
    return np.r_[0, np.linalg.norm(np.diff(gaussian_filter1d(ball, evened, axis=0)[:, [0, 2]], axis=0), axis=1)] * RATE


def dragged(ball, sole, fast=0.35, far=0.15, floor=0.004):
    """Every move of a foot from one spot to another: from, to, and how much of the way its sole goes along the floor. Fast: metres a second; slower than that a foot that stands may roll and turn. Shorter moves than far are none."""
    speed = goes(ball)
    return [(a, b, float(speed[a:b][sole[a:b] < floor].sum() / speed[a:b].sum())) for a, b in footwork.runs(speed > fast) if extent(ball[a:b][:, [0, 2]]) > far]


def to_and_fro(way, evened=3):
    """How far something goes to the side and comes back again. Going over to one side and staying there is none."""
    even = gaussian_filter1d(way, evened)
    return float(np.abs(np.diff(even)).sum() - abs(even[-1] - even[0])) / 2


def seconds_of(a, b, least):
    """A stretch of frames in pieces of a second, each half over the one before; none if it is shorter than least."""
    return [(k, min(k + RATE, b)) for k in range(a, max(b - RATE // 2, a + 1), RATE // 2)] if b - a >= least else []


def rise(neck, spine, shoulder, elbow, built):
    """How high an arm is, in degrees from straight down along the back, and by how many its shoulder is higher than it was built. Built: the same four places then."""

    def lies(neck, spine, shoulder, _):
        out, up = shoulder - neck, mmd.unit(neck - spine)
        return np.degrees(np.arcsin(np.clip(np.sum(out * up, -1) / np.linalg.norm(out, axis=-1), -1, 1)))

    down = -mmd.unit(neck - spine)
    return np.degrees(np.arccos(np.clip(np.sum(mmd.unit(elbow - shoulder) * down, -1), -1, 1))), lies(neck, spine, shoulder, elbow) - lies(*built)


def apart(a, b, c, d, many=9):
    """How near two straight pieces, a to b and c to d, come to each other."""
    along = np.linspace(0, 1, many)[None, :, None]
    one, other = a[:, None] + (b - a)[:, None] * along, c[:, None] + (d - c)[:, None] * along
    return np.linalg.norm(one[:, :, None] - other[:, None], axis=-1).reshape(len(a), -1).min(1)


def jumps(turns):
    """By how many degrees a turn gets faster or slower from one frame to the next."""
    goes = 2 * np.degrees(np.arccos(np.clip(np.abs((turns[1:] * turns[:-1]).sum(1)), 0, 1)))
    return np.r_[0, np.abs(np.diff(goes)), 0]


# What is taken out of the finished files.


def places(figure, rows):
    """Where the joints of the body are in these frames of the dance, on her own body."""
    clip, count = figure.called(CLIP), rows.stop - rows.start
    those = figure.and_above([figure.at[name] for name in JOINTS])

    def film(moves, i, first, last):
        keys = figure.keys(clip, moves, i, last - first, figure.bones[i][2][first:last])
        return np.broadcast_to(keys, (count, last - first)) if len(keys) == 1 else keys[rows]

    at, _ = figure.world({i: film(0, i, 0, 3) for i in those}, {i: mmd.unit(film(1, i, 3, 7)) for i in those}, count, [figure.at[name] for name in JOINTS])
    return {name: np.array(at[figure.at[name]]) for name in JOINTS}


def hangs(figure, rows, limit):
    """Where a bone of hair, cape or skirt jumps in these frames: the row, how many degrees, and which bone."""
    clip, data, found = figure.called(CLIP), figure.data, []
    for (moves, bone), (at, keys) in clip["tracks"].items():
        if moves == 1 and keys == clip["frames"]:
            by = jumps(np.frombuffer(data.data, "<f4", 4 * (rows.stop - rows.start), at + 16 * rows.start).reshape(-1, 4).astype(float))
            found += [(int(f), float(by[f]), data.bones[bone][0] if bone < len(data.bones) else str(bone)) for f in np.flatnonzero(by > limit)]
    return found


def measured(job):
    """All that is measured on one finished file."""
    who, name, file, outfit, since, until, limit = job
    shoes = Shoes(file, outfit)
    frames = shoes.figure.called(CLIP)["frames"]
    first, after = (int(np.clip(round((second - began(frames)) * RATE), 0, frames)) for second in (since, until))
    if after - first < 2:
        sys.exit(f"The dance in {file} is not that long: it goes from {began(frames):.1f} to {began(frames) + frames / RATE:.1f} s of the song.")
    rows, seconds = slice(first, after), began(frames) + np.arange(first, after) / RATE
    lowest, moved = {x: [] for x in "LR"}, shoes.moved(CLIP)
    for at in range(first, after, clothes.AT_ONCE):
        sole = shoes.places(moved, shoes.shoe, slice(at, min(at + clothes.AT_ONCE, after)))[..., 1]
        for x, those in (("L", shoes.left), ("R", ~shoes.left)):
            lowest[x].append(sole[:, those].min(1))
    out = {"seconds": seconds, "sole": {x: np.concatenate(those) for x, those in lowest.items()}, "jumps": hangs(shoes.figure, rows, limit), "arms": clothes.deep(clothes.seen(file, outfit, rows))}
    if outfit is None:
        out["at"], out["built"] = places(shoes.figure, rows), {bone: np.array(shoes.figure.built_place[shoes.figure.at[bone]]) for bone in JOINTS}
    return (who, name), out


# The checks. Each takes all that was measured, and gives what it has found.


def arms_in_clothes(all_of_it):
    """97 of 100 points of each forearm and hand are to be no deeper than in the clips that the game has for the three."""
    found = Found("arms in clothes or body", clothes.LEFT_IN, "cm", 100)
    for (who, outfit), one in all_of_it.items():
        for x, deep in one["arms"].items():
            found.along(deep, f"{NAMES[who]}'s {SIDES[x].lower()} arm, {outfit}", one["seconds"], 3)
    return found


def soles_in_floor(all_of_it):
    """The game's own clips have a sole up to a centimetre in the floor."""
    found = Found("soles in the floor", 0.010, "cm", 100)
    for (who, outfit), one in all_of_it.items():
        for x, low in one["sole"].items():
            found.along(np.maximum(-low, 0), f"{NAMES[who]}'s {SIDES[x].lower()} shoe, {outfit}", one["seconds"])
    return found


def by_the_video(all_of_it, found, each):
    """Goes over all stretches of the film that go by a reading. Each: a function of who, what was measured, the rows of it, the folder of the reading, and which picture each row is."""
    for who in "CLR":
        one = all_of_it[who, "own"]
        seconds, read = one["seconds"], np.zeros(len(one["seconds"]), bool)
        for folder, begins, since, until in carried_from():
            rows = np.flatnonzero((seconds >= since) & (seconds < until))
            if len(rows) < 2 or not readings.file_of(folder, who).exists():
                continue
            at = (seconds[rows] - begins) * RATE
            hidden = readings.hidden(folder, who)
            seen = ~hidden[np.clip(at.round().astype(int), 0, len(hidden) - 1)]
            read[rows] = True
            found.looked += int(seen.sum())
            found.blind += [(NAMES[who], seconds[rows[a]], seconds[rows[b - 1]], "hidden behind another") for a, b in footwork.runs(~seen)]
            each(who, one, rows, folder, at, seen)
        found.blind += [(NAMES[who], seconds[a], seconds[b - 1], "does not go by the video") for a, b in footwork.runs(~read)]
    return found


def theirs_stands(folder, who, at):
    """Of each foot of the dancer, at each of these pictures, whether it stands."""
    out = {}
    for x, side in SIDES.items():
        speed = readings.shoe_speed(folder, who, side)
        out[x] = np.zeros(len(at), bool)
        for a, b in stands(np.interp(at, np.arange(len(speed)), speed)):
            out[x][a:b] = True
    return out


def theirs_ankles(folder, who, at):
    """How high each ankle of the dancer is at these pictures, in metres, as the reading has it."""
    names, read, *_ = readings.together(folder, who)
    high = (read @ poses.Studio.read(CAMERA).turn)[..., 1]
    return {x: np.interp(at, np.arange(len(high)), gaussian_filter1d(median_filter(high[:, names.index(side + "Foot")], 7), 2)) for x, side in SIDES.items()}


def feet_dragged(all_of_it):
    """A foot steps: it does not go along the floor from one spot to the next, unless the dancer draws it in like that and is seen to. The game's own dance has one step at 69 %."""
    found = Found("steps along the floor instead of over it", 0.7, "% of the way", 100)
    drawn = {}

    def each(who, one, rows, folder, at, seen):
        for x, ankle in theirs_ankles(folder, who, at).items():
            for a, b, _ in dragged(one["at"][f"{x} Toe0"], one["sole"][x]):
                those = np.flatnonzero((rows >= a) & (rows < b))
                if len(those) > (b - a) / 2 and seen[those].mean() > 0.5 and ankle[those].max() - max(ankle[those[0]], ankle[those[-1]]) < 0.02:
                    drawn[who, x, a] = True

    by_the_video(all_of_it, Found("", 0, ""), each)
    for who in "CLR":
        one = all_of_it[who, "own"]
        found.looked += len(one["seconds"])
        for x in "LR":
            for a, b, share in dragged(one["at"][f"{x} Toe0"], one["sole"][x]):
                if (who, x, a) not in drawn:
                    found.add(share, f"{NAMES[who]}'s {SIDES[x].lower()} foot", one["seconds"][a], one["seconds"][b - 1])
    return found


def standing_feet_slide(all_of_it):
    """Where the dancer's foot stands in the picture and ours is on the floor or as good as, ours gets about no further than theirs."""
    found = Found("feet that slide further than the dancer's", 0.10, "cm", 100)

    def each(who, one, rows, folder, at, seen):
        for x, theirs in theirs_stands(folder, who, at).items():
            spot = readings.on_the_floor(folder, who, SIDES[x])
            spot = np.stack([np.interp(at, np.arange(len(spot)), gaussian_filter1d(spot[:, k], 2)) for k in (0, 1)], 1)
            for a, b in footwork.runs(theirs & seen & (one["sole"][x][rows] < NEAR_FLOOR)):
                if b - a >= 6:  # its first and last frame are of the step before and after
                    more = extent(one["at"][f"{x} Toe0"][rows[a + 1 : b - 1]][:, [0, 2]]) - extent(spot[a + 1 : b - 1])
                    found.add(max(more, 0.0), f"{NAMES[who]}'s {SIDES[x].lower()} foot", one["seconds"][rows[a]], one["seconds"][rows[b - 1]])

    return by_the_video(all_of_it, found, each)


def heads_sway(all_of_it):
    """Where both feet stand, the dancer's and ours, our head goes to and fro sideways no more than theirs within a second: be as stable as the dancers."""
    found = Found("heads that go to and fro more than the dancer's", 0.015, "cm", 100)

    def each(who, one, rows, folder, at, seen):
        names, read, *_ = readings.together(folder, who)
        head = read[:, names.index("Head")]
        theirs = np.interp(at, np.arange(len(head)), head[:, 0] / head[:, 2]) * np.median(head[:, 2])
        still = seen & np.all([on & (one["sole"][x][rows] < ON_FLOOR) & (goes(one["at"][f"{x} Toe0"][rows]) < 0.2) for x, on in theirs_stands(folder, who, at).items()], 0)
        for a, b in [piece for run in footwork.runs(still) for piece in seconds_of(*run, 0.4 * RATE)]:
            more = to_and_fro(one["at"]["Head"][rows[a:b], 0]) - to_and_fro(theirs[a:b])
            found.add(max(more, 0.0), NAMES[who], one["seconds"][rows[a]], one["seconds"][rows[b - 1]])

    return by_the_video(all_of_it, found, each)


def shoulders_too_low(all_of_it):
    """A shoulder goes up with its arm, as the game's animators have it. A dancer may have it lower than that for once, but not by as much as where the owner missed it."""
    found = Found("shoulders that stay down under a raised arm", 16.0, "degrees")
    for who in "CLR":
        one = all_of_it[who, "own"]
        found.looked += len(one["seconds"])
        for x in "LR":
            names = "Neck", "Spine1", f"{x} UpperArm", f"{x} Forearm"
            high, up = rise(*(one["at"][name] for name in names), [one["built"][name] for name in names])
            for a, b in footwork.runs(high > 80):
                if b - a >= 0.3 * RATE:
                    found.add(float(np.median((np.interp(high, *RISES) - up)[a:b])), f"{NAMES[who]}'s {SIDES[x].lower()} shoulder", one["seconds"][a], one["seconds"][b - 1])
    return found


def on_stage(all_of_it, who):
    x, z = trio_dance.STAGE[who]
    return {name: at + [x, 0, z] for name, at in all_of_it[who, "own"]["at"].items()}


def too_near(all_of_it):
    """From hips to hips: nearer than this, elbows had to give way, and the owner asked for more space."""
    found = Found("room between two of them", 0.70, "cm", 100, at_least=True)
    for a, b in ("CL", "CR", "LR"):
        one, other = on_stage(all_of_it, a), on_stage(all_of_it, b)
        found.along(np.linalg.norm((one["Pelvis"] - other["Pelvis"])[:, [0, 2]], axis=1), f"{NAMES[a]} and {NAMES[b]}", all_of_it[a, "own"]["seconds"])
    return found


def arms_in_another(all_of_it):
    """Forearms and hands of one against trunk, legs and arms of another, from bone to bone. Limit: how thick those are there."""
    found = Found("arms that go into another", 0.0, "cm", 100)
    for who in "CLR":
        mine, seconds = on_stage(all_of_it, who), all_of_it[who, "own"]["seconds"]
        for other in "CLR".replace(who, ""):
            theirs = on_stage(all_of_it, other)
            for part, thick, those in (("trunk", 0.17, TRUNK), ("legs", 0.12, LEGS), ("arm", 0.06, ARMS)):
                if part == "arm" and other < who:
                    continue  # said once is enough
                for x in "LR":
                    near = np.where((seconds > HOLD_HANDS[0]) & (seconds < HOLD_HANDS[1]) & (part == "arm"), 1.0, 0.0) + np.min(
                        [apart(mine[f"{x} {a}"], mine[f"{x} {b}"], theirs[c], theirs[d]) for a, b in (("Forearm", "Hand"), ("Hand", "Finger2")) for c, d in those], 0
                    )
                    found.along(np.maximum(thick - near, 0), f"{NAMES[who]}'s {SIDES[x].lower()} hand and {NAMES[other]}'s {part}", seconds, 3)
    return found


def hair_and_cloth_jump(all_of_it):
    """What hangs does not change its speed by more than this within one frame."""
    found = Found("hair, cape or skirt that jumps", JUMP, "degrees")
    for (who, outfit), one in all_of_it.items():
        found.looked += len(one["seconds"])
        worst = {}
        for f, by, bone in one["jumps"]:
            worst[f // 15] = max(worst.get(f // 15, (0, 0, "")), (by, f, bone))
        for by, f, bone in worst.values():
            found.add(by, f"{NAMES[who]}, {outfit}, {bone}", one["seconds"][f], one["seconds"][f])
    return found


CHECKS = arms_in_clothes, soles_in_floor, feet_dragged, standing_feet_slide, heads_sway, shoulders_too_low, too_near, arms_in_another, hair_and_cloth_jump


def looked_over(all_of_it, checks=CHECKS):
    """What all checks say, and whether everything is as it is to be. One that falls over has not been passed."""
    lines, good = [], True
    for check in checks:
        try:
            found = check(all_of_it)
        except Exception as why:
            lines.append(f"{'FELL OVER':14}{check.__name__.replace('_', ' ')}: {type(why).__name__}: {why}")
            good = False
            continue
        lines.append(found.said())
        good = good and not found.failed()
    return lines, good


def main():
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    since, until = float(sys.argv[1]), float(sys.argv[2])
    folder = (sys.argv[3] if len(sys.argv) > 3 else str(WORK)) + "/assets/characters"
    jobs = [(who, *files, since, until, JUMP) for who in "RLC" for files in outfits(who, folder)]
    with ProcessPoolExecutor(3) as those:
        all_of_it = dict(those.map(measured, jobs))
    lines, good = looked_over(all_of_it)
    print(*lines, sep="\n")
    print(f"{since:g} to {until:g} s: " + ("nothing is over a limit" if good else "look at these places before anybody is shown it"))
    sys.exit(not good)


if __name__ == "__main__":
    main()
