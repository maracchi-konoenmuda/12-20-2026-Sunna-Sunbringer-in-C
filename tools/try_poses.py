"""Tries how well tools/poses.py reads poses from a picture, where the answer is known: a movement is looked at as the camera of a studio would see it, its joints are marked with a fault of some pixels, and
what is read from these marks is held against the movement.

    python tools/try_poses.py STUDIO.json SUNNA.character OUT_FOLDER DANCE.motion... [--bars FROM UNTIL]
    python tools/try_poses.py "the studio's camera.json" assets/characters/Sunna.character build/poses build/trio/C.motion build/trio/L.motion build/trio/R.motion

The movements are those of tools/trio_dance.py, C, L and R for who stands in the middle, at the right and at the left of the picture (a file of another name is taken for the one in the middle). They are
read in phrases of four bars of the song, with a mark for each joint on each beat, for bars 33 to 56: that is Kei's part, all of it. It prints a table and writes "poses read back.html" into OUT_FOLDER: the
table and, for some beats, blocks in the poses that came out over those that went in. Page and studio are made of the video and of Kei's motion, and stay on this computer.

What it takes for granted, and a person at the video has not: that it is always known which foot stands; that nothing hides a joint but her own trunk and the edge of the picture, so no other dancer does, also
not in the mirror; that a dancer is built as Sunna is, only larger, and bends as Sunna does in the game's clips; that the camera is known exactly, but where a line says otherwise; and that who is asked whether a
limb comes nearer is right, but where a line says otherwise, and has nothing to say of one that does so by less than 15 degrees.
"""

import concurrent.futures
import dataclasses
import html
import os
import pathlib
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # several phrases are read at once, each by a process of its own

import numpy as np  # noqa: E402
from scipy.spatial import ConvexHull  # noqa: E402

import mmd_motion as mmd  # noqa: E402
import movement  # noqa: E402
import poses  # noqa: E402
import trio_dance  # noqa: E402

HIP = 0.83                    # metres: how high the hip of a dancer of 1.60 m is over the floor
SPOTS = {"C": (0.0, 3.3), "R": (-0.85, 2.95), "L": (0.85, 2.95)}  # roughly where in a studio three begin: to the right, and away from the camera
BARS, PHRASE = (33, 56), 4
DEEP, RIGHT = 15, 20          # degrees: a limb that goes nearer or away by less has no wrong way round; and so near to the truth an answer is right
THICK = 0.10                  # metres: half as thick as her trunk is, for what it hides
STEPS = 0.03                  # metres: a foot that goes no further between two beats stays
AT_ONCE, SHARES = max(1, min(8, (os.cpu_count() or 2) // 3)), 4  # so many are read at the same time, and in so many lots the cases of one phrase are


@dataclasses.dataclass(frozen=True)
class Case:
    """What is tried: by how many pixels the marks are off, and what is not known, or known wrong."""
    name: str
    off: float = 5
    floor: bool = True
    mirror: bool = True
    hidden: tuple = ()     # joints without a mark
    long: float = 1.0      # so many times as long as she is she is thought to be
    uneven: float = 0.0    # by such a share each of her lengths is thought to be another one
    lens: float = 1.0      # so many times as long as it is the lens is thought to be
    tilt: float = 0.0      # so many degrees further down the camera is thought to look
    clips: bool = True     # it is known how she can bend
    half: bool = False     # marks on half beats too
    told: tuple = ()       # limbs of which somebody says beforehand whether they come nearer
    asks: bool = False     # somebody answers for each limb of which the reading asks that, and it is read again
    wrong: float = 0.0     # such a share of these answers is wrong


USUAL, NO_FLOOR = Case("marks off by 5 pixels"), Case("5 pixels, without the floor", floor=False)
NO_MIRROR, NEITHER = Case("5 pixels, without the mirror", mirror=False), Case("5 pixels, without either", floor=False, mirror=False)
HIDDEN = Case("5 pixels, hips and knees hidden", hidden=("L Thigh", "R Thigh", "L Calf", "R Calf"))
HELPED = Case("3 pixels, what it asks is answered", 3, asks=True)
CASES = [Case("marks without a fault", 0), Case("marks off by 3 pixels", 3), USUAL, Case("marks off by 10 pixels", 10), NO_FLOOR, NO_MIRROR, NEITHER, HIDDEN,
         Case("5 pixels, she is thought 5% too long", long=1.05), Case("5 pixels, she is thought 5% too short", long=0.95), Case("5 pixels, each length off by some 8%", uneven=0.08),
         Case("5 pixels, the lens off by 10%", lens=1.1), Case("5 pixels, the camera tilted by 1 degree", tilt=1), Case("5 pixels, without what her clips say", clips=False),
         Case("5 pixels, on half beats too", half=True), Case("5 pixels, told how hips and shoulders turn", told=("hips", "shoulders")), Case("5 pixels, what it asks is answered", asks=True),
         HELPED, Case("3 pixels, answered, 1 in 10 wrong", 3, asks=True, wrong=0.1)]
BESIDE = USUAL, NO_FLOOR, NO_MIRROR, NEITHER  # are looked at once more where the mirror shows her


class Unbent(poses.Body):
    """Of whom nobody knows how she can bend."""

    def likely(self, ways):
        return np.zeros((*ways.shape[:-2], len(poses.PARTS))), np.zeros_like(ways), np.zeros(ways.shape[:-1])


@dataclasses.dataclass
class Found:
    """How far a reading is off, by beat and joint or limb. Joints: in metres; own: the same, if her hips were in the right place. Limbs: in degrees. Deep: it comes nearer or goes away by over DEEP. Swapped: near
    and far are taken for one another. Asked: somebody has to look whether it comes nearer. Across: it lies across the view, so that this is hard to say, and matters less. Fits: one of its two answers is right.
    In_mirror: by beat how much of her is seen there."""
    joints: np.ndarray
    own: np.ndarray
    limbs: np.ndarray
    deep: np.ndarray
    swapped: np.ndarray
    asked: np.ndarray
    across: np.ndarray
    fits: np.ndarray
    in_mirror: np.ndarray


def apart(a, b):
    return np.degrees(np.arccos(np.clip(np.sum(a * b, -1), -1, 1)))


def held_against(reading, there, studio, in_mirror=None):
    """A reading against where the joints were."""
    was, came = poses.ways_of(there), reading.ways()
    before, after = poses.deep_of(studio, there), poses.deep_of(studio, reading.places)
    deep = np.abs(before) > np.sin(np.radians(DEEP))
    limbs = apart(was, came)
    asked, across, fits = np.zeros((3, *limbs.shape), bool)
    for doubt in reading.doubts:
        one = doubt.beat, poses.limb(doubt.limb)
        (across if doubt.across else asked)[one] = True
        fits[one] = min(apart(way, was[one]) for way in (doubt.nearer, doubt.further)) < RIGHT
    hips = lambda places: places[:, :2].mean(1, keepdims=True)
    off = reading.places - there
    return Found(np.linalg.norm(off, axis=-1), np.linalg.norm(off - hips(off), axis=-1), limbs, deep, deep & (before * after < 0), asked, across, fits, np.zeros(len(there)) if in_mirror is None else in_mirror)


def hidden(there, eye):
    """Which joints cannot be seen from there, as her own trunk is before them: elbows, wrists and hands, and her nose as she looks away."""
    out = np.zeros(there.shape[:2], bool)
    hips, neck = there[:, :2].mean(1), there[:, poses.AT["Neck"]]
    trunk = hips[:, None] + np.linspace(0, 1, 9)[None, :, None] * (neck - hips)[:, None]
    for x in "LR":
        for bone in ("Forearm", "Hand", "Finger2"):
            joint = poses.AT[f"{x} {bone}"]
            far = np.linalg.norm(there[:, joint] - eye, axis=1)
            way = (there[:, joint] - eye) / far[:, None]
            along = np.einsum("fpi,fi->fp", trunk - eye, way)
            beside = np.linalg.norm(trunk - eye - along[..., None] * way[:, None], axis=-1)
            out[:, joint] = ((beside < THICK) & (along < far[:, None] - THICK / 2)).any(1)
    head, nose = there[:, poses.AT["Head"]], there[:, poses.AT["Nose"]]
    out[:, poses.AT["Nose"]] = np.sum(mmd.unit(nose - head) * mmd.unit(eye - head), 1) < -0.3
    return out


def marked(studio, there, mirrored, off, luck):
    """Where somebody would mark her joints in the picture, or in the mirror: each off by so many pixels, whichever way. Luck: a number for each."""
    marks = studio.see(there, mirrored)
    eye = studio.eye if not mirrored else (studio.mirror @ [*studio.eye, 1])[:3]
    unseen = hidden(there, eye) | (marks < 0).any(-1) | (marks >= studio.size).any(-1)
    marks = marks + luck * off / np.sqrt(2)
    marks[unseen] = np.nan
    return marks


def beats_of(first, bars):
    """Of each phrase its half beats as frames, with the one on which the next begins."""
    return [[trio_dance.frame(trio_dance.bar(first + begins, 1 + half / 2)) for half in range(min(PHRASE, bars - begins) * 8 + 1)] for begins in range(0, bars, PHRASE)]


def in_the_studio(joints, who, large):
    """She looks at the camera there, and begins at her spot."""
    x, z = SPOTS.get(who, SPOTS["C"])
    return joints * large * [-1, 1, -1] + [x, 0, z]


def mistaken(her, large, case, uneven):
    """Her body as it is thought to be. Uneven: a number for each limb and tie."""
    body = (poses.Body if case.clips else Unbent)(her, large * case.long)
    body.ball /= case.long
    body.long, body.tied = (long * (1 + case.uneven * off) for long, off in zip((body.long, body.tied), np.split(uneven, [len(body.long)])))
    for k, ends in enumerate(poses.LIMBS.values()):  # a limb and its tie are the same length
        if ends in poses.TIES:
            body.long[k] = body.tied[poses.TIES.index(ends)]
    return body


def answers(doubts, sides, wrong, luck):
    """What somebody says who looks at each limb of which the reading asks. Sides: what there is to be seen. Wrong: such a share of it is said the other way round."""
    told = np.zeros(sides.shape)
    for doubt in doubts:
        if not doubt.across:
            one = doubt.beat, poses.limb(doubt.limb)
            told[one] = sides[one] * (-1 if luck[one] < wrong else 1)
    return told


def one_phrase(given):
    """Reads one phrase of one of them in some cases. Last: the beat on which the next phrase begins is counted here too, as there is no next one."""
    studio_file, character, dance, frames, cases, seed, last = given
    studio, her = poses.Studio.read(studio_file), movement.Figure(character)
    large = HIP / her.built_place[her.at["L Thigh"]][1]
    whole = in_the_studio(poses.joints(movement.read(dance, her), slice(frames[0], frames[-1] + 1)), pathlib.Path(dance).stem, large)
    balls = whole[:, [poses.AT["L Toe0"], poses.AT["R Toe0"]]]
    luck = np.random.default_rng(seed)  # the same for all cases
    lucky, uneven = luck.normal(size=(2, len(frames), len(poses.JOINTS), 2)), luck.normal(size=len(poses.LIMBS) + len(poses.TIES))
    slips, known, out = luck.random((len(frames), len(poses.LIMBS))), {}, {}
    counted = slice(None) if last else slice(None, -1)
    for case in cases:
        key = case.long, case.uneven, case.clips
        body = known[key] = known.get(key) or mistaken(her, large, case, uneven)
        step = 1 if case.half else 2
        rows = np.array(frames[::step]) - frames[0]
        there, low = whole[rows], balls[..., 1] < body.ball + 0.015
        stays = np.array([low[a:b + 1].all(0) & (np.linalg.norm(balls[a:b + 1] - balls[a], axis=-1).max(0) < STEPS) for a, b in zip(rows, rows[1:])])
        marks, reflected = (marked(studio, there, mirrored, case.off, lucky[int(mirrored), ::step]) for mirrored in (False, True))
        for joint in case.hidden:
            marks[:, poses.AT[joint]] = reflected[:, poses.AT[joint]] = np.nan
        thought = poses.Studio({**studio.said, "focal": studio.said["focal"] * case.lens, "pitch": studio.said["pitch"] + case.tilt})
        deep = poses.deep_of(studio, there)
        sides = np.where(np.abs(deep) > np.sin(np.radians(DEEP)), np.sign(deep), 0)
        read = lambda told: poses.read(thought, body, marks, reflected if case.mirror else None, *((low[rows], stays) if case.floor else (None, None)), told, step / 2)
        reading = read(sides * [name in case.told for name in poses.LIMBS] if case.told else None)
        if case.asks:
            reading = read(answers(reading.doubts, sides, case.wrong, slips))
        found = held_against(reading, there, studio, 1 - np.isnan(reflected[..., 0]).mean(1))
        out[case.name] = Found(*(getattr(found, field.name)[::2 if case.half else 1][counted] for field in dataclasses.fields(Found))), reading
    return whole[np.array(frames[::2]) - frames[0]][counted], out


def row_of(found):
    """The numbers of a line in the table, over all beats that are given."""
    every = lambda name: np.concatenate([getattr(one, name).ravel() for one in found])
    deep, swapped, asked, across = every("deep"), every("swapped"), every("asked"), every("across")
    share = lambda those, of: 100 * those[of].mean() if of.any() else 0.0
    joints = [100 * every("joints").mean(), 100 * every("own").mean(), 100 * np.quantile(every("own"), 0.9)] if every("joints").size else [0.0] * 3
    return joints + [every("limbs").mean(), np.quantile(every("limbs"), 0.9),
            share(swapped, deep), share(swapped, deep & ~asked & ~across), 100 * asked.mean(), 100 * across.mean(), share(every("fits"), asked | across)]


HEADS = [("joints, cm", "How far a joint is from where it was, on the mean"), ("own, cm", "The same, with her hips put in the right place: how far off the pose is by itself"), ("9 of 10", "Nine of ten joints are off by less"),
         ("limbs, deg", "By how many degrees a limb points elsewhere, on the mean"), ("9 of 10", "Nine of ten limbs are off by less"), ("swapped, %", f"Of the limbs that come nearer or go away by over {DEEP} degrees: near and far taken for one another"),
         ("if sure, %", "The same, of those limbs only that the reading calls sure"), ("to ask, %", "Limbs it names as unsure, and asks somebody to look whether they come nearer. Where it was answered: what it asks after that"),
         ("across, %", "Limbs it names as unsure since they lie across the view, where a few pixels are many degrees"), ("one fits, %", f"Of all limbs that it names: one of its two answers is within {RIGHT} degrees of the truth")]
OF_LIMBS = HEADS[3:]


def only(found, pick, names):
    """Of these the beats or limbs that are picked: pick has the rows or columns for each."""
    return [Found(*(getattr(one, field.name)[pick(one)] if field.name in names else np.zeros(0) for field in dataclasses.fields(Found))) for one in found]


def beside_the_mirror(done):
    """The rows of a table for those beats only in which over half of her is seen in the mirror, and how many these are."""
    every, rows, count = [field.name for field in dataclasses.fields(Found)], [], 0
    for case in BESIDE:
        found = only([out[case.name][0] for _, out in done], lambda one: one.in_mirror > 0.5, every)
        count = sum(len(one.limbs) for one in found)
        rows += [(case.name, row_of(found))] if count else []
    return rows, count


def by_limb(done, case):
    """The rows of a table with a line for each limb, left and right together, and without what is said of joints."""
    rows = []
    for name in poses.LIMBS:
        if name[:2] != "R ":
            both = [k for k, other in enumerate(poses.LIMBS) if other.removeprefix("R ") == name.removeprefix("L ") or other == name]
            found = only([out[case.name][0] for _, out in done], lambda one: (slice(None), both), ("limbs", "deep", "swapped", "asked", "across", "fits"))
            rows.append((name.removeprefix("L "), row_of(found)[-len(OF_LIMBS):]))
    return rows


def lines_of(rows, first, heads):
    wide = max(len(first), *(len(name) for name, _ in rows)) + 2
    return [first.ljust(wide) + "".join(head.rjust(max(len(head) + 2, 9)) for head, _ in heads)] + [name.ljust(wide) + "".join(f"{value:.1f}".rjust(max(len(head) + 2, 9)) for value, (head, _) in zip(row, heads)) for name, row in rows]


# The page

BLOCKS = {"thigh": 0.055, "shin": 0.042, "foot": 0.03, "upper arm": 0.034, "forearm": 0.027, "hand": 0.024}  # metres: half as wide as each is


def blocks(places):
    """Corners of a block for each limb, for the trunk and for the head, each with its name."""
    out = []
    for name, (a, b) in poses.LIMBS.items():
        wide = BLOCKS.get(name[2:])
        if wide:
            ends = places[poses.AT[a]], places[poses.AT[b]]
            way = mmd.unit(ends[1] - ends[0])
            aside = mmd.unit(np.cross(way, [0, 0, 1.0] if abs(way[2]) < 0.9 else [1.0, 0, 0]))
            over = np.cross(way, aside)
            out.append((name, np.array([end + wide * (s * aside + t * over) for end in ends for s in (-1, 1) for t in (-1, 1)])))
    corners = places[[poses.AT[name] for name in ("L Thigh", "R Thigh", "R UpperArm", "L UpperArm")]]
    ahead = mmd.unit(np.cross(corners[1] - corners[0], places[poses.AT["Neck"]] - corners[:2].mean(0)))
    out.append(("trunk", np.concatenate([corners + 0.08 * ahead, corners - 0.08 * ahead])))
    head, nose = places[poses.AT["Head"]], places[poses.AT["Nose"]]
    ball = np.array([[x, y, z] for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)], float)
    out.append(("head", np.concatenate([head + [0, 0.05, 0] + 0.09 * mmd.unit(ball), nose[None]])))
    return out


def outline(points):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in points[ConvexHull(points, qhull_options="QJ").vertices])


def view(there, came, swapped, named, seen, size, says):
    """One picture: grey is what went in, colour what came out: her left blue, her right orange. Seen: from places to pixels."""
    lines = [f'<figure><svg viewBox="0 0 {size[0]} {size[1]}" width="{size[0]}" height="{size[1]}" role="img" aria-label="{html.escape(says)}">']
    for name, corners in blocks(there):
        lines.append(f'<polygon class="in" points="{outline(seen(corners))}"/>')
    for name, corners in blocks(came):
        those = {"trunk": {"hips", "trunk", "shoulders"}, "head": {"neck", "head"}}.get(name, {name})
        kind = " ".join(["out", {"L": "left", "R": "right"}.get(name[:2].strip(), "middle"), *(["swapped"] if those & swapped else ["named"] if those & named else [])])
        lines.append(f'<polygon class="{kind}" points="{outline(seen(corners))}"/>')
    return "".join(lines) + f"</svg><figcaption>{html.escape(says)}</figcaption></figure>"


def three_views(studio, there, reading, found, beat, title):
    was, came = there[beat], reading.places[beat]
    middle = was[:2].mean(0)
    swapped, named = ({name for k, name in enumerate(poses.LIMBS) if those[beat, k]} for those in (found.swapped, found.asked | found.across))
    corners = studio.see(np.concatenate([block for places in (was, came) for _, block in blocks(places)]))
    low, tall = corners.min(0) - 15, 300 / (np.ptp(corners[:, 1]) + 30)
    camera = lambda p: (studio.see(p) - low) * tall
    flat = lambda a, b: lambda p: np.stack([110 + 165 * a(p - middle), 285 - 165 * b(p)], 1)
    side, above = flat(lambda p: p[:, 2], lambda p: p[:, 1]), lambda p: np.stack([110 + 165 * (p - middle)[:, 0], 150 - 165 * (p - middle)[:, 2]], 1)
    off = f"limbs off by {found.limbs[beat].mean():.0f} degrees on the mean"
    return (f'<section><h3>{html.escape(title)}</h3><p>{off}' + (f"; near and far swapped: {', '.join(sorted(swapped))}" if swapped else "") + (f"; named as unsure: {', '.join(sorted(named))}" if named else "") + '</p><div class="views">'
            + view(was, came, swapped, named, camera, (max(220, round((np.ptp(corners[:, 0]) + 30) * tall)), 300), "As the camera sees it")
            + view(was, came, swapped, named, side, (220, 300), "From the side, the camera is at the left") + view(was, came, swapped, named, above, (220, 300), "From above, the camera is below") + "</div></section>")


STYLE = """body{font:16px/1.5 system-ui,sans-serif;margin:2rem auto;max-width:84rem;padding:0 1rem;color:#1d2230;background:#fbfbfa}h1,h2,h3{line-height:1.2}h3{margin:1.6rem 0 .2rem}p{max-width:46rem}
.wide{overflow-x:auto}table{border-collapse:collapse;font-variant-numeric:tabular-nums}th,td{padding:.35rem .55rem;text-align:right;border-bottom:1px solid #d9dbe0;white-space:nowrap}th:first-child,td:first-child{text-align:left}
.views{display:flex;flex-wrap:wrap;gap:1rem}figure{margin:0;background:#fff;border:1px solid #d9dbe0}figcaption{font-size:.85rem;padding:.3rem .6rem;color:#555c6b}.in{fill:#8b93a3;fill-opacity:.45}.out{fill-opacity:.28;stroke-width:1.4}
.left{fill:#1f6fd6;stroke:#1f6fd6}.right{fill:#d9741a;stroke:#d9741a}.middle{fill:#2c8f63;stroke:#2c8f63}.swapped{stroke:#c8102e;stroke-width:3}.named{stroke-dasharray:5 4}dt{font-weight:600}dd{margin:0 0 .4rem}"""


def table_of(rows, first, heads):
    head = "".join(f"<th>{html.escape(name)}</th>" for name, _ in heads)
    return f'<div class="wide"><table><tr><th>{html.escape(first)}</th>{head}</tr>' + "".join(f"<tr><td>{html.escape(name)}</td>" + "".join(f"<td>{value:.1f}</td>" for value in row) + "</tr>" for name, row in rows) + "</table></div>"


def pictures(studio, done, called):
    """For some cases some beats, from one of the best to the worst. Called: what each phrase is called, for each of its beats."""
    shown = []
    for case, how in ((USUAL, (0.1, 0.5, 0.9, 1.0)), (HELPED, (0.5, 0.9)), (HIDDEN, (0.5, 0.9)), (NEITHER, (0.5, 0.9))):
        order = sorted((float(out[case.name][0].limbs[f].mean()), j, f) for j, (there, out) in enumerate(done) for f in range(len(there)))
        shown.append(f"<h2>{html.escape(case.name[0].upper() + case.name[1:])}</h2>")
        for share in how:
            _, j, f = order[min(int(share * len(order)), len(order) - 1)]
            there, out = done[j]
            how_good = "the worst of all" if share == 1 else f"{round(share * 100)} of 100 are better"
            shown.append(three_views(studio, there, out[case.name][1], out[case.name][0], f, f"{called(j, f)}: {how_good}"))
    return shown


def main():
    given, bars = sys.argv[1:], BARS
    if "--bars" in given:
        i = given.index("--bars")
        try:
            bars = int(given[i + 1]), int(given[i + 2])
        except (IndexError, ValueError):
            sys.exit(__doc__)
        del given[i:i + 3]
    if len(given) < 4 or bars[1] < bars[0]:
        sys.exit(__doc__)
    studio_file, character, folder, *dances = given
    try:
        studio = poses.Studio.read(studio_file)
        for path in (character, *dances):
            if not pathlib.Path(path).is_file():
                raise movement.Wrong(f"There is no file {path}.")
        phrases = beats_of(bars[0], bars[1] - bars[0] + 1)
        read = [(dance, frames, 100 * d + p) for d, dance in enumerate(dances) for p, frames in enumerate(phrases)]
        jobs = [(studio_file, character, dance, frames, CASES[c::SHARES], seed, frames is phrases[-1]) for dance, frames, seed in read for c in range(SHARES)]
        with concurrent.futures.ProcessPoolExecutor(min(AT_ONCE, len(jobs))) as pool:
            parts = list(pool.map(one_phrase, jobs))
    except movement.Wrong as wrong:
        sys.exit(str(wrong))
    done = [(parts[i][0], {name: one for _, out in parts[i:i + SHARES] for name, one in out.items()}) for i in range(0, len(parts), SHARES)]
    says = f"{len(done)} phrases of bars {bars[0]} to {bars[1]}, {sum(len(there) for there, _ in done)} beats"
    tables = [(says, "what is known", [(case.name, row_of([out[case.name][0] for _, out in done])) for case in CASES], HEADS)]
    beside, count = beside_the_mirror(done)
    if beside:
        tables.append((f"Only the {count} beats in which over half of her is seen in the mirror", "what is known", beside, HEADS))
    tables += [(f"By limb, {case.name}", "limb", by_limb(done, case), OF_LIMBS) for case in (USUAL, HELPED)]
    for title, first, rows, heads in tables:
        print("\n".join([title, "", *lines_of(rows, first, heads), ""]))

    def called(j, f):
        bar, beat = divmod(bars[0] * 4 + (j % len(phrases)) * PHRASE * 4 + f, 4)
        return f"{pathlib.Path(read[j][0]).stem}, bar {bar}, beat {beat + 1}"
    page = [f'<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Poses read back</title><style>{STYLE}</style><h1>Poses read back from the picture of one camera</h1>',
            "<p>The poses that went in are known, so what came out can be held against them.</p>"]
    for title, first, rows, heads in tables:
        page += [f"<h2>{html.escape(title)}</h2>", table_of(rows, first, heads)]
    page += ["<dl>", *(f"<dt>{html.escape(name)}</dt><dd>{html.escape(what)}.</dd>" for name, what in HEADS if name != "9 of 10"), "</dl>",
             "<p>In the pictures grey is what went in, and colour what came out: her left is blue, her right orange. A broken line is a limb that was named as unsure, a thick red one a limb with near and far taken for one another.</p>",
             *pictures(studio, done, called), "</html>"]
    out = pathlib.Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    (out / "poses read back.html").write_text("\n".join(page), encoding="utf-8")
    print(f"The pictures are in {out / 'poses read back.html'}")


if __name__ == "__main__":
    main()
