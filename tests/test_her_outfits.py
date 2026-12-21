"""The outfits of those who were taken out of the game: that in each they do just what they do in the default one, that it is whole, and that nothing
flies off as they change. Only who has them can run these."""

import math
import struct
import subprocess
import unittest

import made_up
from hidden_run import ROOT, VIEWER, HiddenRun

FOLDER = ROOT / "assets" / "characters"
OUTFITS = sorted(FOLDER.glob("*.outfit"))


class OutfitFile:
    """What stands in the file of an outfit, or in the character's own, which has the default one: as src/character.h lays it out."""

    def __init__(self, file):
        self.data = file.read_bytes()
        at = made_up.HEAD.size + 2 * 64 + 4
        bones, textures, materials, parts, shapes, self.clip_count, _ = self.numbers("7I", at)
        at += 28
        self.in_default, stored = range(bones), textures
        if file.suffix == ".outfit":
            self.in_default = self.numbers(f"{bones}i", at)
            stored = sum(which < 0 for which in self.numbers(f"{textures}i", at + 4 * bones))
            at += 4 * (bones + textures + shapes + self.clip_count)
        self.bones = [self.name(at + i * len(made_up.bone(""))) for i in range(bones)]
        at += bones * len(made_up.bone(""))
        for _ in range(stored):
            size, = self.numbers("I", at + 80)
            at += 84 + size + -size % 4
        self.materials = at
        at += materials * len(made_up.material())
        self.seen = []        # its parts that are,
        self.carry = set()    # the bones on which something of them hangs,
        self.untextured = []  # and their materials that lack a texture
        for _ in range(parts):
            at = self.read_part(at)
        for _ in range(shapes):
            at += 72 + 16 * self.numbers("I", at + 68)[0]
        self.clips = at

    def numbers(self, which, at):
        return struct.unpack_from("<" + which, self.data, at)

    def name(self, at, size=64):
        return self.data[at:at + size].split(b"\0")[0].decode()

    def read_part(self, at):
        """Returns where the next one is."""
        called, (shown, vertices, joints, indices, sections) = self.name(at), self.numbers("5I", at + 64)
        size = len(made_up.vertex((0, 0, 0)))
        first_vertex = at + 112
        first_joint = first_vertex + vertices * size
        first_section = first_joint + joints * len(made_up.joint()) + 4 * indices
        materials = [self.numbers("3I", first_section + 12 * i)[2] for i in range(sections)]
        materials = [i for i in materials if i not in (made_up.NO_MATERIAL, made_up.SHADES_FACE)]
        if shown and materials:
            self.seen.append(called)
            self.untextured += [self.name(material) for material in (self.materials + i * len(made_up.material()) for i in materials) if self.lacks_a_texture(material)]
            bones = [self.bones[self.numbers("I", first_joint + i * len(made_up.joint()))[0]] for i in range(joints)]
            for carried in struct.iter_unpack(f"<28x4H4f{size - 52}x", self.data[first_vertex:first_joint]):
                self.carry.update(bones[joint] for joint, weight in zip(carried[:4], carried[4:]) if weight)
        return first_section + 12 * sections

    def lacks_a_texture(self, at):
        texture, look, *more = self.numbers("i40xI3i", at + 64)
        return texture < 0 or look == made_up.DRAWN and min(more) < 0

    def own_clips(self):
        """What it has of its own of each clip that can be played: whether there are keys for a bone that the default outfit has too, and whether the clip
        is said to leave out what only this outfit has."""
        at, found = self.clips, {}
        for _ in range(self.clip_count):
            name, why_not = self.name(at, 128), self.name(at + 320, 128)
            tracks, leaves = self.numbers("I", at + 464)[0], self.numbers("I", at + 476)[0]
            at += 480
            shared = False
            for _ in range(tracks):
                moves, target, keys = self.numbers("3I", at)
                shared = shared or (moves < 3 and self.in_default[target] >= 0)
                at += 12 + 4 * keys * (3, 4, 3, 1, 3, 4, 1)[moves]
            if not why_not:
                before = found.get(name, (False, False))
                found[name] = shared or before[0], bool(leaves) or before[1]
        return found


@unittest.skipUnless(OUTFITS, "there is no game data here")
class HerOutfits(HiddenRun):
    # Of her outfits: how many clips it has that are played instead of the default one's, in how many no clip moves what only it has, and how many bones that
    # both have swing in one of the two: in any clip at most, and in all of them together. Each is just as measured.
    NOT_COMPARED = {"Cuteness": (0, 0, 76, 3235), "Tea Break": (7, 44, 79, 3241)}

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

    @staticmethod
    def file_of(outfit):
        return OutfitFile(next(file for file in OUTFITS if file.name.endswith(f".{outfit.replace(' ', '-')}.outfit")))

    @staticmethod
    def places(report, start="bone "):
        return {k: [float(x) for x in v.split()] for k, v in report.items() if k.startswith(start)}

    def film(self, called, seconds):
        self.names = [f"{called}{i}.txt" for i in range(round(seconds * 120))]
        return "".join(f"report {name}\nwait {1 / 120:.6f}\n" for name in self.names)

    def test_each_is_drawn_whole_and_with_nothing_of_another(self):
        """Whatever of her has something on it in the default outfit has so in each. Nothing that is seen lacks a texture. And the viewer draws the parts
        that the outfit's own file has to be seen, each of some size, and no other."""
        for outfit in self.each("report default.txt\n{change}report worn.txt\n"):
            worn = self.file_of(outfit)
            default = OutfitFile(FOLDER / f"{self.report('default.txt')['character']}.character")
            for file, report in ((default, self.report("default.txt")), (worn, self.report("worn.txt"))):
                self.assertEqual(report["shown parts"].split(", "), file.seen)
                self.assertEqual(file.untextured, [])
                for part in file.seen:
                    low, high = ([float(x) for x in corner.split()] for corner in report[f"part {part} fills"].split(" to "))
                    self.assertGreater(math.dist(low, high), 0.01, part)
            self.assertGreater(len(default.carry), 150)
            self.assertEqual((default.carry & set(worn.bones)) - worn.carry, set(), outfit)

    def test_every_clip_that_can_be_played_has_her_as_in_the_default_outfit(self):
        """Each is picked in turn, and changed into the outfit in the midst of it. Her body, face and hair are where they were; and her shoulders go with
        her arms: of what a clip keys nothing is lost only because the default outfit has no use for it. But in the clips that an outfit has of its own
        instead, as its list says, her body is otherwise too. And what only an outfit with clips of its own has is keyed in each clip but those of
        which its list says that nothing moves it.

        What is not compared is counted, so that it cannot grow unseen: those clips, which are found in the outfits' files and not only by what the list
        says of them, and the bones that swing in one of the two outfits."""
        def rows():
            return [(int(k[4:]), *v.split(" | ")[1:]) for k, v in self.report("list.txt").items() if k.startswith("row ") and v.count(" | ") == 3]

        instead, left_out, all_left_out = {}, {}, {}
        for outfit in self.each("{change}press L\ntype _\nreport list.txt\n"):
            clips = [(row, name) for row, _, name, why in rows() if not why]
            instead[outfit] = {name.split("_Ani_")[1] for _, _, name, why in rows() if "played instead" in why}
            own = self.file_of(outfit).own_clips()
            self.assertEqual(instead[outfit], {name.split("_Ani_")[1] for name, (moves_her, _) in own.items() if moves_her})
            about = {int(k[10:]): v for k, v in self.report("list.txt").items() if k.startswith("about row ")}
            all_left_out[outfit] = sum(leaves for _, leaves in own.values())
            left_out[outfit] = {name for row, _, name, why in rows() if f"what only {outfit}" in about.get(row, "") or f"In {outfit} nothing" in about.get(row, "")}
            if outfit in self.NOT_COMPARED:
                self.assertEqual((len(instead[outfit]), all_left_out[outfit]), self.NOT_COMPARED[outfit][:2])
            self.assertEqual(len(left_out[outfit]), all_left_out[outfit])
        self.assertGreater(len(clips), 150)
        script, at = "press L\ntype _\n", 1
        for number, (row, _) in enumerate(clips):
            script += "press Down\n" * (row - at) + f"press Enter\nwait 0.6\nreport a{number}.txt\n{{change}}report b{number}.txt\n{{back}}"
            at = row
        # The key that changes writes no letter once a clip has been picked.
        for outfit in self.each(script):
            swinging = []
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
                             if bone in there and bone not in swings}
                    self.assertGreater(len(apart), 150)
                    swinging.append(len(self.places(default).keys() & there.keys()) - len(apart))
                    if own:
                        self.assertGreater(max(apart.values()), 0.02)
                        continue
                    for bone, far in apart.items():
                        self.assertLess(far, 0.004, bone)
                    self.assertEqual(self.places(default, "shape "), self.places(worn, "shape "))
            self.assertEqual(len(swinging), len(clips))
            if outfit in self.NOT_COMPARED:
                most, together = self.NOT_COMPARED[outfit][2:]
                self.assertLessEqual(max(swinging), most)
                self.assertLessEqual(sum(swinging), together)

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

    def test_driven_she_goes_by_the_clips_that_the_outfit_has_of_its_own(self):
        """As she sets off, runs, sprints, slows to a walk, turns back, stops and stands again: what only that outfit has is keyed all the way, and no clip
        but its own knows of that."""
        ways = ["hold S\nwait 0.3\n", "wait 1.6\n", "hold Shift\nwait 1.5\n", "let go Shift\nhold Ctrl\nwait 1\n", "let go Ctrl\nwait 1.5\nlet go S\nhold W\nwait 0.35\n",
                "wait 2\nlet go W\nwait 0.5\n", "wait 5\n"]
        for outfit in self.each("report default.txt\n{change}wait 0.5\n" + "".join(f"{way}report {i}.txt\n" for i, way in enumerate(ways))):
            default, reports = self.report("default.txt"), [self.report(f"{i}.txt") for i in range(len(ways))]
            self.assertEqual(len({report["clip"] for report in reports}), len(ways))
            # Only of an outfit with clips of its own is it said that one leaves something of it out.
            has_its_own = any(leaves for _, leaves in self.file_of(outfit).own_clips().values())
            for report in reports:
                own = [bone for bone in report["keyed"].split(", ") if f"bone {bone}" not in default]
                self.assertEqual(bool(own), has_its_own, f"{outfit}: {report['clip']}")

    def test_in_the_midst_of_a_passage_all_that_is_keyed_is_as_if_the_outfit_had_been_worn_all_along(self):
        """Also what an outfit lacks that she is changed through, or left: her skirt, or the tie on the way through Cuteness. Into each outfit and all the way
        round, in a passage, in one that cut another short, as driving begins and as one mixing cuts another short."""
        ways = ["press 1\nwait 1\nhold 3\nwait 0.08\n", "press 1\nwait 1\npress 0\nwait 0.08\n", "press 2\nwait 1\npress 1\nwait 0.08\npress 2\nwait 0.08\n",
                "press 1\nwait 1\nhold S\nwait 0.08\n", "hold S\nwait 1.9\nlet go S\nwait 0.1\nhold W\nwait 0.03\n"]
        look = "report now.txt\nwait 0.05\nreport later.txt\n"
        for way in ways:
            list(self.each("wait 0.5\n" + way + look))
            before = [self.report(name) for name in ("now.txt", "later.txt")]
            for back in ("", "{back}"):
                all_along = {}
                for outfit in self.each("" if back else "{change}wait 0.5\n" + way + look):
                    all_along[outfit] = before if back else [self.report(name) for name in ("now.txt", "later.txt")]
                for outfit in self.each("wait 0.5\n" + way + "{change}" + back + look):
                    for name, was in zip(("now.txt", "later.txt"), all_along[outfit]):
                        now = self.report(name)
                        self.assertEqual(now["outfit"], was["outfit"])
                        there, here = self.places(was), self.places(now)
                        keyed = there.keys() - {f"bone {bone}" for bone in was["swings"].split(", ")}
                        self.assertGreater(len(keyed), 250)
                        apart = {bone: math.dist(there[bone], here[bone]) for bone in keyed}
                        worst = max(apart, key=apart.get)
                        self.assertLess(apart[worst], 0.0005, f"{outfit}{back}, {name}, {way!r}: {worst}")

    def test_as_a_passage_ends_nothing_is_flung_at_whatever_moment_she_changes(self):
        """A millisecond apart. What is keyed is as if the outfit had been worn all along; what swings begins from rest, and in Tea Break is less than 10 mm off for
        that here. The spirit is hidden, and goes too fast to compare."""
        moments = range(349, 355)
        look = "report now.txt\nwait 0.008\nreport 8.txt\nwait 0.032\nreport 40.txt\n"
        for way in ("press 1\n", "press 1\nwait 1\npress 0\n"):
            for at in moments:
                script = f"{way}wait {at / 1000:.3f}\n"
                names = ("now.txt", "8.txt", "40.txt")
                all_along = {outfit: [self.report(name) for name in names] for outfit in self.each("{change}wait 0.5\n" + script + look)}
                for outfit in self.each("wait 0.5\n" + script + "{change}" + look):
                    for name, was in zip(names, all_along[outfit]):
                        there, here = self.places(was), self.places(self.report(name))
                        swings = {f"bone {bone}" for bone in was["swings"].split(", ")}
                        for bone, place in there.items():
                            if "Elf" not in bone:
                                self.assertLess(math.dist(place, here[bone]), 0.01 if bone in swings else 0.0005, f"{outfit}, {way!r}, {at} ms, {name}: {bone}")

    def test_a_second_after_a_change_what_swings_is_as_if_the_outfit_had_been_worn_all_along(self):
        """It begins from rest, as no clip tells how it would have swung (docs/outfits.md). In half a second it has all but caught up, and after a whole one
        nothing is left to be seen of that. The ends of what swings are looked at too, as they are the furthest off."""
        ways = ["press 1\nwait 3.2\n", "press 2\nwait 6.1\n", "press 1\nwait 2.7\npress 0\nwait 0.02\n", "hold Shift\nhold A\nwait 1.45\npress 4\nwait 0.12\n",
                "hold S\nwait 1.2\nlet go S\nwait 0.26\nhold W\nwait 0.15\n"]
        look = "wait 0.5\nreport half.txt\nwait 0.5\nreport whole.txt\n"
        for way in ways:
            all_along = {outfit: [self.report("half.txt"), self.report("whole.txt")] for outfit in self.each("{change}wait 0.5\n" + way + look)}
            for outfit in self.each("wait 0.5\n" + way + "{change}" + look):
                for name, was, most in zip(("half.txt", "whole.txt"), all_along[outfit], (0.015, 0.003)):
                    now = self.report(name)
                    self.assertEqual((now["outfit"], now["moment"]), (outfit, was["moment"]))
                    here = {**self.places(now), **self.places(now, "end of ")}
                    for what, place in {**self.places(was), **self.places(was, "end of ")}.items():
                        if "Elf" not in what:
                            self.assertLess(math.dist(place, here[what]), most, f"{outfit}, {name}, {way!r}: {what}")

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
