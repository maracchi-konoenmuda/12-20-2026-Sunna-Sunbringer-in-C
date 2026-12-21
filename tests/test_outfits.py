"""Changing somebody's outfit while they go on with what they do, with made-up characters who have a file for each outfit."""

import math
import random
import struct
import unittest
from unittest import mock

import made_up
import test_driving
import test_gaze
import test_playing
from hidden_run import HiddenRun
from made_up import (DANCE, NO_BONE, POSITION, ROTATION, SHAPE, STAND, bone, box, character, clip, cloth, joint, material, part, plain, point,
                     sealed, shape, track, worn)

RED, BLUE = (255, 0, 0), (0, 0, 255)
SAME = ("clip", "moment", "passing into it", "facing", "place", "driven", "marks on the ground", "looks at the camera", "expression")


def lists_of(make):
    """What a test makes up somebody of, before it is a file."""
    with mock.patch.dict(make.__globals__, character=lambda **lists: lists):
        return make()


def dressed(make):
    """Somebody, and the same in another outfit: it is blue, and has a sash that the default outfit has not and no clip knows of."""
    lists = lists_of(make)
    default = character(**{**lists, "textures": [plain(*RED, 255)]})
    count, sash = len(lists["bones"]), part("sash", *box((-0.05, -0.05, -0.05), (0.05, 0.05, 0.05)), joints=[joint(len(lists["bones"]))])
    same = [range(count), [], range(len(lists.get("shapes", ()))), range(len(lists["clips"]))]
    return default, character(**{**lists, "textures": [plain(*BLUE, 255)], "bones": [*lists["bones"], bone("sash", 0, (0, 0.2, 0.1))],
                                 "parts": [*lists["parts"], sash], "clips": [worn(one) for one in lists["clips"]]},
                              outfit="Blue", over=(default, [[*same[0], -1], [-1], *same[2:]]))


def of_two_boxes():
    """Her default outfit has a hat, and in the other she has a bag: each on a bone that the other has not. Her hand is another bone in each by its
    number. In her dance her hand and her bag go up and down."""
    small = box((-0.1, -0.1, -0.1), (0.1, 0.1, 0.1))
    hip, hat, hand = bone("hip", -1, (0, 0.5, 0)), bone("hat", 0, (0, 0.6, 0)), bone("hand", 0, (0.5, 0, 0))
    up = [track(POSITION, 2, (0.5, 0, 0), (0.5, 0.4, 0), (0.5, 0, 0)), track(SHAPE, 1, (0,), (1,), (0,))]
    clips = [clip("stand", STAND, [], 2), clip("dance", DANCE, up, 3)]
    grin = shape("grin", [(0, (0, 0.1, 0))], 1)
    default = character(bones=[hip, hat, hand], textures=[plain(*RED, 255)], shapes=[shape("tilt", [(0, (0, 0.1, 0))], 0), grin],
                        parts=[part("hat", *small, joints=[joint(1)]), part("hand", *small, joints=[joint(2)])], clips=clips)
    blue = character(bones=[hip, hand, bone("bag", 0, (-0.5, 0, 0))], textures=[plain(*RED, 255), plain(*BLUE, 255)][1:], materials=[material(1)],
                     shapes=[grin], parts=[part("bag", *small, joints=[joint(2)]), part("hand", *small, joints=[joint(1)])],
                     clips=[worn(clips[0]), worn(clips[1], track(POSITION, 2, (-0.5, 0, 0), (-0.5, 0.2, 0), (-0.5, 0, 0)))],
                     outfit="Blue", over=(default, [[0, 2, -1], [0, -1], [1], [0, 1]]))
    return default, blue


def turn(degrees):
    half = math.radians(degrees) / 2
    return (0, 0, math.sin(half), math.cos(half))


def with_pendants():
    """In both outfits a pendant hangs from her, and in the other one a second, which is upside down as she was built. She stands for long; in her dance
    she goes to and fro within a second."""
    small, long = box((-0.02, -0.02, -0.02), (0.02, 0.02, 0.02)), 0.3
    end = (0, -long, 0)
    bones = [bone("hip", -1, (0, 0.5, 0)), bone("strap", 0, (0, 1, 0)), bone("bell", 1, end)]
    clips = [clip("stand", STAND, [], 2, rate=0.05),
             clip("dance", DANCE, [track(POSITION, 0, *[(0.3 * math.sin(i * math.pi / 5), 0.5, 0) for i in range(11)])], 11)]
    hangs = {"weight": 1}
    swings = cloth("pendant", [point(1, to_pose=0), point(1, 0, end, to_pose=0)], **hangs)
    default = character(bones=bones, parts=[part("bell", *small, joints=[joint(2)])], clips=clips, cloths=[swings])
    other = character(textures=[], bones=[*bones, bone("second strap", 0, (0.2, 1, 0), turn(170)), bone("second bell", 3, end)],
                      parts=[part("bell", *small, joints=[joint(2)]), part("second bell", *small, joints=[joint(4)])], clips=[worn(c) for c in clips],
                      cloths=[cloth("second", [point(3, to_pose=0), point(3, 0, end, to_pose=0)], **hangs), swings],
                      outfit="Blue", over=(default, [[0, 1, 2, -1, -1], [0], [], [0, 1]]))
    return default, other


class Outfits(HiddenRun):
    def after(self, script, who, *options, **more):
        """Of somebody and their other outfit. The buttons are there."""
        done = self.run_viewer(f"resize 640 480\n{script}report now.txt\n", *options, **{"character": who[0], "outfits": {"Blue": who[1]}, "buttons": True, **more})
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return self.report("now.txt")

    @staticmethod
    def at(report, called):
        return [float(x) for x in report[f"bone {called}"].split()]

    def button(self, report):
        """What the button of the outfits says, and whether it is on; None if there is none."""
        says = report.get("button Outfit")
        return says and (says.split(": ")[0], says.split(", ")[-1])

    @staticmethod
    def middle_of_button(report):
        left, top, right, bottom = map(int, report["button Outfit"].split(": ")[1].split(",")[0].split())
        return f"{(left + right) // 2} {(top + bottom) // 2}"


class Changing(Outfits):
    def test_a_key_and_a_button_change_it_and_say_which_she_wears(self):
        two = of_two_boxes()
        before = self.after("", two)
        self.assertEqual((before["outfit"], self.button(before)), ("Default", ("Default", "off")))
        blue = self.after("press V\n", two)
        self.assertEqual((blue["outfit"], self.button(blue)), ("Blue", ("Blue", "on")))
        self.assertEqual(self.button(self.after("press V\npress V\n", two)), ("Default", "off"))
        self.assertEqual(self.after(f"click {self.middle_of_button(before)}\n", two)["outfit"], "Blue")

    def test_who_has_one_outfit_has_no_button_for_it(self):
        report = self.after("press V\n", of_two_boxes(), outfits={})
        self.assertEqual((report["outfit"], self.button(report)), ("Default", None))

    def test_all_that_is_seen_is_of_the_outfit_she_wears(self):
        two = of_two_boxes()
        self.after("press H\npicture default.png\npress V\npicture blue.png\nreport blue.txt\npress V\npicture again.png\n", two)
        default, blue, again = (self.picture(f"{name}.png") for name in ("default", "blue", "again"))
        is_red, is_blue = (lambda *c: c == RED), (lambda *c: c == BLUE)
        self.assertIsNone(default.box_of(is_blue))
        self.assertIsNone(blue.box_of(is_red))
        self.assertEqual(default.rows, again.rows)
        left, _, right, _ = blue.box_of(is_blue)
        self.assertGreater(right - left, 200, "bag and hand are over a metre from one end to the other")
        self.assertEqual(self.report("blue.txt")["shown parts"], "bag, hand")

    def test_the_graphics_card_has_all_outfits_before_one_is_worn(self):
        report = self.after("picture x.png\n", of_two_boxes())
        self.assertEqual(report["on the graphics card"], "Somebody, Somebody in Blue")

    def test_a_clip_moves_what_both_have_and_what_only_the_other_has(self):
        """The hand goes by the track in the default outfit's file, by whichever number it is there, and so does its shape. The bag goes by a track that only
        the file of the other outfit has, as nothing of the default outfit is on that bone: that is how Sunna's shoulders are."""
        two = of_two_boxes()
        for script, hand, bag in (("press V\npress 1\nwait 3.1\n", 0.9, 0.7), ("press 1\nwait 3.1\npress V\n", 0.9, 0.7), ("press V\nwait 3\n", 0.5, 0.5)):
            report = self.after(script + "press Space\n", two)
            seconds = float(report["moment"].split()[0])
            share = 1 - abs(seconds - 0.1) / 0.1 if report["clip"] == "dance" else 0
            self.assertAlmostEqual(self.at(report, "hand")[1], 0.5 + 0.4 * share, delta=0.001)
            self.assertAlmostEqual(self.at(report, "bag")[1], 0.5 + 0.2 * share, delta=0.001)
            self.assertAlmostEqual(float(report["shape hand grin"]), share, delta=0.01)


class GoingOn(Outfits):
    """With the change she is just where, and as, she is without it: then, a moment later, and long after."""

    def assert_goes_on(self, make, script):
        who = dressed(make)
        for later in (0, 0.05, 0.4, 2.5):
            with self.subTest(script=script, later=later):
                without = self.after(f"{script}wait {later}\n" if later else script, who)
                changed = self.after(f"{script}press V\nwait {later}\n" if later else f"{script}press V\n", who)
                self.assertEqual((without["outfit"], changed["outfit"]), ("Default", "Blue"))
                self.assertEqual([changed.get(what) for what in SAME], [without.get(what) for what in SAME])
                for what, was in without.items():
                    if what.startswith(("bone ", "shape ", "camera")):
                        for a, b in zip(was.split(), changed[what].split()):
                            self.assertAlmostEqual(float(a), float(b), delta=0.0003, msg=what)

    def test_standing_and_in_a_dance(self):
        for script in ("wait 0.33\n", "press 1\nwait 1.23\n"):
            self.assert_goes_on(test_playing.actor, script)

    def test_while_one_clip_passes_into_the_next(self):
        self.assert_goes_on(test_playing.actor, "wait 0.3\npress 1\nwait 0.1\n")

    def test_in_a_mood_that_is_held_and_as_it_ends(self):
        self.assert_goes_on(test_playing.actor, "hold 3\nwait 1.7\n")
        self.assert_goes_on(test_playing.actor, "hold 3\nwait 1.7\nlet go\nwait 0.1\n")

    def test_a_key_still_holds_what_it_began(self):
        who = dressed(test_playing.actor)
        self.assertEqual(self.after("hold 3\nwait 1\npress V\nwait 5\n", who)["clip"], "glad, loop")
        self.assertEqual(self.after("hold 3\nwait 1\npress V\nwait 5\nlet go 3\nwait 3\n", who)["clip"], "stand")

    def test_with_an_expression_that_is_worn_comes_or_goes(self):
        for script in ("press R\nwait 1\n", "press R\nwait 0.07\n", "press R\nwait 1\npress R\nwait 0.07\n"):
            self.assert_goes_on(test_playing.actor, script)

    def test_while_she_looks_at_the_camera(self):
        for seconds in (0.2, 3):
            self.assert_goes_on(test_gaze.somebody, f"drag -100 0\npress G\nwait {seconds}\n")

    def test_while_she_is_driven(self):
        """As she sets off, on her way, as one clip is mixed into another, as another crossing cuts that short, as she turns back and as she stops."""
        for script in ("hold S\nwait 0.13\n", "hold S\nwait 1.5\n", "hold S\nhold D\nwait 1.55\nlet go D\nhold Ctrl\nwait 0.05\n",
                       "hold S\nwait 1.5\nhold Ctrl\nwait 0.03\nlet go Ctrl\nwait 0.03\n", "hold S\nwait 1.5\nlet go S\nhold W\nwait 0.2\n",
                       "press 1\nwait 0.35\nhold D\nwait 0.1\n", "hold S\nwait 1.5\nlet go S\nwait 0.2\n"):
            self.assert_goes_on(test_driving.walker, script)

    def test_an_outfit_put_on_again_goes_on_from_now_and_not_from_when_it_was_taken_off(self):
        who = dressed(test_playing.actor)
        without = self.after("wait 1\npress 1\nwait 1.9\n", who)
        self.assertEqual(self.at(self.after("wait 1\npress V\npress 1\nwait 0.7\npress V\nwait 1.2\n", who), "hand"), self.at(without, "hand"))


class WhatSwings(Outfits):
    def film(self, script, seconds, who):
        names = range(round(seconds * 100) + 1)
        self.after(script + "".join(f"report {i}.txt\nwait 0.01\n" for i in names), who)
        self.assertEqual(self.report("now.txt")["outfit"], "Blue" if "press V" in script else "Default")
        return [self.report(f"{i}.txt") for i in names]

    def test_what_both_have_swings_on_as_it_did(self):
        who = with_pendants()
        without, changed = self.film("press 1\nwait 1.37\n", 1, who), self.film("press 1\nwait 1.37\npress V\n", 1, who)
        self.assertGreater(max(math.dist(self.at(a, "bell"), self.at(b, "bell")) for a, b in zip(without, without[20:])), 0.1, "it does not swing")
        for a, b in zip(without, changed):
            self.assertLess(math.dist(self.at(a, "bell"), self.at(b, "bell")), 0.012)  # a step of the swinging lies between them

    def test_what_she_puts_on_hangs_already_and_does_not_fly_off(self):
        """She stands: it is at rest from the first. She dances: it goes along with her. As she was built it points up."""
        who = with_pendants()
        for report in self.film("wait 1\npress V\n", 1, who):
            self.assertLess(math.dist(self.at(report, "second bell"), (0.2, 1.2, 0)), 0.002)
        film = self.film("press 1\nwait 1.37\npress V\n", 1, who)
        for before, now in zip(film, film[1:]):
            self.assertLess(math.dist(self.at(before, "second bell"), self.at(now, "second bell")), 0.04)  # she goes at 1.9 m/s at most
            self.assertLess(self.at(now, "second bell")[1], 1.45)


class Remembered(Outfits):
    def test_the_viewer_starts_with_the_outfit_that_was_worn_last(self):
        who = of_two_boxes()
        self.after("press V\n", who, "--choices", "kept.txt")
        again = self.after("", who, "--choices", "kept.txt")
        self.assertEqual((again["outfit"], self.button(again)), ("Blue", ("Blue", "on")))
        self.assertNotIn("card", again)
        self.after("press V\n", who, "--choices", "kept.txt")
        self.assertEqual(self.after("", who, "--choices", "kept.txt")["outfit"], "Default")

    def test_one_that_is_gone_is_told_and_she_wears_the_one_that_is_there(self):
        who = of_two_boxes()
        self.after("press V\n", who, "--choices", "kept.txt")
        without = self.after("press 1\n", who, "--choices", "kept.txt", outfits={})
        self.assertEqual((without["outfit"], without["clip"]), ("Default", "dance"))
        for word in ("Blue", "not there any more", "Default", "README.md"):
            self.assertIn(word, without["card"])
        self.assertEqual(self.after("", who, "--choices", "kept.txt")["outfit"], "Blue", "it is back, and so is the choice")

    def test_a_damaged_one_is_told_and_passed_over(self):
        who = of_two_boxes()
        self.after("press V\n", who, "--choices", "kept.txt")
        for options in ((), ("--choices", "kept.txt")):
            report = self.after("press V\n", who, *options, outfits={"Blue": who[1][:-1]})
            self.assertEqual((report["game data"], report["outfit"], self.button(report)), ("found", "Default", None))
            for word in ("somebody.Blue.outfit", "cut off", "Default"):
                self.assertIn(word, report["card"])
        report = self.after("press V\n", who, outfits={"Blue": who[1], "Azure": who[1][:-1], "Torn-Dress": b""})
        self.assertEqual(report["outfit"], "Blue", "the others are there all the same")
        self.assertIn("Torn Dress", report["card"])


class ThatDoNotGoTogether(Outfits):
    def told(self, body, who):
        report = self.after("press V\n", who, outfits={"Blue": body})
        self.assertEqual(report["outfit"], "Default")
        return report["card"]

    def test_an_outfit_of_another_file_is_refused(self):
        who = of_two_boxes()
        self.assertIn("not made together", self.told(dressed(test_playing.actor)[1], who))
        self.assertIn("not made together", self.told(who[0], who))
        done = self.after("", (who[1], who[1]), outfits={})
        self.assertIn("that of an outfit", done["told"])

    def test_what_it_says_of_the_default_outfit_has_to_be_so(self):
        who = of_two_boxes()
        first = made_up.HEAD.size + 64 + 64 + 32
        for number, value in ((0, 3), (0, -2), (1, 0), (3, 1), (5, 2), (6, 1), (6, 2)):
            with self.subTest(number=number, value=value):
                body = bytearray(who[1][made_up.HEAD.size:])
                struct.pack_into("<i", body, first - made_up.HEAD.size + 4 * number, value)
                self.told(sealed(bytes(body)), who)

    def test_one_in_which_she_is_driven_otherwise_is_refused(self):
        lists = lists_of(test_driving.walker)
        default = character(**lists)
        count = len(lists["bones"])
        other = character(**{**lists, "clips": [worn(c) for c in lists["clips"]], "driving": made_up.NOT_DRIVEN, "textures": []}, outfit="Blue",
                          over=(default, [range(count), [0], [0], range(len(lists["clips"]))]))
        self.assertIn("driven otherwise", self.told(other, (default, other)))

    def test_no_change_in_it_brings_the_viewer_down(self):
        random.seed(18)
        default, good = dressed(test_driving.walker)
        for _ in range(60):
            body = bytearray(good[made_up.HEAD.size:])
            for _ in range(random.choice((1, 3))):
                at = random.randrange(128, len(body) // 4) * 4 if random.random() < 0.5 else random.randrange(128, 128 + 32 + 4 * 24)
                struct.pack_into("<I", body, at // 4 * 4, random.choice((0, 1, 2, 7, 0x7FFFFFFF, 0xFFFFFFFF, 0x7FC00000, random.getrandbits(32))))
            self.after("press V\nhold S\nwait 0.5\npress V\npress V\npress 1\nwait 0.3\npress R\nwait 0.1\npicture x.png\n", (default, sealed(bytes(body))))


class LookingBack(Outfits):
    def test_she_is_looked_back_at_as_far_as_the_change_and_no_further(self):
        who = dressed(test_playing.actor)
        report = self.after("wait 0.5\nwait 0.5\npress V\nwait 0.2\nwait 0.2\n" + "press Comma\n" * 9, who)
        self.assertEqual((report["recorded"].split(",")[:2]), ["1.000000 to 1.400000 s", " 3 pictures"])
        self.assertEqual((report["their time"], report["outfit"], report["seen"]), ("1.000000 s", "Blue", "paused, looking back"))

    def test_whoever_changes_it_while_she_is_looked_back_at_has_her_live_again(self):
        who = dressed(test_playing.actor)
        for back in ("press Space\n", "press Comma\npress Comma\n", "press Backspace\nwait 0.3\n"):
            report = self.after("press 1\n" + "wait 0.1\n" * 10 + back + "press V\nreport then.txt\nwait 0.1\n", who)
            then = self.report("then.txt")
            self.assertEqual((then["seen"], then["their time"], then["outfit"]), ("live", "1.000000 s", "Blue"))
            self.assertEqual((report["seen"], report["their time"]), ("live", "1.100000 s"))


class TheList(Outfits):
    def test_it_stays_open_and_searched_and_picks_for_the_outfit_she_wears(self):
        who = dressed(test_playing.actor)
        script = "press L\ntype j\nwait 0.1\n"
        self.assertEqual(self.after(script + "press Enter\nwait 0.1\n", who)["clip"], "jump")
        change = f"click {self.middle_of_button(self.after(script, who))}\n"
        report = self.after(script + change, who)
        self.assertEqual((report["outfit"], report["list"], report["search"]), ("Blue", "open", "j"))
        self.assertIn("chosen", next(v for v in report.values() if v.endswith("| jump | jump | ")))
        self.assertEqual(self.after(script + change + "press Enter\nwait 0.1\n", who)["clip"], "jump")

    def test_of_a_dance_it_says_in_which_outfits_there_is_one_and_where_nothing_moves_their_clothes(self):
        lists = lists_of(test_playing.actor)
        default = character(**lists)
        count, which = len(lists["bones"]), range(len(lists["clips"]))

        def of(called, leaves, clips=which):
            return character(**{**lists, "textures": [], "clips": [worn(lists["clips"][i], leaves_outfit=leaves) for i in clips]}, outfit=called,
                             over=(default, [range(count), [0], range(len(lists.get("shapes", ()))), clips]))
        outfits = {"Blue": of("Blue", 0), "Red": of("Red", 1)}
        for script, wears in (("", "Default"), ("press V\n", "Blue"), ("press V\npress V\n", "Red")):
            report = self.after(f"{script}press L\ntype a\n", (default, b""), outfits=outfits)
            self.assertEqual(report["outfit"], wears)
            rows = {v.split(" | ")[1]: report.get("about " + k) for k, v in report.items() if k.startswith("row ") and v.count(" | ") == 3}
            self.assertGreater(len(rows), 4)
            self.assertEqual(rows.pop("dance"), "In the outfits Default, Blue and Red. In Red nothing moves its own clothes: they only swing.")
            for name, about in rows.items():
                self.assertEqual(about, "No clip moves what only Red has here: it only swings." if wears == "Red" else None, name)


if __name__ == "__main__":
    unittest.main()
