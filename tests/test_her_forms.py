"""Sunbringer's forms: how the game has her and Lindverne change into one another, and what is Campus Lead's own. Only who has them can run these."""

import math
import subprocess
import sys
import unittest

from hidden_run import ROOT, VIEWER, HiddenRun
from those_here import FILES, OWN, of_the_body

sys.path.insert(0, str(ROOT / "tools"))
import measure_driving as measured  # noqa: E402


class InHerRoom(HiddenRun):
    def after(self, script):
        (self.folder / "script.txt").write_text(f"resize 480 360\npress H\n{script}report now.txt\n", encoding="utf-8")
        done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--character", "Sunbringer"], cwd=self.folder, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return self.report("now.txt")


@unittest.skipUnless((OWN / "Sunbringer.Lindverne.form").exists(), "there is no game data of Sunbringer's form here")
class HerForms(InHerRoom):
    # By which clip each comes, and when whoever leaves is gone, in seconds.
    CHANGES = {"Lindverne": ("UI_EtoS2", "Sunbringer", 0.917), "Sunbringer": ("UI_S2toD", "Lindverne", 0.65)}
    TO = {"Lindverne": "press F5\n", "Sunbringer": "hold Shift\npress F5\nlet go Shift\n"}  # from the other of the two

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


@unittest.skipUnless((OWN / "Sunbringer.Campus-Lead.form").exists(), "there is no game data of Campus Lead here")
class CampusLead(InHerRoom):
    ROUND = ["Lindverne", "Campus Lead", "Sunbringer"]  # the game numbers the sizes of their figures 03, 02 and 01: that is Sunbringer, then these two
    BACK = "hold Shift\npress F5\nlet go Shift\n"
    # The clips of the menus in which the game has her weapon in the room. In all others it is under the floor; and her figure in town, which her moods are played on too, has none.
    ARMED = {"Default": {"Gacha_Start", "Gacha_Loop", "Gacha_Loop_02", "UI_CharSel_Loop_02", "UI_CharSel_Loop_03", "UI_MainPage_01"}}
    ARMED["Moonlit"] = ARMED["Default"] - {"UI_MainPage_01"}

    def test_they_go_round_by_their_size_and_with_shift_the_other_way(self):
        for outfit, wear in (("Default", ""), ("Moonlit", "press V\n")):
            for keys, order in (("press F5\n", self.ROUND), (self.BACK, [*self.ROUND[1::-1], self.ROUND[2]])):
                self.after(wear + "".join(f"{keys}report {i}.txt\nwait 4\n" for i in range(3)))
                self.assertEqual([(self.report(f"{i}.txt")["character"], self.report(f"{i}.txt")["outfit"]) for i in range(3)], [(form, outfit) for form in order])

    def test_into_her_and_out_of_her_the_other_is_there_at_once_where_she_stood(self):
        """No clip of the game turns another into her alone, or her into another."""
        for file in FILES:
            if file.stem != "Sunna":
                self.assertNotIn("Campus Lead", {clip["becomes"] for clip in measured.Data(file).clips}, file.stem)
            if file.stem == "Campus-Lead":
                self.assertEqual({clip["becomes"] for clip in measured.Data(file).clips}, {""})
        for begin, keys, comes in (("press F5\nwait 5\n", "press F5\n", "Campus Lead"), ("", self.BACK, "Campus Lead"), (self.BACK, "press F5\n", "Sunbringer"), (self.BACK, self.BACK, "Lindverne")):
            with self.subTest(begin=begin, comes=comes):
                before = self.after(f"{begin}hold D\nwait 1\nlet go D\nwait 4\n")
                now = self.after(f"{begin}hold D\nwait 1\nlet go D\nwait 4\n{keys}")
                self.assertEqual((now["character"], now["facing"], now["place"]), (comes, before["facing"], before["place"]))
                self.assertNotIn("leaving", now)
                self.assertTrue(now["clip"].endswith("_MC_Idle_Loop"), now["clip"])
                self.assertGreater(of_the_body(now, "Pelvis")[1], 0.6)

    def test_her_weapon_is_seen_in_the_clips_that_have_it_in_the_room_and_in_no_other(self):
        """Each clip in turn, in both outfits, once she has passed into it. Where it is seen it is with her."""
        for outfit, wear in (("Default", ""), ("Moonlit", "press V\n")):
            open_list = f"{self.BACK}{wear}press L\ntype _\n"
            rows = [about.split(" | ") for row, about in self.after(open_list).items() if row.startswith("row ")]
            clips = [(number, row[2]) for number, row in enumerate(rows) if len(row) == 4 and not row[3]]
            self.assertGreater(len(clips), 115)
            script, at = open_list, 1
            for number, _ in clips:
                script += "press Down\n" * (number - at) + f"press Enter\nwait 0.5\nreport {number}.txt\n"
                at = number
            self.after(script)
            armed = set()
            for number, name in clips:
                report = self.report(f"{number}.txt")
                self.assertIn("CampusLead_Weapon", report["shown parts"] + report["hidden parts"], name)
                if "CampusLead_Weapon" in report["shown parts"]:
                    self.assertEqual(report["clip"], name)
                    armed.add(name.split("_Ani_")[1])
                    low, high = ([float(x) for x in corner.split()] for corner in report["part CampusLead_Weapon fills"].split(" to "))
                    self.assertGreater(low[1], -0.06, name)
                    self.assertGreater(math.dist(low, high), 0.8, name)
                    self.assertLess(math.dist([(a + b) / 2 for a, b in zip(low, high)], of_the_body(report, "Pelvis")), 1.5, name)
            self.assertEqual(armed, self.ARMED[outfit], outfit)


if __name__ == "__main__":
    unittest.main()
