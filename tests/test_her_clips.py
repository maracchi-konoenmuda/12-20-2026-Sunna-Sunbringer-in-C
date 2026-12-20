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

    def film(self, called, seconds):
        names = [f"{called}{i}.txt" for i in range(round(seconds * 240))]
        self.names = getattr(self, "names", []) + names
        return "".join(f"report {name}\nwait {1 / 240:.6f}\n" for name in names)


if __name__ == "__main__":
    unittest.main()
