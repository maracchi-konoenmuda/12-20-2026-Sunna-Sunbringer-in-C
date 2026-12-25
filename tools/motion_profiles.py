"""Learns how the game's animators move somebody in each situation, and holds a movement of our own against that (docs/adr/0009-we-make-moves-of-our-own.md).

    python tools/motion_profiles.py learn PROFILES FILE...
    python tools/motion_profiles.py check PROFILES FILE CLIP FROM UNTIL WHO SITUATION
    python tools/motion_profiles.py learn "assets/motion profiles.json" assets/characters/Sunna.character assets/characters/Sunbringer.Lindverne.form
    python tools/motion_profiles.py check "assets/motion profiles.json" assets/characters/Sunbringer.Lindverne.form Together_ReDreamingAngel 28.8 30.4 Sunna dance

PROFILES is made of the game's clips, so it stays where they are. WHO is the beginning of a file's name, or Lindverne or Campus-Lead; SITUATION one of those below. What is said of a stretch of our own:

    too fast          of a hundred frames one is faster than in any clip of that situation, or speeds up harder
    too still         a part hardly moves, where theirs go on: even its fastest is below half of what one frame in ten of theirs has
    shoulder alone    a shoulder swings, and neither the chest nor the other shoulder answers it
    shoulder up       it goes further up than nine of ten of theirs
    off balance       her center of mass is beyond the base for longer than theirs ever is, or while she holds still

These are places to look at, as with motion_faults.py. That none is found does not make a movement good: only the owner says that.
"""

import json
import pathlib
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import mmd_motion as mmd
import trio_dance
from footwork import runs
from motion_faults import DOWN, Moves, weight_of

# By the names that the game gives its clips; the first that fits. None: not the game's own, or a still picture.
SITUATIONS = [(r"Together_", None), (r"Pose|LieDown|Revive|S3CH04", None), (r"Dancing", "dance"), (r"(MC|MainCity)_Idle_Loop|Gal(game)?_Idle", "stands"),
              (r"(MC|MainCity)_(Stand_|AFK|Special|Sit)|MC_AFK", "idle gestures"), (r"Gal(game)?_\w+_(Start|Loop|End)", "moods"), (r"(MC|MainCity)_Walk_Loop", "walk"), (r"(MC|MainCity)_Run_Loop", "run"),
              (r"(MC|MainCity)_Sprint_Loop", "sprint"), (r"(MC|MainCity)_(Walk|Run)_Start$", "starts"), (r"(MC|MainCity)_(\w*End|RunToWalk)", "stops"), (r"(MC|MainCity)_\w*Turn", "turns"),
              (r"Hit|Death|Struggle|UI_|Gacha|SwitchIn|SwitchOut|Parry", None), (r"Attack|Execute", "attacks"), (r"Evade|Dash", "evades")]
BOTH = {"shoulders": "Clavicle", "upper arms": "UpperArm", "forearms": "Forearm", "hands": "Hand", "thighs": "Thigh", "calves": "Calf", "feet": "Foot"}
ONE = {"pelvis": "Pelvis", "chest": "Spine2", "head": "Head"}
LITTLE, FAR = 0.05, 0.15     # metres beyond the base
HOLDS = 6.0, 20.0            # she holds still while her hips go no faster than so many cm a second, and her chest turns no faster than so many degrees
OVER = 1.05                  # of theirs: so much faster still counts as the same
SWING, ANSWERS = 5.0, 0.3    # degrees: a shoulder that goes further has swung; and what of that chest or other shoulder do at least
WIDE, HEEL, TIP = 0.035, 0.04, 0.06  # metres: half of a foot's width, and how far it goes on behind the ankle and ahead of the ball
AROUND = np.radians(np.arange(0, 360, 1.0))
CALM = 4                     # seconds: no clip counts for more, or the longest would say it all


def situation_of(clip, borrows):
    """What somebody does in a clip of the game, by its name. Borrows: the dance of who is a form is Sunna's, carried over by us."""
    situation = next((situation for name, situation in SITUATIONS if re.search(name, clip)), None)
    return None if borrows and situation == "dance" else situation


def who_is(path):
    """Who a file holds: Sunbringer.Lindverne.form is Lindverne."""
    parts = pathlib.Path(path).name.split(".")
    return parts[1] if parts[-1] == "form" else parts[0]


def speed(values, rate):
    """How fast something goes, of what is given for each frame, over two frames."""
    return np.gradient(values, axis=0) * rate


def turning(turns, rate):
    """How fast it turns, as an axis times degrees a second."""
    those = mmd.both(turns[2:], mmd.back(turns[:-2]))
    those = those * np.where(those[:, 3:] < 0, -1, 1)
    size = np.linalg.norm(those[:, :3], axis=1, keepdims=True)
    fast = np.degrees(2 * np.arctan2(size, those[:, 3:])) * those[:, :3] / np.maximum(size, 1e-12) * rate / 2
    return np.concatenate([fast[:1], fast, fast[-1:]])


def shoulder(moves, side):
    """By how many degrees its outer end is up, and forward, as the chest sees it. The chest is taken as it lies between hips and neck, and both arms."""
    at = moves.at
    across = at["R UpperArm"] * 0 + mmd.turned(moves.round["Spine2"], np.tile(moves.across, (len(at["Neck"]), 1)))
    up = at["Neck"] - at["Spine2"]
    up = up - np.sum(up * across, 1, keepdims=True) * across
    up /= np.maximum(np.linalg.norm(up, axis=1, keepdims=True), 1e-6)
    ahead = np.cross(across, up)
    out = at[f"{side} UpperArm"] - at[f"{side} Clavicle"]
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    return np.degrees(np.stack([np.arcsin(np.clip(np.sum(out * up, 1), -1, 1)), np.arctan2(np.sum(out * ahead, 1), np.sum(out * across, 1) * (-1 if side == "L" else 1))], 1))


def beyond(points, corners, there):
    """For each frame, how many metres a point on the floor is beyond all that lies between those corners that are there; less than 0 is inside. It is asked in each direction how far the corners reach."""
    ways = np.stack([np.cos(AROUND), np.sin(AROUND)])
    reach = np.where(there[:, :, None], corners @ ways, -np.inf).max(1)
    return np.where(there.any(1), (points @ ways - reach).max(1), np.nan)


def off_balance(moves, stands):
    """For each frame, by how many metres her center of mass is beyond the base; nothing (nan) while no foot is down."""
    at, flat, weight = moves.at, [0, 2], weight_of(moves.at)
    corners, there = [], []
    for x in "LR":
        ball, ankle = at[f"{x} Toe0"], at[f"{x} Foot"]
        way = (ball - ankle)[:, flat]
        way /= np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-6)
        aside = np.stack([-way[:, 1], way[:, 0]], 1) * WIDE
        toes, heel = (at[f"{x} {bone}"][:, 1] < np.median(stands.at[f"{x} {bone}"][:, 1]) + 2 * DOWN for bone in ("Toe0", "Foot"))
        for down, spot in ((toes, ball[:, flat] + way * TIP), (toes, ball[:, flat]), (heel, ankle[:, flat]), (heel, ankle[:, flat] - way * HEEL)):
            for side in (aside, -aside):
                corners.append(spot + side)
                there.append(down)
    return beyond(weight, np.stack(corners, 1), np.stack(there, 1))


def longest(those, rate):
    """Of the frames for which it holds, the longest stretch, in seconds, and at which frame it begins."""
    return max(((b - a) / rate, a) for a, b in [*runs(those), (0, 0)])


def measured(moves):
    """Of each part: how fast it turns and how hard that changes, in each frame."""
    out = {}
    for part, bones in [(part, [f"{x} {bone}" for x in "LR"]) for part, bone in BOTH.items()] + [(part, [bone]) for part, bone in ONE.items()]:
        turns = moves.round if part in ONE else moves.own
        fast = [turning(turns[bone], moves.rate) for bone in bones]
        out[part] = np.concatenate([np.linalg.norm(f, axis=1) for f in fast]), np.concatenate([np.linalg.norm(speed(f, moves.rate), axis=1) for f in fast])
    return out


def read(figure, clip, *part):
    """How she moves in a clip, and which way lies across her chest as the chest sees it."""
    moves = Moves(figure, clip, *part)
    bones = [i for x in "LR" for i, b in enumerate(figure.data.bones) if b[0].endswith(f"{x} UpperArm") and b[0].startswith("Bip")]
    chest = next(i for i, b in enumerate(figure.data.bones) if b[0].startswith("Bip") and b[0].endswith("Spine2"))
    across = figure.built_place[bones[1]] - figure.built_place[bones[0]]
    moves.across = mmd.turned(mmd.back(mmd.unit(figure.built_turn[chest]))[None], (across / np.linalg.norm(across))[None])[0]
    return moves


def stand_of(figure):
    return read(figure, next(c["name"] for c in figure.data.clips if c["frames"] and re.search("(MainCity|MC)_Idle_Loop$", c["name"])))


def swings(moves):
    """Each time that a shoulder goes one way: from which frame to which, by how many degrees up and forward, and how far the other one and the chest go meanwhile."""
    out = []
    both = {x: shoulder(moves, x) for x in "LR"}
    for x, other in (("L", "R"), ("R", "L")):
        fast = np.linalg.norm(speed(both[x], moves.rate), axis=1)
        for a, b in runs(fast > 4):
            # A turn back within it begins another.
            way = both[x][b - 1] - both[x][a]
            if np.linalg.norm(both[x][a:b] - both[x][a], axis=1).max() > 1.2 * np.linalg.norm(way):
                b = a + int(np.linalg.norm(both[x][a:b] - both[x][a], axis=1).argmax()) + 1
                way = both[x][b - 1] - both[x][a]
            far = np.linalg.norm(way)
            if far > SWING:
                chest = mmd.far_apart(moves.round["Spine2"][a:b], moves.round["Spine2"][a:a + 1]).max()
                rest = np.linalg.norm(both[other][a:b] - both[other][a], axis=1).max()
                out.append((x, a, b, far, way[0], max(chest, rest) / far))
    return out


def learnt(path):
    """Of one of them in each situation what the clips of the game have."""
    figure, borrows, cells = trio_dance.Figure(pathlib.Path(path)), not pathlib.Path(path).name.startswith("Sunna"), {}
    stands = stand_of(figure)
    for clip in dict.fromkeys(c["name"] for c in figure.data.clips if c["frames"] > 12):
        situation = situation_of(clip, borrows)
        if situation is None:
            continue
        moves = read(figure, clip)
        if np.linalg.norm(np.diff(moves.at["Pelvis"], axis=0), axis=1).max() < 0.35:  # else she is put somewhere else within it
            cells.setdefault(situation, []).append((moves, off_balance(moves, stands)))
    return {situation: profile_of(those) for situation, those in sorted(cells.items())}


def learn(paths):
    with ProcessPoolExecutor(min(len(paths), 4)) as those:
        return dict(zip(map(who_is, paths), those.map(learnt, paths)))


def profile_of(clips):
    parts, ups = {}, []
    those = [(measured(moves), len(off)) for moves, off in clips]
    for part in [*BOTH, *ONE]:
        for k, name in enumerate(("speed", "change")):
            values = [one[part][k] for one, _ in those]
            weights = np.concatenate([np.full(len(v), min(count / 60, CALM) / len(v)) for v, (_, count) in zip(values, those)])
            all_of_it = np.concatenate(values)
            order = np.argsort(all_of_it)
            share = np.cumsum(weights[order]) / weights.sum()
            parts.setdefault(part, {})[name] = [round(float(np.interp(q, share, all_of_it[order])), 1) for q in (0.5, 0.9, 0.99)] + [round(max(float(np.quantile(v, 0.99)) for v in values), 1)]
    for moves, _ in clips:
        ups += [max(up, 0) for *_, up, _ in swings(moves)]
    return dict(clips=len(clips), parts=parts, little=round(max(longest(off > LITTLE, m.rate)[0] for m, off in clips), 2), far=round(max(longest(off > FAR, m.rate)[0] for m, off in clips), 2),
                up=round(max(float(np.quantile(ups, 0.9)) if ups else 0, SWING), 1), swings=len(ups))


def check(profile, moves, stands):
    """What of a movement does not go with a profile: what it is, at which second, and in words."""
    found, second = [], moves.second
    for part, (fast, change) in measured(moves).items():
        theirs, count = profile["parts"][part], len(moves.at["Pelvis"])
        for values, limit, what in ((fast, theirs["speed"], "degrees a second"), (change, theirs["change"], "degrees a second, each second")):
            most = np.quantile(values, 0.99)
            if most > OVER * max(limit[2:]):
                found.append(("too fast", second(int(values.argmax()) % count), f"{part}: {most:.0f} {what}, theirs {max(limit[2:]):.0f}"))
        if np.quantile(fast, 0.99) < 0.5 * theirs["speed"][1]:
            found.append(("too still", second(0), f"{part}: {np.quantile(fast, 0.99):.0f} degrees a second at most, theirs {theirs['speed'][1]:.0f} in one frame of ten"))
    for x, a, _, far, up, answers in swings(moves):
        if answers < ANSWERS:
            found.append(("shoulder alone", second(a), f"{x}: it goes {far:.0f} degrees, and what answers it {answers * far:.1f}"))
        if up > profile["up"]:
            found.append(("shoulder up", second(a), f"{x}: {up:.0f} degrees, theirs {profile['up']:.0f} in nine of ten"))
    off = off_balance(moves, stands)
    for limit, theirs in ((LITTLE, profile["little"]), (FAR, profile["far"])):
        for a, b in runs(off > limit):
            if (b - a) / moves.rate > theirs:
                found.append(("off balance", second(a), f"by over {limit * 100:.0f} cm for {(b - a) / moves.rate:.2f} s, and up to {np.nanmax(off[a:b]) * 100:.0f} cm; theirs for {theirs:.2f} s at most"))
    hips = np.linalg.norm(speed(moves.at["Pelvis"], moves.rate), axis=1) * 100
    holds = (hips < HOLDS[0]) & (np.linalg.norm(turning(moves.round["Spine2"], moves.rate), axis=1) < HOLDS[1])
    for a, b in runs(holds):
        if b - a > 0.3 * moves.rate and np.nanmedian(np.r_[off[a:b], -1.0]) > 0.02:
            found.append(("off balance", second(a), f"while she holds still for {(b - a) / moves.rate:.2f} s, by {np.nanmedian(off[a:b]) * 100:.0f} cm"))
    return sorted(found, key=lambda one: (one[0], one[1]))


def main():
    if len(sys.argv) > 3 and sys.argv[1] == "learn":
        profiles = learn(sys.argv[3:])
        pathlib.Path(sys.argv[2]).write_text(json.dumps(profiles, indent=1), encoding="utf-8")
        for who, cells in profiles.items():
            print(f"{who}: " + ", ".join(f"{situation} ({cell['clips']})" for situation, cell in cells.items()))
    elif len(sys.argv) == 9 and sys.argv[1] == "check":
        _, _, profiles, path, clip, first, last, who, situation = sys.argv
        known = json.loads(pathlib.Path(profiles).read_text(encoding="utf-8"))
        if situation not in known.get(who, {}):
            sys.exit(f"No profile of {who} for {situation}. There are: " + "; ".join(f"{name}: {', '.join(cells)}" for name, cells in known.items()))
        figure = trio_dance.Figure(pathlib.Path(path))
        found = check(known[who][situation], read(figure, clip, float(first), float(last)), stand_of(figure))
        print("\n".join(f"{second:7.2f} s  {what:15} {said}" for what, second, said in found) or "nothing found")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
