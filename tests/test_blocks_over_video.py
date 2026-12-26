"""tools/blocks_over_video.py: blocks in the pose of somebody made up come to lie over her in the picture and in the mirror."""

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

import numpy as np

import made_up_dance
from hidden_run import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import blocks_over_video  # noqa: E402
import marks  # noqa: E402
import movement  # noqa: E402
import poses  # noqa: E402

try:
    import cv2
except ImportError:
    cv2 = None

STUDIO = {"focal": 1000, "middle": [960, 540], "size": [1920, 1080], "height": 1.0, "pitch": 0, "roll": 0, "mirror": {"left": 1.2, "along": 0}}
GREY = 90


class Blocks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.held = tempfile.TemporaryDirectory(prefix="sunna blocks ")
        cls.folder = pathlib.Path(cls.held.name)
        cls.path = cls.folder / "Made.character"
        cls.path.write_bytes(made_up_dance.figure(clips=("MainCity_Idle_Loop", "MainCity_Walk_Loop")))
        cls.her = movement.Figure(str(cls.path))
        # She stands 3.5 m away, looks at the camera, and is 1.2 times as large as the figure: so are her lengths, but for her forearms.
        cls.there = poses.joints(cls.her.clip("Walk_Loop"), [20])[0] * 1.2 * [-1, 1, -1] + [0, 0, 3.5]
        cls.limbs = {"thigh": {"long": 0.33 * 1.2}, "shin": {"long": 0.35 * 1.2}, "forearm": {"long": 0.3}}

    @classmethod
    def tearDownClass(cls):
        cls.held.cleanup()

    def test_a_body_is_as_large_as_the_dancer_and_has_the_lengths_that_were_measured(self):
        body = blocks_over_video.body_of(self.her, self.limbs)
        long = dict(zip(poses.LIMBS, body.long.round(3)))
        self.assertEqual((long["L thigh"], long["R shin"], long["L forearm"], long["L upper arm"]), (0.396, 0.42, 0.3, 0.24))

    def test_without_the_legs_nobody_knows_how_large(self):
        with self.assertRaisesRegex(movement.Wrong, "thigh and shin"):
            blocks_over_video.body_of(self.her, {"thigh": {"long": 0.4}})

    @unittest.skipIf(cv2 is None, "OpenCV is not there")
    def test_blocks_lie_over_her_and_nowhere_else(self):
        studio, picture = poses.Studio(STUDIO), np.full((1080, 1920, 3), GREY, np.uint8)
        marked = [studio.see(self.there, mirrored) for mirrored in (False, True)]
        touched = (blocks_over_video.drawn(picture, studio, self.there, marked) != GREY).any(-1)
        for those in marked:
            for name, (a, b) in poses.LIMBS.items():
                if "thigh" in name or "shin" in name:
                    x, y = those[[poses.AT[a], poses.AT[b]]].mean(0).round().astype(int)
                    self.assertTrue(touched[y, x], name)
        columns = np.flatnonzero(touched.any(0))
        reach = [part[:, 0] for part in marked]
        near = np.any([(columns > part.min() - 60) & (columns < part.max() + 60) for part in reach], 0)
        self.assertTrue(near.all())
        only_here = (blocks_over_video.drawn(picture, studio, self.there, [marked[0], np.full_like(marked[1], np.nan)]) != GREY).any(-1)
        self.assertFalse(only_here[:, :int(reach[0].min()) - 60].any())

    @unittest.skipIf(cv2 is None, "OpenCV is not there")
    def test_from_marks_to_a_picture(self):
        folder, studio = self.folder, poses.Studio(STUDIO)
        (folder / "studio.json").write_text(json.dumps(STUDIO), encoding="utf-8")
        (folder / "cameras.json").write_text(json.dumps({"083.1": {"pushed": [0, 0, 0]}}), encoding="utf-8")
        (folder / "profiles.json").write_text(json.dumps({"Lindverne": {"limbs": {name: self.limbs[name] for name in ("thigh", "shin")}}}), encoding="utf-8")
        cv2.imwrite(str(folder / "083.1.jpg"), np.full((1080, 1920, 3), GREY, np.uint8))
        kept = marks.Marks(folder / "marks.json")
        for mirrored in (False, True):
            for joint, at in zip(poses.JOINTS, studio.see(self.there, mirrored)):
                kept.set("Lindverne", "083.1", joint, at.tolist(), mirrored)
        kept.save()
        tool = [sys.executable, str(ROOT / "tools/blocks_over_video.py"), *(str(folder / name) for name in ("marks.json", "", "profiles.json", "out")), f"Lindverne={self.path}"]
        run = subprocess.run([*tool, "083.1"], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertRegex(run.stdout, r"^Lindverne, bar 83, beat 1\.jpg: [0-3]\.\d pixels from the marks")
        self.assertTrue((folder / "out" / "Lindverne, bar 83, beat 1.jpg").is_file())


if __name__ == "__main__":
    unittest.main()
