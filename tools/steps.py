"""More and shorter steps where a dancer crosses the stage in too few (tools/trio_dance.py).

Kei's dancers change places in three steps. On a wider stage, and by somebody larger, those were 1.9 m, with the feet further apart than a leg is long: a lunge. Here they walk: each step ends on a beat of
the song, the pelvis turns to where they go and the chest half as far, the toes point there, and the ball of a foot stays where it came down. How high a foot is lifted on its way, and how it rolls, is as in the walk that the
game made for that very character. That they walk here, and how many steps, is ours.
"""

import numpy as np

import mmd_motion as mmd

# Who; from when until when, in seconds; which way the pelvis looks meanwhile, and which way the feet point, in degrees from the audience towards the left of whoever watches; and which foot lands when. A foot's
# last landing is where it stands afterwards: so both are to be on the ground at the end. On the way back she goes aside and away from the audience, turned to the side, as in the rehearsal video: Kei has her go backwards there, after one step of 1.05 m.
CROSSINGS = {"L": [dict(begins=26.80, ends=28.82, looks=62.0, feet=84.0, lands=(("R", 27.17), ("L", 27.55), ("R", 27.94), ("L", 28.32), ("R", 28.71))),
                   dict(begins=32.90, ends=34.42, looks=-75.0, feet=-100.0, lands=(("L", 33.32), ("R", 33.71), ("L", 34.09), ("R", 34.41)))]}
WALKS = {"L": ("Sunbringer.Lindverne.form", "MC_Walk_Loop")}
TURNS_IN, TURNS_OUT = 0.42, 0.45  # seconds that the pelvis takes to turn to there, and back into the dance
CHEST = 0.45       # of what the pelvis turns more than in the motion, the chest does; the head keeps to the audience
BETWEEN = 0.02     # metres from one foot's line to the other's: in the walks that the game made for the three it is one line, to 2 cm
TOES_IN = 4.0      # degrees that each foot points inwards, as in those
SOFT = 0.08        # metres that the hips are lower than as they stand tallest: with less a knee is straight for a moment, and snaps as it bends
SWINGS = 0.98      # of a beat a foot is in the air: hardly do both stand at once, at this pace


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
        share = eased((seconds - one["begins"]) / TURNS_IN) * (1 - eased((seconds - one["ends"] + TURNS_OUT) / TURNS_OUT))
        more = (one["looks"] - heading(rounds["Pelvis"], built("Pelvis"))) * share
        those = share > 0
        for bone, turn in rounds.items():
            much = 1 if bone in ("Bip001", "Pelvis") else 0.8 if bone == "Spine" else 0.6 if bone == "Spine1" else 0 if bone == "Head" or "Eye" in bone else 0 if any(w in bone for w in ("Thigh", "Calf", "Foot", "Toe")) else CHEST
            if bone == "Neck":
                much = CHEST / 2
            if much:
                turn[those] = mmd.unit(mmd.both(yaw(more[those] * much), turn[those]))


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


def walked(called, seconds, hips, ankles, feet, toes, leg, walk):
    """Where the hips and the ankles are then, and how the feet are turned. Toes: where the ball of each foot is, as the foot sees it."""
    hips, ankles, feet = hips.copy(), [a.copy() for a in ankles], [f.copy() for f in feet]
    rate = 1 / (seconds[1] - seconds[0])
    for one in CROSSINGS.get(called, []):
        a, b = (int(round(one[x] * rate)) for x in ("begins", "ends"))
        rolling = rolls(walk)
        f = np.arange(a, b + 1)
        balls = [ankles[k] + mmd.turned(feet[k], np.tile(toes[k], (len(seconds), 1))) for k in range(2)]
        goes = (hips[b] - hips[a]) * [1, 0, 1]
        ahead = goes / np.linalg.norm(goes)
        aside = np.array([-ahead[2], 0, ahead[0]])  # to their left as they go: x is to the right of whoever looks along z
        # Where each foot comes down: evenly from where they stood to where they end, each on its line. The last landing of a foot is as the dance has it.
        ends = {"L": balls[0][b], "R": balls[1][b]}
        last = {side: max(i for i, (s, _) in enumerate(one["lands"]) if s == side) for side in "LR"}
        begins = (balls[0][a] + balls[1][a]) / 2
        whole = min(last.values())
        spots = []
        for i, (side, _) in enumerate(one["lands"]):
            if last[side] == i:
                spots.append(ends[side])
                continue
            way = np.dot(ends[one["lands"][whole][0]] - begins, ahead) * (i + 1) / (whole + 1)
            line = hips[a] * (1 - (i + 1) / len(one["lands"])) + hips[b] * (i + 1) / len(one["lands"])
            spot = begins + ahead * way
            spot = spot + aside * (np.dot(line - spot, aside) + (BETWEEN / 2 if side == "L" else -BETWEEN / 2))
            spots.append(np.array([spot[0], ends[side][1], spot[2]]))
        beat = np.diff([t for _, t in one["lands"]]).mean()
        for k, side in enumerate("LR"):
            high, pitch, air = rolling[k]
            mine = [(t, spots[i], i == last[side]) for i, (s, t) in enumerate(one["lands"]) if s == side]
            ball, turn, heel = balls[k][f].copy(), feet[k][f].copy(), np.zeros(len(f))
            was, was_turn = balls[k][a], feet[k][a]
            own = heading(feet[k][[a]], feet[k][a])[0]
            flat_way = mmd.turned(feet[k][a][None], toes[k][None])[0]
            points = np.degrees(np.arctan2(flat_way[0], flat_way[2]))  # which way the foot points as they stand
            left_off = a
            for lands, spot, ending in mine:
                to, off = int(round(lands * rate)), int(round((lands - beat * SWINGS) * rate))
                off = max(off, a + 1)
                then = feet[k][b] if ending else mmd.both(yaw(one["feet"] + (TOES_IN if side == "L" else -TOES_IN) - points - own), feet[k][a][None])[0]
                for g in range(left_off, to + 1):
                    x = np.clip((g - off) / (to - off), 0, 1)
                    s = x * x * x * (10 - 15 * x + 6 * x * x)
                    i = g - a
                    if i >= len(f):
                        break
                    ball[i] = was + (spot - was) * s
                    if x > 0:
                        ball[i, 1] += np.interp(x, np.linspace(0, 1, len(high)), high) * leg
                    turn[i] = mmd.between(was_turn[None], then[None], np.array([[s]]))[0]
                    # The heel comes up in the last fifth of the time that it stands, as in the walk, and is down soon after it lands.
                    n = len(pitch)
                    phase = x * air if x > 0 else 1 - np.clip((off - g) / (beat * rate * (1 / air - 1) * 1.0 + 1e-6), 0, 1) * (1 - air)
                    fades = eased((g - a) / 6) * (1 - eased((g - (b - 5)) / 5) if ending else 1)
                    heel[i] = np.interp(phase * n, np.arange(n + 1), np.r_[pitch, pitch[0]]) * fades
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
        middles = [(p + q) / 2 for p, q in zip([begins, *spots], spots)]
        knots = np.array([seconds[a], *[t for _, t in one["lands"][:-1]], seconds[b]])
        along = np.array([0, *[np.dot(m - hips[a], ahead) for m in middles[:-1]], np.dot(hips[b] - hips[a], ahead)])
        way = smooth(knots, along, seconds[f], [np.dot(hips[a] - hips[a - 1], ahead) * rate, np.dot(hips[b + 1] - hips[b], ahead) * rate])
        level = hips[a] + ahead * way[:, None]
        level[:, 1] = hips[f, 1]
        tall = max(hips[a, 1], np.quantile(hips[a - 60:b + 60, 1], 0.9)) - SOFT
        level[:, 1] = hips[f, 1] + (tall - hips[f, 1]) * eased((f - a) / 12) * (1 - eased((f - b + 12) / 12))
        hips[f] = level
        print(f"   {called} crosses from {seconds[a]:.2f} to {seconds[b]:.2f} s in {len(spots)} steps, of " + ", ".join(f"{np.linalg.norm((q - p)[[0, 2]]):.2f}" for p, q in zip(spots, spots[1:])) + " m")
    return hips, ankles, feet
