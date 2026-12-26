"""The file in which joints are kept that somebody set by hand on the pictures of a video, and what tools/poses.py needs of it.

    marks = Marks("the marks.json")
    marks.set("Lindverne", "083.1", "L Hand", [812.5, 640])         where her left hand is in the picture of the first beat of bar 83
    marks.set("Lindverne", "083.1", "L Hand", [204, 655], mirrored=True)   and where it is seen in the mirror
    marks.hide("Lindverne", "083.1", "R Hand")                       nobody can say where that is: the reading works it out by itself
    marks.read(studios, body, "Lindverne", ["083.1", "083.2"])       how she stands, as poses.read says it

Each change is written at once. For each dancer and beat the file has "joints" and "mirror", each {joint: {"at": [x, y], "hidden": true, "followed": true}}, of which only what holds is there; "stands", {"L": true, "R": false}
for the balls of her feet; and "told", {limb: -1 or 1}, nearer or further away, as somebody saw it who looked at the picture. L and R are her own left and right, in the mirror too.

A mark that was followed by itself from another beat counts for nothing until somebody has looked at it (seen).
"""

import json
import os
import pathlib

import numpy as np

import poses
from movement import Wrong

DANCERS = {"Sunbringer": "Eldreda", "Campus-Lead": "Dracaene", "Lindverne": "Lindverne"}  # as files call them, and as the owner does
STAYS = 0.04  # metres: a foot that stands at two beats and is no further from where it was has stayed


class Marks:
    def __init__(self, path):
        self.path = pathlib.Path(path)
        try:
            self.all = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        except ValueError as wrong:
            raise Wrong(f"{path} cannot be read, and is left as it is: {wrong}") from None
        if not isinstance(self.all, dict) or set(self.all) - set(DANCERS):
            raise Wrong(f"{path} is no file of marks, and is left as it is.")

    def save(self):
        """In one go, so that nothing is lost if it is stopped meanwhile."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        beside = self.path.with_name(self.path.name + ".new")
        beside.write_text(json.dumps(self.all, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(beside, self.path)

    def of(self, who, beat):
        """What there is of her at that beat; to look at, not to change."""
        return self.all.get(who, {}).get(beat, {})

    def _part(self, who, beat, part, name, known):
        if who not in DANCERS:
            raise Wrong(f"Nobody is called {who}.")
        if name not in known:
            raise Wrong(f"There is no {name} to be marked.")
        return self.all.setdefault(who, {}).setdefault(beat, {}).setdefault(part, {})

    def _kept(self, who, beat):
        """Without what is empty."""
        there = self.all[who][beat]
        for part in [part for part, those in there.items() if not those]:
            del there[part]
        if not there:
            del self.all[who][beat]
        if not self.all[who]:
            del self.all[who]
        try:
            self.save()
        except OSError:
            self.all = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}  # what was not kept is not to come back with the next mark
            raise

    def set(self, who, beat, joint, at, mirrored=False, hidden=False, followed=False):
        at = [round(float(x), 1) for x in at]
        if len(at) != 2 or not np.isfinite(at).all():
            raise Wrong(f"A mark is two numbers, and not {at}.")
        self._part(who, beat, "mirror" if mirrored else "joints", joint, poses.JOINTS)[joint] = {"at": at} | ({"hidden": True} if hidden else {}) | ({"followed": True} if followed else {})
        self._kept(who, beat)

    def hide(self, who, beat, joint, hidden=True, mirrored=False):
        """Hidden or not after all. Where it was thought to be is kept, if it was marked."""
        those = self._part(who, beat, "mirror" if mirrored else "joints", joint, poses.JOINTS)
        one = {what: value for what, value in those.get(joint, {}).items() if what != "hidden"} | ({"hidden": True} if hidden else {})
        those[joint] = one
        if not one:
            del those[joint]
        self._kept(who, beat)

    def take_back(self, who, beat, joint, mirrored=False):
        self._part(who, beat, "mirror" if mirrored else "joints", joint, poses.JOINTS).pop(joint, None)
        self._kept(who, beat)

    def seen(self, who, beat):
        """Somebody has looked at what was followed there, and it is right."""
        for part in ("joints", "mirror"):
            for one in self._part(who, beat, part, poses.JOINTS[0], poses.JOINTS).values():
                one.pop("followed", None)
        self._kept(who, beat)

    def stands(self, who, beat, foot, does):
        """Whether the ball of that foot is on the floor; None takes it back."""
        self._say(who, beat, "stands", foot, "LR", does if does is None else bool(does))

    def tell(self, who, beat, limb, side):
        """Whether the far end of that limb is nearer to the camera (-1) or further away (1); None takes it back."""
        if side not in (None, -1, 1):
            raise Wrong(f"A limb comes nearer, -1, or goes away, 1, and not {side}.")
        self._say(who, beat, "told", limb, poses.LIMBS, side)

    def _say(self, who, beat, part, name, known, what):
        those = self._part(who, beat, part, name, known)
        if what is None:
            those.pop(name, None)
        else:
            those[name] = what
        self._kept(who, beat)

    def beats(self, who):
        """At which beats something of her is marked."""
        return sorted(beat for beat, there in self.all.get(who, {}).items() if there.get("joints"))

    def pixels(self, who, beats, mirrored=False):
        """Beat by joint; nan for what is hidden, not marked, or followed and not yet looked at."""
        out = np.full((len(beats), len(poses.JOINTS), 2), np.nan)
        for row, beat in zip(out, beats):
            for joint, one in self.of(who, beat).get("mirror" if mirrored else "joints", {}).items():
                if "at" in one and not one.get("hidden") and not one.get("followed"):
                    row[poses.AT[joint]] = one["at"]
        return out

    def known(self, who, beats, studio, ball):
        """All that poses.read takes for these beats, by the names it has there. Studio: one, or one for each beat. Ball: how high the ball of a foot is that stands."""
        marks, reflected = self.pixels(who, beats), self.pixels(who, beats, True)
        stands = np.array([[self.of(who, beat).get("stands", {}).get(x, False) for x in "LR"] for beat in beats])
        told = np.array([[self.of(who, beat).get("told", {}).get(limb, 0) for limb in poses.LIMBS] for beat in beats])
        studios = [studio] * len(beats) if isinstance(studio, poses.Studio) else studio
        balls = np.array([one.on_the_floor(row[[poses.AT["L Toe0"], poses.AT["R Toe0"]]], ball) for one, row in zip(studios, marks)])
        near = np.linalg.norm(np.diff(balls, axis=0), axis=-1) < STAYS  # not marked is nan, and that is not near
        return {"marks": marks, "reflected": None if np.isnan(reflected).all() else reflected, "stands": stands, "stays": stands[1:] & stands[:-1] & near, "told": told if told.any() else None}

    def read(self, studio, body, who, beats, every=1.0):
        return poses.read(studio, body, **self.known(who, beats, studio, body.ball), every=every)
