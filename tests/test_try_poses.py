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
import movement  # noqa: E402
import poses  # noqa: E402
import try_poses  # noqa: E402


class Trials(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(prefix="sunna try poses ")
        cls.addClassCleanup(folder.cleanup)
        cls.folder = pathlib.Path(folder.name)
        (cls.folder / "Sunna.character").write_bytes(made_up_dance.figure())
        (cls.folder / "studio.json").write_text(json.dumps(STUDIO), encoding="utf-8")
        cls.her = movement.Figure(cls.folder / "Sunna.character")
        cls.her.clip("Dancing01_Loop").write(cls.folder / "R.motion")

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
        self.assertEqual(found.fits[:, k].tolist(), [True, False, False], "one of both answers is right")
        self.assertFalse(found.across.any())
        self.assertAlmostEqual(float(found.joints[0, tip]), float(np.linalg.norm(wrong[0, tip] - there[0, tip])), places=6)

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
