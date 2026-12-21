"""The outfits of those who were taken out of the game: that in each they do just what they do in the default one, that it is whole, and that nothing
flies off as they change. Only who has them can run these."""

import math
import subprocess
import unittest

from hidden_run import ROOT, VIEWER, HiddenRun

FOLDER = ROOT / "assets" / "characters"
OUTFITS = sorted(FOLDER.glob("*.outfit"))


@unittest.skipUnless(OUTFITS, "there is no game data here")
class HerOutfits(HiddenRun):
    def each(self, script):
        """Runs the script for each outfit, with {change} for the keys that change from the default one into it."""
        for file in FOLDER.glob("*.character"):
            for number, outfit in enumerate(sorted(FOLDER.glob(f"{file.stem}.*.outfit")), 1):
                (self.folder / "script.txt").write_text("resize 480 360\n" + script.replace("{change}", "press V\n" * number), encoding="utf-8")
                done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--character", file.stem], cwd=self.folder,
                                      capture_output=True, text=True, encoding="utf-8", timeout=120)
                self.assertEqual((done.returncode, done.stderr), (0, ""))
                yield outfit.name.split(".")[-2].replace("-", " ")

    @staticmethod
    def places(report, start="bone "):
        return {k: [float(x) for x in v.split()] for k, v in report.items() if k.startswith(start)}

    def film(self, called, seconds):
        self.names = [f"{called}{i}.txt" for i in range(round(seconds * 120))]
        return "".join(f"report {name}\nwait {1 / 120:.6f}\n" for name in self.names)

    def test_every_clip_that_can_be_played_has_her_as_in_the_default_outfit(self):
        """Each is picked in turn, and changed into the outfit in the midst of it. Her body, face and hair are where they were; and her shoulders go with
        her arms: of what a clip keys nothing is lost only because the default outfit has no use for it."""
        def rows():
            return [(int(k[4:]), *v.split(" | ")[1:]) for k, v in self.report("list.txt").items() if k.startswith("row ") and v.count(" | ") == 3]

        for _ in self.each("press L\ntype _\nreport list.txt\n"):
            clips = [(row, name) for row, _, name, why in rows() if not why]
        self.assertGreater(len(clips), 150)
        script, at = "press L\ntype _\n", 1
        for number, (row, _) in enumerate(clips):
            script += "press Down\n" * (row - at) + f"press Enter\nwait 0.6\nreport a{number}.txt\n{{change}}report b{number}.txt\n{{back}}"
            at = row
        # The key that changes writes no letter once a clip has been picked.
        for outfit in self.each(script.replace("{back}", "press V\n" * len(OUTFITS))):
            turned = 0
            for number, (_, name) in enumerate(clips):
                with self.subTest(outfit=outfit, clip=name):
                    default, worn = self.report(f"a{number}.txt"), self.report(f"b{number}.txt")
                    self.assertEqual((default["outfit"], worn["outfit"]), ("Default", outfit))
                    self.assertEqual([default[k] for k in ("clip", "moment", "expression", "facing")], [worn[k] for k in ("clip", "moment", "expression", "facing")])
                    there = self.places(worn)
                    for bone, place in self.places(default).items():
                        if bone in there and not bone.startswith("bone Ctr_Elf") and not bone.startswith("bone Skn_Elf"):  # those swing, hidden
                            self.assertLess(math.dist(place, there[bone]), 0.004, bone)
                    self.assertEqual(self.places(default, "shape "), self.places(worn, "shape "))

    def test_her_shoulders_go_with_her_arms(self):
        """In the default outfit's skeleton, too, and keyed in most of its clips; but nothing of that outfit hangs on them, so its file has neither.
        They hang from her neck, and without their keys would stay as far from it as they were built."""
        script = "{change}press 1\nwait 0.5\n" + "".join(f"wait 0.2\nreport {i}.txt\n" for i in range(40))
        for outfit in self.each(script):
            for side in "LR":
                far = []
                for i in range(40):
                    report = self.places(self.report(f"{i}.txt"))
                    if f"bone Skn_{side}_Clavicle_B" in report:
                        far.append(math.dist(report[f"bone Skn_{side}_Clavicle_B"], report["bone Bip001 Neck"]))
                if "Summer" in self.report("0.txt")["clip"]:
                    self.assertGreater(max(far) - min(far), 0.002, f"{outfit} {side}")

    def test_driven_she_goes_on_just_the_same_wherever_she_changes(self):
        """Also in the midst of one clip mixed into the next, and of a mixing that another cuts short."""
        film = [f"{i}.txt" for i in range(16)]
        looks = [f"report {name}\nwait 0.04\n" for name in film]
        keys = "hold S\nwait 0.3\n{0}\nwait 1.6\nlet go S\nwait 0.1\n{1}\nhold W\nwait 0.03\n{2}\n" + "".join(looks[:8]) + \
            "wait 0.5\nhold Ctrl\nwait 0.35\n{3}\n" + "".join(looks[8:])
        list(self.each(keys.format("", "", "watch 0.01 cut.txt", "")))
        self.assertTrue((self.folder / "cut.txt").read_text(encoding="utf-8").strip().endswith(" 1"), "no mixing is cut short there")
        for at in range(4):
            changes = ["", "", "", ""]
            list(self.each(keys.format(*changes)))
            without = [self.places(self.report(name)) for name in film]
            changes[at] = "{change}"
            for outfit in self.each(keys.format(*changes)):
                self.assertEqual(self.report(film[-1])["outfit"], outfit)
                for name, was in zip(film, without):
                    now = self.places(self.report(name))
                    for bone in was.keys() & now.keys():
                        if "Elf" not in bone:
                            self.assertLess(math.dist(was[bone], now[bone]), 0.002, f"changed at {at}, {name}: {bone}")

    def test_in_both_dances_nothing_flies_off_as_she_changes(self):
        """Seen from her hips no bone goes further in a 120th of a second than it does later in the same dance, but for a little."""
        for dance in "12":
            for outfit in self.each(f"press {dance}\nwait 3.21\n" + "{change}" + self.film("a", 0.5) + "wait 2\n" + self.film("b", 1.5)):
                def fastest(names):
                    films = [self.places(self.report(name)) for name in names]
                    return {bone: max(math.dist(a[bone], b[bone]) for a, b in zip(films, films[1:])) for bone in films[0]}
                first = fastest([f"a{i}.txt" for i in range(60)])
                later = max(fastest([f"b{i}.txt" for i in range(180)]).values())
                for bone, far in first.items():
                    self.assertLess(far, 1.5 * later, f"{outfit}, dance {dance}: {bone}")


    def test_looked_back_at_over_a_change_she_is_just_as_she_was(self):
        """In the midst of a dance and as she is driven, into each outfit and back: her bones, face, all that swings, and each part of her."""
        lived = "press 1\nwait 1\n{0}hold S\n{1}{{change}}{2}press V\n{3}"
        film = [f"wait 0.016667\nreport live {i}.txt\n" for i in range(24)]
        script = lived.format(*("".join(film[at:at + 6]) for at in (0, 6, 12, 18)))
        script += "press Space\n" + "".join(f"report again {i}.txt\npress Comma\n" for i in reversed(range(24)))
        for outfit in self.each(script):
            worn = []
            for i in range(24):
                live, again = ({k: v for k, v in self.report(f"{name} {i}.txt").items() if k.startswith(("outfit", "clip", "moment", "place", "bone", "shape", "part", "end of", "button Outfit"))}
                               for name in ("live", "again"))
                worn.append(live["outfit"])
                self.assertEqual(live, again)
            self.assertEqual(worn[:18], ["Default"] * 12 + [outfit] * 6)
            self.assertNotEqual(worn[18], outfit)


if __name__ == "__main__":
    unittest.main()
