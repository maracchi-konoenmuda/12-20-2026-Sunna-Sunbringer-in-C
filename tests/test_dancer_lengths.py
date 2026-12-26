"""tools/dancer_lengths.py: how long somebody's limbs are, from joints marked in the picture of a made-up studio and in its mirror."""

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from hidden_run import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import dancer_lengths  # noqa: E402
import marks  # noqa: E402
import poses  # noqa: E402

STUDIO = {"focal": 1000, "middle": [960, 540], "size": [1920, 1080], "height": 1.0, "pitch": -4, "roll": 1, "mirror": {"left": 2.0, "along": 3}}
# Somebody who stands with straight legs: thighs of 0.36 m, shins of 0.35, hips 0.16 apart, and a trunk of 0.5 from between the hips to the neck.
STANDS = {"L Thigh": (0.08, 0.8, 4), "R Thigh": (-0.08, 0.8, 4), "L Calf": (0.08, 0.44, 4), "R Calf": (-0.08, 0.44, 4), "L Foot": (0.08, 0.09, 4), "R Foot": (-0.08, 0.09, 4), "Neck": (0, 1.3, 4)}


def places(beats, large=1.0):
    """At each beat she is somewhat elsewhere. What is not in STANDS is not known."""
    out = np.full((beats, len(poses.JOINTS), 3), np.nan)
    for f in range(beats):
        for joint, place in STANDS.items():
            out[f, poses.AT[joint]] = np.array(place) * large + [0.1 * f, 0, 0.2 * f]
    return out


class Meet(unittest.TestCase):
    def test_two_lines_of_sight_meet_where_the_joint_is(self):
        studio, there = poses.Studio(STUDIO), places(2)
        found, apart = dancer_lengths.meet(studio, studio.see(there), studio.see(there, mirrored=True))
        known = ~np.isnan(there[..., 0])
        self.assertLess(np.abs(found[known] - there[known]).max(), 1e-6)
        self.assertLess(apart[known].max(), 1e-6)

    def test_marks_of_two_different_places_pass_one_another(self):
        """Marked 0.2 m higher in the mirror than in the picture: the lines miss by nearly that."""
        studio, there = poses.Studio(STUDIO), places(1)
        _, apart = dancer_lengths.meet(studio, studio.see(there), studio.see(there + [0, 0.2, 0], mirrored=True))
        self.assertTrue(0.05 < apart[0, poses.AT["Neck"]] < 0.2, apart[0])


class Lengths(unittest.TestCase):
    def test_each_limb_is_measured_on_both_sides(self):
        long = dancer_lengths.measured(places(3))
        self.assertEqual({name: (len(those), those.round(6).tolist()[0]) for name, those in long.items() if name in ("thigh", "shin", "trunk", "hips")},
                         {"thigh": (6, 0.36), "shin": (6, 0.35), "trunk": (3, 0.5), "hips": (3, 0.16)})
        self.assertTrue(np.isnan(long["forearm"]).all())

    def test_a_trunk_is_measured_with_one_hip_hidden(self):
        there = places(4)
        there[1:, poses.AT["R Thigh"]] = np.nan
        self.assertLess(np.abs(dancer_lengths.measured(there)["trunk"] - 0.5).max(), 0.002)

    def test_one_that_is_far_off_does_not_move_the_length(self):
        found = dancer_lengths.profile(np.array([0.35, 0.36, 0.37, 0.36, 0.9, np.nan]))
        self.assertEqual((found["long"], found["times"], found["each"]), (0.36, 5, [0.35, 0.36, 0.36, 0.37, 0.9]))

    def test_it_is_less_sure_the_more_they_differ_and_never_surer_than_the_marks(self):
        same, wide = (dancer_lengths.profile(np.array(those))["sure"] for those in ([0.36] * 9, [0.3, 0.33, 0.36, 0.39, 0.42]))
        self.assertEqual(same, dancer_lengths.SAME)
        self.assertGreater(wide, 2 * same)
        self.assertEqual(dancer_lengths.profile(np.array([0.36] * 9), dancer_lengths.HIDDEN)["sure"], dancer_lengths.HIDDEN)

    def test_what_was_measured_twice_only_has_no_length(self):
        self.assertIsNone(dancer_lengths.profile(np.array([0.36, 0.36, np.nan])))


class Tool(unittest.TestCase):
    def test_from_marks_to_a_file_of_profiles(self):
        """The camera is pushed for the last beat; and at the second one the left knee is marked elsewhere in the mirror, so it is named and left out."""
        with tempfile.TemporaryDirectory(prefix="sunna lengths ") as folder:
            folder = pathlib.Path(folder)
            names, there, studio = ["001.1", "001.2", "001.3"], places(3), poses.Studio(STUDIO)
            (folder / "studio.json").write_text(json.dumps(STUDIO), encoding="utf-8")
            moved = [0.1, -0.05, 0.2]
            cameras = {name: {"focal": 1000, "pitch": -4, "roll": 1, "yaw": 0, "pushed": pushed} for name, pushed in zip(names, ([0, 0, 0], [0, 0, 0], moved))}
            (folder / "cameras.json").write_text(json.dumps(cameras), encoding="utf-8")
            kept = marks.Marks(folder / "marks.json")
            for f, name in enumerate(names):
                eye = studio.moved(cameras[name]["pushed"])
                for mirrored in (False, True):
                    for joint in STANDS:
                        wrong = [0, 0.3, 0] if mirrored and name == "001.2" and joint == "L Calf" else [0, 0, 0]
                        kept.set("Lindverne", name, joint, eye.see(there[f, poses.AT[joint]] + wrong, mirrored).tolist(), mirrored)
            kept.save()
            run = subprocess.run([sys.executable, str(ROOT / "tools/dancer_lengths.py"), str(folder / "marks.json"), str(folder), str(folder / "profiles.json")], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("Lindverne at 001.2: L Calf is not in the same place", run.stdout)
            limbs = json.loads((folder / "profiles.json").read_text(encoding="utf-8"))["Lindverne"]["limbs"]
        self.assertEqual({name: (one["long"], one["times"]) for name, one in limbs.items()}, {"thigh": (0.36, 5), "shin": (0.35, 5), "trunk": (0.5, 3), "hips": (0.16, 3)})
        for name, one in limbs.items():  # also at the beat for which the camera was pushed, which the middle one of them would not show
            self.assertLess(max(one["each"]) - min(one["each"]), 0.003, name)


if __name__ == "__main__":
    unittest.main()
