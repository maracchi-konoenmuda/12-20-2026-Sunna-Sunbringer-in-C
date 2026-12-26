"""Has several stand in a held key pose in which they hold one another's hands (tools/trio_dance.py).

What is not known beforehand is where two hands meet. The arms of the three are of other lengths, and one's shoulders are over 30 cm above another's, so it is found for all of them at once, by least squares, on
the bones of each form herself and not on the figure that the movement is written for. What is asked of it:

    the palms         are on one another, one hand in front of the other. That holds by how it is worked out: a hand is laid there, and the arm bent for it
    the arms          point as they do in the key pose, as nearly as that goes; an elbow is a little bent
    a wrist           is bent and turned as little as it can be
    a collar bone     helps by a few degrees. The back does not help at all
    who has both      has them equally high

Below the neck all else is how each stands in the game: she breathes, and hands that are together go along with both by half. Her feet are where they are in that clip.

A key pose says of each where she stands on the stage (to her right and forwards, in metres), and of each of her arms which way it points from the shoulder: out from her, up, and forwards. Of one that holds a hand,
which ("L R" is Lindverne's right one, by the letters of tools/trio_dance.py), and which way its palm looks in the world; of one that does not, by how many degrees its elbow bends. The key poses of the dance are
read from the video, and so are in no repository.
"""

import json

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

import mmd_motion as mmd
from movement import Wrong
from stretches import eased

UP, AHEAD = np.array([0, 1.0, 0]), np.array([0, 0, 1.0])
PALM, DEEP = 0.75, 0.018        # where the middle of a palm is: at this share of the way from the wrist to the knuckle of the middle finger, and so many metres below that, a little less than their skin is (0.018 to 0.025)
BENT, BENDS = 18.0, 4.0         # degrees that an elbow is bent, and at least
TOO_SHORT = 2000.0              # an arm that is too short by a millimetre counts as much as twice what is allowed of anything else
CURLED = (10, 70, 35)           # degrees that each joint of a finger is bent round the other's hand
ASIDE, ASIDE_FOR = 14.0, (16, 48)  # degrees that an arm goes out of the way of the hand that it is about to hold, or has just let go: most so many frames from there, and nothing any more so many from there
# How far each may be from what is asked before it counts as much as the others, in degrees; for "long" as a share of how long an arm is that is bent so, as that says it also of one that does not reach, and for
# "high" in metres.
MAY = {"points": 25.0, "long": 0.015, "wrist": 22.0, "about": 40.0, "clavicle": 4.0, "elbow": 45.0, "palm": 20.0, "high": 0.04}


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def angle(a, b):
    """Degrees between two ways."""
    return np.degrees(np.arctan2(np.linalg.norm(np.cross(a, b), axis=-1), np.sum(a * b, -1)))


def frame_of(first, second):
    """The turn whose x is along the first way, and whose y is as near to the second as that leaves it."""
    x = unit(first)
    y = unit(second - x * np.sum(second * x, -1, keepdims=True))
    return Rotation.from_matrix(np.stack([x, y, np.cross(x, y)], -1))


class Arm:
    """How somebody's arm is built, and how it is turned for its hand to be somewhere. All of it in the world."""

    def __init__(self, her, side):
        self.her, self.side, self.out = her, side, -1 if side == "L" else 1  # x is to her right
        self.clavicle, self.upper, self.lower, self.hand, finger = (her.at[f"{side} {bone}"] for bone in ("Clavicle", "UpperArm", "Forearm", "Hand", "Finger2"))
        offsets = [her.bones[i][2][:3] for i in (self.lower, self.hand, finger)]
        self.long = [np.linalg.norm(offset) for offset in offsets[:2]]
        self.along = unit(offsets[0])
        limb = her.built_place[self.lower] - her.built_place[self.upper]
        # An elbow bends about one of its own axes, so that the hand comes forwards.
        hinge = mmd.turned(mmd.back(her.built_turn[self.upper])[None], unit(np.cross(limb, AHEAD))[None])[0]
        self.hinge = np.eye(3)[np.abs(hinge).argmax()] * np.sign(hinge[np.abs(hinge).argmax()])
        # Her palms look down and towards her as she is built.
        down = unit(np.cross(AHEAD, limb)) * -self.out
        self.fingers = unit(offsets[2])
        palm = mmd.turned(mmd.back(her.built_turn[self.hand])[None], down[None])[0]
        self.palm = unit(palm - self.fingers * (palm @ self.fingers))
        self.grip = offsets[2] * PALM + self.palm * DEEP
        self.as_built = Rotation.from_quat(mmd.unit(her.bones[self.hand][2][3:7]))

    def as_long_as(self, bend):
        """From shoulder to wrist, where the elbow is bent by so many degrees."""
        a, b = self.long
        return np.sqrt(a * a + b * b + 2 * a * b * np.cos(np.radians(bend)))

    def hand_turned(self, fingers, palm):
        return frame_of(np.asarray(palm, float), np.asarray(fingers, float)) * frame_of(self.palm, self.fingers).inv()

    def reaches(self, shoulder, wrist, elbow):
        """How upper arm and forearm are turned, by how many degrees the elbow is bent, and by how many metres the arm is too short. Elbow: to which side it goes."""
        a, b = self.long
        way = wrist - shoulder
        whole = np.linalg.norm(way, axis=-1)
        far = np.clip(whole, abs(a - b) * 1.01, self.as_long_as(BENDS))
        bend = np.arccos(np.clip((far * far - a * a - b * b) / (2 * a * b), -1, 1))
        first = np.arctan2(b * np.sin(bend), a + b * np.cos(bend))  # between the upper arm and the way to the hand
        x = unit(way)
        side = unit(elbow - x * np.sum(elbow * x, -1, keepdims=True))
        upper = x * np.cos(first)[..., None] + side * np.sin(first)[..., None]
        turn = frame_of(upper, np.cross(upper, -side)) * frame_of(self.along, self.hinge).inv()
        return turn, turn * Rotation.from_rotvec(np.multiply.outer(bend, self.hinge)), np.degrees(bend), whole - far

    def wrist(self, lower, hand):
        """By how many degrees the hand is bent against the forearm, and turned about it."""
        turn = self.as_built.inv() * lower.inv() * hand
        x, w = turn.as_quat()[..., :3] @ self.along, turn.as_quat()[..., 3]
        about = 2 * np.degrees(np.arctan2(x, w))
        return angle(lower.apply(self.along), hand.apply(self.fingers)), about - 360 * np.round(about / 360)


class Held:
    """An arm that holds a hand, as what is looked for has it."""

    def __init__(self, arm, says, shoulder, clavicle):
        self.arm, self.palm = arm, unit(np.array(says["palm"], float))
        self.points = unit(np.array(says["points"], float) * [arm.out, 1, 1])
        self.shoulder, self.clavicle = shoulder, clavicle

    def helped(self, up, ahead):
        """How the collar bone turns by so many degrees upwards and forwards, and where the shoulder comes by that."""
        by = Rotation.from_rotvec(np.radians(up) * AHEAD * self.arm.out + np.radians(ahead) * UP * -self.arm.out)
        return by, self.clavicle + by.apply(self.shoulder - self.clavicle)

    def elbow(self, about):
        """To which side it goes: backwards and a little down, turned by so many degrees about the arm."""
        return Rotation.from_rotvec(np.radians(about) * self.points * self.arm.out).apply(unit(-AHEAD - 0.4 * UP))


def bodies(standing):
    """Where shoulders and collar bones of each are on the stage in each frame."""
    out = {}
    for who, (moving, spot) in standing.items():
        her = moving.her
        at, rounds = moving.world(only=[her.at[f"{x} UpperArm"] for x in "LR"])
        put = np.array([spot[0], 0, spot[1]])
        out[who] = {x: (at[her.at[f"{x} UpperArm"]] + put, at[her.at[f"{x} Clavicle"]] + put, rounds[her.at[f"{x} Clavicle"]]) for x in "LR"}
    return out


def pairs_of(pose):
    """Which hands hold one another, each once: ("C", "L", "L", "R") is the middle one's left and Lindverne's right."""
    those = {(who, x): tuple(arm["holds"].split()) for who, one in pose.items() for x, arm in one["arms"].items() if "holds" in arm}
    for mine, other in those.items():
        if those.get(other) != mine:
            raise Wrong(f"In the key pose {' '.join(mine)} holds {' '.join(other)}, but not the other way round.")
    return [(*mine, *other) for mine, other in those.items() if mine < other]


def met(pairs, held):
    """Where the hands of each pair meet and how they are turned, for all at once. Gives of each pair where it is, and of each hand what its arm does for it."""
    each = 11  # of a pair: where it is, how the palms lean, which way each hand's fingers point, and of each arm its collar bone and its elbow

    def hands(x):
        for k, (who, side, other, theirs) in enumerate(pairs):
            now = x[k * each:(k + 1) * each]
            palm = unit(held[who, side].palm - held[other, theirs].palm)
            leans = Rotation.from_rotvec(np.radians([now[3], now[4], 0]) * 10)
            for n, key in enumerate(((who, side), (other, theirs))):
                one = held[key]
                looks = leans.apply(palm if n == 0 else -palm)
                by, shoulder = one.helped(*now[5 + 3 * n:7 + 3 * n] * 10)
                elbow = one.elbow(now[7 + 3 * n] * 10)
                # The fingers go on as the forearm does, as far as a palm that looks there lets them.
                wrist, lower = now[:3], None
                for _ in range(6):
                    way = one.points if lower is None else lower.apply(one.arm.along)
                    hand = one.arm.hand_turned(way, looks)
                    wrist = now[:3] - hand.apply(one.arm.grip)
                    upper, lower, bend, short = one.arm.reaches(shoulder, wrist, elbow)
                yield k, key, one, dict(collar=by, elbow=elbow, hand=hand, upper=upper, lower=lower, bend=bend, short=short, wrist=wrist, shoulder=shoulder, leans=now[3:5] * 10, helps=now[5 + 3 * n:7 + 3 * n] * 10, about=now[7 + 3 * n] * 10)

    def asked(x):
        out, high = [], {}
        for k, (who, _), one, does in hands(x):
            bent, about = one.arm.wrist(does["lower"], does["hand"])
            out += [angle(does["wrist"] - does["shoulder"], one.points) / MAY["points"], (np.linalg.norm(does["wrist"] - does["shoulder"]) / one.arm.as_long_as(BENT) - 1) / MAY["long"], does["short"] * TOO_SHORT, bent / MAY["wrist"], about / MAY["about"],
                    *(does["helps"] / MAY["clavicle"]), does["about"] / MAY["elbow"], *(does["leans"] / MAY["palm"])]
            high.setdefault(who, []).append(x[k * each + 1])
        return np.array(out + [(those[0] - those[1]) / MAY["high"] for those in high.values() if len(those) == 2])
    begins = []
    for who, side, other, theirs in pairs:
        ends = [held[key].shoulder + held[key].points * sum(held[key].arm.long) for key in ((who, side), (other, theirs))]
        begins += [*np.mean(ends, 0), *[0] * (each - 3)]
    best = least_squares(asked, begins, x_scale="jac", max_nfev=300)
    return [best.x[k * each:k * each + 3] for k in range(len(pairs))], {key: does for _, key, _, does in hands(best.x)}


def told(called, arm, does):
    bent, about = arm.wrist(does["lower"], does["hand"])
    print(f"   {called}: elbow bent by {float(np.max(does['bend'])):.0f} degrees, collar bone {does['helps'][0]:+.0f} up and {does['helps'][1]:+.0f} forwards, wrist bent by {float(np.max(bent)):.0f} and turned by {float(np.max(np.abs(about))):.0f}")


def curl(her, side, arm):
    """How the joints of the four fingers are turned that lie round another's hand, by their numbers."""
    out, axis = {}, mmd.turned(her.built_turn[arm.hand][None], np.cross(arm.fingers, arm.palm)[None])
    for finger in "1234":
        for end, degrees in zip(("", "1", "2"), CURLED):
            i = her.at[f"{side} Finger{finger}{end}"]
            own = mmd.turned(mmd.back(her.built_turn[i])[None], axis)[0]
            out[i] = mmd.both(mmd.unit(her.bones[i][2][3:7]), Rotation.from_rotvec(np.radians(degrees) * own).as_quat())
    return out


def standing_so(pose, standing):
    """How each is turned in each frame where that differs from how she stands, by the number of the bone. Standing: of each the movement in which she stands, on her own bones, as long as the pose is held."""
    unknown = set(pose) ^ set(standing)
    if unknown:
        raise Wrong(f"The key pose is of {', '.join(sorted(pose))}, and those who dance are {', '.join(sorted(standing))}.")
    count = {len(moving) for moving in standing.values()}.pop()
    at = bodies({who: (moving, pose[who]["stands"]) for who, moving in standing.items()})
    arms = {(who, x): Arm(standing[who].her, x) for who in standing for x in "LR"}
    pairs = pairs_of(pose)
    middle = {key: [way.mean(0) for way in at[key[0]][key[1]][:2]] for key in arms}
    held = {key: Held(arms[key], pose[key[0]]["arms"][key[1]], *middle[key]) for pair in pairs for key in (pair[:2], pair[2:])}
    spots, does = met(pairs, held)
    out = {who: {} for who in standing}
    for (who, side, other, theirs), spot in zip(pairs, spots):
        sways = sum(at[key[0]][key[1]][0] - middle[key][0] for key in ((who, side), (other, theirs))) / 2
        print(f"   {who} and {other} hold hands {spot[1] * 100:.0f} cm high")
        for key in ((who, side), (other, theirs)):
            arm, one = arms[key], does[key]
            _, clavicle, round_it = at[key[0]][key[1]]
            collar = one["collar"] * Rotation.from_quat(round_it)
            shoulder = clavicle + collar.apply(standing[key[0]].her.bones[arm.upper][2][:3])
            upper, lower, bend, short = arm.reaches(shoulder, one["wrist"] + sways, np.tile(one["elbow"], (count, 1)))
            if short.max() > 0.002:
                raise Wrong(f"The {'left' if key[1] == 'L' else 'right'} arm of {key[0]} is too short by {short.max() * 100:.1f} cm to hold the hand of {other if key[0] == who else who}: they are to stand nearer to one another.")
            told(" ".join(key), arm, dict(one, lower=lower, bend=bend))
            hand = Rotation.from_quat(np.tile(one["hand"].as_quat(), (count, 1)))
            put(out[key[0]], standing[key[0]], arm, collar, upper, lower, hand)
            out[key[0]].update({i: np.tile(turn, (count, 1)) for i, turn in curl(standing[key[0]].her, key[1], arm).items()})
    for (who, side), arm in arms.items():
        says = pose[who]["arms"][side]
        if "holds" in says:
            continue
        shoulder, _, round_it = at[who][side]
        points = unit(np.array(says["points"], float) * [arm.out, 1, 1])
        upper, lower, _, _ = arm.reaches(shoulder, shoulder + points * arm.as_long_as(says["bends"]), np.tile(unit(-AHEAD - 0.4 * UP), (count, 1)))
        put(out[who], standing[who], arm, Rotation.from_quat(round_it), upper, lower, None)
    return out


def put(out, moving, arm, collar, upper, lower, hand):
    """Writes down how the arm is turned as each bone's parent sees it. Without a hand that stays as she has it."""
    her = moving.her
    _, rounds = moving.world(only=[her.bones[arm.clavicle][1]])
    above = Rotation.from_quat(rounds[her.bones[arm.clavicle][1]])
    for i, turn, before in ((arm.clavicle, collar, above), (arm.upper, upper, collar), (arm.lower, lower, upper), (arm.hand, hand, lower)):
        if turn is not None:
            out[i] = (before.inv() * turn).as_quat()


def aside(her, arms, turns, away):
    """The turns, but with the arms that hold a hand going to it from the side that they hold it from, or the hands would go through one another: forwards if the palm looks back, and backwards if it looks
    ahead. Arms: hers in the key pose; away: how many frames each is from where they hold hands."""
    much = np.radians(ASIDE) * eased(away / ASIDE_FOR[0]) * (1 - eased((away - ASIDE_FOR[0]) / (ASIDE_FOR[1] - ASIDE_FOR[0])))
    turns = dict(turns)
    _, rounds = her.world({}, turns, len(away))
    for side, says in arms.items():
        if "holds" in says:
            arm = Arm(her, side)
            above = Rotation.from_quat(rounds[arm.clavicle])
            goes = Rotation.from_rotvec(np.outer(much * arm.out * np.sign(says["palm"][2]), UP))
            turns[arm.upper] = (above.inv() * goes * above * Rotation.from_quat(turns[arm.upper])).as_quat()
    return turns


def refused(pose):
    """What is wrong with how a key pose is written, or None."""
    three = lambda way: isinstance(way, list) and len(way) == 3 and all(isinstance(x, (int, float)) for x in way) and any(way)
    for who, one in pose.items():
        if len(one.get("stands", ())) != 2 or set(one.get("arms", ())) != {"L", "R"}:
            return f'{who} needs "stands" with two numbers, and "arms" with L and R.'
        for side, says in one["arms"].items():
            if not three(says.get("points")):
                return f'The arm {who} {side} needs "points" with three numbers.'
            if "holds" in says and not three(says.get("palm")):
                return f'The arm {who} {side} holds a hand, so it needs "palm" with three numbers.'
            if "holds" in says and says["holds"].split()[:1] == [who]:
                return f"{who} is to hold a hand of her own."
            if "holds" not in says and not isinstance(says.get("bends"), (int, float)):
                return f'The arm {who} {side} holds nobody, so it needs "bends" in degrees.'


def read(path, name):
    """The key pose of that name."""
    if not path.exists():
        raise Wrong(f"There is no {path}, in which the key poses are (tools/hand_in_hand.py).")
    try:
        poses = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as why:
        raise Wrong(f"{path} is not written as JSON is: {why}.") from why
    if name not in poses:
        raise Wrong(f"{path} has no key pose \"{name}\".")
    if why := refused(poses[name]):
        raise Wrong(f"{path}, {name}: {why}")
    return poses[name]
