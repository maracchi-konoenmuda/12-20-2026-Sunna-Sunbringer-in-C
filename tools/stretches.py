"""Joins the stretches of a dance into one movement (tools/trio_dance.py): some are finished, and between them she stands as she does in the game.

What is finished is taken frame by frame. Only the standing gives way: it begins with the pose and the speed that the stretch before it ends with, and ends with those that the next one begins with. Her
feet do not slide there: they go in steps, one after the other, each as long as a beat. If the next stretch begins somewhere else, she goes there as soon as the one before it is over, and stands there. After the last one she goes to where the viewer has her stand, and is in her clip as it begins there.
"""

import dataclasses

import numpy as np

import mmd_motion as mmd

STEP = 0.35            # metres of hers that a step of these is long at most
BOTH = 0.2             # metres: no further, and one step with each foot is enough
LIFTS = 0.05           # metres that a foot is lifted in it
POSE_TAKES = 36        # frames until arms and body have gone from one pose into the other
SPEED_LASTS = 18       # and until nothing is left of how fast they were
FACE_TAKES = 21


@dataclasses.dataclass
class Film:
    """Of each bone, by its number, where it is and how it is turned at each frame, as its parent sees it; and of each shape of the face how much there is of it."""
    places: dict
    turns: dict
    shapes: dict

    def __len__(self):
        return len(self.places[1])

    def part(self, first, count, moved=(0, 0, 0)):
        rows = slice(first, first + count)
        places = {i: way[rows] for i, way in self.places.items()}
        places[1] = places[1] + moved
        return Film(places, {i: turn[rows] for i, turn in self.turns.items()}, {name: much[rows] for name, much in self.shapes.items()})


def joined(films):
    return Film(*({key: np.concatenate([getattr(film, what)[key] for film in films]) for key in getattr(films[0], what)} for what in ("places", "turns", "shapes")))


def turn_of(line):
    """The turn about a line, by as many radians as that is long."""
    far = np.linalg.norm(line, axis=-1, keepdims=True)
    return np.concatenate([line * np.where(far < 1e-7, 0.5, np.sin(far / 2) / np.maximum(far, 1e-7)), np.cos(far / 2)], -1)


def line_of(q):
    q = q * np.where(q[..., 3:] < 0, -1, 1)
    sine = np.linalg.norm(q[..., :3], axis=-1, keepdims=True)
    return q[..., :3] * np.where(sine < 1e-7, 2, 2 * np.arctan2(sine, q[..., 3:]) / np.maximum(sine, 1e-7))


def fading(count, takes):
    """How much is left of a difference so many frames after the edge, from the first one on; and by how much one goes on that was as fast as one a frame."""
    after = np.arange(1, count + 1)
    x, y = np.minimum(after / takes, 1), np.minimum(after / min(takes, SPEED_LASTS), 1)
    return ((1 - x) ** 2 * (1 + 2 * x))[:, None], (after * (1 - y) ** 2)[:, None]


def places_from(edge, before, way, takes):
    """That way, but beginning where something was at the edge, and as fast as it came there."""
    left, goes_on = fading(len(way), takes)
    return way + (edge - way[0]) * left + (edge - before) * goes_on


def turns_from(edge, before, turns, takes):
    left, goes_on = fading(len(turns), takes)
    off, fast = line_of(mmd.both(edge, mmd.back(turns[0]))), line_of(mmd.both(edge, mmd.back(before)))
    return mmd.unit(mmd.both(turn_of(off * left + fast * goes_on), turns))


class Foot:
    """An ankle and how the foot is turned, in the world."""

    def __init__(self, place, turn, before=None):
        self.place, self.turn = place, turn
        self.fast = place - before if before is not None else np.zeros(3)  # a frame


def steps_there(feet, goals, beat):
    """The way of both feet from where they are to where they are to stand, frame by frame: first the one that is in the air or on its way."""
    middle = [np.mean([foot.place for foot in those], 0) * [1, 0, 1] for those in (feet, goals)]
    far = np.linalg.norm(middle[1] - middle[0])
    count = 2 if far < BOTH else 1 + int(np.ceil(far / STEP)) + 1
    begins = int(np.argmax([foot.place[1] - goal.place[1] + np.linalg.norm(foot.fast) * 10 + 0.01 * np.linalg.norm(goal.place - foot.place) for foot, goal in zip(feet, goals)]))
    frames = int(np.ceil(count * beat))
    ways, turns = [], []
    for k in range(2):
        foot, goal = feet[k], goals[k]
        _, goes_on = fading(frames, 8)
        way, turn = foot.place + foot.fast * goes_on, np.tile(foot.turn, (frames, 1))  # until it is lifted it comes to rest where it is
        was, was_turn = foot.place, foot.turn
        for step in range(count):
            if (begins + step) % 2 != k:
                continue
            share = min((step + 1) / (count - 1), 1)
            spot, then = foot.place + (goal.place - foot.place) * share, mmd.between(foot.turn, goal.turn, np.array([share]))
            spot[1] = goal.place[1]
            off, on = round(step * beat), round((step + 1) * beat)
            x = np.clip((np.arange(1, frames + 1) - off) / (on - off), 0, 1)
            goes = x[:, None] ** 3 * (10 - 15 * x[:, None] + 6 * x[:, None] ** 2)
            there = was + (spot - was) * goes + np.outer(16 * LIFTS * x ** 2 * (1 - x) ** 2, [0, 1, 0])
            if step == 0:
                there = there + foot.fast * goes_on
            those = np.arange(1, frames + 1) > off
            way[those], turn[those] = there[those], mmd.between(np.tile(was_turn, (those.sum(), 1)), np.tile(then, (those.sum(), 1)), goes[those])
            was, was_turn = spot, then
        ways.append(way)
        turns.append(turn)
    return ways, turns


def standing(her, stand, before, after, frames, beat, legs, follow, fitted):
    """How she stands for so many frames between two stretches. Stand: a film of how she does it, which goes round. Follow: what rounds her joints then. Fitted: the turns of her legs and where her
    hips are, for ankles that are to be at a place. After is None behind the last stretch."""
    names = her.at
    pose_of = lambda film, f: her.world([film.places[i][[f]] if i in film.places else np.array(b[2][:3])[None] for i, b in enumerate(her.bones)],
                                        [film.turns[i][[f]] if i in film.turns else mmd.unit(np.array(b[2][3:7]))[None] for i, b in enumerate(her.bones)])

    def feet_of(film, f, beside=None):
        (at, rounds), was = pose_of(film, f), pose_of(film, beside)[0] if beside is not None else None
        return [Foot(at[names[f"{x} Foot"]][0], rounds[names[f"{x} Foot"]][0], None if was is None else was[names[f"{x} Foot"]][0]) for x in "LR"]
    leaves, comes, still = feet_of(before, -1, -2), feet_of(after, 0, 1) if after else None, feet_of(stand, 0)
    # She stands where the next stretch begins.
    there = (np.mean([foot.place for foot in comes], 0) - np.mean([foot.place for foot in still], 0)) * [1, 0, 1] if after else np.zeros(3)
    goals = [Foot(foot.place + there, foot.turn) for foot in still]
    round_and_round = (np.arange(frames) - (0 if after else frames)) % (len(stand) - 1)
    film = Film({i: way[round_and_round] for i, way in stand.places.items()}, {i: turn[round_and_round] for i, turn in stand.turns.items()}, {name: much[round_and_round] for name, much in stand.shapes.items()})
    film.places[1] = film.places[1] + there

    ankles, feet = [np.tile(goal.place, (frames, 1)) for goal in goals], [np.tile(goal.turn, (frames, 1)) for goal in goals]
    taken = []
    for from_it, backwards in ((leaves, False), (comes, True))[:2 if after else 1]:  # into the next stretch she goes as if out of it, backwards
        ways, turns = steps_there(from_it, goals, beat)
        taken.append(len(ways[0]))
        rows = slice(0, len(ways[0])) if not backwards else slice(frames - len(ways[0]), frames)
        for k in range(2):
            ankles[k][rows], feet[k][rows] = (ways[k][::-1], turns[k][::-1]) if backwards else (ways[k], turns[k])
    if sum(taken) > frames:
        raise ValueError(f"There are {frames} frames between two stretches, and she needs {sum(taken)} to get from one to the other.")

    def from_both(way, edge, takes, how):
        """Has it begin as the stretch before it ends, and end as the next one begins. Edge: what a stretch has of it."""
        way = how(edge(before)[-1], edge(before)[-2], way, takes[0])
        return how(edge(after)[0], edge(after)[1], way[::-1], takes[-1])[::-1] if after else way
    hips = from_both(film.places[1], lambda one: one.places[1], taken, places_from)
    leg = {i for those in legs for i in those[:3]}
    turns = {i: from_both(turn, lambda one, i=i: one.turns[i], [POSE_TAKES], turns_from) for i, turn in film.turns.items() if i in before.turns and i not in leg}
    for i in leg:  # their knees keep to the side that they are on
        turns[i] = from_both(film.turns[i], lambda one, i=i: one.turns[i], taken, turns_from)
    hips, turns = fitted(hips, turns, ankles, feet)
    beside = follow(turns)
    places = {1: hips}
    for i, (place, turn) in beside.items():
        places[i] = from_both(place, lambda one, i=i: one.places[i], [FACE_TAKES], places_from)
        turns[i] = from_both(turn, lambda one, i=i: one.turns[i], [FACE_TAKES], turns_from)
    for i in before.places:
        places.setdefault(i, np.tile(np.array(her.bones[i][2][:3]), (frames, 1)))
    left = fading(frames, FACE_TAKES)[0][:, 0]
    shapes = {}
    for name, much in before.shapes.items():
        own = film.shapes.get(name, np.zeros(frames))
        shapes[name] = np.clip(own + (much[-1] - own[0]) * left + ((after.shapes[name][0] - own[-1]) * left[::-1] if after else 0), 0, 1)
    return Film(places, {i: turns[i] for i in before.turns}, shapes)
