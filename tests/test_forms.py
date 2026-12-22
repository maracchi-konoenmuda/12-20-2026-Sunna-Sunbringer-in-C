"""Changing somebody into another of their forms, with made-up characters: each form has a file of her own, with bones and clips that no other has."""

import math

import made_up
import test_driving
from hidden_run import HiddenRun
from made_up import DANCE, EXPRESSION, MOOD, NOT_DRIVEN, OTHER, POSITION, SHAPE, STAND, bone, character, clip, cloth, joint, part, plain, point, track, worn
from test_outfits import BLUE, RED, dressed, lists_of

GREEN, WHITE = (0, 255, 0), (255, 255, 255)


def day():
    """Their own form: red, and blue in her outfit Blue, which has a sash. She can be driven, has one dance and one expression, and no mood."""
    return dressed(test_driving.walker)


def night(**more):
    """Another form: green, and white in her outfit Blue, which has a sash too. She has a mood and no dance; what both have is called alike, though as clips
    they have other names and stand elsewhere in the list. A bell hangs from her lantern."""
    lists = lists_of(test_driving.walker)
    lantern, down = len(lists["bones"]), (0, -0.3, 0)
    bones = [bone("night root"), bone("night hips", 0, (0, 0.8, 0)), *lists["bones"][2:], bone("lantern", 1, (0.5, 0.2, 0)), bone("bell", lantern, down)]
    clips = list(lists["clips"])
    clips[0] = clip("night stand", STAND, [track(POSITION, 0, (0, 0, 0))], 21, plain="stand")
    clips[7] = clip("night nod, start", MOOD, [track(POSITION, 1, (0, 0.8, 0), (0, 1, 0))], 2, rate=1, goes_round=0, plain="nod, start", button="nod")
    clips[8:] = [clip("night only", OTHER, [], 2), clip("night face", EXPRESSION, [track(SHAPE, 0, (0.9,))], 2, plain="face")]
    small = made_up.box((-0.1, -0.1, -0.1), (0.1, 0.1, 0.1))
    lists.update({"bones": bones, "clips": clips, "called": "Night", "cloths": [cloth("bell", [point(lantern), point(lantern, 0, down)], weight=1)],
                  "parts": [*lists["parts"], part("lantern", *small, joints=[joint(lantern)])], **more})
    default = character(**{**lists, "textures": [plain(*GREEN, 255)]})
    same = [[*range(len(bones)), -1], [-1], range(len(lists["shapes"])), range(len(clips))]
    return default, character(**{**lists, "textures": [plain(*WHITE, 255)], "bones": [*bones, bone("night sash", 0, (0, 0.2, 0.1))],
                                 "parts": [*lists["parts"], part("night sash", *small, joints=[joint(len(bones))])], "clips": [worn(one) for one in clips]},
                              outfit="Blue", over=(default, same))


class Forms(HiddenRun):
    @classmethod
    def setUpClass(cls):
        (cls.day, cls.day_blue), (cls.night, cls.night_blue) = day(), night()

    def after(self, script, *options, **more):
        """The buttons are there."""
        given = {"character": self.day, "outfits": {"Blue": self.day_blue, "Night.Blue": self.night_blue}, "forms": {"Night": self.night}, "buttons": True}
        done = self.run_viewer(f"resize 800 700\n{script}report now.txt\n", *options, **{**given, **more})
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return self.report("now.txt")

    @staticmethod
    def button(report, called="Form"):
        """What that button says, and whether it is on; None if there is none."""
        says = report.get(f"button {called}")
        return says and (says.split(": ")[0], says.split(", ")[-1])

    @staticmethod
    def is_on(report, called):
        return report[f"button {called}"].endswith(", on")


class Changing(Forms):
    def test_a_key_and_a_button_change_it_and_say_which_is_there(self):
        before = self.after("")
        self.assertEqual((before["character"], self.button(before)), ("Somebody", ("Somebody", "off")))
        there = self.after("press Q\n")
        self.assertEqual((there["character"], self.button(there)), ("Night", ("Night", "on")))
        back = self.after("press Q\npress Q\n")
        self.assertEqual((back["character"], self.button(back)), ("Somebody", ("Somebody", "off")))
        left, top, right, bottom = map(int, before["button Form"].split(": ")[1].split(",")[0].split())
        self.assertEqual(self.after(f"click {(left + right) // 2} {(top + bottom) // 2}\n")["character"], "Night")

    def test_all_that_is_seen_is_of_the_form_and_the_outfit_that_is_there(self):
        """Nothing of the other is left over, in either outfit, there and back."""
        self.after("press H\n" + "".join(f"picture {i}.png\nreport {i}.txt\npress {key}\n" for i, key in enumerate("QVQVQ")))
        seen = [("Somebody", "Default", RED), ("Night", "Default", GREEN), ("Night", "Blue", WHITE), ("Somebody", "Blue", BLUE), ("Somebody", "Default", RED)]
        for i, (form, outfit, colour) in enumerate(seen):
            report, picture = self.report(f"{i}.txt"), self.picture(f"{i}.png")
            self.assertEqual((report["character"], report["outfit"]), (form, outfit))
            self.assertEqual("lantern" in report["shown parts"], form == "Night")
            self.assertEqual("sash" in report["shown parts"], outfit == "Blue")
            for other in (RED, GREEN, BLUE):
                self.assertEqual(picture.box_of(lambda *c: c == other) is not None, other == colour, (i, other))
        self.assertEqual(self.picture("0.png").rows, self.picture("4.png").rows)

    def test_who_has_one_form_has_no_button_for_it(self):
        report = self.after("press Q\n", forms={}, outfits={"Blue": self.day_blue})
        self.assertEqual((report["character"], self.button(report)), ("Somebody", None))

    def test_the_other_form_comes_in_her_default_outfit_if_she_has_none_of_that_name(self):
        report = self.after("press V\npress Q\n", outfits={"Blue": self.day_blue})
        self.assertEqual((report["character"], report["outfit"], self.button(report, "Outfit")), ("Night", "Default", None))

    def test_the_graphics_card_has_all_forms_before_another_is_there(self):
        self.assertEqual(self.after("picture x.png\n")["on the graphics card"], "Somebody, Somebody in Blue, Night, Night in Blue")

    def test_the_buttons_and_the_list_are_for_the_form_that_is_there(self):
        own, there = self.after("press L\ntype night\n"), self.after("press Q\npress L\ntype night\n")
        self.assertEqual((own["found"].split()[0], there["found"].split()[0]), ("0", "4"))
        mood, dance = "button Mood  \u00b7  hold to go on - nod", "button Dance - dance"
        self.assertEqual([(mood in report, dance in report) for report in (own, there)], [(False, True), (True, False)])
        self.assertEqual(self.after("press Q\npress 3\nwait 3\n")["clip"], "night stand", "her mood is over")
        self.assertEqual(self.after("press Q\npress 3\nwait 0.4\n")["clip"], "night nod, start")
        picked = "press L\ntype only\npress Enter\n"
        self.assertEqual(self.after("press Q\n" + picked)["clip"], "night only")

    def test_of_a_dance_the_list_names_the_outfits_of_the_form_that_is_there(self):
        there = self.after("press Q\npress Q\npress L\ntype dance\n")
        self.assertIn("In the outfits Default and Blue.", [value for name, value in there.items() if name.startswith("about row")])


class GoingOn(Forms):
    """Whoever comes is where the other was, faces as she did and is as fast."""

    @staticmethod
    def place(report):
        return [float(x) for x in (*report["place"].split(), report["facing"].split()[0])]

    @staticmethod
    def at(report, called):
        return [float(x) for x in report[f"bone {called}"].split()]

    def test_she_stands_where_the_other_stood_and_faces_as_she_did(self):
        script = "hold D\nwait 1\nlet go D\nwait 3\npress 1\nwait 0.33\n"
        before, after = self.after(script), self.after(script + "press Q\n")
        self.assertEqual((before["clip"], after["clip"], after["moment"].split()[0]), ("dance", "night stand", "0.0000"))
        self.assertEqual(self.place(before), self.place(after))
        self.assertGreater(abs(self.place(before)[0]), 1)
        self.assertGreater(abs(self.place(before)[2]), 45)
        self.assertEqual(before["their time"], after["their time"])

    def test_driven_she_goes_on_as_fast_and_the_same_way(self):
        for hold, clip_of_it in (("", "run"), ("hold Ctrl\n", "walk"), ("hold Shift\n", "sprint")):
            with self.subTest(clip=clip_of_it):
                script = f"{hold}hold D\nwait 1.5\n"
                there, at_once = self.after(script), self.after(script + "press Q\n")
                self.assertEqual((at_once["character"], at_once["clip"], at_once["driven"]), ("Night", clip_of_it, "yes"))
                for a, b in zip(self.place(there), self.place(at_once)):
                    self.assertAlmostEqual(a, b, delta=0.03)
                without, later = self.after(script + "wait 1\n"), self.after(script + "press Q\nwait 1\n")
                self.assertEqual(later["marks on the ground"], "1.00")
                for a, b in zip(self.place(without), self.place(later)):
                    self.assertAlmostEqual(a, b, delta=0.03)

    def test_asked_no_longer_to_go_she_comes_to_stand(self):
        report = self.after("hold D\nwait 1.5\npress Q\nwait 0.5\nlet go D\nwait 3\n")
        self.assertEqual((report["clip"], report["driven"]), ("night stand", "no"))
        braking = self.after("hold D\nwait 1.5\nlet go D\nwait 0.2\npress Q\n")
        self.assertEqual((braking["clip"], braking["driven"]), ("night stand", "no"))

    def test_who_cannot_be_driven_stands_and_the_other_is_driven_again_after_her(self):
        still, still_blue = night(driving=NOT_DRIVEN)
        data = {"forms": {"Night": still}, "outfits": {"Blue": self.day_blue, "Night.Blue": still_blue}}
        report = self.after("hold D\nwait 1.5\npress Q\nwait 0.5\n", **data)
        self.assertEqual((report["clip"], report["driven"]), ("night stand", "no"))
        report = self.after("hold D\nwait 1.5\npress Q\nwait 0.5\npress Q\nwait 1.5\n", **data)
        self.assertEqual((report["character"], report["clip"], report["driven"]), ("Somebody", "run", "yes"))

    def test_the_expression_of_that_name_stays_on(self):
        there = self.after("press R\nwait 1\npress Q\n")
        self.assertEqual((there["expression"], there["shape body smile"]), ("night face", "0.9000"))
        self.assertTrue(self.is_on(there, "Face, with any clip - night face"))
        self.assertEqual(self.after("press R\nwait 1\npress Q\nwait 1\npress Q\nwait 1\n")["expression"], "face")
        self.assertEqual(self.after("press R\nwait 1\npress Q\npress R\npress Q\nwait 1\n")["expression"], "that of the clip")

    def test_a_form_that_comes_again_does_not_bring_what_was_asked_of_her_before(self):
        report = self.after("press R\npress 1\nwait 1\npress Q\nwait 0.1\npress R\nwait 3\npress Q\n")
        self.assertEqual((report["clip"], report["moment"].split()[0], report["expression"]), ("stand", "0.0000", "that of the clip"))

    def test_what_hangs_on_her_hangs_as_it_did_wherever_she_comes(self):
        at_rest = self.after("press Q\nwait 3\n")
        far = math.dist(self.at(at_rest, "lantern"), self.at(at_rest, "bell"))
        self.after("hold D\nwait 2\nlet go D\nwait 3\npress Q\n" + "".join(f"report {i}.txt\nwait 0.02\n" for i in range(20)))
        for i in range(20):
            report = self.report(f"{i}.txt")
            lantern, bell = self.at(report, "lantern"), self.at(report, "bell")
            self.assertAlmostEqual(math.dist(lantern, bell), far, delta=0.001)
            self.assertLess(math.hypot(lantern[0] - bell[0], lantern[2] - bell[2]), 0.01, "it hangs straight down")


class Remembered(Forms):
    def kept(self, script, **more):
        return self.after(script, "--choices", "kept.txt", **more)

    def test_the_viewer_starts_with_the_form_that_was_there_last_in_her_outfit(self):
        self.kept("press V\npress Q\npress R\n")
        again = self.kept("")
        self.assertEqual((again["character"], again["outfit"], again["expression"], self.button(again)), ("Night", "Blue", "night face", ("Night", "on")))
        self.assertNotIn("card", again)
        self.kept("press Q\n")
        again = self.kept("")
        self.assertEqual((again["character"], again["outfit"], again["expression"]), ("Somebody", "Blue", "face"))

    def test_what_is_chosen_holds_whichever_form_is_there(self):
        self.kept("press Q\npress H\npress L\n")
        kept = (self.folder / "kept.txt").read_text(encoding="utf-8").splitlines()
        self.assertTrue(all(" of Somebody: " in line for line in kept), kept)
        self.assertIn("form of Somebody: Night", kept)

    def test_one_that_is_gone_is_told_and_they_are_their_own_form(self):
        self.kept("press Q\n")
        without = self.kept("", forms={})
        self.assertEqual((without["character"], self.button(without)), ("Somebody", None))
        for word in ("form Night", "not there any more", "README.md"):
            self.assertIn(word, without["card"])
        self.assertEqual(self.kept("")["character"], "Night", "she is back, and so is the choice")

    def test_a_damaged_one_is_told_and_passed_over(self):
        report = self.after("press Q\n", forms={"Night": self.night[:-1]})
        self.assertEqual((report["game data"], report["character"], self.button(report)), ("found", "Somebody", None))
        for word in ("form Night", "somebody.Night.form", "cut off"):
            self.assertIn(word, report["card"])
        report = self.after("press Q\n", forms={"Night": self.night, "Dark-Night": b""})
        self.assertEqual(report["character"], "Night", "the others are there all the same")
        self.assertIn("form Dark Night", report["card"])

    def test_an_outfit_of_hers_that_is_damaged_leaves_her_the_others(self):
        report = self.after("press V\npress Q\n", outfits={"Blue": self.day_blue, "Night.Blue": self.night_blue[:-1]})
        self.assertEqual((report["character"], report["outfit"]), ("Night", "Default"))
        for word in ("outfit Blue", "somebody.Night.Blue.outfit"):
            self.assertIn(word, report["card"])


class LookingBack(Forms):
    SEEN = ("character", "outfit", "shown parts", "bone", "shape", "clip", "moment", "expression", "facing", "place", "keyed", "swings")

    def told(self, name):
        report = self.report(f"{name}.txt")
        return {k: v for k, v in report.items() if k.startswith(self.SEEN)}, self.button(report), self.button(report, "Outfit")

    def test_what_is_seen_again_is_the_form_that_was_there(self):
        """Backwards, picture by picture, over two changes of form and one of outfit; and live again, she who was there last goes on."""
        keys = {5: "Q", 11: "V", 17: "Q"}
        script = "press R\nhold D\nwait 0.5\n" + "".join(f"wait 0.02\nreport live {i}.txt\n" + (f"press {keys[i]}\n" if i in keys else "") for i in range(24))
        script += "press Space\n" + "".join(f"report back {i}.txt\npress Comma\n" for i in reversed(range(24))) + "press End\nwait 0.1\n"
        now = self.after(script)
        for i in range(24):
            self.assertEqual(self.told(f"back {i}"), self.told(f"live {i}"), i)
        self.assertEqual([self.told(f"back {i}")[0]["character"] for i in (5, 6, 17, 18)], ["Somebody", "Night", "Night", "Somebody"])
        self.assertEqual((now["character"], now["outfit"], now["clip"]), ("Somebody", "Blue", "run"))

    def test_a_change_while_another_is_looked_back_at_is_from_the_one_who_is_there(self):
        report = self.after("wait 0.5\npress Q\nwait 0.5\npress Backspace\nwait 0.8\nreport then.txt\npress Q\n")
        self.assertEqual((self.report("then.txt")["character"], report["character"], report["seen"]), ("Somebody", "Somebody", "live"))

    def test_the_buttons_say_what_is_seen_also_of_the_other_form(self):
        self.after("wait 0.5\npress R\nwait 1\npress Q\npress R\nwait 0.5\npress 3\nwait 0.5\npress Backspace\nwait 0.9\nreport then.txt\n")
        then = self.report("then.txt")
        self.assertEqual((then["character"], then["expression"]), ("Somebody", "face"))
        self.assertTrue(self.is_on(then, "Face, with any clip - night face"))
        self.assertTrue(self.is_on(then, "Stand"))
