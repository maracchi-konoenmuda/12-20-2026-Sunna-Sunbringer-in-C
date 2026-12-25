"""Small steps where a dancer goes across the stage (tools/trio_dance.py).

Kei's dancers change places in three steps. On a wider stage, and by somebody larger, those were 1.9 m, with the feet further apart than a leg is long: a lunge. Here they go in small steps, two on each beat of
the song, and look at the audience: the pelvis turns first to where they go, the shoulders come after it and less far, and the head stays. Each foot keeps to its own side of the other, and the last one is
put down beside the one before: so the legs never cross. How a foot rolls is as in the walk that the game made for that very character. All of that is ours, as the owner asked for it.
"""

import numpy as np

import mmd_motion as mmd

# Who; from when until when, in seconds; which way the pelvis looks meanwhile, and which way the feet point, in degrees from the audience towards the left of whoever watches; which foot goes first, when it
# lands, and how many steps there are: an even number, so that the other foot is the last. The first is the one on the side she goes to. At the end both are on the ground in the dance, and stand there.
CROSSINGS = {"L": [dict(begins=26.80, ends=28.82, looks=70.0, feet=75.0, first="R", lands=26.98, steps=10), dict(begins=32.92, ends=35.08, looks=-65.0, feet=-75.0, first="L", lands=33.13, steps=10)]}
STEP = 60 / 156 / 2  # seconds from one landing to the next: half a beat
WALKS = {"L": ("Sunbringer.Lindverne.form", "MC_Walk_Loop")}
LEADS = 0.16       # seconds that the pelvis begins to turn before a foot is lifted
TURNS_IN, TURNS_OUT = 0.62, 0.5  # seconds that it takes to turn to there, and back into the dance
CHEST = 0.45       # of what the pelvis turns more than in the motion, the chest does; the head keeps to the audience
AFTER = {"Spine": 0.04, "Spine1": 0.08}  # seconds that these come after the pelvis, and all above them:
SHOULDERS_AFTER = 0.12
BETWEEN = 0.10     # metres from one foot's line to the other's, as they stand
TOES_IN = 4.0      # degrees that each foot points inwards, as in the walks that the game made for the three
SOFT = 0.05        # metres that the hips are lower than as they stand tallest: with less a knee is straight for a moment, and snaps as it bends
SWINGS = 0.98      # of the time from one landing to the next a foot is in the air: hardly do both stand at once, at this pace
LIFTS = 0.045      # metres that a foot is lifted: these steps are small
ROLLS = 0.4        # of how far a foot rolls in the walk, with its longer steps
FOOT_TURNS = 50.0  # degrees that a foot turns in one step at most


def eased(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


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
            share = eased((after - one["begins"] + LEADS) / TURNS_IN) * (1 - eased((after - one["ends"] + TURNS_OUT + SHOULDERS_AFTER) / TURNS_OUT))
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


def landings(one, begins, ends, points, ending):
    """Which foot comes down when, where its ball is then, and which way it points. Begins, ends: where the ball of each foot is before and after; points, ending: which way they point then, in degrees."""
    way = np.radians(one["feet"])
    ahead, left = np.array([np.sin(way), 0, np.cos(way)]), np.array([-np.cos(way), 0, np.sin(way)])  # x is to the right of whoever looks along z
    middle = (begins["L"] + begins["R"]) / 2
    goes = (ends["L"] + ends["R"]) / 2 - middle
    count, out = one["steps"], []
    for i in range(count):
        side = one["first"] if i % 2 == 0 else "R" if one["first"] == "L" else "L"
        when = one["lands"] + i * STEP
        if i >= count - 2:
            out.append((side, when, ends[side], ending[side]))
            continue
        # Ahead they pass one another as in any walk. To the side the second foot comes after the first, and never beyond it.
        spot = middle + ahead * (goes @ ahead) * (i + 1) / (count - 1) + left * ((goes @ left) * (i // 2 + 1) / (count // 2) + (BETWEEN / 2 if side == "L" else -BETWEEN / 2))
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
            mine = [(when, spot, way) for x, when, spot, way in lands if x == side]
            ball, turn, heel = balls[k][f].copy(), feet[k][f].copy(), np.zeros(len(f))
            was, was_turn, points = balls[k][a], feet[k][a], pointing(k, a)
            left_off = a
            for when, spot, way in mine:
                ending = when == mine[-1][0]
                to, off = int(round(when * rate)), int(round((when - STEP * SWINGS) * rate))
                off = max(off, a + 1)
                then = feet[k][b] if ending else mmd.both(yaw(way - points), feet[k][a][None])[0]
                for g in range(left_off, to + 1):
                    x = np.clip((g - off) / (to - off), 0, 1)
                    s = x * x * x * (10 - 15 * x + 6 * x * x)
                    i = g - a
                    ball[i] = was + (spot - was) * s
                    if x > 0:
                        ball[i, 1] += np.interp(x, np.linspace(0, 1, len(high)), high / high.max()) * LIFTS
                    turn[i] = mmd.between(was_turn[None], then[None], np.array([[s]]))[0]
                    # The heel comes up in the last part of the time that it stands, as in the walk, and is down soon after it lands.
                    n = len(pitch)
                    phase = x * air if x > 0 else 1 - np.clip((off - g) / (STEP * rate * (1 / air - 1) + 1e-6), 0, 1) * (1 - air)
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
        # As a foot lands the hips are midway between both, and go on from there without a halt. They stay as high as she stands; how far they come down as the feet are apart is worked out after this.
        stands = {"L": balls[0][a], "R": balls[1][a]}
        knots, middles = [seconds[a]], [np.zeros(3)]
        offset = hips[a] - (stands["L"] + stands["R"]) / 2, hips[b] - (balls[0][b] + balls[1][b]) / 2  # she need not be right between them in the dance
        for i, (side, when, spot, _) in enumerate(lands[:-1]):
            stands[side] = spot
            share = (i + 1) / len(lands)
            knots.append(when)
            middles.append((stands["L"] + stands["R"]) / 2 + offset[0] * (1 - share) + offset[1] * share - hips[a])
        knots, middles = np.array(knots + [seconds[b]]), np.array(middles + [hips[b] - hips[a]])
        level = hips[f].copy()
        for axis in (0, 2):
            level[:, axis] = hips[a, axis] + smooth(knots, middles[:, axis], seconds[f], [(hips[a] - hips[a - 1])[axis] * rate, (hips[b + 1] - hips[b])[axis] * rate])
        tall = max(hips[a, 1], np.quantile(hips[a - 60:b + 60, 1], 0.9)) - SOFT
        level[:, 1] = hips[f, 1] + (tall - hips[f, 1]) * eased((f - a) / 12) * (1 - eased((f - b + 12) / 12))
        hips[f] = level
        print(f"   {called} goes from {seconds[a]:.2f} to {seconds[b]:.2f} s in {len(lands)} steps, of up to " + f"{max(np.linalg.norm((q[2] - p[2])[[0, 2]]) for p, q in zip(lands, lands[2:])):.2f} m with a foot")
    return hips, ankles, feet
