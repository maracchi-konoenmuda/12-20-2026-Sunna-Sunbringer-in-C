"""tools/try_poses.py: somebody made up dances in a made-up studio, and the trial says how well her poses can be read there."""

import json
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

import numpy as np

import made_up_dance
from hidden_run import ROOT
from test_poses import STUDIO

sys.path.insert(0, str(ROOT / "tools"))
import mmd_motion as mmd  # noqa: E402
import movement  # noqa: E402
import poses  # noqa: E402
import trio_dance  # noqa: E402
import try_poses  # noqa: E402


class Trials(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(prefix="sunna try poses ")
        cls.addClassCleanup(folder.cleanup)
        cls.folder = pathlib.Path(folder.name)
        (cls.folder / "Sunna.character").write_bytes(made_up_dance.figure())
        near = {**STUDIO, "mirror": {"left": 1.6, "along": 0}}  # so that she is seen in it
        (cls.folder / "studio.json").write_text(json.dumps(near), encoding="utf-8")
        cls.her = movement.Figure(cls.folder / "Sunna.character")
        dance = cls.her.clip("Dancing01_Loop")
        dance.turns[cls.her.hips] = mmd.both(np.array(made_up_dance.about("y", 30)), dance.turns[cls.her.hips])  # she does not face the camera squarely, so there is something to be told of her hips
        movement.joined([dance.part(0, 1)] * trio_dance.EARLIER + [dance]).write(cls.folder / "R.motion")  # until the motion begins she waits

    def run_it(self, *given):
        return subprocess.run([sys.executable, ROOT / "tools" / "try_poses.py", *given], cwd=self.folder, capture_output=True, text=True, encoding="utf-8")

    def test_it_ends_with_a_table_and_a_page_of_pictures(self):
        done = self.run_it("studio.json", "Sunna.character", "out", "R.motion", "--bars", "33", "33")
        self.assertEqual(done.returncode, 0, done.stderr)
        rows = {line[:line.index("  ")]: [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", line[line.index("  "):])] for line in done.stdout.splitlines() if re.match(r"\S.*  +\d", line)}
        for case in try_poses.CASES:
            self.assertIn(case.name, rows)
        exact, off = (rows[next(case.name for case in try_poses.CASES if case.off == pixels)] for pixels in (0, 10))
        self.assertLess(exact[0], off[0], "joints are read better from better marks")
        for case in try_poses.CASES:
            if case != try_poses.USUAL and not case.told:  # she is read so well here that being told changes nothing
                self.assertNotEqual(rows[case.name], rows[try_poses.USUAL.name], f"{case.name}: this makes no difference")
        self.assertIn(", 5 beats", done.stdout)
        page = (self.folder / "out" / "poses read back.html").read_text(encoding="utf-8")
        self.assertGreaterEqual(page.count("<svg"), 6)
        self.assertNotIn("nan", page)
        for case in try_poses.CASES:
            self.assertIn(case.name, page)

    def test_what_is_wrong_is_counted(self):
        """An arm that was read the wrong way round is counted as such, and as named or not named."""
        there = poses.joints(self.her.clip("Dancing01_Loop"), slice(0, 60, 23)) * [-1, 1, -1] + [0, 0, 4]
        wrong, k = there.copy(), poses.limb("L forearm")
        elbow, tip = poses.AT["L Forearm"], poses.AT["L Hand"]
        wrong[:, tip, 2] = 2 * there[:, elbow, 2] - there[:, tip, 2]
        ways = poses.ways_of(there)
        doubt = poses.Doubt(0, "L forearm", ways[0, k], poses.ways_of(wrong)[0, k], False, 1.0)
        found = try_poses.held_against(poses.Reading(wrong, [doubt]), there, poses.Studio(STUDIO))
        deep = np.abs(ways[:, k, 2]) > np.sin(np.radians(try_poses.DEEP)) + 0.05
        self.assertTrue(deep.any())
        self.assertTrue(found.swapped[deep, k].all())
        self.assertFalse(np.delete(found.swapped, [k, poses.limb("L hand")], 1).any())
        self.assertEqual(found.asked[:, k].tolist(), [True, False, False])
        self.assertEqual(found.fits[:, k].tolist(), [True, False, False], "one of its two answers is right")
        self.assertFalse(found.across.any())
        neither = poses.Doubt(0, "L forearm", -ways[0, k], -ways[0, k], True, 0.0)
        self.assertFalse(try_poses.held_against(poses.Reading(there, [neither]), there, poses.Studio(STUDIO)).fits.any(), "though the pose itself is right")
        self.assertAlmostEqual(float(found.joints[0, tip]), float(np.linalg.norm(wrong[0, tip] - there[0, tip])), places=6)

    def test_who_is_told_how_hips_and_shoulders_turn_has_them_right(self):
        """From marks that are far off, and without knowing how she bends, some of them are swapped."""
        guessed, told = try_poses.Case("guessed", 20, clips=False), try_poses.Case("told", 20, clips=False, told=("hips", "shoulders"))
        frames = try_poses.beats_of(33, 2)[0]
        there, out = try_poses.one_phrase((self.folder / "studio.json", self.folder / "Sunna.character", self.folder / "R.motion", frames, [guessed, told], 3, False))
        self.assertEqual((len(there), len(out["told"][0].limbs)), (8, 8), "two bars; the beat after them belongs to the next phrase")
        both = [poses.limb("hips"), poses.limb("shoulders")]
        self.assertTrue(out["guessed"][0].swapped[:, both].any())
        self.assertFalse(out["told"][0].swapped[:, both].any())

    def test_the_numbers_of_a_line(self):
        """Two beats with four limbs, counted by hand."""
        yes, no = True, False
        found = try_poses.Found(joints=np.array([[0.01, 0.03], [0.02, 0.02]]), own=np.array([[0.01, 0.01], [0.01, 0.05]]), limbs=np.array([[0, 10, 20, 30], [0, 0, 0, 20]]),
                                deep=np.array([[yes, yes, yes, yes], [no, no, no, yes]]), swapped=np.array([[no, no, yes, yes], [no, no, no, no]]), asked=np.array([[no, no, yes, no], [no, no, no, no]]),
                                across=np.array([[no, no, no, no], [yes, no, no, no]]), fits=np.array([[no, no, yes, no], [no, no, no, no]]), in_mirror=np.zeros(2))
        said = dict(zip([name for name, _ in try_poses.HEADS if name != "9 of 10"], [value for value, (name, _) in zip(try_poses.row_of([found]), try_poses.HEADS) if name != "9 of 10"]))
        expected = {"joints, cm": 2, "own, cm": 2, "limbs, deg": 10, "swapped, %": 40, "if sure, %": 25, "to ask, %": 12.5, "across, %": 12.5, "one fits, %": 50}
        self.assertEqual({name: round(float(value), 6) for name, value in said.items()}, expected)

    def test_an_answer_is_given_where_it_is_asked_for(self):
        """Not for a limb across the view, and the other way round for so many of a hundred."""
        ways, sides = np.zeros(3), np.ones((2, len(poses.LIMBS)))
        doubts = [poses.Doubt(0, "trunk", ways, ways, False, 0), poses.Doubt(1, "head", ways, ways, False, 0), poses.Doubt(1, "hips", ways, ways, True, 0)]
        luck = np.full(sides.shape, 0.5)
        luck[1, poses.limb("head")] = 0.05
        told = try_poses.answers(doubts, sides, 0.1, luck)
        self.assertEqual({(int(beat), list(poses.LIMBS)[k]): told[beat, k] for beat, k in np.argwhere(told)}, {(0, "trunk"): 1, (1, "head"): -1})

    def test_what_her_own_body_hides_is_not_marked(self):
        there = poses.joints(self.her.clip("Dancing01_Loop"), slice(0, 1)) * [-1, 1, -1] + [0, 0, 4]
        hand = poses.AT["L Hand"]
        self.assertFalse(try_poses.hidden(there, np.array([0, 1, 0])).any())
        behind = there.copy()
        behind[0, hand] = (there[0, poses.AT["Neck"]] + there[0, poses.AT["L Thigh"]]) / 2 + [0, 0, 0.3]
        self.assertEqual(np.argwhere(try_poses.hidden(behind, np.array([0, 1, 0]))).tolist(), [[0, hand]])
        self.assertTrue(try_poses.hidden(there * [1, 1, -1] + [0, 0, 8], np.array([0, 1, 0]))[0, poses.AT["Nose"]], "her nose, as she looks away")

    def test_who_forgets_a_file_is_told(self):
        done = self.run_it("nothing.json", "Sunna.character", "out", "R.motion")
        self.assertEqual(done.returncode, 1)
        self.assertIn("nothing.json", done.stderr)
        self.assertNotIn("Traceback", done.stderr)
        self.assertNotEqual(self.run_it().returncode, 0)


if __name__ == "__main__":
    unittest.main()
