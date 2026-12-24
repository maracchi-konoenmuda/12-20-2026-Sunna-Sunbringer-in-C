"""All the clips of those who were taken out of the game: that each can be played, and passes into another without a jump. Only who has
them can run these."""

import math
import re
import subprocess
import unittest

from hidden_run import VIEWER, HiddenRun
from those_here import ASSETS, FILES, of_the_body

# Clips of the game's own in which somebody is not whole all the time: Lindverne waits under the ground at the beginning and the end of this one, with her head metres away from her.
NOT_WHOLE = "Lindverne_Ani_SL_Attack_Execute_03", "Lindverne_Ani_SL_Attack_Execute_03_End"


@unittest.skipUnless(FILES, "there is no game data here")
class HerClips(HiddenRun):
    def after(self, script, character):
        """Her report after a script; it may write others."""
        (self.folder / "script.txt").write_text(f"resize 480 360\n{script}report now.txt\n", encoding="utf-8")
        done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--assets", ASSETS, "--character", character], cwd=self.folder,
                              capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return self.report("now.txt")

    def rows(self, character):
        """The list with all its groups open: for each clip its row, its plain name, the game's, and why it cannot be played."""
        rows = [v.split(" | ") for k, v in self.after("press L\ntype _\n", character).items() if k.startswith("row ")]
        return [(number, *row[1:]) for number, row in enumerate(rows) if len(row) == 4]  # the others are headings

    def test_no_two_buttons_and_no_two_clips_are_called_alike(self):
        """The game has some clips twice, one of them with next to nothing in it: such a one is no clip of its own."""
        for file in FILES:
            rows = [(plain, name) for _, plain, name, _ in self.rows(file.stem)]
            self.assertEqual(len(rows), len(set(rows)), file.stem)
            text = (self.folder / "now.txt").read_text(encoding="utf-8")
            buttons = [line.split(": ")[0] for line in text.splitlines() if line.startswith("button ")]
            self.assertGreater(len(buttons), 25)
            self.assertEqual(len(buttons), len(set(buttons)), file.stem)

    def test_her_happy_face_with_eyes_shut_is_on_key_j_and_keeps_them_shut(self):
        """The face the owner chose (docs/adr/0002): her happy face with both wink shapes shut, after her seven faces. Her eyes stay shut
        while she stands, also through her blinks, and the face comes off again with J. What else her happy face does with her lids stays as it is. Lindverne's lids are
        those of her own Happy mood, which has the wink shapes at nine tenths (test_her_forms.py)."""
        for file in FILES:
            self.after("press T\nwait 1\n" + "".join(f"report happy {i}.txt\nwait 0.25\n" for i in range(4)), file.stem)
            lids = min(self.of_her_face(self.report(f"happy {i}.txt"), "Fac_Eye_Close") for i in range(4))  # not in a blink
            if file.stem == "Sunna":
                self.assertEqual(lids, 0)
            worn = self.after("press J\nwait 1\n" + "".join(f"report shut {i}.txt\nwait 0.25\n" for i in range(16)), file.stem)
            self.assertTrue(worn["button Face, with any clip - Happy, eyes shut"].endswith(", key J, on"))
            self.assertTrue(worn["button Face, with any clip - Thinking"].endswith(", key P, off"))
            for i in range(16):
                report = self.report(f"shut {i}.txt")
                for side in "LR":
                    self.assertGreater(self.of_her_face(report, f"Fac_Eye_{side}_Wink"), 0.9 if file.stem == "Lindverne" else 0.99, f"shut {i}")
                self.assertLess(self.of_her_face(report, "Fac_Eye_Close"), lids + 0.01, f"shut {i}")
            off = self.after("press J\nwait 1\npress J\nwait 1\n", file.stem)
            self.assertEqual(off["expression"], "that of the clip")
            self.assertLess(self.of_her_face(off, "Fac_Eye_L_Wink"), 0.01)

    def test_a_face_without_a_clip_to_go_by_is_gone_within_a_fifth_of_a_second(self):
        """Thinking, as her idle face comes with Y. The clip after a face is the same face as it blinks, and Sunbringer's and Lindverne's thinking one has no blink in it: it
        is not for all that a clip that the face goes by. A little over a fifth of a second after Y her face is as if Thinking had never been on."""
        for file in FILES:
            faces = []
            for script in ("press P\nwait 1.2\npress Y\nwait 0.22\n", "press Y\nwait 1.42\n"):
                report = self.after(script, file.stem)
                self.assertTrue(report["expression"].endswith("_Facial_Idle"), file.stem)
                faces.append({name: float(value) for name, value in report.items() if name.startswith("shape ")})
            self.assertGreater(len(faces[0]), 40)
            self.assertEqual({name for name, value in faces[0].items() if abs(value - faces[1][name]) > 0.001}, set(), file.stem)

    def of_her_face(self, report, shape):
        """How far a shape is there, on the one part that is a face."""
        value, = (float(about) for name, about in report.items() if name.startswith("shape ") and name.endswith(f"_Face {shape}"))
        return value

    def test_each_is_listed_and_either_plays_or_says_why_not(self):
        """Each is picked in turn, with the keys, 0.6 s after the one before: often while that one is still passing into its clip. She is never
        larger than she can be; her hammer can, in one of the clips of a fight, and the weapons of Sunbringer and her forms, which they throw; and so can the cat in her own model, which stands elsewhere besides: of that it is held that it is seen where
        the viewer says so. In the attacks of Sunbringer and her forms that show two of them, there are moments in which none of the one is seen."""
        for file in FILES:
            rows = self.rows(file.stem)
            self.assertEqual(self.report("now.txt")["found"], f"{len(rows)} of {len(rows)}")
            script, at = "press L\ntype _\n", 1
            for number, _, _, why in rows:
                script += "press Down\n" * (number - at) + f"press Enter\nreport picked {number}.txt\nwait 0.6\nreport later {number}.txt\n"
                at = number
            self.after(script, file.stem)
            before, comes_from = None, ""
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
                        comes_from, was = report["clip"], comes_from
                        if any(clip.endswith(NOT_WHOLE) for clip in (comes_from, was)):
                            continue
                        ends = [value.split(" to ") for what, value in report.items() if what.startswith("part ") and "_Weapon" not in what and "_FX" not in what]
                        if not ends and any(re.search("_Ani_(Attack_ExSp_|P[12]SwitchToP|SwitchIn_Attack)", clip) for clip in (comes_from, was)) and file.stem != "Sunna":
                            continue
                        low, high = ([limit(float(end[side].split()[axis]) for end in ends) for axis in range(3)] for side, limit in enumerate((min, max)))
                        self.assertLess(math.dist(low, high), 4)
                        self.assertTrue(report["cat"] == "in their own model" or not any("_FX" in what for what in report if what.startswith("part ")))

    def test_each_turns_to_the_camera_when_asked(self):
        """Seen from both sides, 60 degrees round, her head comes nearer to facing the camera by a quarter of the way or more. By the
        game's settings her neck takes 0.3 of it and her head as much of the rest, both less the further it is."""
        def facing(report):
            """How many degrees her head faces past the camera, seen from above: from the bone of her head to between her eyes."""
            eyes = [next(f"bone Skn_{whose}{side}_Eye" for whose in ("", "Wis_", "Cpl_") if f"bone Skn_{whose}{side}_Eye" in report) for side in "LR"]
            head, (left, right, camera) = of_the_body(report, "Head"), ([float(x) for x in report[what].split()] for what in (*eyes, "camera"))
            to_face, to_camera = (math.atan2(at[0] - head[0], at[2] - head[2]) for at in ([(a + b) / 2 for a, b in zip(left, right)], camera))
            return abs(math.degrees(math.remainder(to_face - to_camera, math.tau)))
        for file in FILES:
            for sideways in (-120, 120):
                with self.subTest(character=file.stem, sideways=sideways):
                    looks = self.after(f"drag {sideways} 0\npress G\nwait 2\n", file.stem)
                    self.assertEqual(looks["looks at the camera"], "yes")
                    self.assertTrue(looks["button Look at camera"].endswith(", key G, on"))
                    away = self.after(f"drag {sideways} 0\nwait 2\n", file.stem)
                    self.assertGreater(facing(away), 35 if file.stem == "Campus-Lead" else 45)  # as she stands her head is turned by 20 to 27 degrees already
                    self.assertLess(facing(looks), 0.75 * facing(away))

    def test_one_for_another_outfit_says_to_wear_that_only_if_it_is_there(self):
        for file in FILES:
            there = {outfit.stem.split(".")[1].replace("-", " ") for outfit in file.parent.glob(f"{file.stem}.*.outfit")}
            for _, _, name, why in self.rows(file.stem):
                if made_for := re.match("It is made for the (.+) outfit", why):
                    self.assertEqual("wear that" in why, made_for[1] in there, f"{name}: {why}")

    def test_no_bone_of_what_is_seen_jumps(self):
        """Into both dances, if she has them, and two moods, half way through a passage into another, and through a whole mood; at 240 pictures a second
        no part of her reaches further or less far than before by more than 2.5 cm, which would be 6 m/s."""
        for file in FILES:
            self.names = []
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
        """As near as the wheel brings it, from twelve sides and from above and below, all through two of their dances, or for who has fewer through moods in
        their place: it is nowhere nearer to a bone than it may come to what is round that."""
        for file in FILES:
            script, names = "", []
            buttons = self.after("", file.stem).items()
            dances = "".join(key for key in "12" if any(name.startswith("button Dance - ") and f", key {key}," in about for name, about in buttons))
            for dance in (dances + "34")[:2]:
                script += f"press 0\nwait 1\npress {dance}\nwait 1\n"
                hold = "" if dance in dances else f"hold {dance}\n"
                for i in range(120):
                    names.append(f"near {dance} {i}.txt")
                    script += f"press F{i % 4 + 1}\n{hold}wait 0.7\ndrag {i * 60} {(i // 4 % 5 - 1) * 40}\nscroll 200\nwait {i % 7 / 10}\nreport {names[-1]}\n"
                script += "let go\n"
            self.after(script, file.stem)
            for name in names:
                report = self.report(name)
                self.assertNotIn("_Idle_Loop", report["clip"], f"{file.stem} {name}: she is to do something meanwhile")
                camera, at = ([float(x) for x in report[what].split()] for what in ("camera", "camera looks at"))
                nearest = min((math.dist(camera, [float(x) for x in about.split()]), bone) for bone, about in report.items()
                              if bone.startswith("bone ") and "Weapon" not in bone and "_Wp_" not in bone)  # those may have nothing on them that is seen
                self.assertGreater(nearest[0], 0.05, f"{file.stem} {name} {nearest[1]}")
                self.assertGreater(camera[1], 0.04)
                self.assertLess(math.dist(camera, at), 1.5, f"{file.stem} {name}")

    def film(self, called, seconds):
        names = [f"{called}{i}.txt" for i in range(round(seconds * 240))]
        self.names = getattr(self, "names", []) + names
        return "".join(f"report {name}\nwait {1 / 240:.6f}\n" for name in names)


if __name__ == "__main__":
    unittest.main()
