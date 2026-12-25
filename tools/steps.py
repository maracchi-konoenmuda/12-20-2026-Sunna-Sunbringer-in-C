"""Steps where a dancer goes across the stage (tools/trio_dance.py).

Kei's dancers change places in three steps. On a wider stage, and by somebody larger, those were 1.9 m, with the feet further apart than a leg is long: a lunge. Here they take six, to the beat: slow, then
quick, and slow again to close. She looks at the audience: the pelvis turns first to where she goes, the shoulders come after it and less far, and the head stays.

One clock drives hips and feet, so that they stay together. It has a tame, in which her weight goes onto the foot that stays, and then a tsume, fastest past the middle. Her hips come down once for it and stay as
high until she recovers. That begins as the first foot lands where it is to stay: from there on nothing is Kei's until she stands. Each part goes on as fast as it was and comes to rest softly, her pelvis first
and her hands last; Kei's keys had all of them go on evenly, and stop at one moment. How long a step is comes of that: a foot lands where her hips will be as she stands on it. Each foot keeps to its own side of the other, and the last one is put down beside the one before: so the legs never
cross. How a foot rolls is as in the walk that the game made for that very character. All of that is ours, as the owner asked for it.
"""

import re

import numpy as np
from scipy.ndimage import gaussian_filter1d

import mmd_motion as mmd
from stretches import line_of, turn_of

# Who; from when until when, in seconds; which way the pelvis looks meanwhile, and which way the feet point, in degrees from the audience towards the left of whoever watches; which foot goes first; and when
# they land, the first, the third, and the last two of them on the beat or halfway to the next: an even number, so that the other foot is the last. The first is the one on the side she goes to. At the end both are on the ground in the dance, and stand there.
# Settled: the moment of the dance whose pose she recovers into, and from which it goes on. Whole: her body and arms do so too, and not her hips alone, as where the next move of the dance has begun by then.
# Were the last foot to land sooner the first time it would leave sooner too, and she be far off balance.
CROSSINGS = {"L": [dict(begins=26.70, ends=28.90, looks=70.0, feet=75.0, first="R", lands=(27.17, 27.45, 27.74, 28.03, 28.32, 28.76), settled=29.20, whole=True),
                   dict(begins=32.80, ends=35.08, looks=-95.0, feet=-110.0, first="L", lands=(33.32, 33.61, 33.90, 34.19, 34.48, 34.86), settled=35.08, whole=False)]}
# Who stands still in the motion while the other two still perform. As her chest turns to her left she moves her left shoulder forward, from one beat to the next (begins, top), and her right one back after it, as in
# the game at the end of her own angry gesture (Gal_Angry_Start, 0.5 to 1.3 s). By then her hips have gone aside. As the shoulder returns (back) she already sets off: her weight goes onto the leg on her left, and
# her hips lead to the front, until the dance has her there itself (there). A rest of it goes only after that (gone). She sinks for the step as the other two do.
IDLES = {"L": [dict(begins=29.306, top=29.691, back=30.30, gone=30.75, there=30.40, sinks=29.66)]}
# Whose arm hangs still in the motion, for as long as this, and then flies up at once. From since on she swings it back a little, as she still steps (apex), and out of that it goes into its arc, slowly at first; that is where
# the motion has it at until. What little the motion has between the apex and leaves is over by goes. Her hand hangs as it did at hangs, and bends as the motion has it only on the way up.
ARCS = {"L": [dict(arm="R", since=33.62, apex=34.08, goes=34.36, leaves=34.57, until=34.92, hangs=33.52)]}
WALKS = {"L": ("Sunbringer.Lindverne.form", "MC_Walk_Loop")}
TAME = 0.25        # how much longer the slow part before the fast one is; at 0 it is as fast on both sides of the middle
ARRIVES = 0.02     # seconds before the last foot lands that her hips are there
ONTO = 0.04        # metres that they go over towards the foot that stays, before the first one is lifted
RECOVERS = {"Bip001": 0.7, "Spine": 0.72, "Spine1": 0.76, "Spine2": 0.8, "Neck": 0.84, "Head": 0.88, "Clavicle": 0.84, "UpperArm": 0.88, "Forearm": 0.94, "Hand": 1.0, "Finger": 1.04}  # seconds until each is at rest
ASIDE, ONTO_LEFT, SINKS, LEADS = 0.03, 0.03, 0.03, 0.035  # metres that her hips go away from that shoulder, then onto the other leg, down, and to the front
HIPS_FIRST = 0.35  # seconds before the shoulder that the hips begin
STAYS = 0.3        # of its way the shoulder does not come back at once
# With the shoulder: how much later each part is, by how many degrees its left end goes up, its left side comes to the front, and its lower end does.
SHOULDER = {"Spine1": (-0.15, 2.0, -3.0, 0), "Neck": (0, 0, 1.5, 0), "Head": (0.05, -3.0, 1.5, 0), "L Clavicle": (0, 2.0, 12.0, 0), "L UpperArm": (0.08, 3.0, -4.0, 9.0), "L Forearm": (0.15, 3.0, 0, 9.0), "L Hand": (0.2, 14.0, 0, 6.0),
            "R Clavicle": (0.1, 1.0, 8.0, 0), "R UpperArm": (0.17, -3.0, -3.0, -6.0), "R Forearm": (0.24, -3.0, 0, -5.0), "R Hand": (0.29, -10.0, 0, 0)}
# As she steps her arms hang from her: how often a second they would swing by themselves, how much of that is lost, how much of it is seen, as she holds them, and how much later and how much of it the forearm has.
HANGS, LOSES, SEEN, FOREARM = 1.1, 0.45, 0.7, (0.07, 0.5)
TRAILS = 0.045     # seconds by which the shoulders come after the chest as it turns
THROUGH = 0.75     # how fast the motion goes by as the arc begins in it, where at 1 it goes as it was made: at 0 her arm would stop there
SOFTENED = 0.06    # seconds over which that beginning is spread, each way
SWINGS_BACK = {"UpperArm": (0, 14.0), "Forearm": (0.05, 8.0), "Hand": (0.1, 10.0)}  # how much later than her arm, and how many degrees back
HIPS_RECOVER = 0.8  # and until her hips are where she stands, and as high
TURNS_IN, TURNS_OUT = 0.75, 0.65  # seconds that the pelvis takes to turn to there, and back into the dance
CHEST = 0.45       # of what the pelvis turns more than in the motion, the chest does; the head keeps to the audience
AFTER = {"Spine": 0.04, "Spine1": 0.08}  # seconds that these come after the pelvis, and all above them:
SHOULDERS_AFTER = 0.12
BETWEEN = 0.12     # metres from one foot's line to the other's, as they stand
TOES_IN = 4.0      # degrees that each foot points inwards, as in the walks that the game made for the three
SOFT = 0.07        # metres that the hips are lower than as they stand tallest: with less a knee is straight for a moment, and snaps as it bends
SWINGS, LONGEST = 0.9, 0.34  # of the time from one landing to the next a foot is in the air, but no more seconds than that: on the slow ones both stand for a moment
LIFTS = 0.022, 0.045 # metres that a foot is lifted at least, and for each metre that it goes
CLEARS = 0.9       # of that it is up at least on its way, or it would brush over the floor before it lands
OVER_IT = 0.84     # of its time in the air after which a foot is over its spot, and only comes down
ROLLS = 0.55       # of how far a foot rolls in the walk, with its longer steps
FOOT_TURNS = 62.0  # degrees that a foot turns in one step at most


def eased(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def clock(u):
    """The same time with a tame in it: slow for longer, and then all the faster."""
    u = np.clip(u, 0, 1)
    return 0.85 * u ** (1 + TAME) + 0.15 * u


def travelled(one, seconds):
    """How much of the way her hips have come, from 0 to 1."""
    x = clock((np.asarray(seconds, float) - one["begins"]) / (one["lands"][-1] - ARRIVES - one["begins"]))
    return 0.3 * x * x * x * (10 - 15 * x + 6 * x * x) + 0.7 * eased(x)  # the first of them alone has her steps longer than her legs carry, where she is fastest


def bump(seconds, begins, top, ends):
    """From 0 up to 1 at the top, and back."""
    return eased((seconds - begins) / (top - begins)) * (1 - eased((seconds - top) / (ends - top)))


def yaw(degrees):
    half = np.radians(np.atleast_1d(np.asarray(degrees, float))) / 2
    return np.stack([np.zeros_like(half), np.sin(half), np.zeros_like(half), np.cos(half)], 1)


def heading(turns, built):
    """Which way something looks that looked at the audience as it was built, in degrees."""
    way = mmd.turned(mmd.both(turns, np.tile(mmd.back(built)[None], (len(turns), 1))), np.tile([0.0, 0, 1], (len(turns), 1)))
    return np.degrees(np.unwrap(np.arctan2(way[:, 0], way[:, 2])))


def look_there(called, rounds, seconds, built):
    """Turns pelvis and chest to where they walk. Changes how the bones are turned on the stage."""
    for one in CROSSINGS.get(called, []):
        far = one["looks"] - heading(rounds["Pelvis"], built("Pelvis"))
        for bone, turn in rounds.items():
            much = 1 if bone in ("Bip001", "Pelvis") else 0.8 if bone == "Spine" else 0.6 if bone == "Spine1" else 0 if bone == "Head" or "Eye" in bone else 0 if any(w in bone for w in ("Thigh", "Calf", "Foot", "Toe")) else CHEST
            if bone == "Neck":
                much = CHEST / 2
            after = seconds - (0 if bone in ("Bip001", "Pelvis") else AFTER.get(bone, SHOULDERS_AFTER))
            share = eased(clock((after - one["begins"]) / TURNS_IN)) * (1 - eased((after - one["ends"] + TURNS_OUT + SHOULDERS_AFTER) / TURNS_OUT))
            those = share > 0
            if much:
                turn[those] = mmd.unit(mmd.both(yaw((far * share)[those] * much), turn[those]))


def smooth(knots, values, x, ends):
    """Through all of these, with no sudden change of speed, and as fast at both ends as is said: a cubic spline."""
    n, h = len(knots), np.diff(knots)
    a, b = np.zeros((n, n)), np.zeros(n)
    a[0, 0], a[-1, -1], b[0], b[-1] = 1, 1, *ends
    for i in range(1, n - 1):
        a[i, i - 1:i + 2] = h[i], 2 * (h[i - 1] + h[i]), h[i - 1]
        b[i] = 3 * (h[i] * (values[i] - values[i - 1]) / h[i - 1] + h[i - 1] * (values[i + 1] - values[i]) / h[i])
    speed = np.linalg.solve(a, b)
    i = np.clip(np.searchsorted(knots, x, "right") - 1, 0, n - 2)
    t = (x - knots[i]) / h[i]
    return ((1 + 2 * t) * (1 - t) ** 2 * values[i] + t * (1 - t) ** 2 * h[i] * speed[i] + t * t * (3 - 2 * t) * values[i + 1] + t * t * (t - 1) * h[i] * speed[i + 1])


def rolls(walk):
    """Of the walk: while a foot is in the air, from when it leaves until it lands, how high its ball is, as a share of the leg; and all through a step's round, how far the heel is up, in radians.
    A walk is given as where the balls and the ankles are at each frame, and how long a leg is."""
    balls, ankles, leg = walk
    out = []
    for ball, ankle in zip(balls, ankles):
        count = len(ball) - 1  # the last is the first again
        high = ball[:count, 1] - ball[:count, 1].min()
        down = high < 0.01 * leg / 0.7  # no higher: a foot that goes by the other one is only a little above that
        # The longest time in the air, going round.
        best, at = 0, 0
        for f in range(count):
            n = 0
            while n < count and not down[(f + n) % count]:
                n += 1
            if n > best:
                best, at = n, f
        way = ankle[:count] - ball[:count]
        pitch = np.arctan2(way[:, 1], -way[:, 2])  # beyond a right angle the heel is ahead of the ball, as it is when a foot has just left the ground
        pitch = pitch - np.median(pitch[down])
        out.append((np.array([high[(at - 1 + k) % count] for k in range(best + 2)]) / leg, np.roll(pitch, -at), best / count))
    return out


def left_of(count, takes):
    """So many frames after she begins to recover: how much is left of how far she is from there, and how far she has gone on by how fast she was, which was one a frame. The end is longer than the beginning."""
    after = np.arange(1, count + 1)
    x = np.clip(after / takes, 0, 1)
    return ((1 - x) ** 3 * (1 + 3 * x))[:, None], (after * (1 - x) ** 3)[:, None]


def recovering(place, fast, way, takes):
    """From a place, and as fast as she was there, into a way."""
    left, goes_on = left_of(len(way), takes)
    return way + (place - way[0]) * left + fast * goes_on


def recovers(called, seconds, turns, names):
    """Has her body and arms recover too. Turns: of each bone by its number how it is turned, as its parent sees it, which is changed; names: what each is called."""
    rate = 1 / (seconds[1] - seconds[0])
    for one in CROSSINGS.get(called, []):
        if not one["whole"]:
            continue
        at, still = int(round(one["lands"][-2] * rate)), int(round(one["settled"] * rate))
        for i, turn in turns.items():
            takes = next((takes for part, takes in RECOVERS.items() if names[i] == part or names[i][2:].startswith(part)), None)
            if takes is None:
                continue
            into = turn[at + 1:].copy()
            into[:still - at - 1] = turn[still]
            left, goes_on = left_of(len(into), takes * rate)
            off, fast = line_of(mmd.both(turn[at], mmd.back(into[0]))), line_of(mmd.both(turn[at], mmd.back(turn[at - 1])))
            turn[at + 1:] = mmd.unit(mmd.both(turn_of(off * left + fast * goes_on), into))


def goes_and_stays(seconds, begins, top, back, gone):
    """From 0 up to 1, sooner than evenly; then most of the way back, and the rest of it slowly."""
    x = np.clip((seconds - begins) / (top - begins), 0, 1) ** 0.85
    return eased(x) * (1 - (1 - STAYS) * eased(np.clip((seconds - top) / (back - top), 0, 1) ** 0.85) - STAYS * eased((seconds - back) / (gone - back)))


def turned_more(turns, i, above, more):
    """Turns a bone further, in the world. Above: how what carries it is turned there."""
    turns[i] = mmd.unit(mmd.both(mmd.back(above), mmd.both(more, mmd.both(above, turns[i]))))


def idles(called, seconds, hips, turns, rounds, names, parents):
    """Has her move her shoulders where she would stand still, and set off to the front as they go back. Changes her hips and the turns; rounds: how each bone is turned in the world, before that."""
    for one in IDLES.get(called, []):
        begins, top, back = one["begins"], one["top"], one["back"]
        # To the front they go faster and faster, in one go: Kei's slow down once more just before the step.
        rate = 1 / (seconds[1] - seconds[0])
        a, b = int(round((begins + 0.05) * rate)), int(round(one["there"] * rate))
        ahead = hips[:, 2]
        ahead[a:b + 1] = smooth(seconds[[a, b]], ahead[[a, b]], seconds[a:b + 1], ((ahead[a] - ahead[a - 1]) * rate, (ahead[b + 1] - ahead[b]) * rate))
        hips += np.stack([ASIDE * bump(seconds, begins - HIPS_FIRST, begins + 0.05, top + 0.1) - ONTO_LEFT * bump(seconds, begins + 0.1, top + 0.2, one["there"]),
                          -SINKS * bump(seconds, one["sinks"] - 0.42, one["sinks"], one["there"] - 0.1),
                          LEADS * bump(seconds, begins + 0.05, top + 0.45, one["there"] + 0.3)], 1)
        for part, (after, lifts, comes, swings) in SHOULDER.items():
            i, share = names.index(part), goes_and_stays(seconds - after, begins, top, back, one["gone"])
            turned_more(turns, i, rounds[parents[i]], turn_of(np.radians(np.outer(share, (-swings, comes, -lifts)))))


def arcs(called, seconds, at, turns, rounds, names, parents):
    """Has an arm swing into its arc where in the motion it hangs still before that. At: where each bone is in the world, and rounds how it is turned, before that. Changes the turns."""
    rate = 1 / (seconds[1] - seconds[0])
    for one in ARCS.get(called, []):
        a, goes, b = (int(round(one[x] * rate)) for x in ("apex", "goes", "until"))
        # Which moment of the motion is seen when.
        when = seconds.copy()
        when[a:goes + 1] = smooth(seconds[[a, goes]], np.array([seconds[a], one["leaves"]]), seconds[a:goes + 1], (1, THROUGH))
        when[goes:b + 1] = smooth(seconds[[goes, b]], np.array([one["leaves"], seconds[b]]), seconds[goes:b + 1], (THROUGH, 1))
        those = np.arange(a, b + 1)
        whole = np.clip((when[those] * rate).astype(int), 0, len(seconds) - 2)
        part = (when[those] * rate - whole)[:, None]
        hangs = int(round(one["hangs"] * rate))
        for i, name in enumerate(names):
            if not re.match(f"{one['arm']} (Clavicle|UpperArm|Forearm|Hand|Finger)", name):
                continue
            turn = turns[i].copy()
            turns[i][those] = mmd.between(turn[whole], turn[whole + 1], part)
            # The motion flies up from one frame to the next: softened on both sides of that.
            near = np.arange(a, b + 1)
            soft = np.stack([gaussian_filter1d(way, SOFTENED * rate) for way in (turns[i] * np.where(turns[i] @ turns[i][goes] < 0, -1, 1)[:, None])[a - 30:b + 31].T], 1)[30:-30]
            turns[i][near] = mmd.between(turns[i][near], mmd.unit(soft), bump(seconds[near], one["apex"], one["goes"] + 0.05, one["until"] - 0.12)[:, None])
            if name.endswith("Hand"):
                rows = np.arange(hangs, b + 1)
                share = eased((seconds[rows] - one["hangs"]) / 0.15) * (1 - eased((seconds[rows] - one["apex"] - 0.2) / (one["until"] - one["apex"] - 0.15)))
                turns[i][rows] = mmd.between(turns[i][rows], np.tile(turn[hangs], (len(rows), 1)), share[:, None])
        right = (at[names.index("R UpperArm")] - at[names.index("L UpperArm")]) * [1, 0, 1]
        right /= np.linalg.norm(right, axis=1, keepdims=True)
        for part_of_her, (after, back) in SWINGS_BACK.items():
            i = names.index(f"{one['arm']} {part_of_her}")
            much = np.radians(back) * bump(seconds - after, one["since"], one["apex"], one["apex"] + 0.5)
            turned_more(turns, i, rounds[parents[i]], turn_of(right * much[:, None]))


def answers(pushed, rate):
    """What hangs from something that is pushed like that, in metres a second squared: how far it swings, in radians. Worked out from one frame to the next."""
    own, swing, fast, out = 2 * np.pi * HANGS, np.zeros(pushed.shape[1]), np.zeros(pushed.shape[1]), np.zeros_like(pushed)
    for f, push in enumerate(pushed):
        fast = fast + (-own * own * swing - 2 * LOSES * own * fast - push * own * own / 9.81) / rate
        swing = swing + fast / rate
        out[f] = swing
    return out


def arms_answer(called, seconds, at, turns, rounds, names, parents):
    """Has her shoulders and arms come after her body as she steps, where the motion holds them still. At: where each bone is in the world, and rounds how it is turned, before that. Changes the turns."""
    rate = 1 / (seconds[1] - seconds[0])
    for one in CROSSINGS.get(called, []):
        if not one["whole"]:
            continue
        a, b = int(round((one["begins"] - 0.2) * rate)), int(round((one["settled"] + 0.5) * rate))
        shows = (eased((seconds - one["begins"] + 0.1) / 0.2) * (1 - eased((seconds - one["settled"]) / 0.45)))[a:b, None]

        def add(name, turn):
            """As an axis times radians, in the world."""
            i = names.index(name)
            more = np.tile([0, 0, 0, 1.0], (len(seconds), 1))
            more[a:b] = turn_of(turn * shows)
            turned_more(turns, i, rounds[parents[i]], more)
        chest = np.radians(heading(rounds[names.index("Spine2")], np.array([0, 0, 0, 1.0])))
        fast = np.convolve(np.gradient(chest) * rate, np.hanning(9) / np.hanning(9).sum(), "same")[a:b]
        for x in "LR":
            add(f"{x} Clavicle", np.stack([np.zeros(b - a), -TRAILS * fast, np.zeros(b - a)], 1))
            where = at[names.index(f"{x} UpperArm")][a - 6:b + 6][:, [0, 2]]
            soft = np.stack([np.convolve(np.pad(one_way, 4, "edge"), np.hanning(11)[1:-1] / np.hanning(11).sum(), "valid") for one_way in where.T], 1)
            swing = SEEN * answers((np.gradient(np.gradient(soft, axis=0), axis=0) * rate * rate)[6:-6], rate)
            later = np.stack([np.interp(np.arange(b - a) - FOREARM[0] * rate, np.arange(b - a), one_way) for one_way in swing.T], 1) * FOREARM[1]
            for bone, way in (("UpperArm", swing), ("Forearm", later)):
                add(f"{x} {bone}", np.stack([-way[:, 1], np.zeros(b - a), way[:, 0]], 1))  # so its end goes along that way, as it hangs


def landings(one, begins, ends, points, ending):
    """Which foot comes down when, where its ball is then, and which way it points. Begins, ends: where the ball of each foot is before and after; points, ending: which way they point then, in degrees."""
    way = np.radians(one["looks"])  # on which side of her a foot is goes by her pelvis
    ahead, left = np.array([np.sin(way), 0, np.cos(way)]), np.array([-np.cos(way), 0, np.sin(way)])  # x is to the right of whoever looks along z
    middle = (begins["L"] + begins["R"]) / 2
    goes = (ends["L"] + ends["R"]) / 2 - middle
    count, out = len(one["lands"]), []
    over = travelled(one, (np.array(one["lands"]) + np.r_[one["lands"][1:], one["ends"]]) / 2)  # how far her hips are when they are right over that foot
    for i, when in enumerate(one["lands"]):
        side = one["first"] if i % 2 == 0 else "R" if one["first"] == "L" else "L"
        if i >= count - 2:
            out.append((side, when, ends[side], ending[side]))
            continue
        # Ahead they pass one another as in any walk. To the side the second foot comes after the first, and never beyond it.
        spot = middle + ahead * (goes @ ahead) * over[i] + left * ((goes @ left) * over[i // 2 * 2] + (BETWEEN / 2 if side == "L" else -BETWEEN / 2))
        done, still = i // 2 + 1, count // 2 - i // 2 - 1
        toes = one["feet"] + (TOES_IN if side == "L" else -TOES_IN)
        toes = np.clip(np.clip(toes, points[side] - FOOT_TURNS * done, points[side] + FOOT_TURNS * done), ending[side] - FOOT_TURNS * still, ending[side] + FOOT_TURNS * still)
        out.append((side, when, np.array([spot[0], ends[side][1], spot[2]]), toes))
    return out


def walked(called, seconds, hips, ankles, feet, toes, leg, walk):
    """Where the hips and the ankles are then, and how the feet are turned. Toes: where the ball of each foot is, as the foot sees it."""
    hips, ankles, feet = hips.copy(), [a.copy() for a in ankles], [f.copy() for f in feet]
    rate = 1 / (seconds[1] - seconds[0])
    for one in CROSSINGS.get(called, []):
        a, b = (int(round(one[x] * rate)) for x in ("begins", "ends"))
        rolling = rolls(walk)
        f = np.arange(a, b + 1)
        balls = [ankles[k] + mmd.turned(feet[k], np.tile(toes[k], (len(seconds), 1))) for k in range(2)]

        def pointing(k, at):
            way = mmd.turned(feet[k][at][None], toes[k][None])[0]
            return np.degrees(np.arctan2(way[0], way[2]))
        lands = landings(one, {"L": balls[0][a], "R": balls[1][a]}, {"L": balls[0][b], "R": balls[1][b]}, {"L": pointing(0, a), "R": pointing(1, a)}, {"L": pointing(0, b), "R": pointing(1, b)})
        for k, side in enumerate("LR"):
            high, pitch, air = rolling[k]
            swings = [min(SWINGS * (when - before), LONGEST) for when, before in zip(one["lands"], (one["lands"][0] - 1, *one["lands"]))]
            mine = [(when, spot, way, swing) for (x, when, spot, way), swing in zip(lands, swings) if x == side]
            ball, turn, heel = balls[k][f].copy(), feet[k][f].copy(), np.zeros(len(f))
            was, was_turn, points = balls[k][a], feet[k][a], pointing(k, a)
            left_off = a
            for when, spot, way, swing in mine:
                ending = when == mine[-1][0]
                to, off = int(round(when * rate)), int(round((when - swing) * rate))
                off = max(off, a + 1)
                then = feet[k][b] if ending else mmd.both(yaw(way - points), feet[k][a][None])[0]
                for g in range(left_off, to + 1):
                    x = np.clip((g - off) / (to - off), 0, 1)
                    there = min(x / OVER_IT, 1)
                    s = there ** 3 * (10 - 15 * there + 6 * there ** 2)
                    i = g - a
                    ball[i] = was + (spot - was) * s
                    if x > 0:
                        ball[i, 1] += max(np.interp(x, np.linspace(0, 1, len(high)), high / high.max()), CLEARS * np.sin(np.pi * x)) * (LIFTS[0] + LIFTS[1] * np.linalg.norm(spot - was))
                    turn[i] = mmd.between(was_turn[None], then[None], np.array([[s]]))[0]
                    # The heel comes up in the last part of the time that it stands, as in the walk, and is down soon after it lands.
                    n = len(pitch)
                    phase = x * air if x > 0 else 1 - np.clip((off - g) / (swing * rate * (1 / air - 1) + 1e-6), 0, 1) * (1 - air)
                    fades = eased((g - a) / 6) * (1 - eased((g - (to - 5)) / 5) if ending else 1)
                    heel[i] = np.interp(phase * n, np.arange(n + 1), np.r_[pitch, pitch[0]]) * fades * ROLLS
                was, was_turn, left_off = spot, then, to + 1
            for g in range(left_off, b + 1):  # it stands until the dance goes on
                ball[g - a], turn[g - a] = was, was_turn
            out_of = mmd.turned(turn, np.tile(toes[k], (len(f), 1)))
            level = out_of * [1, 0, 1]
            level /= np.linalg.norm(level, axis=1, keepdims=True)
            over = np.stack([level[:, 2], np.zeros(len(f)), -level[:, 0]], 1)  # about this the heel comes up over the ball
            lift = np.concatenate([over * np.sin(heel / 2)[:, None], np.cos(heel / 2)[:, None]], 1)
            turn = mmd.unit(mmd.both(lift, turn))
            feet[k][f] = turn
            ankles[k][f] = ball - mmd.turned(turn, np.tile(toes[k], (len(f), 1)))
        # Her hips go by the clock, and come out of the dance and back into it as fast as they are there.
        t = seconds[f]
        level = hips[f].copy()
        out_of, into = (hips[a] - hips[a - 1]) * rate, (hips[b + 1] - hips[b]) * rate
        fades = lambda since: since * np.clip(1 - since / 0.3, 0, 1) ** 2
        level[:, [0, 2]] = (hips[a] + np.outer(travelled(one, t), hips[b] - hips[a]) + np.outer(fades(t - t[0]), out_of) - np.outer(fades(t[-1] - t), into))[:, [0, 2]]
        first = one["lands"][0]
        stays = 1 if one["first"] == "L" else 0
        lifted = first - min(SWINGS, LONGEST)
        onto = (balls[stays][a] - balls[1 - stays][a]) * [1, 0, 1]
        level += np.outer(bump(t, t[0], lifted, first), onto / np.linalg.norm(onto) * ONTO)
        tall = max(hips[a, 1], np.quantile(hips[a - 60:b + 60, 1], 0.9)) - SOFT
        level[:, 1] = hips[f, 1] + (tall - hips[f, 1]) * eased((t - t[0]) / (first - t[0]))
        dance = hips.copy()
        hips[f] = level
        at, still = int(round(one["lands"][-2] * rate)), int(round(one["settled"] * rate))
        dance[at:still] = dance[still]
        hips[at + 1:] = recovering(hips[at], hips[at] - hips[at - 1], dance[at + 1:], HIPS_RECOVER * rate)
        print(f"   {called} goes from {seconds[a]:.2f} to {seconds[b]:.2f} s in {len(lands)} steps, of up to " + f"{max(np.linalg.norm((q[2] - p[2])[[0, 2]]) for p, q in zip(lands, lands[2:])):.2f} m with a foot")
    return hips, ankles, feet
