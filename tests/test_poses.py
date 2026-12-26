"""tools/poses.py: joints marked in the picture of a made-up studio go in, and how somebody made up stands in space comes out."""

import json
import pathlib
import sys
import tempfile
import unittest

import numpy as np

import made_up_dance
from hidden_run import ROOT
from made_up_dance import about, both

sys.path.insert(0, str(ROOT / "tools"))
import movement  # noqa: E402
import poses  # noqa: E402

# A camera one metre over the floor that looks straight ahead, and a mirror along the wall three metres to its left.
STUDIO = {"focal": 1000, "middle": [960, 540], "size": [1920, 1080], "height": 1.0, "pitch": 0, "roll": 0, "mirror": {"left": 3.0, "along": 0}}


class Studios(unittest.TestCase):
    """What is where in the picture is worked out by hand here."""

    def test_it_sees_things_smaller_the_further_away_they_are(self):
        seen = poses.Studio(STUDIO).see(np.array([[0, 1, 5], [1, 1, 5], [1, 1, 10], [0, 0, 5], [0, 2, 5]]))
        self.assertEqual(seen.round(6).tolist(), [[960, 540], [1160, 540], [1060, 540], [960, 740], [960, 340]])

    def test_who_looks_up_has_in_the_middle_what_is_high(self):
        up = poses.Studio({**STUDIO, "pitch": -45})
        self.assertEqual(up.see(np.array([0, 6, 5])).round(6).tolist(), [960, 540])
        self.assertGreater(up.see(np.array([0, 1, 5]))[1], 1000)

    def test_a_camera_that_leans_has_the_level_lean_the_other_way(self):
        left, right = poses.Studio({**STUDIO, "roll": 10}).see(np.array([[-1, 1, 5], [1, 1, 5]]))
        self.assertAlmostEqual((right[1] - left[1]) / (right[0] - left[0]), -np.tan(np.radians(10)), places=6)

    def test_the_mirror_shows_what_is_as_far_behind_it(self):
        """A metre to the left is two metres before the mirror, so it is seen five metres to the left."""
        studio = poses.Studio(STUDIO)
        self.assertEqual(studio.see(np.array([-1, 1, 10]), mirrored=True).round(6).tolist(), [460, 540])
        across = poses.Studio({**STUDIO, "mirror": {"left": 3.0, "along": 90}})  # a mirror right ahead, for which left is away from the camera
        self.assertEqual(across.see(np.array([1, 1, 1]), mirrored=True).round(6).tolist(), [1160, 540])

    def test_a_ray_leads_back_to_what_is_seen(self):
        studio, there = poses.Studio({**STUDIO, "pitch": -4, "roll": 1.2}), np.array([[0.4, 1.3, 3.1], [-0.9, 0.1, 2.7]])
        self.assertLess(np.abs(studio.on_the_floor(studio.see(there), there[:, 1]) - there).max(), 1e-9)

    def test_a_camera_that_was_pushed_sees_the_same_room_from_elsewhere(self):
        """Half a metre to the right, 0.2 lower and one ahead: the room, its floor and its mirror stay where they are."""
        studio, there = poses.Studio(STUDIO), np.array([[0.5, 0.8, 5], [-1, 0, 4], [0.7, 1.4, 3]])
        pushed = studio.moved([0.5, -0.2, 1])
        self.assertEqual(pushed.see(there[0]).round(6).tolist(), [960, 540])
        self.assertLess(np.abs(pushed.on_the_floor(pushed.see(there[1:]), there[1:, 1]) - there[1:]).max(), 1e-9)
        # The mirror is three metres to the left of where the camera was: who is a metre to the left of that is seen behind it at -5.
        self.assertEqual(pushed.see(there[1], mirrored=True).round(6).tolist(), pushed.see(np.array([-5, 0, 4])).round(6).tolist())

    def test_it_comes_out_of_a_file(self):
        with tempfile.TemporaryDirectory(prefix="sunna studio ") as folder:
            path = pathlib.Path(folder) / "studio.json"
            path.write_text(json.dumps(STUDIO), encoding="utf-8")
            self.assertEqual(poses.Studio.read(path).see(np.array([1, 1, 5])).round(6).tolist(), [1160, 540])
            for empty, says in (("{}", "studio.json.*focal"), ("[]", "studio.json.*nothing said"), ("no", "studio.json")):
                path.write_text(empty, encoding="utf-8")
                with self.subTest(empty), self.assertRaisesRegex(poses.Wrong, says):
                    poses.Studio.read(path)


def apart(a, b):
    """Degrees between two ways."""
    return np.degrees(np.arccos(np.clip(np.sum(a * b, -1) / np.linalg.norm(a, axis=-1) / np.linalg.norm(b, axis=-1), -1, 1)))


class Readings(unittest.TestCase):
    """She is built with her arms out to the sides, and looks at the camera from four metres away, a metre to its left."""

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(prefix="sunna poses ")
        cls.addClassCleanup(folder.cleanup)
        (pathlib.Path(folder.name) / "Sunna.character").write_bytes(made_up_dance.figure(clips=("MainCity_Idle_Loop", "MainCity_Walk_Loop", "MainCity_Stand_Dancing01_Loop")))
        cls.her = movement.Figure(pathlib.Path(folder.name) / "Sunna.character")
        cls.studio = poses.Studio(STUDIO)
        cls.body = poses.Body(cls.her)                       # knows how she stands and walks
        cls.dancer = poses.Body(cls.her, leave_out="Nothing")  # and her dances too, where she bends her arms

    def standing(self, beats=3, **turned):
        """She stands still for so many beats, with these bones turned from how she is built: L_UpperArm=(axis, degrees)."""
        turns = {self.her.at[name.replace("_", " ")]: np.tile(both(about(*how), tuple(self.her.bones[self.her.at[name.replace("_", " ")]][2][3:7])), (beats, 1)) for name, how in turned.items()}
        turns.setdefault(self.her.at["Head"], np.tile([0, 0, 0, 1.0], (beats, 1)))
        return self.placed(poses.joints(movement.Movement(self.her, {}, turns, {})))

    def placed(self, there):
        """The lower ball of her feet is set on the floor: she is made up, and her dance is not so exact."""
        low = there[:, [poses.AT["L Toe0"], poses.AT["R Toe0"]], 1].min(1)
        there = there + np.outer(self.body.ball - low, [0, 1, 0])[:, None]
        return there * [-1, 1, -1] + [-1, 0, 4]

    def read(self, there, body=None, hidden=(), off=0, **more):
        marks = self.studio.see(there)
        if off:
            marks = marks + np.random.default_rng(7).normal(0, off, marks.shape)
        marks[:, [poses.AT[joint] for joint in hidden]] = np.nan
        beats = len(there)
        return poses.read(self.studio, body or self.body, marks, **{"stands": np.full((beats, 2), True), "stays": np.full((beats - 1, 2), True), **more})

    def doubted(self, reading, beat):
        return {one.limb: one for one in reading.doubts if one.beat == beat}

    def test_marks_without_a_fault_give_back_how_she_stands(self):
        there = self.placed(poses.joints(self.her.clip("Dancing01_Loop"), slice(0, 200, 23)))
        reading = self.read(there, self.dancer)
        self.assertLess(np.linalg.norm(reading.places - there, axis=-1).max(), 0.05)
        ways, off = reading.ways(), apart(reading.ways(), poses.ways_of(there))
        self.assertEqual(ways.shape, (9, len(poses.LIMBS), 3))
        for beat in range(9):
            for limb, name in enumerate(poses.LIMBS):
                if name not in self.doubted(reading, beat):
                    self.assertLess(off[beat, limb], 12, f"{name} at beat {beat}")

    def test_an_arm_of_which_nobody_can_say_whether_it_comes_nearer_is_named_with_both_answers(self):
        """None of her clips here has a bent elbow. Ahead or back, it is the same in the picture."""
        for ahead in (50, -50):
            there = self.standing(L_UpperArm=("z", 60), L_Forearm=("y", ahead))
            truth = poses.ways_of(there)[1, poses.limb("L forearm")]
            doubt = self.doubted(self.read(there), 1)["L forearm"]
            self.assertFalse(doubt.across)
            self.assertLess(doubt.nearer[2], -0.4)
            self.assertGreater(doubt.further[2], 0.4)
            self.assertLess(apart(doubt.nearer if ahead > 0 else doubt.further, truth), 12)

    def test_the_nearer_answer_is_the_nearer_one(self):
        """Whichever of both the reading has taken: she faces the camera, and then has her back to it."""
        there = self.standing(L_UpperArm=("z", 60), L_Forearm=("y", 50), R_UpperArm=("z", -40), R_Forearm=("y", 40))
        spot, taken = np.array([-1, 0, 4]), set()
        for those in (there, (there - spot) * [-1, 1, -1] + spot):
            reading = self.read(those)
            for doubt in reading.doubts:
                nearer, further = (np.dot(way, spot) for way in (doubt.nearer, doubt.further))
                self.assertLess(nearer, further, doubt.limb)
                if not doubt.across:
                    taken.add(np.dot(reading.ways()[doubt.beat, poses.limb(doubt.limb)], spot) > 0)
        self.assertEqual(taken, {False, True}, "both kinds are tried here")

    def test_how_she_can_bend_settles_it(self):
        """In her dances her left elbow only ever bends ahead."""
        there = self.standing(L_UpperArm=("z", 20), L_Forearm=("y", 50))
        reading = self.read(there, self.dancer)
        self.assertNotIn("L forearm", self.doubted(reading, 1))
        self.assertLess(apart(reading.ways(), poses.ways_of(there))[1, poses.limb("L forearm")], 12)

    def test_who_looks_at_the_picture_settles_it(self):
        """Somebody says for one limb at one beat whether it comes nearer: then it does, and is no doubt any more."""
        there, k = self.standing(L_UpperArm=("z", 60), L_Forearm=("y", 50)), poses.limb("L forearm")
        for side in (-1, 1):
            told = np.zeros((3, len(poses.LIMBS)))
            told[1, k] = side
            reading = self.read(there, told=told)
            self.assertGreater(reading.ways()[1, k, 2] * side, 0.4)
            self.assertNotIn("L forearm", self.doubted(reading, 1))

    def test_the_mirror_settles_it(self):
        for ahead in (50, -50):
            there = self.standing(L_UpperArm=("z", 60), L_Forearm=("y", ahead))
            reading = self.read(there, reflected=self.studio.see(there, mirrored=True))
            self.assertNotIn("L forearm", self.doubted(reading, 1))
            self.assertLess(apart(reading.ways(), poses.ways_of(there))[1, poses.limb("L forearm")], 6)

    def test_each_beat_can_have_a_camera_of_its_own(self):
        """It is pushed after the first beat, by as much as in the video and more; who takes it for one that stands still has her move instead."""
        there = self.standing(4, L_UpperArm=("z", 60), R_UpperArm=("z", -60))
        cameras = [self.studio.moved(way) for way in ([0, 0, 0], [0.15, -0.1, 0], [0.15, -0.1, 0.1], [-0.1, -0.2, 0.1])]
        marks, reflected = (np.array([camera.see(those, mirrored) for camera, those in zip(cameras, there)]) for mirrored in (False, True))
        known = {"stands": np.full((4, 2), True), "stays": np.full((3, 2), True)}
        for more in ({}, {"reflected": reflected}):
            reading = poses.read(cameras, self.body, marks, **known, **more)
            self.assertLess(np.linalg.norm(reading.places - there, axis=-1).max(), 0.06)
        self.assertGreater(np.linalg.norm(poses.read(self.studio, self.body, marks, **known).places - there, axis=-1).max(), 0.10)
        with self.assertRaisesRegex(poses.Wrong, "3 cameras.*4 beats"):
            poses.read(cameras[:3], self.body, marks)

    def test_a_dancer_has_the_lengths_that_were_measured(self):
        """Her shins and upper arms are longer than the figure's. With the lengths given she is read as she is, and the other lengths stay."""
        longer = {"shin": 0.42, "upper arm": 0.26}
        body = self.body.measured(longer)
        for x in "LR":
            for name, long in longer.items():
                self.assertAlmostEqual(body.long[poses.limb(f"{x} {name}")], long)
                self.assertAlmostEqual(body.tied[poses.TIES.index(poses.LIMBS[f"{x} {name}"])], long)
        self.assertEqual(body.long[poses.limb("L thigh")], self.body.long[poses.limb("L thigh")])
        self.assertNotEqual(self.body.long[poses.limb("L shin")], 0.42, "the figure itself stays as it is")
        for name, hips in (("trunk", 0.5), ("hips", 0.2)):  # the ties across the trunk go with it
            other = self.body.measured({name: hips})
            self.assertAlmostEqual(other.long[poses.limb(name)], hips)
            trunk, half = other.long[poses.TRUNK], other.long[poses.HIPS] / 2
            self.assertAlmostEqual(other.tied[poses.TIES.index(("Neck", "L Thigh"))], np.hypot(trunk, half), places=2)
        with self.assertRaisesRegex(poses.Wrong, "tail"):
            self.body.measured({"tail": 1})

    def test_a_limb_that_lies_across_the_view_is_named(self):
        """A pixel more or less has it lie some degrees to or fro."""
        doubt = self.doubted(self.read(self.standing(L_UpperArm=("z", 45))), 1)["L upper arm"]
        self.assertTrue(doubt.across)
        self.assertLess(doubt.nearer[2], -0.05)
        self.assertGreater(doubt.further[2], 0.05)
        self.assertLess(apart(doubt.nearer, doubt.further), 60)

    def test_hidden_hips_and_knees_come_out_the_way_a_leg_bends(self):
        """One foot is off the floor and its knee bent, as she walks; each beat is another moment of it."""
        there = self.placed(poses.joints(self.her.clip("Walk_Loop"), slice(10, 70, 12)))
        down = there[:, [poses.AT["L Toe0"], poses.AT["R Toe0"]], 1] < self.body.ball + 0.01
        reading = self.read(there, hidden=("L Thigh", "R Thigh", "L Calf", "R Calf"), stands=down, stays=None)
        for x in "LR":
            hip, knee, ankle = (reading.places[:, poses.AT[f"{x} {bone}"]] for bone in ("Thigh", "Calf", "Foot"))
            for a, b, name in ((hip, knee, "thigh"), (knee, ankle, "shin")):
                self.assertLess(np.abs(np.linalg.norm(b - a, axis=1) - self.body.long[poses.limb(f"{x} {name}")]).max(), 0.02)
            self.assertLess(np.max((knee - (hip + ankle) / 2)[:, 2]), 0.02, "ahead of her is towards the camera")
            self.assertLess(np.linalg.norm(knee - there[:, poses.AT[f"{x} Calf"]], axis=1).max(), 0.10)

    def test_a_foot_that_stands_is_on_the_floor_and_stays_there(self):
        there = self.standing(6, L_UpperArm=("z", 60), R_UpperArm=("z", -60))
        balls = [poses.AT["L Toe0"], poses.AT["R Toe0"]]
        reading = self.read(there, off=5)
        self.assertLess(np.abs(reading.places[:, balls, 1] - self.body.ball).max(), 0.02)
        self.assertLess(np.linalg.norm(np.diff(reading.places[:, balls], axis=0), axis=-1).max(), 0.03)
        loose = poses.read(self.studio, self.body, self.studio.see(there) + np.random.default_rng(7).normal(0, 5, (6, len(poses.JOINTS), 2)))
        self.assertGreater(np.linalg.norm(np.diff(loose.places[:, balls], axis=0), axis=-1).max(), 0.03, "without the floor nothing holds it there")

    def test_a_studio_and_a_dancer_that_are_both_larger_make_no_difference(self):
        """So a scale that is wrong for all alike has the ways of the limbs as they are, and only the metres are wrong."""
        there = self.standing(L_UpperArm=("z", 20), L_Forearm=("y", 50))
        larger = poses.read(poses.Studio({**STUDIO, "height": 1.05, "mirror": {"left": 3.15, "along": 0}}), poses.Body(self.her, 1.05, leave_out="Nothing"), self.studio.see(there),
                            stands=np.full((3, 2), True), stays=np.full((2, 2), True))
        as_it_is = self.read(there, self.dancer)
        self.assertLess(apart(larger.ways(), as_it_is.ways()).max(), 3)
        self.assertLess(np.abs(larger.places / 1.05 - as_it_is.places).max(), 0.03)

    def test_what_cannot_be_read_is_said(self):
        there = self.standing()
        marks = self.studio.see(there)
        with self.assertRaisesRegex(poses.Wrong, "19 joints"):
            poses.read(self.studio, self.body, marks[:, :5])
        marks[1] = np.nan
        with self.assertRaisesRegex(poses.Wrong, "beat 1"):
            poses.read(self.studio, self.body, marks)
        with self.assertRaisesRegex(poses.Wrong, "told.*17 limbs"):
            poses.read(self.studio, self.body, self.studio.see(there), told=np.zeros((3, 4)))


if __name__ == "__main__":
    unittest.main()
