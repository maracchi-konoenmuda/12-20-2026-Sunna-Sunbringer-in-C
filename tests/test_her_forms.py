"""Sunbringer's form Lindverne, as the game has the two of them change into one another. Only who has them can run these."""

import math
import subprocess
import sys
import unittest

from hidden_run import ROOT, VIEWER, HiddenRun
from those_here import FILES, OWN, of_the_body

sys.path.insert(0, str(ROOT / "tools"))
import measure_driving as measured  # noqa: E402


@unittest.skipUnless((OWN / "Sunbringer.Lindverne.form").exists(), "there is no game data of Sunbringer's form here")
class HerForms(HiddenRun):
    # By which clip each comes, and when whoever leaves is gone, in seconds.
    CHANGES = {"Lindverne": ("UI_EtoS2", "Sunbringer", 0.917), "Sunbringer": ("UI_S2toD", "Lindverne", 0.65)}
    TO = {"Lindverne": "press F5\n", "Sunbringer": "hold Shift\npress F5\nlet go Shift\n"}  # from the other of the two

    def after(self, script):
        (self.folder / "script.txt").write_text(f"resize 480 360\npress H\n{script}report now.txt\n", encoding="utf-8")
        done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--character", "Sunbringer"], cwd=self.folder, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return self.report("now.txt")

    def test_whoever_leaves_is_gone_once_the_clip_has_her_under_the_ground(self):
        """That is after the last frame that has her hips above it: they stay under it from then on, and were above it all the time before."""
        for comes, (clip, leaves, gone) in self.CHANGES.items():
            data = measured.Data(next(file for file in FILES if file.stem == leaves))
            hers, = [c for c in data.clips if c["becomes"]]
            self.assertEqual((hers["name"].split("_Ani_")[1], hers["becomes"], round(hers["gone_at"], 3)), (clip, comes, gone))
            hips = data.bones[data.legs[0][0]][1]
            for pose in range(hers["frames"]):
                high = measured.places(data, hers, pose, [hips])[hips][1]
                self.assertEqual(high > 0, pose / hers["rate"] < gone + 0.001, f"{clip}, frame {pose}: {high}")

    def test_each_comes_by_the_clip_that_brings_her_and_the_other_is_gone(self):
        """In both outfits. She comes from under the ground, and once she stands she is where the other stood, the same way round. From a second after it began, when she is
        out of the ground, nothing of her body goes further than 12 cm in a 60th of a second: she whirls on, and passes into standing without a jump."""
        for outfit, wear in (("Default", ""), ("Moonlit", "press V\n")):
            for comes, (clip, leaves, gone) in self.CHANGES.items():
                with self.subTest(outfit=outfit, comes=comes):
                    script = wear + ("press F5\nwait 5\n" if leaves == "Lindverne" else "wait 1\n")
                    before = self.after(script)
                    self.after(script + self.TO[comes] + "".join(f"report {i}.txt\nwait 0.0166667\n" for i in range(240)) + "wait 1\n")
                    film, end = [self.report(f"{i}.txt") for i in range(240)], self.report("now.txt")
                    self.assertEqual({(report["character"], report["outfit"]) for report in film}, {(comes, outfit)})
                    for report in film:
                        seconds = float(report["moment"].split()[0])
                        if report["clip"].endswith(clip):
                            self.assertEqual("leaving" in report, seconds < gone - 0.0005, seconds)
                        else:
                            self.assertNotIn("leaving", report)
                        if "leaving" in report:
                            self.assertEqual((report["leaving"], report["she leaves by"].split("_Ani_")[1]), (f"{leaves} in {outfit}", clip))
                    self.assertTrue(film[0]["clip"].endswith(clip))
                    self.assertLess(of_the_body(film[0], "Pelvis")[1], -0.5)
                    self.assertGreater(min(of_the_body(report, "Pelvis")[1] for report in film[60:]), 0.5)
                    self.assertTrue(end["clip"].endswith("MC_Idle_Loop"))
                    (ax, _, az), (bx, _, bz) = of_the_body(before, "Pelvis"), of_the_body(end, "Pelvis")
                    self.assertLess(math.hypot(ax - bx, az - bz), 0.06)
                    self.assertEqual(before["facing"], end["facing"])
                    furthest = max((math.dist(*([float(x) for x in report[bone].split()] for report in (a, b))), bone, b["moment"])
                                   for a, b in zip(film[60:], film[61:]) for bone in a if bone.startswith("bone Bip") and "Prop" not in bone)
                    self.assertLess(furthest[0], 0.12, furthest)

    def test_from_a_mood_nobody_jumps_as_the_change_begins(self):
        """Whoever leaves passes into the clip from where the mood has her."""
        for begin, key, comes in (("", "3", "Lindverne"), ("press F5\nwait 5\n", "3", "Sunbringer")):
            script = f"{begin}press {key}\nwait 1.4\n"
            before, first = self.after(script), self.after(script + self.TO[comes])
            for bone in (name for name in before if name.startswith("bone ")):
                here, there = [float(x) for x in before[bone].split()], [float(x) for x in first[f"her {bone}"].split()]
                self.assertLess(math.dist(here, there), 0.001, bone)

    def test_driven_she_goes_on_at_the_other_s_own_pace(self):
        for pace, speeds in (("hold Ctrl\n", (1.03, 1.10)), ("", (5.18, 4.50)), ("hold Shift\n", (7.00, 6.63))):
            before = self.after(f"{pace}hold S\nwait 3\nreport a.txt\nwait 1\nreport b.txt\npress F5\nreport c.txt\nwait 1\nreport d.txt\nwait 1\n")
            self.assertEqual((before["character"], before["driven"], self.report("c.txt")["clip"] == self.report("d.txt")["clip"]), ("Lindverne", "yes", True))
            self.assertNotIn("leaving", self.report("c.txt"))
            for names, wanted in ((("a.txt", "b.txt"), speeds[0]), (("d.txt", "now.txt"), speeds[1])):
                self.assertAlmostEqual(math.dist(*([float(x) for x in self.report(name)["place"].split()] for name in names)), wanted, delta=0.03 * wanted, msg=pace)


if __name__ == "__main__":
    unittest.main()
