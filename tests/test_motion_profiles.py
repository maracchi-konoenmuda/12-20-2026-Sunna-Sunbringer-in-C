"""tools/motion_profiles.py: learns how somebody made up dances, and is then given the same dance, and others with one thing wrong in each."""

import json
import math
import pathlib
import re
import sys
import tempfile
import unittest

import made_up
import made_up_dance
from hidden_run import ROOT
from made_up_dance import about, both
from test_dance_tools import tool

sys.path.insert(0, str(ROOT / "tools"))
import motion_profiles  # noqa: E402
import movement  # noqa: E402

RATE, FRAMES = 60, 241


def dancer(quicker=1.0, larger=1.0, alone=0.0, up=0.0, back=0.0, called="Her_Ours"):
    """Stands, dances as the game would have it, and dances our own dance. Chest, head, shoulders and arms go to and fro once a second. Alone: a left shoulder that goes forward by so many degrees with nothing else; up: that goes
    up; back: so far her body leans back for two seconds."""
    built = {name: turn for name, _, _, turn in made_up_dance.bones()}
    at = {one[0]: i for i, one in enumerate(made_up_dance.bones())}

    def clip(name, use, much, quick=1.0, alone=0.0, up=0.0, back=0.0):
        def track(bone, *turns):
            return made_up.track(made_up.ROTATION, at[f"Bip001 {bone}"], *(both(both(*(about(axis, degrees(f)) for axis, degrees in turns)) if len(turns) == 2 else about(turns[0][0], turns[0][1](f)), built[f"Bip001 {bone}"]) for f in range(FRAMES)))

        def sway(degrees, late=0.0):
            return lambda f: much * degrees * math.sin((f / RATE - late) * math.tau * quick)

        def once(degrees):
            return lambda f: degrees * math.exp(-((f / RATE - 2) / 0.2) ** 2)
        tracks = [made_up.track(made_up.POSITION, at["Bip001"], (0, 0.77, 0)), track("Spine", ("y", sway(15)), ("x", lambda f: -back * min(max(math.sin((f / RATE - 0.5) / 3 * math.pi) * 3, 0), 1))), track("Head", ("y", sway(10, 0.1)))]
        for x, side in (("L", 1), ("R", -1)):
            mine = x == "L"
            tracks += [track(f"{x} Clavicle", ("y", lambda f, s=sway(7, 0.05), o=once(alone * mine): s(f) + o(f)), ("z", lambda f, o=once(-up * mine): o(f))), track(f"{x} UpperArm", ("z", lambda f, s=sway(20, 0.1), side=side: 60 * side + s(f))),
                       track(f"{x} Forearm", ("y", sway(20, 0.15))), track(f"{x} Hand", ("z", sway(15, 0.2)))]
        return made_up.clip(name, use, tracks, FRAMES, rate=RATE)
    return made_up.character(bones=[made_up.bone(name, at.get(parent, -1), place, turn) for name, parent, place, turn in made_up_dance.bones()], parts=[made_up.part("body", *made_up.box((-0.1, 0, -0.1), (0.1, 1, 0.1)))],
                             clips=[clip("Her_MainCity_Idle_Loop", made_up.STAND, 0.02), clip("Her_MainCity_Stand_Dancing01_Loop", made_up.DANCE, 1.0), clip(called, made_up.OTHER, larger, quicker, alone, up, back)])


class MotionProfiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(prefix="sunna profiles ")
        cls.addClassCleanup(folder.cleanup)
        cls.folder = pathlib.Path(folder.name)
        (cls.folder / "Sunna.character").write_bytes(dancer())
        done = tool("motion_profiles.py", "learn", cls.folder / "profiles.json", cls.folder / "Sunna.character")
        if done.returncode:
            raise AssertionError(done.stderr)
        cls.said, cls.known = done.stdout, json.loads((cls.folder / "profiles.json").read_text(encoding="utf-8"))

    def found(self, **fault):
        file = self.folder / "Ours.character"
        file.write_bytes(dancer(**fault))
        figure = movement.Figure(file)
        return motion_profiles.check(self.known["Sunna"]["dance"], motion_profiles.read(figure.clip("Her_Ours")), motion_profiles.read(figure.stands()))

    def test_it_learns_each_situation_from_the_games_clips_and_not_from_ours(self):
        self.assertEqual({situation: cell["clips"] for situation, cell in self.known["Sunna"].items()}, {"stands": 1, "dance": 1})
        self.assertIn("dance (1)", self.said)
        # A chest that goes to and fro by 15 degrees once a second is fastest at 15 times a full round.
        self.assertAlmostEqual(self.known["Sunna"]["dance"]["parts"]["chest"]["speed"][2], 15 * math.tau, delta=1)

    def test_the_same_dance_has_nothing_against_it(self):
        self.assertEqual(self.found(), [])

    def test_each_fault_is_found_and_by_its_own_name(self):
        for kind, fault in (("too fast", dict(quicker=2.0)), ("too still", dict(larger=0.2)), ("shoulder alone", dict(larger=0.02, alone=20.0)), ("shoulder up", dict(up=20.0)), ("off balance", dict(back=80.0))):
            with self.subTest(kind):
                self.assertIn(kind, {what for what, _, _ in self.found(**fault)})

    def test_one_quick_moment_is_enough_to_be_too_fast(self):
        """Its mean says nothing of it."""
        self.assertIn("too fast", {what for what, _, _ in self.found(alone=60.0)})

    def test_a_shoulder_that_the_chest_answers_is_not_alone(self):
        self.assertNotIn("shoulder alone", {what for what, _, _ in self.found(alone=20.0)})

    def test_it_says_when(self):
        (_, second, said), *_ = [one for one in self.found(larger=0.02, alone=20.0) if one[0] == "shoulder alone"]
        self.assertAlmostEqual(second, 1.6, delta=0.2)
        self.assertTrue(said.startswith("L: "))

    def test_from_a_command_line_it_needs_a_situation_that_was_learnt(self):
        asked = "motion_profiles.py", "check", self.folder / "profiles.json", self.folder / "Sunna.character", "Her_Ours", "0", "3", "Sunna"
        good, wrong = tool(*asked, "dance"), tool(*asked, "swims")
        self.assertEqual(good.stdout.strip(), "nothing found", good.stderr)
        self.assertEqual(wrong.returncode, 1)
        self.assertIn("swims", wrong.stderr)

    def test_a_movement_file_is_held_against_a_profile_as_a_clip_is(self):
        file, made = self.folder / "Quick.character", self.folder / "Quick.motion"
        file.write_bytes(dancer(quicker=2.0))
        movement.Figure(file).clip("Her_Ours").write(made)
        by_clip, by_file = (tool("motion_profiles.py", "check", self.folder / "profiles.json", *which, "0", "3", "Sunna", "dance") for which in ((file, "Her_Ours"), (made, file)))
        self.assertIn("too fast", by_clip.stdout, by_clip.stderr)
        self.assertEqual(by_file.stdout, by_clip.stdout, by_file.stderr)

    def test_a_dance_that_a_form_borrows_is_not_the_games_for_her(self):
        self.assertIsNone(motion_profiles.situation_of("Her_MainCity_Stand_Dancing01_Loop", True))
        self.assertIsNone(motion_profiles.situation_of("Together_ReDreamingAngel", False))
        self.assertEqual(motion_profiles.situation_of("Her_MC_Walk_Loop", True), "walk")


if __name__ == "__main__":
    unittest.main()
