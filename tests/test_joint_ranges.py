"""tools/joint_ranges.py: how far each joint goes in the clips of a made-up figure, and what of a movement is beyond that."""

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

import numpy as np

import made_up_dance
from hidden_run import ROOT
from made_up_dance import about, both

sys.path.insert(0, str(ROOT / "tools"))
import joint_ranges  # noqa: E402
import movement  # noqa: E402


def moving(her, joint, *turns):
    """One frame for each of these turns, which come on top of how the joint is built."""
    bone = her.at[joint]
    built = her.bones[bone][2][3:7]
    return movement.Movement(her, {her.hips: np.tile(her.bones[her.hips][2][:3], (len(turns), 1))}, {bone: np.array([both(built, turn) for turn in turns])}, {})


class Ranges(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.held = tempfile.TemporaryDirectory(prefix="sunna ranges ")
        cls.path = pathlib.Path(cls.held.name) / "Made.character"
        cls.path.write_bytes(made_up_dance.figure(clips=("MainCity_Idle_Loop", "MainCity_Walk_Loop", "MainCity_Stand_Dancing01_Loop")))
        cls.her = movement.Figure(str(cls.path))
        cls.ranges = joint_ranges.learnt(cls.her, "Made")

    @classmethod
    def tearDownClass(cls):
        cls.held.cleanup()

    def test_an_angle_is_about_the_axis_it_was_turned_about(self):
        found = joint_ranges.angles(moving(self.her, "L Thigh", about("x", 30), about("y", -40), about("z", 100), about("z", -170)), "L Thigh")
        self.assertLess(np.abs(found - [[30, 0, 0], [0, -40, 0], [0, 0, 100], [0, 0, -170]]).max(), 1e-6)

    def test_what_is_turned_about_its_length_and_leans_has_both(self):
        found = joint_ranges.angles(moving(self.her, "L Thigh", both(about("z", 60), about("x", 25))), "L Thigh")
        self.assertLess(np.abs(found - [25, 0, 60]).max(), 1e-6)

    def test_the_knee_goes_as_far_as_it_does_as_she_walks(self):
        """Her calf only bends about its z, and only one way."""
        calf = self.ranges["joints"]["Calf"]
        self.assertEqual((calf["x"]["ever"], calf["y"]["ever"]), ([0, 0], [0, 0]))
        clip = np.concatenate([joint_ranges.angles(self.her.clip("Walk_Loop"), f"{x} Calf")[:, 2] for x in "LR"])
        self.assertAlmostEqual(calf["z"]["ever"][1], clip.max(), delta=0.1)
        self.assertGreaterEqual(calf["z"]["ever"][0], -0.1)
        self.assertLess(calf["z"]["usual"][1], calf["z"]["ever"][1])

    def test_a_dance_is_not_learnt_from(self):
        """Only as she dances her forearm turns about its y."""
        self.assertEqual(self.ranges["clips"], 2)
        self.assertEqual(self.ranges["joints"]["Forearm"]["y"]["ever"], [0, 0])

    def test_a_form_is_not_learnt_from_clips_of_another_one_nor_from_broken_ones(self):
        clip = lambda name: {"name": name, "frames": 1}
        her = type("Her", (), {"data": type("Data", (), {"clips": [clip("Size03_Sunbringer_Ani_Attack"), clip("Size01_CampusLead_Ani_Attack"), clip("Size01_CampusLead_Ani_Gal_Facial_Shy"), clip("Size01_CampusLead_Ani_Attack_ExSp_01_Sw_02")]})})
        self.assertEqual(joint_ranges.hers(her, "Campus-Lead"), ["Size01_CampusLead_Ani_Attack"])

    def test_both_sides_do_the_same(self):
        """She stands with both arms down by 70 degrees: that is one angle, and the arm of either side that goes there is not beyond it."""
        low, high = self.ranges["joints"]["UpperArm"]["z"]["ever"]
        self.assertAlmostEqual(high, 70, delta=0.1)
        self.assertGreaterEqual(low, -0.1)
        for joint, way in (("L UpperArm", 1), ("R UpperArm", -1)):
            within, outside = (joint_ranges.beyond(self.ranges, moving(self.her, joint, *[about("z", way * degrees)] * 5)) for degrees in (60, -60))
            self.assertEqual(within, [])
            self.assertEqual([(one[0], one[1], one[2], one[3], round(one[4]), one[6]) for one in outside], [(joint, "z", 0, 4, -60, True)])

    def test_a_moment_or_a_little_is_not_named(self):
        ranges = {"joints": {joint.removeprefix("L "): {axis: {"usual": [-20, 20], "ever": [-50, 50]} for axis in "xyz"} for joint in joint_ranges.JOINTS if joint[:2] != "R "}}
        turns = lambda *those: moving(self.her, "Head", *(about("y", degrees) for degrees in those))
        self.assertEqual(joint_ranges.beyond(ranges, turns(*[22] * 9)), [])
        self.assertEqual(joint_ranges.beyond(ranges, turns(0, 0, *[40] * 7, 0)), [])
        self.assertEqual([(*one[:4], round(one[4]), one[6]) for one in joint_ranges.beyond(ranges, turns(0, *[30] * 4, 40, *[30] * 4, 0))], [("Head", "y", 1, 9, 40, False)])

    def test_the_tool_warns_and_goes_on(self):
        ranges, tool = pathlib.Path(self.held.name) / "ranges.json", [sys.executable, str(ROOT / "tools/joint_ranges.py")]
        run = lambda *given: subprocess.run([*tool, *map(str, given)], capture_output=True, text=True)
        self.assertEqual(run("learn", ranges, self.path).returncode, 0)
        self.assertEqual(json.loads(ranges.read_text(encoding="utf-8")), {"Made": self.ranges})
        dances = run("check", ranges, self.path, "Dancing01_Loop", "Made", 1, 3)
        self.assertEqual(dances.returncode, 0, dances.stderr)
        self.assertRegex(dances.stdout, r"1\.\d\d to \d\.\d\d s  L Forearm y: \d+ degrees, usual is -?0 to 0, and no clip of hers goes there")
        nobody = run("check", ranges, self.path, "Dancing01_Loop", "Nobody")
        self.assertEqual(nobody.returncode, 1)
        self.assertIn("no ranges of Nobody", nobody.stderr)


if __name__ == "__main__":
    unittest.main()
