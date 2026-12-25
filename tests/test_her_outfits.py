"""The outfits of those who were taken out of the game: that in each they do just what they do in the default one, that it is whole, and that nothing
flies off as they change. Only who has them can run these."""

import concurrent.futures
import math
import random
import re
import shutil
import struct
import subprocess
import unittest

import made_up
from hidden_run import VIEWER, HiddenRun, Picture
from those_here import ASSETS, FOLDER, of_the_body

LET_GO = "".join(f"let go {key}\n" for key in ("S", "W", "A", "Shift", "Ctrl", "3", "4", "7"))


def picked(name):
    """From the list, which is closed again."""
    return f"press L\ntype {name}\npress Enter\npress Escape\npress Escape\n"


class OutfitFile:
    """What stands in the file of an outfit, or in the character's own, which has the default one: as src/character.h lays it out."""

    def __init__(self, file):
        self.data = file.read_bytes()
        self.outfit = self.name(made_up.HEAD.size + 64)
        self.counts = at = made_up.HEAD.size + 2 * 64 + 4
        bones, textures, self.material_count, parts, shapes, self.clip_count, _ = self.numbers("7I", at)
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
        at += self.material_count * len(made_up.material())
        self.parts = {}       # where the number of each material of a part stands,
        self.seen = []        # which of them are to be seen, but for what is seen in a fight alone,
        self.carry = set()    # the bones on which something of those hangs,
        self.untextured = []  # and the materials of all of these that lack a texture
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
        numbers = [first_section + 12 * i + 8 for i in range(sections)]
        self.parts[called] = [number for number in numbers if self.numbers("I", number)[0] != made_up.NO_MATERIAL]
        if shown:
            self.untextured += [called for number in self.parts[called] if self.lacks_a_texture(self.numbers("I", number)[0])]
        if shown == 1 and self.parts[called]:
            self.seen.append(called)
            bones = [self.bones[self.numbers("I", first_joint + i * len(made_up.joint()))[0]] for i in range(joints)]
            for carried in struct.iter_unpack(f"<28x4H4f{size - 52}x", self.data[first_vertex:first_joint]):
                self.carry.update(bones[joint] for joint, weight in zip(carried[:4], carried[4:]) if weight)
        return first_section + 12 * sections

    def lacks_a_texture(self, material):
        if material == made_up.SHADES_FACE:
            return False
        texture, look, *more = self.numbers("i40xI3i", self.materials + material * len(made_up.material()) + 64)
        return texture < 0 or look == made_up.DRAWN and min(more) < 0

    def without(self, parts):
        """The file with all that is seen of these parts black, and nothing else changed: each uses a copy of its material that differs in that alone. The shadow of her hair on her
        face has no material: it is taken away."""
        data, size = bytearray(self.data), len(made_up.material())
        for number in (number for part in parts for number in self.parts[part]):
            material, = self.numbers("I", number)
            struct.pack_into("<I", data, number, made_up.NO_MATERIAL if material == made_up.SHADES_FACE else material + self.material_count)
        struct.pack_into("<I", data, self.counts + 8, 2 * self.material_count)
        end = self.materials + self.material_count * size
        black = bytearray(self.data[self.materials:end])
        for colour in range(76, len(black), size):
            black[colour:colour + 12] = bytes(12)
        data[end:end] = black
        return made_up.sealed(bytes(data[made_up.HEAD.size:]))

    def own_clips(self):
        """What it has of its own of each clip that can be played: which bones there are keys for that the default outfit has too, and whether the clip
        is said to leave out what only this outfit has."""
        at, found = self.clips, {}
        for _ in range(self.clip_count):
            name, why_not = self.name(at, 128), self.name(at + 320, 128)
            tracks, leaves = self.numbers("I", at + 464)[0], self.numbers("I", at + 476)[0]
            at += 556
            shared = set()
            for _ in range(tracks):
                moves, target, keys = self.numbers("3I", at)
                shared |= {self.bones[target]} if moves < 3 and self.in_default[target] >= 0 else set()
                at += 12 + 4 * keys * (3, 4, 3, 1, 3, 4, 1, 1, 9)[moves]
            if not why_not:
                before = found.get(name, (set(), False))
                found[name] = shared | before[0], bool(leaves) or before[1]
        return found


def without_whose(name):
    """What a clip is called without whose it is: the game's have _Ani_ there, and the dance of three forms (tools/trio_dance.py) has not."""
    return re.split("_Ani_|_(?=Together_)", name)[1]


@unittest.skipUnless(any(FOLDER.glob("Sunna.*.outfit")), "there is no game data here")
class HerOutfits(HiddenRun):
    # Of her outfits: how many clips it has that are played instead of the default one's, in how many no clip moves what only it has, and how many bones that
    # both have swing in one of the two: in any clip at most, and in all of them together. Each is just as measured.
    NOT_COMPARED = {"Cuteness": (0, 0, 76, 3235), "Tea Break": (7, 44, 79, 3241)}
    # On so many bones something of the default outfit hangs, and the other one has none of that name: most are of what it does not have on, such as a skirt.
    NOT_THERE = {"Cuteness": 42, "Tea Break": 48}
    # So many parts that the default outfit has not are to be seen, of its clothes and hair.
    OF_ITS_OWN_PARTS = {"Cuteness": 3, "Tea Break": 3}
    WHO = "Sunna"
    # What of the default outfit is to be seen in the others too: her face, and what is on her belt.
    SEEN_IN_ALL = {"Summer_Eyebrow", "Summer_Face", "Summer_Shy", "Summer_Weapon_3"}
    UNTEXTURED = ["Summer_Phone_Screen"]  # what is to be seen and has no texture in the game: that screen is off
    ALONE = {}  # the clips that only this outfit has: they are picked in it, and changed into the default one
    OF_ANOTHER_LENGTH = ()  # those of the clips it has instead that are not as long as the default one's
    AFTER_SHORT_CLIPS = False  # whether what swung in a clip that is over after 0.6 s may still hang otherwise in the outfit
    HANGS_OTHERWISE = "-", 0  # what an outfit has settings of its own for though the default one has it too, and how far it may be elsewhere as she changes
    DANCES = "press 1\n", "press 2\n"
    LOOPS = [f"Galgame_{mood}_Loop" for mood in ("Think", "Surprise", "Sad")] + [f"MainCity_Pose0{pose}_Loop" for pose in (1, 4, 5)]
    CUT_SHORT = 1.6, 0.1  # when to let go as she runs, and how soon to turn her back, for a mixing to be cut short
    MOOD = "press 7\n"  # one that takes as long in all outfits
    FIGHTS = True  # by keys
    SPECIALS = "press Special\nwait 0.7\n", "wait 1.2\n", "press ExSpecial\nwait 0.9\n", "wait 1.5\n", "press SecondExSpecial\nwait 1\n", "wait 2\n", "press Counter\nwait 0.6\n", "wait 2.5\n"  # her special attacks and her counter, and as each ends
    FIGHT_LASTS = 0.25, 0.6, 0.6, 0.8, 2.5, 4, 0.5, 0.4  # seconds after each key: her four attacks, an end, standing, an evade and the attack out of it
    CLIPS, PARTS, BONES = 150, 6, 150  # she has more of each: of clips, parts that are seen, and bones that both outfits have and that do not swing in a clip
    KEYED_ANYWAY = {"else": ()}  # what only an outfit has, and the default one's clips have keys for all the same: in all but those named
    NOT_IN_IT = ()  # clips in which she stands still and is not seen, as they are of an attack of another form's
    ALIKE = STRINGS_ALIKE = 0.0005  # metres that anything may be off that has hung on her all along or not, and a string at her chest
    COMPARED = 250, 200  # so many bones and loose ends are compared as one outfit is held against itself, and so many bones as two are held against one another
    HOLDS = ""  # a clip in which something is to be seen of her that is not there in the others
    # In Sunna's dance her elbows go out of her chest's way as much as the clothes of each outfit ask for (docs/adr/0006): the bones of her arms, and of her chest, alone may be elsewhere in another outfit.
    WORKED_OUT = {}
    BY_ITS_CLOTHES = dict.fromkeys(("MainCity_Stand_Dancing01_Loop", "Together_ReDreamingAngel"), "_Chest$|_Chest_Cj_0[1-4]$| (UpperArm|Forearm|Hand)$|_(UpArm|ForeArm)_Twist0[1-3]$|_Elbow0[12]$|_Forearm$")
    OF_ITS_OWN = "UI_Skill", "UI_StoD", "UI_DtoS", "UI_EtoS", "Idle_AFK"  # some in which Tea Break moves her body in its own way

    def outfits(self):
        """What her other outfits are called, in the order in which the key that changes brings them."""
        return [file.name.split(".")[-2].replace("-", " ") for file in sorted(FOLDER.glob(f"{self.WHO}.*.outfit"))]

    def each(self, script, folder="."):
        """Runs the script for each outfit, with {change} for the keys that change from the default one into it, and {back} for those that change back. What it reports is in
        that folder. A script without a change is the same for all of them: run_her plays it once."""
        outfits = self.outfits()
        for number, outfit in enumerate(outfits, 1):
            self.run_her(self.WHO, script.replace("{change}", "press V\n" * number).replace("{back}", "press V\n" * (len(outfits) + 1 - number)), folder)
            yield outfit

    def run_her(self, character, script, folder="."):
        for key, dance in enumerate(self.DANCES, 1):
            script = script.replace(f"press {key}\n", dance)
        (self.folder / folder).mkdir(exist_ok=True)
        (self.folder / folder / "script.txt").write_text("resize 480 360\n" + script, encoding="utf-8")
        done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--assets", ASSETS, "--character", character], cwd=self.folder / folder,
                              capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual((done.returncode, done.stderr), (0, ""))

    def file_of(self, outfit):
        return OutfitFile(FOLDER / f"{self.WHO}.{outfit.replace(' ', '-')}.outfit")

    @staticmethod
    def places(report, start="bone "):
        return {k: [float(x) for x in v.split()] for k, v in report.items() if k.startswith(start)}

    def film(self, called, seconds):
        self.names = [f"{called}{i}.txt" for i in range(round(seconds * 120))]
        return "".join(f"report {name}\nwait {1 / 120:.6f}\n" for name in self.names)

    def test_each_has_all_of_her_and_nothing_of_another(self):
        """In its file. Whatever of her has something on it in the default outfit has so in each, but for bones that this one has not, which are counted. Of the parts that the default
        outfit has too, those are to be seen that are named above, and no other. And nothing that is to be seen lacks a texture but what is named above."""
        for file in FOLDER.glob(f"{self.WHO}.character"):
            default = OutfitFile(file)
            self.assertEqual(default.untextured, self.UNTEXTURED)
            for outfit in map(OutfitFile, FOLDER.glob(f"{file.stem}.*.outfit")):
                with self.subTest(outfit=outfit.outfit):
                    self.assertEqual(outfit.untextured, self.UNTEXTURED)
                    self.assertEqual(default.carry & set(outfit.bones) - outfit.carry, set())
                    if outfit.outfit in self.NOT_THERE:
                        self.assertEqual({part for part in outfit.seen if part in default.parts}, self.SEEN_IN_ALL)
                        self.assertEqual(sum(part not in default.parts for part in outfit.seen), self.OF_ITS_OWN_PARTS[outfit.outfit])
                        self.assertEqual(len(default.carry - set(outfit.bones)), self.NOT_THERE[outfit.outfit])

    def test_all_that_is_to_be_seen_is_drawn_and_nothing_else(self):
        """Of each part by itself something is seen in one of three pictures: black in a copy of the outfit's file, it changes them. All that is not to be seen changes none. One of the
        three is of a moment at which her eyes are pressed shut: those are a part that lies in her head at other times (docs/look.md). What lies wholly behind the middle
        of the face may be hidden in all three, and then is seen in one of two more: from behind, and of her head from the side. Of Sunna nothing is. What she holds in some clips alone
        is looked for in one of those."""
        script = "resize 480 360\n{change}press L\ntype Gacha_Start\npress Enter\npress Escape\npress Escape\npress H\nwait 2.1\npress Pause\npress F3\nwait 1.5\n" \
                 "picture shut.png\npress 0\nwait 3\npress F3\nwait 1.5\npicture face.png\npress F1\nresize 960 720\nwait 1.5\npicture whole.png\n" \
                 "press F4\nwait 1.5\npicture back.png\nreport back.txt\npress F3\nwait 1.5\ndrag 360 0\nwait 1.5\npicture side.png\n"
        script += f"{picked(self.HOLDS)}press F1\nwait 1.5\npicture holds.png\n" if self.HOLDS else ""

        def look(character, file):
            outfit, folder = OutfitFile(file), self.folder / file.stem
            (folder / "characters").mkdir(parents=True)
            if file != character:
                shutil.copyfile(character, folder / "characters" / character.name)
            (folder / "script.txt").write_text(script.replace("{change}", "" if file == character else "press V\n"), encoding="utf-8")
            pictures = {}
            for name, parts in (("", []), ("the others", [part for part in outfit.parts if part not in outfit.seen]), *((part, [part]) for part in outfit.seen)):
                (folder / "characters" / file.name).write_bytes(outfit.without(parts))
                done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--assets", folder], cwd=folder, capture_output=True, text=True, encoding="utf-8", timeout=120)
                pictures[name] = (done.returncode, done.stderr), *([row for view in views for row in Picture(folder / f"{view}.png").rows]
                                                                   for views in (("shut", "face", "whole", *(["holds"] if self.HOLDS else [])), ("back", "side")))
            fills = {name[len("part "):-len(" fills")]: [[float(x) for x in corner.split()] for corner in about.split(" to ")]
                     for name, about in self.report(folder / "back.txt").items() if name.startswith("part ")}
            face = next((low[2] + high[2]) / 2 for part, (low, high) in fills.items() if part.endswith("_Face"))
            return outfit, pictures, {part for part, (_, high) in fills.items() if high[2] < face}

        def differs(rows, others):
            return sum(a[x:x + 3] != b[x:x + 3] for a, b in zip(rows, others) if a != b for x in range(0, len(a), 3))

        for character in FOLDER.glob(f"{self.WHO}.character"):
            files = [character, *FOLDER.glob(f"{character.stem}.*.outfit")]
            with concurrent.futures.ThreadPoolExecutor(3) as pool:
                for outfit, pictures, behind in pool.map(look, [character] * len(files), files):
                    changed, from_behind = {}, {}
                    for name, (done, rows, back) in pictures.items():
                        self.assertEqual(done, (0, ""))
                        changed[name], from_behind[name] = differs(rows, pictures[""][1]), differs(back, pictures[""][2])
                    self.assertEqual(changed.pop("the others") + changed.pop("") + from_behind["the others"], 0, outfit.outfit)
                    self.assertGreater(len(changed), self.PARTS)
                    if character.stem != "Sunna":
                        changed.update({part: max(changed[part], from_behind[part]) for part in behind})
                    self.assertGreater(min(changed.values()), 20, f"{outfit.outfit}: {changed}")

    def test_every_clip_that_can_be_played_has_her_as_in_the_default_outfit(self):
        """Each is picked in turn, and changed into the outfit in the midst of it. Her body, face and hair are where they were; and her shoulders go with
        her arms: of what a clip keys nothing is lost only because the default outfit has no use for it. But in the clips that an outfit has of its own
        instead, as its list says, her body is otherwise too; and in a dance that was worked out for
        each outfit, chest and elbows and Sunbringer's long hair, but not her hands. And what only an outfit with clips of its own has is keyed in each clip but those of
        which its list says that nothing moves it.

        What is not compared is counted, so that it cannot grow unseen: those clips, which are found in the outfits' files and not only by what the list
        says of them, and the bones that swing in one of the two outfits."""
        def rows():
            return [(int(k[4:]), *v.split(" | ")[1:]) for k, v in self.report("list.txt").items() if k.startswith("row ") and v.count(" | ") == 3]

        self.run_her(self.WHO, "press L\ntype _\nreport list.txt\n")
        in_default = {name for _, _, name, why in rows() if not why}
        instead, left_out, all_left_out = {}, {}, {}
        for outfit in self.each("{change}press L\ntype _\nreport list.txt\n"):
            clips = [(row, name) for row, _, name, why in rows() if not why]
            instead[outfit] = {without_whose(name) for _, _, name, why in rows() if "played instead" in why}
            own = self.file_of(outfit).own_clips()
            moved = {without_whose(name): bones for name, (bones, _) in own.items() if bones}
            for what, those in self.WORKED_OUT.items():
                self.assertEqual({bone for bone in moved.pop(what) if not re.search(those, bone)}, set())
            self.assertEqual(instead[outfit], set(moved))
            about = {int(k[10:]): v for k, v in self.report("list.txt").items() if k.startswith("about row ")}
            all_left_out[outfit] = sum(leaves for _, leaves in own.values())
            left_out[outfit] = {name for row, _, name, why in rows() if f"what only {outfit}" in about.get(row, "") or f"In {outfit} nothing" in about.get(row, "")}
            self.assertEqual([without_whose(name) for _, name in clips if name not in in_default], self.ALONE.get(outfit, []))
            if outfit in self.NOT_COMPARED:
                self.assertEqual((len(instead[outfit]), all_left_out[outfit]), self.NOT_COMPARED[outfit][:2])
            self.assertEqual(len(left_out[outfit]), all_left_out[outfit])
        self.assertGreater(len(clips), self.CLIPS)
        scripts, seen = [], "wait 0.01\nreport c{}.txt\nwait 0.59\n" if self.AFTER_SHORT_CLIPS else "wait 0.6\n"
        for number, (row, name) in enumerate(clips):
            if not scripts or number % 60 == 0 and name in in_default:  # not all in one go: that takes long on a busy machine
                scripts.append("press L\ntype _\n")
                at = 1
            picks, a, b = "press Down\n" * (row - at) + f"press Enter\n{seen.format(number)}", f"report a{number}.txt\n", f"report b{number}.txt\n"
            scripts[-1] += f"{picks}{a}{{change}}{b}{{back}}" if name in in_default else f"{{change}}{picks}{b}{{back}}{a}"
            at = row
        # The key that changes writes no letter once a clip has been picked: so each part begins with one that is picked before it.
        for outfit, *_ in zip(*(self.each(script) for script in scripts)):
            swinging = []
            for number, (_, name) in enumerate(clips):
                with self.subTest(outfit=outfit, clip=name):
                    default, worn = self.report(f"a{number}.txt"), self.report(f"b{number}.txt")
                    self.assertEqual((default["outfit"], worn["outfit"]), ("Default", outfit))
                    self.assertEqual([default[k] for k in ("clip", "expression", "facing")], [worn[k] for k in ("clip", "expression", "facing")])
                    if name not in in_default:
                        self.assertEqual(worn["clip"], name)
                    what = without_whose(name)
                    there, own = self.places(worn), what in instead[outfit]
                    moments = [report["moment"].split(" of ") for report in (default, worn)]
                    self.assertEqual(moments[0][0], moments[1][0])
                    self.assertEqual(moments[0][1] == moments[1][1], what not in self.OF_ANOTHER_LENGTH)
                    keyed = any(bone and f"bone {bone}" not in default and bone not in self.KEYED_ANYWAY.get(what, self.KEYED_ANYWAY["else"]) for bone in worn["keyed"].split(", "))
                    self.assertEqual(keyed, bool(instead[outfit]) and worn["clip"] not in left_out[outfit] and name in in_default and not name.endswith(self.NOT_IN_IT))
                    # What swings need not hang alike: a tie does in one outfit that is keyed in the other, where a clip moves only its end and this one has none.
                    swings = {f"bone {bone}" for bone in f"{default['swings']}, {worn['swings']}".split(", ")}
                    apart = {bone: math.dist(place, there[bone]) for bone, place in self.places(default).items()
                             if bone in there and bone not in swings and (bone.endswith((" Hand", " UpperArm")) or not re.search(self.WORKED_OUT.get(what, "(?!)"), bone))}
                    self.assertGreater(len(apart), self.BONES)
                    swinging.append(len(self.places(default).keys() & there.keys()) - len(apart))
                    if self.AFTER_SHORT_CLIPS and worn["clip"] != name:
                        before = self.report(f"c{number}.txt")["swings"].split(", ")
                        apart = {bone: far for bone, far in apart.items() if bone[len("bone "):] not in before}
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
                    report = self.report(f"{i}.txt")
                    if f"bone Skn_{side}_Clavicle_B" in report:
                        far.append(math.dist(self.places(report)[f"bone Skn_{side}_Clavicle_B"], of_the_body(report, "Neck")))
                if "Summer" in self.report("0.txt")["clip"]:
                    self.assertGreater(max(far) - min(far), 0.002, f"{outfit} {side}")

    def test_driven_she_goes_on_just_the_same_wherever_she_changes(self):
        """Also in the midst of one clip mixed into the next, and of a mixing that another cuts short."""
        film = [f"{i}.txt" for i in range(16)]
        looks = [f"report {name}\nwait 0.04\n" for name in film]
        keys = "hold S\nwait 0.3\n{0}\nwait %s\nlet go S\nwait %s\n{1}\nhold W\nwait 0.03\n{2}\n" % self.CUT_SHORT + "".join(looks[:8]) + \
            "wait 0.5\nhold Ctrl\nwait 0.35\n{3}\n" + "".join(looks[8:])
        self.run_her(self.WHO, keys.format("", "", "watch 0.01 cut.txt", ""))
        self.assertTrue((self.folder / "cut.txt").read_text(encoding="utf-8").strip().endswith(" 1"), "no mixing is cut short there")
        self.run_her(self.WHO, keys.format("", "", "", ""))
        without = [self.places(self.report(name)) for name in film]  # in the default outfit all the while
        for at in range(4):
            changes = ["", "", "", ""]
            changes[at] = "{change}"
            for outfit in self.each(keys.format(*changes)):
                self.assertEqual(self.report(film[-1])["outfit"], outfit)
                for name, was in zip(film, without):
                    now = self.places(self.report(name))
                    for bone in was.keys() & now.keys():
                        self.assertLess(math.dist(was[bone], now[bone]), 0.002, f"changed at {at}, {name}: {bone}")

    def test_driven_she_goes_by_the_clips_that_the_outfit_has_of_its_own(self):
        """As she sets off, runs, sprints, slows down, walks, turns back, stops and stands again."""
        self.goes_by_its_own_clips(["hold S\nwait 0.7\n", "wait 1.3\n", "hold Shift\nwait 1.5\n", "let go Shift\nhold Ctrl\nwait 1\n", "wait 2\n",
                "let go Ctrl\nwait 2\nlet go S\nhold W\nwait 0.7\n", "wait 2\nlet go W\nwait 0.7\n", "wait 5\n"])

    def test_she_fights_by_the_clips_that_the_outfit_has_of_its_own(self):
        """In each of her four attacks, in the end of the last and as she stands in a fight; as she evades back, and in the attack out of it."""
        if not self.FIGHTS:
            self.skipTest(f"{self.WHO} has one attack, and no four that follow one another")
        keys = ["press Combat\nwait 1\npress Attack\n"] + ["press Attack\n"] * 3 + ["", "", "press Evade\n", "press Attack\n"]
        self.goes_by_its_own_clips([f"{key}wait {seconds}\n" for key, seconds in zip(keys, self.FIGHT_LASTS, strict=True)])

    def test_so_she_does_in_her_special_attacks_and_her_counter_and_as_they_end(self):
        if not self.SPECIALS:
            self.skipTest(f"{self.WHO} becomes another form by all of them")
        self.goes_by_its_own_clips(self.SPECIALS)

    def goes_by_its_own_clips(self, ways):
        """At the end of each of these what only that outfit has is where the same clip has it at that moment when it is picked from the list. Seen from her hips and her head, as she is
        elsewhere then. An outfit without clips of its own has none of that keyed, nor has one whose own are others."""
        driven = {outfit: [self.report(f"{i}.txt") for i in range(len(ways))]
                  for outfit in self.each("report default.txt\n{change}wait 0.5\n" + "".join(f"{way}report {i}.txt\n" for i, way in enumerate(ways)))}
        default, script, moments = self.report("default.txt"), "{change}wait 0.5\n", []
        for i, report in enumerate(next(iter(driven.values()))):
            moments.append((report["clip"], float(report["moment"].split()[0])))
            # It begins once she has passed into it, which takes up to 0.35 s.
            script += f"press L\ntype {re.split(r'_Size[0-9]+_', moments[i][0])[1]}\npress Enter\npress Escape\npress Escape\nwait {moments[i][1]}\n{self.film(f'picked {i} ', 0.4)}press 0\nwait 1\n"
        self.assertEqual(len({clip for clip, _ in moments}), len(ways))
        for outfit in self.each(script):
            own_clips = self.file_of(outfit).own_clips()
            has_its_own = any(leaves for _, leaves in own_clips.values())
            for i, ((clip, at), report) in enumerate(zip(moments, driven[outfit])):
                self.assertEqual((report["clip"], float(report["moment"].split()[0])), (clip, at))
                own = [bone for bone in report["keyed"].split(", ") if bone and f"bone {bone}" not in default]
                self.assertEqual(bool(own), has_its_own and bool(not own_clips[clip][1] or self.KEYED_ANYWAY["else"]), f"{outfit}: {clip}")
                film = [picked for picked in (self.report(f"picked {i} {n}.txt") for n in range(48)) if picked["clip"] == clip and "passing into it" not in picked]
                times = [float(picked["moment"].split()[0]) for picked in film]
                first = next(n for n in range(len(film)) if times[n] <= at <= times[n + 1])
                share = (at - times[first]) / (times[first + 1] - times[first])
                moments_of_it = report, *film[first:first + 2]
                here, before, after = map(self.places, moments_of_it)
                for bone in own:
                    for seen_from in ("Pelvis", "Head"):
                        now, a, b = (math.dist(places[f"bone {bone}"], of_the_body(one, seen_from)) for places, one in zip((here, before, after), moments_of_it))
                        self.assertAlmostEqual(now, a + share * (b - a), delta=0.0005, msg=f"{outfit}, {clip}: {bone}")

    def assert_alike(self, changed, all_along):
        """That all of her is as it is in the other report: her face, and seen from where she stands each bone and the loose ends of what swings."""
        def places(report):
            x, z = map(float, report["place"].split())
            return {what: (at[0] - x, at[1], at[2] - z) for start in ("bone ", "end of ") for what, at in self.places(report, start).items()}
        for what in ("outfit", "clip", "moment", "passing into it", "driven", "facing", "expression"):
            self.assertEqual(changed.get(what), all_along.get(what))
        face = self.places(all_along, "shape ")
        for shape, (share,) in self.places(changed, "shape ").items():
            self.assertAlmostEqual(share, *face[shape], delta=0.0005, msg=shape)
        here, there = places(changed), places(all_along)
        # In a fight the camera goes up with a leap, by how fast that was from one picture to the next; so it is not at one height in both, and she looks at it.
        looks = 0.1 * math.dist(*([float(x) for x in one["camera"].split()] for one in (changed, all_along))) if changed["looks at the camera"] == "yes" else 0
        self.assertGreater(len(here), self.COMPARED[0])
        for what, place in here.items():
            self.assertLess(math.dist(place, there[what]), (self.STRINGS_ALIKE if "CheString" in what else self.ALIKE) + looks, what)

    def test_a_change_leaves_all_as_if_the_outfit_had_been_worn_all_along(self):
        """Into each outfit, and out of it into the default one; right after the change, and later. The strap at her chest shows best whether that is so: it can rest on either side of
        her arm, by the way that it came (docs/what-swings.md). Nor is anything seen to jump that both have, but where an outfit moves her body in its own way."""
        ways = [
            "press 1\nwait 3.2\n", "press 2\nwait 6.1\n", f"{self.MOOD}wait 6\n",  # dances and a mood,
            "press 1\nwait 1\nhold 3\nwait 0.08\n", "press 1\nwait 1\npress 0\nwait 0.08\n", "press 1\nwait 2.7\npress 0\nwait 0.02\n",  # passages,
            "press 2\nwait 1\npress 1\nwait 0.08\npress 2\nwait 0.08\n",  # one that cuts another short,
            *(f"{way}wait {at / 1000}\n" for way in ("press 1\n", "press 1\nwait 1\npress 0\n") for at in range(349, 355)),  # one that ends, a millisecond apart,
            "press 1\nwait 1\nhold S\nwait 0.08\n", "hold S\nwait 1.9\nlet go S\nwait 0.1\nhold W\nwait 0.03\n",  # driven,
            "hold S\nwait 1.2\nlet go S\nwait 0.26\nhold W\nwait 0.15\n", "hold Shift\nhold A\nwait 1.45\npress 4\nwait 0.12\n",
            *(f"wait {stood}\n{picked(name)}wait 2\n" for name in self.LOOPS for stood in (0.6, 1.6, 2.6))]  # clips picked from the list as she stands,
        ways += [way for name in self.OF_ITS_OWN for way in (f"press 1\nwait 1\n{picked(name)}wait 0.12\n", f"{picked(name)}wait 1.2\npress 0\nwait 0.08\n")]
        looks = {"at once": 0.04, "later": 0.46, "after a while": 0}
        keys = {"worn all along": ("{change}", "", ""), "put on": ("", "{change}", "{back}"),
                "the default one worn all along": ("", "", ""), "taken off": ("{change}", "{back}", "{change}")}

        def film(called):
            before, change, after = keys[called]
            script = before + "wait 1\n"
            for i, way in enumerate(ways):
                script += way + change + "".join(f"report {i} {when}.txt\nwait {wait}\n" for when, wait in looks.items()) + after + LET_GO + "press Town\npress 0\nwait 3\n"
            if "{change}" not in script:  # the default outfit all along: the same film whichever of the others it is held against
                self.run_her(self.WHO, script, called)
            return {(outfit, way, when): self.report(f"{called}/{i} {when}.txt") for outfit in (self.each(script, called) if "{change}" in script else self.outfits())
                    for i, way in enumerate(ways) for when in looks}
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            films = dict(zip(keys, pool.map(film, keys)))
        for all_along, changed in (("worn all along", "put on"), ("the default one worn all along", "taken off")):
            for what, was in films[all_along].items():
                with self.subTest(what, changed=changed):
                    self.assert_alike(films[changed][what], was)
        otherwise, how_far = self.HANGS_OTHERWISE
        furthest = 0
        for (outfit, way, when), was in films["the default one worn all along"].items():
            if when == "at once" and not any(name in way for name in self.OF_ITS_OWN):
                before, after = self.places(was), self.places(films["put on"][outfit, way, when])
                both = [bone for bone in before if bone in after]
                with self.subTest(outfit=outfit, way=way):
                    self.assertGreater(len(both), self.COMPARED[1])
                    furthest = max([furthest, *(math.dist(before[bone], after[bone]) for bone in both if otherwise in bone)])
                    for bone in both:
                        self.assertLess(math.dist(before[bone], after[bone]), how_far if otherwise in bone else 0.0015, bone)
        self.assertGreaterEqual(furthest, how_far / 2, "it goes by the settings of the default outfit")

    def test_it_makes_no_difference_since_when_an_outfit_is_worn(self):
        """Clips from the list, dances, moods, faces, looking at the camera and driving, at random, for a moment each or so long that nobody works out all of it. All of it is asked in one
        outfit, as that decides how long a passage takes. The next one is worn at the end alone, or after each wish until the next. Time passes in the same steps in both."""
        keys = [*(f"press {key}\n" for key in "012R"), "drag -100 0\npress G\n", *(f"hold {key}\n" for key in ("S", "W", "A", "Shift", "Ctrl", "3", "4", "7")), LET_GO, LET_GO]

        def lived(character, seed):
            chance, count = random.Random(seed), 1 + len(list(FOLDER.glob(f"{character.stem}.*.outfit")))
            clips = [without_whose(name) for name in OutfitFile(character).own_clips()]
            wishes = [(picked(chance.choice(clips)) if chance.random() < 0.4 else chance.choice(keys), chance.choice((0.004, 0.03, 0.1, 0.2, 0.3, 1.1, 2.3, 17)))
                      for _ in range(chance.randint(1, 12))]
            at_the_end, all_the_time = (
                "press V\n" * (seed % count) + "wait 0.7\n" + "".join(f"{wish}{on}wait {min(wait, 0.3)}\n{off}wait {max(wait - 0.3, 0):.3f}\n" for wish, wait in wishes)
                for on, off in (("", ""), ("press V\n", "press V\n" * (count - 1))))
            for called, script in (("at the end", at_the_end), ("all the time", all_the_time)):
                self.run_her(character.stem, script + "press V\nreport 0.txt\nwait 0.012\nreport 1.txt\nwait 0.2\nreport 2.txt\n", f"{seed}, {called}")
            return at_the_end

        for character in FOLDER.glob(f"{self.WHO}.character"):
            with concurrent.futures.ThreadPoolExecutor(6) as pool:
                for seed, script in enumerate(pool.map(lived, [character] * 30, range(30))):
                    for i in range(3):
                        with self.subTest(seed=seed, script=script, report=i):
                            self.assert_alike(*(self.report(f"{seed}, {called}/{i}.txt") for called in ("all the time", "at the end")))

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
        script += "press Pause\n" + "".join(f"report again {i}.txt\npress Comma\n" for i in reversed(range(24)))
        for outfit in self.each(script):
            worn = []
            for i in range(24):
                live, again = ({k: v for k, v in self.report(f"{name} {i}.txt").items() if k.startswith(("outfit", "clip", "moment", "place", "bone", "shape", "part", "end of", "button Outfit"))}
                               for name in ("live", "again"))
                worn.append(live["outfit"])
                self.assertEqual(live, again)
            self.assertEqual(worn[:18], ["Default"] * 12 + [outfit] * 6)
            self.assertNotEqual(worn[18], outfit)


# By their special attacks Sunbringer and Lindverne become each other. What each does alone: her counter, her chain attack and the parts of her ultimate.
COUNTER_CHAIN_ULTIMATE = "press Counter\nwait 0.6\n", "wait 2.5\n", "press ChainAttack\nwait 1.2\n", "wait 2.1\n", "press Ultimate\nwait 1\n", "wait 3\n", "wait 4\n"


@unittest.skipUnless(any(FOLDER.glob("Sunbringer.*.outfit")), "there is no game data of Sunbringer's outfits here")
class SunbringersOutfits(HerOutfits):
    """All of the above for her. Two clips that go round stand for the dances here, though she has one, which is Sunna's: in the first of them all of her hair swings."""
    WHO = "Sunbringer"
    NOT_IN_IT = ("Lindverne_Ani_SwitchIn_Attack_Ex_End",)
    WORKED_OUT = {dance: f"{those}|_[BLR]_Hair_D_" for dance, those in HerOutfits.BY_ITS_CLOTHES.items()}  # her long hair too: it lies on her clothes, and on a cape in one of them
    SPECIALS = COUNTER_CHAIN_ULTIMATE
    FIGHT_LASTS = 0.25, 0.6, 0.6, 0.8, 2.5, 4, 0.3, 0.4
    NOT_COMPARED = {"Moonlit": (2, 27, 55, 1382)}  # in the dance 26 of them those of her chest and elbows, and 29 her long hair
    NOT_THERE = {"Moonlit": 104}
    OF_ITS_OWN_PARTS = {"Moonlit": 4}
    SEEN_IN_ALL = {"Sunbringer_Body_3", "Sunbringer_Eyebrow", "Sunbringer_Face", "Sunbringer_Hair", "Sunbringer_HairShadow"}
    UNTEXTURED = []
    ALONE = {"Moonlit": ["S3CH04_SquareMusicPose"]}
    OF_ANOTHER_LENGTH = "UI_MainPage_01",
    AFTER_SHORT_CLIPS = True
    HANGS_OTHERWISE = "_Hair_D_", 0.18  # her long hair, in the few clips in which it swings: under it is no cape in Moonlit
    DANCES = picked("UI_Skill_02"), picked("MC_Sprint_Loop")
    LOOPS = "Gal_Think_Loop", "Gal_Shy_Loop", "Gal_Special_Loop", "UI_Skill_01", "UI_CharSel_Loop", "S3CH04_SquareSpeechPose"
    CUT_SHORT = 1.5, 0.15
    # Not MC_Stand_Photo: out of that she passes in 0.26 s in Moonlit and in 0.31 in the default outfit, as docs/outfits.md says of such clips.
    OF_ITS_OWN = "UI_MainPage_01",


@unittest.skipUnless(any(FOLDER.glob("Lindverne.*.outfit")), "there is no game data of Lindverne's outfits here")
class LindvernesOutfits(HerOutfits):
    """All of the above for Sunbringer's form. Two clips that go round stand for the dances here, though she has one, which is Sunna's. The game has no clips of its own for Moonlit, so what only
    that has swings in every clip but two still poses, which are made for it."""
    WHO = "Lindverne"
    WORKED_OUT = HerOutfits.BY_ITS_CLOTHES
    SPECIALS = COUNTER_CHAIN_ULTIMATE
    FIGHT_LASTS = 0.35, 0.5, 0.6, 1.1, 2.7, 5, 0.3, 0.4
    # In the dance two of them what holds her hair, and 26 those of her chest and elbows. The two clips by which her face with eyes shut comes and goes are faces as the others: 113 each.
    NOT_COMPARED = {"Moonlit": (0, 121, 113, 3287)}
    MOOD = "press 3\n"
    CLIPS, PARTS, BONES = 130, 5, 130  # there are 160 clips and six parts; and in her still faces and poses all of her hair swings: 113 bones
    ENDS = "Ctr_Wis_L_String_C_06", "Ctr_Wis_R_String_C_06"
    EARS = tuple(f"Ctr_Wis_{side}_Ear_0{i}" for side in "LR" for i in (1, 2))
    KNOTS = "Ctr_Wis_F_Knot_01", "Ctr_Wis_B_Knot_01", *(f"Ctr_Wis_{side}_Knot_{which}_01" for side in "LR" for which in "ABC")
    KEYED_ANYWAY = {"else": ENDS, "SwitchIn_Attack": (*ENDS, *EARS, "Ctr_R_Shoes_03"), "SwitchIn_Attack_End": (*ENDS, *EARS),
                    "Attack_ExSp_01_Sw_02": (*ENDS, *EARS, *KNOTS, "Ctr_R_Shoes_03"), "Attack_ExSp_01_Sw_02_End": (*ENDS, *EARS, *KNOTS)}
    STRINGS_ALIKE = 0.0015  # one at her chest that is still swinging was 1.1 mm off, once
    NOT_THERE = {"Moonlit": 29}
    OF_ITS_OWN_PARTS = {"Moonlit": 2}
    SEEN_IN_ALL = {"Lindverne_Eyebrow", "Lindverne_Face", "Lindverne_Hair", "Lindverne_HairShadow"}
    UNTEXTURED = []
    ALONE = {"Moonlit": ["S3CH04_StreetChasePose", "S3CH04_TeaShopTalkPose"]}
    AFTER_SHORT_CLIPS = True
    DANCES = picked("UI_CharSel_Loop_03"), picked("MC_Sprint_Loop")
    LOOPS = "Gal_Think_Loop", "Gal_Sad_Loop", "Gal_Special02_Loop", "MC_Stand_Idle01_Loop", "MC_Stand_Think_Loop", "UI_CharSel_Loop_03"
    CUT_SHORT = 1.5, 0.15
    OF_ITS_OWN = ()


@unittest.skipUnless(any(FOLDER.glob("Campus-Lead.*.outfit")), "there is no game data of Campus Lead's outfits here")
class CampusLeadsOutfits(HerOutfits):
    """All of the above for Sunbringer's other form. She has one dance, which is Sunna's: two clips that go round stand for two here as well. Moonlit has a clip of its own for the main page of the menus, a shorter one, which is played instead of the
    default outfit's, and in which her weapon is not seen."""
    WHO = "Campus-Lead"
    FIGHTS, SPECIALS = False, ()
    WORKED_OUT = {"Together_ReDreamingAngel": HerOutfits.BY_ITS_CLOTHES["Together_ReDreamingAngel"]}  # not Sunna's dance: in that her arms are the same in both
    NOT_COMPARED = {"Moonlit": (1, 104, 60, 1501)}  # two of them her hairpins in the dance
    MOOD = "press 3\n"
    CLIPS, PARTS, BONES = 115, 5, 110  # there are 122 clips and seven parts; and in her still faces and poses all of her hair and skirt swing: 60 bones
    NOT_THERE = {"Moonlit": 11}  # her wristbands and her collar
    OF_ITS_OWN_PARTS = {"Moonlit": 2}
    SEEN_IN_ALL = {"CampusLead_Eyebrow", "CampusLead_Face", "CampusLead_Hair", "CampusLead_HairShadow", "CampusLead_Weapon"}
    UNTEXTURED = []
    ALONE = {"Moonlit": ["S3CH04_CampusPlayPose", "S3CH04_CampusRunPose"]}
    OF_ANOTHER_LENGTH = "UI_MainPage_01",
    AFTER_SHORT_CLIPS = True
    DANCES = picked("UI_CharSel_Loop_02"), picked("MC_Sprint_Loop")
    LOOPS = "Gal_Think_Loop", "Gal_Sad_Loop", "Gal_Special_Loop", "MC_Stand_Think_Loop", "UI_CharSel_Loop_03", "Gacha_Loop"
    CUT_SHORT = 1.35, 0.15
    COMPARED = 220, 170  # she has 190 bones, and 213 in Moonlit
    HOLDS = "Gacha_Loop"
    OF_ITS_OWN = "UI_MainPage_01",


if __name__ == "__main__":
    unittest.main()
