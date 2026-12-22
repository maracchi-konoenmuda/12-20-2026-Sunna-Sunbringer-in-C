"""All the clips of those who were taken out of the game: that each can be played, and passes into another without a jump. Only who has
them can run these."""

import math
import subprocess
import unittest

from hidden_run import ROOT, VIEWER, HiddenRun

FILES = sorted((ROOT / "assets" / "characters").glob("*.character"))


@unittest.skipUnless(FILES, "there is no game data here")
class HerClips(HiddenRun):
    def after(self, script, character):
        """Her report after a script; it may write others."""
        (self.folder / "script.txt").write_text(f"resize 480 360\n{script}report now.txt\n", encoding="utf-8")
        done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--character", character], cwd=self.folder,
                              capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return self.report("now.txt")

    def rows(self, character):
        """The list with all its groups open: for each clip its row, its plain name, the game's, and why it cannot be played."""
        rows = [v.split(" | ") for k, v in self.after("press L\ntype _\n", character).items() if k.startswith("row ")]
        return [(number, *row[1:]) for number, row in enumerate(rows) if len(row) == 4]  # the others are headings

    def test_her_happy_face_with_eyes_shut_is_on_key_j_and_keeps_them_shut(self):
        """The face the owner chose (docs/adr/0002): her happy face with both wink shapes shut, after her seven faces. Her eyes stay shut
        while she stands, also through her blinks, and the face comes off again with J."""
        for file in FILES:
            worn = self.after("press J\nwait 1\n" + "".join(f"report shut {i}.txt\nwait 0.25\n" for i in range(16)), file.stem)
            self.assertTrue(worn["button Face, with any clip - Happy, eyes shut"].endswith(", key J, on"))
            self.assertTrue(worn["button Face, with any clip - Thinking"].endswith(", key P, off"))
            for i in range(16):
                report = self.report(f"shut {i}.txt")
                for side in "LR":
                    self.assertGreater(float(report[f"shape Summer_Face Fac_Eye_{side}_Wink"]), 0.99, f"shut {i}")
                self.assertLess(float(report["shape Summer_Face Fac_Eye_Close"]), 0.01, f"shut {i}")
            off = self.after("press J\nwait 1\npress J\nwait 1\n", file.stem)
            self.assertEqual(off["expression"], "that of the clip")
            self.assertLess(float(off["shape Summer_Face Fac_Eye_L_Wink"]), 0.01)

    def test_each_is_listed_and_either_plays_or_says_why_not(self):
        """Each is picked in turn, with the keys, 0.6 s after the one before: often while that one is still passing into its clip."""
        for file in FILES:
            rows = self.rows(file.stem)
            self.assertEqual(self.report("now.txt")["found"], f"{len(rows)} of {len(rows)}")
            script, at = "press L\ntype _\n", 1
            for number, _, _, why in rows:
                script += "press Down\n" * (number - at) + f"press Enter\nreport picked {number}.txt\nwait 0.6\nreport later {number}.txt\n"
                at = number
            self.after(script, file.stem)
            before = None
            for number, plain, name, why in rows:
                with self.subTest(clip=name, plain=plain):
                    picked, later = self.report(f"picked {number}.txt"), self.report(f"later {number}.txt")
                    self.assertTrue(plain)
                    if why:
                        self.assertEqual(picked["expression"], before["expression"], "it was to do nothing")
                    else:
                        self.assertIn(name, (picked["clip"], picked["expression"]))
                    before = later
                    for report in (picked, later):
                        low, high = report["fills"].split(" to ")
                        self.assertLess(math.dist([float(x) for x in low.split()], [float(x) for x in high.split()]), 4)

    def test_each_turns_to_the_camera_when_asked(self):
        """Seen from both sides, 60 degrees round, her head comes nearer to facing the camera by a quarter of the way or more. By the
        game's settings her neck takes 0.3 of it and her head as much of the rest, both less the further it is."""
        def facing(report):
            """How many degrees her head faces past the camera, seen from above: from the bone of her head to between her eyes."""
            head, left, right, camera = ([float(x) for x in report[what].split()] for what in ("bone Bip001 Head", "bone Skn_L_Eye", "bone Skn_R_Eye", "camera"))
            to_face, to_camera = (math.atan2(at[0] - head[0], at[2] - head[2]) for at in ([(a + b) / 2 for a, b in zip(left, right)], camera))
            return abs(math.degrees(math.remainder(to_face - to_camera, math.tau)))
        for file in FILES:
            for sideways in (-120, 120):
                with self.subTest(character=file.stem, sideways=sideways):
                    looks = self.after(f"drag {sideways} 0\npress G\nwait 2\n", file.stem)
                    self.assertEqual(looks["looks at the camera"], "yes")
                    self.assertTrue(looks["button Look at camera"].endswith(", key G, on"))
                    away = self.after(f"drag {sideways} 0\nwait 2\n", file.stem)
                    self.assertGreater(facing(away), 45)
                    self.assertLess(facing(looks), 0.75 * facing(away))

    def test_no_bone_of_what_is_seen_jumps(self):
        """Into both dances and all moods, half way through a passage into another, and through a whole mood; at 240 pictures a second
        no part of her reaches further or less far than before by more than 2.5 cm, which would be 6 m/s."""
        for file in FILES:
            script = "press 1\nwait 2\n" + self.film("a", 0.05) + "press 4\n" + self.film("b", 0.1) + "press 2\n" + self.film("c", 0.15) + \
                "press 5\n" + self.film("d", 10.6) + "press T\n" + self.film("e", 0.3)
            self.after(script, file.stem)
            before = None
            for name in self.names:
                report = self.report(name)
                parts = {k: [float(x) for x in v.replace(" to ", " ").split()] for k, v in report.items() if k.startswith("part ")}
                for part, box in parts.items():
                    if before:
                        self.assertLess(max(abs(a - b) for a, b in zip(box, before[part])), 0.025, f"{file.stem} {name} {part}")
                before = parts

    def test_the_camera_stays_outside_however_she_moves(self):
        """As near as the wheel brings it, from twelve sides and from above and below, all through both dances: it is nowhere nearer to a
        bone than it may come to what is round that."""
        for file in FILES:
            script, names = "", []
            for dance in "12":
                script += f"press 0\nwait 1\npress {dance}\nwait 1\n"
                for i in range(120):
                    names.append(f"near {dance} {i}.txt")
                    script += f"press F{i % 4 + 1}\nwait 0.7\ndrag {i * 60} {(i // 4 % 5 - 1) * 40}\nscroll 200\nwait {i % 7 / 10}\nreport {names[-1]}\n"
            self.after(script, file.stem)
            for name in names:
                report = self.report(name)
                camera, at = ([float(x) for x in report[what].split()] for what in ("camera", "camera looks at"))
                nearest = min((math.dist(camera, [float(x) for x in about.split()]), bone) for bone, about in report.items()
                              if bone.startswith("bone ") and "Weapon" not in bone)  # those may have nothing on them that is seen
                self.assertGreater(nearest[0], 0.05, f"{file.stem} {name} {nearest[1]}")
                self.assertGreater(camera[1], 0.04)
                self.assertLess(math.dist(camera, at), 1.5, f"{file.stem} {name}")

    def film(self, called, seconds):
        names = [f"{called}{i}.txt" for i in range(round(seconds * 240))]
        self.names = getattr(self, "names", []) + names
        return "".join(f"report {name}\nwait {1 / 240:.6f}\n" for name in names)


if __name__ == "__main__":
    unittest.main()
