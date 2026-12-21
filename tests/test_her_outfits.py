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
        """Runs the script for each outfit, with {change} for the keys that change from the default one into it, and {back} for those that change back."""
        for file in FOLDER.glob("*.character"):
            outfits = sorted(FOLDER.glob(f"{file.stem}.*.outfit"))
            for number, outfit in enumerate(outfits, 1):
                keys = script.replace("{change}", "press V\n" * number).replace("{back}", "press V\n" * (len(outfits) + 1 - number))
                (self.folder / "script.txt").write_text("resize 480 360\n" + keys, encoding="utf-8")
                done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--character", file.stem], cwd=self.folder,
                                      capture_output=True, text=True, encoding="utf-8", timeout=120)
                self.assertEqual((done.returncode, done.stderr), (0, ""))
                yield outfit.name.split(".")[-2].replace("-", " ")

    def bones_on_the_way(self):
        """For each outfit the bones that it has and all those have that are changed through to get there. What one of them lacks, such as the tie, is
        where the clip has it after that, also in the midst of a passage."""
        there, common = {}, None
        for outfit in self.each("report default.txt\n{change}report worn.txt\n"):
            for name in ("default.txt", "worn.txt"):
                bones = self.places(self.report(name)).keys()
                common = bones if common is None else common & bones
            there[outfit] = common
        return there

    @staticmethod
    def places(report, start="bone "):
        return {k: [float(x) for x in v.split()] for k, v in report.items() if k.startswith(start)}

    def film(self, called, seconds):
        self.names = [f"{called}{i}.txt" for i in range(round(seconds * 120))]
        return "".join(f"report {name}\nwait {1 / 120:.6f}\n" for name in self.names)

    def test_every_clip_that_can_be_played_has_her_as_in_the_default_outfit(self):
        """Each is picked in turn, and changed into the outfit in the midst of it. Her body, face and hair are where they were; and her shoulders go with
        her arms: of what a clip keys nothing is lost only because the default outfit has no use for it. But in the clips that an outfit has of its own
        instead, as its list says, her body is otherwise too. And what only an outfit with clips of its own has is keyed in each clip but those of
        which its list says that nothing moves it."""
        def rows():
            return [(int(k[4:]), *v.split(" | ")[1:]) for k, v in self.report("list.txt").items() if k.startswith("row ") and v.count(" | ") == 3]

        instead, left_out = {}, {}
        for outfit in self.each("{change}press L\ntype _\nreport list.txt\n"):
            clips = [(row, name) for row, _, name, why in rows() if not why]
            instead[outfit] = {name.split("_Ani_")[1] for _, _, name, why in rows() if "played instead" in why}
            about = {int(k[10:]): v for k, v in self.report("list.txt").items() if k.startswith("about row ")}
            left_out[outfit] = {name for row, _, name, why in rows() if f"what only {outfit}" in about.get(row, "") or f"In {outfit} nothing" in about.get(row, "")}
        self.assertGreater(len(clips), 150)
        script, at = "press L\ntype _\n", 1
        for number, (row, _) in enumerate(clips):
            script += "press Down\n" * (row - at) + f"press Enter\nwait 0.6\nreport a{number}.txt\n{{change}}report b{number}.txt\n{{back}}"
            at = row
        # The key that changes writes no letter once a clip has been picked.
        both = self.bones_on_the_way()
        for outfit in self.each(script):
            for number, (_, name) in enumerate(clips):
                with self.subTest(outfit=outfit, clip=name):
                    default, worn = self.report(f"a{number}.txt"), self.report(f"b{number}.txt")
                    self.assertEqual((default["outfit"], worn["outfit"]), ("Default", outfit))
                    self.assertEqual([default[k] for k in ("clip", "moment", "expression", "facing")], [worn[k] for k in ("clip", "moment", "expression", "facing")])
                    what = name.split("_Ani_")[1]
                    there, own = self.places(worn), what in instead[outfit]
                    keyed = any(bone and f"bone {bone}" not in default for bone in worn["keyed"].split(", "))
                    self.assertEqual(keyed, bool(instead[outfit]) and worn["clip"] not in left_out[outfit])
                    # What swings need not hang alike: a tie does in one outfit that is keyed in the other, where a clip moves only its end and this one has none.
                    swings = {f"bone {bone}" for bone in f"{default['swings']}, {worn['swings']}".split(", ")}
                    apart = {bone: math.dist(place, there[bone]) for bone, place in self.places(default).items()
                             if bone in both[outfit] and bone not in swings}
                    self.assertGreater(len(apart), 150)
                    if own:
                        self.assertGreater(max(apart.values()), 0.02)
                        continue
                    for bone, far in apart.items():
                        self.assertLess(far, 0.004, bone)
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
        both = self.bones_on_the_way()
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
                    for bone in both[outfit]:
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
