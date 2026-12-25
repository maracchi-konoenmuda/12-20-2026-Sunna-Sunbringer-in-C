"""Changing somebody into another of their forms, with made-up characters: each form has a file of her own, with bones and clips that no other has."""

import math

import made_up
import test_driving
from hidden_run import HiddenRun
from made_up import DANCE, EXPRESSION, MOOD, NOT_DRIVEN, OTHER, POSITION, SHAPE, STAND, bone, character, clip, cloth, joint, part, plain, point, track, worn
from test_outfits import BLUE, RED, dressed, lists_of

GREEN, WHITE = (0, 255, 0), (255, 255, 255)


def day(by_clip=False):
    """Their own form: red, and blue in her outfit Blue, which has a sash. She can be driven, has one dance and one expression, and no mood."""
    def make():
        lists = lists_of(test_driving.walker)
        return character(**{**lists, "clips": [*lists["clips"], *(changing("Night", True) if by_clip else [])]})
    return dressed(make)


UNDER = (0, -2, 0.8)  # where whoever is not there is in a clip in which one form leaves and the other comes
AWAY, UP = [(-0.4 * i, 0, 0) for i in range(6)], [UNDER, UNDER, (0, -1.4, 0.5), (0, -0.7, 0.2)]  # one goes 2 m aside within half a second, the other is there after 0.4 s


def changing(into, first):
    """Somebody's part in both clips by which the two forms change into one another, each a second long. She leaves by the first of them or by the other."""
    leaves, comes = [*AWAY, *[UNDER] * 5], [*UP, *[(0, 0, 0)] * 7]
    clips = [clip("to and fro", OTHER, [track(POSITION, 0, *leaves)], 11, goes_round=0, becomes=into, gone_at=0.5),
             clip("fro and to", OTHER, [track(POSITION, 0, *comes)], 11, goes_round=0)]
    if first:
        return clips
    return [clip("to and fro", OTHER, [track(POSITION, 0, *comes)], 11, goes_round=0),
            clip("fro and to", OTHER, [track(POSITION, 0, *leaves)], 11, goes_round=0, becomes=into, gone_at=0.5)]


def night(by_clip=False, faces=(), **more):
    """Another form: green, and white in her outfit Blue, which has a sash too. She has a mood and no dance; what both have is called alike, though as clips
    they have other names and stand elsewhere in the list. A bell hangs from her lantern. More faces come after her own, which is her ninth clip."""
    lists = lists_of(test_driving.walker)
    lantern, down = len(lists["bones"]), (0, -0.3, 0)
    bones = [bone("night root"), bone("night hips", 0, (0, 0.8, 0)), *lists["bones"][2:], bone("lantern", 1, (0.5, 0.2, 0)), bone("bell", lantern, down)]
    clips = list(lists["clips"])
    clips[0] = clip("night stand", STAND, [track(POSITION, 0, (0, 0, 0))], 21, plain="stand")
    clips[7] = clip("night nod, start", MOOD, [track(POSITION, 1, (0, 0.8, 0), (0, 1, 0))], 2, rate=1, goes_round=0, plain="nod, start", button="nod")
    clips[8:] = [clip("night only", OTHER, [], 2), clip("night face", EXPRESSION, [track(SHAPE, 0, (0.9,))], 2, plain="face"), *faces,
                 *(changing("Somebody", False) if by_clip else [])]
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
        there = self.after("press Form\n")
        self.assertEqual((there["character"], self.button(there)), ("Night", ("Night", "on")))
        back = self.after("press Form\npress Form\n")
        self.assertEqual((back["character"], self.button(back)), ("Somebody", ("Somebody", "off")))
        left, top, right, bottom = map(int, before["button Form"].split(": ")[1].split(",")[0].split())
        self.assertEqual(self.after(f"click {(left + right) // 2} {(top + bottom) // 2}\n")["character"], "Night")

    def test_all_that_is_seen_is_of_the_form_and_the_outfit_that_is_there(self):
        """Nothing of the other is left over, in either outfit, there and back."""
        self.after("press H\n" + "".join(f"picture {i}.png\nreport {i}.txt\npress {key}\n" for i, key in enumerate(["Form", "V", "Form", "V", "Form"])))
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
        report = self.after("press Form\n", forms={}, outfits={"Blue": self.day_blue})
        self.assertEqual((report["character"], self.button(report)), ("Somebody", None))

    def test_the_other_form_comes_in_her_default_outfit_if_she_has_none_of_that_name(self):
        report = self.after("press V\npress Form\n", outfits={"Blue": self.day_blue})
        self.assertEqual((report["character"], report["outfit"], self.button(report, "Outfit")), ("Night", "Default", None))

    def test_the_graphics_card_has_all_forms_before_another_is_there(self):
        self.assertEqual(self.after("picture x.png\n")["on the graphics card"], "Somebody, Somebody in Blue, Night, Night in Blue")

    def test_the_buttons_and_the_list_are_for_the_form_that_is_there(self):
        own, there = self.after("press L\ntype night\n"), self.after("press Form\npress L\ntype night\n")
        self.assertEqual((own["found"].split()[0], there["found"].split()[0]), ("0", "4"))
        mood, dance = "button Mood  \u00b7  hold to go on - nod", "button Dance - dance"
        self.assertEqual([(mood in report, dance in report) for report in (own, there)], [(False, True), (True, False)])
        self.assertEqual(self.after("press Form\npress 3\nwait 3\n")["clip"], "night stand", "her mood is over")
        self.assertEqual(self.after("press Form\npress 3\nwait 0.4\n")["clip"], "night nod, start")
        picked = "press L\ntype only\npress Enter\n"
        self.assertEqual(self.after("press Form\n" + picked)["clip"], "night only")

    def test_of_a_dance_the_list_names_the_outfits_of_the_form_that_is_there(self):
        there = self.after("press Form\npress Form\npress L\ntype dance\n")
        self.assertIn("In the outfits Default and Blue.", [value for name, value in there.items() if name.startswith("about row")])


def small(called, high):
    """One more form, a box so many metres high, who does nothing but stand."""
    return character(called=called, bones=[bone("root")], parts=[part("body", *made_up.box((-0.1, 0, -0.1), (0.1, high, 0.1)))],
                     clips=[clip("stand", STAND, [track(POSITION, 0, (0, 0, 0))], 21)])


class Several(Forms):
    """The game has its figures in three sizes, by which the names of the figures count, and F5 goes by them: from the largest to the smallest, whatever their files are called. Their
    own form is the first all the same."""

    def order(self, press, start="", **more):
        """Whoever is there after each of so many changes."""
        self.after(start + "".join(f"{press}\nreport {i}.txt\n" for i in range(5)), **{"forms": {"Night": self.night, "Dawn": small("Dawn", 0.9), "Morning": small("Morning", 1.9)}, **more})
        return [self.report(f"{i}.txt")["character"] for i in range(5)]

    def test_the_key_goes_from_the_tallest_to_the_smallest_and_with_shift_the_other_way(self):
        self.assertEqual(self.order("press Form"), ["Morning", "Night", "Dawn", "Somebody", "Morning"])
        self.assertEqual(self.order("press Form", "hold Shift\n"), ["Dawn", "Night", "Morning", "Somebody", "Dawn"])
        self.assertEqual(self.order("press Form", "hold Shift\nlet go Shift\n")[0], "Morning")
        self.assertEqual(self.order("press Form", "hold Shift\nlook away\n")[0], "Morning")

    def test_so_does_the_button(self):
        left, top, right, bottom = map(int, self.after("")["button Form"].split(": ")[1].split(",")[0].split())
        click = f"click {left + 5} {(top + bottom) // 2}"
        self.assertEqual(self.order(click)[0], "Morning")
        self.assertEqual(self.order(click, "hold Shift\n")[0], "Dawn")

    def test_while_she_sprints_shift_is_for_that_alone(self):
        self.assertEqual(self.order("press Form", "hold Shift\nhold D\nwait 1\n")[0], "Morning")

    def test_who_is_as_tall_comes_by_the_name_of_her_file_and_who_cannot_be_used_not_at_all(self):
        forms = {"B": small("B", 1), "A": small("A", 1), "C": small("C", 1.2), "Bad": b""}
        self.assertEqual(self.order("press Form", forms={k: forms[k] for k in ("B", "A", "Bad")})[:3], ["A", "B", "Somebody"])
        self.assertEqual(self.order("press Form", forms={k: forms[k] for k in ("B", "Bad", "C")})[:3], ["C", "B", "Somebody"])


class Dancers(Forms):
    """Three forms who have the dance of three: a box each, one in the middle and one behind her to each side."""
    ASIDE, BEHIND = 1.25, 0.95  # metres
    TOGETHER = f"0 0 The Middle\n{-ASIDE} {-BEHIND} Left\n{ASIDE} {-BEHIND} Right\n"

    @staticmethod
    def dancers(rising=((0, 0, 0),), rate=10, goes_round=1):
        return {called: character(called=called, bones=[bone("root")], parts=[part("body", *made_up.box((-0.1, 0, -0.1), (0.1, high, 0.1)))],
                                  clips=[clip("stand", STAND, [track(POSITION, 0, (0, 0, 0))], 301), clip("Her_Together_ReDreamingAngel", DANCE, [track(POSITION, 0, *rising)], 301, rate=rate, goes_round=goes_round)])
                for called, high in (("The Middle", 1.4), ("Left", 1.7), ("Right", 1.7))}

    def after(self, script, *options, **more):
        return super().after(script, *options, **{"forms": self.dancers(), "outfits": {}, "character": small("Somebody", 1.6), "together": self.TOGETHER, **more})

    @staticmethod
    def seen_from(report):
        return [report[what] for what in ("camera", "camera looks at", "camera leans over", "view")]


class AllThree(Dancers):
    def test_they_dance_together_only_if_a_file_says_who_stands_where(self):
        self.assertIn("button All three dance", self.after(""))
        for wrong in (None, "", "0 0\n", "0 The Middle\n", self.TOGETHER + "x", self.TOGETHER.replace("Left", "Nobody"), self.TOGETHER.replace("1.25", "nan"), self.TOGETHER * 9, f"0 0 {'x' * 500}\n"):
            with self.subTest(wrong=wrong):
                there = self.after("press F6\nwait 1\n", together=wrong)
                self.assertNotIn("button All three dance", there)
                self.assertEqual(there["character"], "Somebody")

    def test_picked_from_the_list_while_they_dance_it_begins_anew_for_all_of_them(self):
        def seen(script):
            self.after(f"{script}press Home\nwait 1\npress H\npicture now.png\n", forms=self.dancers(rising=[(0, 0.003 * i, 0) for i in range(301)]))
            return self.picture("now.png").rows
        pick, begun = "press L\ntype Together\npress Enter\npress Escape\npress Escape\n", seen("press F6\n")
        self.assertFalse(seen("press F6\nwait 2\n") == begun)
        for before in ("wait 2\n", "wait 2\npress 0\nwait 1\n"):
            with self.subTest(before=before):
                self.assertTrue(seen(f"press F6\n{before}{pick}") == begun)

    def test_from_wherever_she_was_driven_she_is_in_the_middle_at_once(self):
        lists = lists_of(test_driving.walker)
        lists.update(called="The Middle", clips=[*lists["clips"], clip("Her_Together_ReDreamingAngel", DANCE, [track(POSITION, 0, (0, 0, 0))], 301)])
        forms = {**self.dancers(), "The Middle": character(**lists)}
        turns = next(i for i in range(1, 4) if self.after("press F5\n" * i, forms=forms, character=self.day)["character"] == "The Middle")
        for become in ("", "press F5\n" * turns):
            before = f"{become}hold D\nwait 1.5\n"
            driven, there, begun = (self.after(script, forms=forms, character=self.day) for script in (before, f"{before}press F6\nwait 0.02\n", "press F6\nwait 0.02\n"))
            with self.subTest(become=become):
                self.assertGreater(abs(float(driven["place"].split()[0])), 1)
                for what in ("clip", "place", "facing", "bone root", "driven"):
                    self.assertEqual(there[what], begun[what], what)

    def test_the_camera_comes_back_to_where_it_takes_in_all_three(self):
        alone, begun = self.after(""), self.after("press F6\nwait 1\n")
        self.assertEqual(begun["view"], "whole body")
        self.assertNotEqual(begun["camera"], alone["camera"])
        away = "drag 200 300\ndrag right 3000 500\nscroll right -9\nscroll left 5\n"
        for script in (f"press F6\nwait 1\n{away}press Home\nwait 1\n", f"{away}press F6\nwait 1\npress F3\nwait 1\npress Home\nwait 1\n"):
            self.assertEqual(self.seen_from(self.after(script)), self.seen_from(begun))
        self.assertEqual(self.seen_from(self.after(f"press F6\nwait 1\n{away}press 0\nwait 1\npress Home\nwait 1\n")), self.seen_from(alone))

    def test_moved_against_one_of_the_others_the_camera_stays_outside_of_her(self):
        metres = 2 * (float(self.after("press F6\nwait 1\n")["camera"].split()[2]) + 0.5) * math.tan(0.305) / 700  # for a pixel
        for side in (-1, 1):
            with self.subTest(side=side):
                self.after(f"press F6\nwait 1\ndrag right {round(side * self.ASIDE / metres)} 0\n" + "".join(f"scroll right 1\nreport {i}.txt\n" for i in range(80)))
                places = [[float(x) for x in self.report(f"{i}.txt")["camera"].split()] for i in range(80)]
                self.assertAlmostEqual(places[-1][0], side * self.ASIDE, delta=0.05)
                self.assertGreater(min(z for _, _, z in places), 0.1 + 0.04 - self.BEHIND)
                self.assertLess(places[-1][2], 0.4 - self.BEHIND, "it could be nearer")


class ToTheSong(Dancers):
    """The same dance where it belongs in the whole song: 5 seconds from the third on, of 12. Before and after it they stand."""
    SONG = Dancers.TOGETHER + "song 3 12\npart 0.1 Intro\npart 2 Build\npart 4 Chorus\npart 10 Ending\n"
    RISES = [(0, 0.003 * i, 0) for i in range(301)]

    def after(self, script, *options, **more):
        return super().after(script, *options, **{"forms": self.dancers(self.RISES, rate=60, goes_round=0), "together": self.SONG, **more})

    def bodies(self, report):
        """The bone of each of the three."""
        return [value for name, value in report.items() if name.endswith("bone root")]

    def clips(self, report):
        return [value for name, value in report.items() if name == "clip" or name.endswith(" plays")]

    def test_the_dance_begins_and_ends_for_all_three_where_it_lies_in_the_song(self):
        dance, stand = ["Her_Together_ReDreamingAngel"] * 3, ["stand"] * 3
        self.after("press F6\n" + "".join(f"wait {wait}\nreport {i}.txt\n" for i, wait in enumerate((2.6, 0.4, 4.99, 0.01, 3.9, 0.11, 1))))
        there = [self.report(f"{i}.txt") for i in range(7)]
        self.assertEqual([self.clips(one) for one in there], [stand, dance, dance, stand, stand, stand, stand])
        self.assertEqual([one.get("song") for one in there], ["2.600 of 12.000 s, Build", "3.000 of 12.000 s, Build", "7.990 of 12.000 s, Chorus", "8.000 of 12.000 s, Chorus", "11.900 of 12.000 s, Ending", None, None])
        self.assertEqual(there[1]["moment"].split()[0], "0.0000")
        self.assertEqual(there[2]["moment"].split()[0], "4.9900")
        at_once = self.after("press F6\nwait 9.5\n")  # however long the viewer was held up, all three stand since the same moment
        self.assertEqual([value.split()[0] for name, value in at_once.items() if name.endswith(" is at")], [at_once["moment"].split()[0]] * 2)
        self.assertGreater(float(at_once["moment"].split()[0]), 1)

    def test_every_frame_of_it_is_as_it_is_without_the_song(self):
        for at in (0, 0.05, 1.234, 4.9):
            with self.subTest(at=at):
                alone = self.after(f"press F6\nwait {at}\n", together=self.TOGETHER)
                for begins, script in (("song", f"press F6\nwait {3 + at:.3f}\n"), ("a part", f"press F7\npress F7\nwait {1 + at:.3f}\n")):
                    there = self.after(script)
                    self.assertEqual(self.bodies(there), self.bodies(alone), begins)
                    self.assertEqual(there["moment"], alone["moment"], begins)
        self.assertEqual(self.after("press F6\nwait 2\n", together=self.TOGETHER)["song"], "2.000 of 5.000 s, ")

    def test_the_key_begins_it_at_the_next_part_and_with_shift_at_this_or_the_one_before(self):
        def song(script):
            return self.after(script).get("song")
        self.assertEqual(song("press F7\n"), "0.100 of 12.000 s, Intro")
        self.assertEqual(song("press F7\n" * 3), "4.000 of 12.000 s, Chorus")
        self.assertEqual(song("press F7\n" * 5), "0.100 of 12.000 s, Intro")
        self.assertEqual(song("press F6\nwait 5\npress F7\n"), "10.000 of 12.000 s, Ending")
        self.assertEqual(song("press F6\nwait 6.5\nhold Shift\npress F7\n"), "4.000 of 12.000 s, Chorus")
        self.assertEqual(song("press F6\nwait 5\nhold Shift\npress F7\n"), "2.000 of 12.000 s, Build")
        self.assertEqual(song("press F7\npress F7\npress 0\nwait 1\npress F7\n"), "2.000 of 12.000 s, Build", "the one that was tried last")

    def test_begun_in_its_midst_the_dance_is_there_at_once_and_all_three_are_as_far(self):
        there = self.after("press F7\npress F7\npress F7\nwait 0.5\n")
        self.assertEqual(there["moment"].split()[0], "1.5000")
        self.assertEqual([value for name, value in there.items() if name.endswith(" is at")], ["1.5000 s"] * 2)

    def test_they_go_into_it_without_a_leap(self):
        off = [(0.2, 0, 0)] * 301
        self.after("press F6\nwait 2.5\n" + "".join(f"wait 0.02\nreport {i}.txt\n" for i in range(30)), forms=self.dancers(off, rate=60, goes_round=0))
        ways = [[float(body.split()[0]) for body in self.bodies(self.report(f"{i}.txt"))] for i in range(30)]
        self.assertAlmostEqual(ways[-1][0] - ways[0][0], 0.2, places=3)
        self.assertLess(max(abs(b - a) for one, other in zip(ways, ways[1:]) for a, b in zip(one, other)), 0.03)

    def test_stopped_anywhere_the_song_is_over_too(self):
        for at in (1, 2.8, 5, 9):
            for stop in ("press 0\n", "press L\ntype stand\npress Enter\n", "press F5\n"):
                with self.subTest(at=at, stop=stop):
                    for later in ("", "wait 4\n"):
                        there = self.after(f"press F6\nwait {at}\n{stop}{later}")
                        self.assertNotIn("song", there)
                    self.assertEqual(there["clip"], "stand")

    def test_an_outfit_in_which_one_of_them_cannot_dance_ends_it(self):
        forms = self.dancers(self.RISES, rate=60, goes_round=0)

        def blue(called, why=""):
            """That one in the outfit Blue, for which it may be said why they cannot dance in it."""
            clips = [clip("stand", STAND, [], 301), clip("Her_Together_ReDreamingAngel", DANCE, [], 301, rate=60, goes_round=0, why=why)]
            return character(called=called, bones=[bone("root")], parts=[part("body", *made_up.box((-0.1, 0, -0.1), (0.1, 1.5, 0.1)))], clips=clips, outfit="Blue", over=(forms[called], [[0], [-1], [], [0, 1]]))
        for cannot in (None, *forms):
            for changes in ("press F6\nwait 1\npress V\nwait 1.8\n", "press F6\nwait 2.8\npress V\nwait 0.01\n"):
                with self.subTest(cannot=cannot, changes=changes):
                    outfits = {f"{called}.Blue": blue(called, "It is not to be." if called == cannot else "") for called in forms}
                    there = self.after(changes + "report then.txt\nwait 1\n", forms=forms, outfits=outfits)
                    self.assertEqual(there["outfit"], "Blue")
                    self.assertEqual(self.clips(there), ["Her_Together_ReDreamingAngel"] * 3 if cannot is None else ["stand"])
                    self.assertEqual("song" in there, cannot is None)

    def test_the_song_is_heard_from_there_and_is_still_while_time_is_not_as_fast_as_it_is(self):
        def heard(script):
            return self.after("press F6\nwait 4.5\n" + script).get("song is to be heard from")
        self.assertEqual(heard(""), "4.500 s")
        self.assertEqual(heard("press F7\n"), "10.000 s")
        for still in ("press Minus\n", "press Space\n", "press Comma\n", "press 0\n", "wait 9\n"):
            self.assertIsNone(heard(still), still)
        self.assertEqual(heard("press Minus\nwait 1\npress Equals\n"), "5.000 s")

    def test_slowed_paused_and_looked_back_at_it_goes_on_from_where_it_was(self):
        self.assertEqual(self.after("press F6\nwait 2\npress -\nwait 2\n".replace("-", "Minus"))["song"], "3.000 of 12.000 s, Build")
        self.assertEqual(self.after("press F6\nwait 4.5\npress Space\nwait 3\npress End\nwait 1\n")["song"], "5.500 of 12.000 s, Chorus")
        self.assertEqual(self.after("press F6\n" + "wait 0.5\n" * 9 + "press Comma\npress Comma\n")["song"], "3.500 of 12.000 s, Build")

    def test_the_camera_takes_in_all_three_from_the_first_and_stays_where_it_is_moved_to(self):
        self.assertEqual(self.seen_from(self.after("press F6\nwait 1\n")), self.seen_from(self.after("press F6\nwait 5\n")))
        moved = "press F6\nwait 1\ndrag 200 100\nwait 1\n"
        self.assertEqual(self.seen_from(self.after(moved)), self.seen_from(self.after(moved + "press F7\nwait 3\npress F7\nwait 1\n")))

    def test_what_is_wrong_with_the_song_leaves_nobody_dancing(self):
        for wrong in ("song 3\n", "song 12 3\n", "song -1 12\n", "song nan 12\n", "part 1 Intro\n", "song 3 12\npart 2 B\npart 1 A\n", "song 3 12\npart 13 A\n", "song 3 12\npart 1\n", "song 3 12\n" + "part 1 A\n" * 99):
            with self.subTest(wrong=wrong):
                self.assertNotIn("button All three dance", self.after("", together=self.TOGETHER + wrong))
        self.assertNotIn("Part: ", " ".join(self.after("", together=self.TOGETHER)))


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
        before, after = self.after(script), self.after(script + "press Form\n")
        self.assertEqual((before["clip"], after["clip"], after["moment"].split()[0]), ("dance", "night stand", "0.0000"))
        self.assertEqual(self.place(before), self.place(after))
        self.assertGreater(abs(self.place(before)[0]), 1)
        self.assertGreater(abs(self.place(before)[2]), 45)
        self.assertEqual(before["their time"], after["their time"])

    def test_driven_she_goes_on_as_fast_and_the_same_way(self):
        for hold, clip_of_it in (("", "run"), ("hold Ctrl\n", "walk"), ("hold Shift\n", "sprint")):
            with self.subTest(clip=clip_of_it):
                script = f"{hold}hold D\nwait 1.5\n"
                there, at_once = self.after(script), self.after(script + "press Form\n")
                self.assertEqual((at_once["character"], at_once["clip"], at_once["driven"]), ("Night", clip_of_it, "yes"))
                for a, b in zip(self.place(there), self.place(at_once)):
                    self.assertAlmostEqual(a, b, delta=0.03)
                without, later = self.after(script + "wait 1\n"), self.after(script + "press Form\nwait 1\n")
                self.assertEqual(later["marks on the ground"], "1.00")
                for a, b in zip(self.place(without), self.place(later)):
                    self.assertAlmostEqual(a, b, delta=0.03)

    def test_driven_she_is_in_her_clip_only_since_she_came(self):
        """Also if the other came the same way just before, and is in the clip of that number."""
        report = self.after("hold D\nwait 1.5\npress Form\nwait 0.3\npress Form\n")
        since, now = report["state"].split(", since ")[1].split(" s")[0], report["their time"].split()[0]
        self.assertAlmostEqual(float(since), float(now), delta=0.002)

    def test_asked_no_longer_to_go_she_comes_to_stand(self):
        report = self.after("hold D\nwait 1.5\npress Form\nwait 0.5\nlet go D\nwait 3\n")
        self.assertEqual((report["clip"], report["driven"]), ("night stand", "no"))
        braking = self.after("hold D\nwait 1.5\nlet go D\nwait 0.2\npress Form\n")
        self.assertEqual((braking["clip"], braking["driven"]), ("night stand", "no"))

    def test_who_cannot_be_driven_stands_and_the_other_is_driven_again_after_her(self):
        still, still_blue = night(driving=NOT_DRIVEN)
        data = {"forms": {"Night": still}, "outfits": {"Blue": self.day_blue, "Night.Blue": still_blue}}
        report = self.after("hold D\nwait 1.5\npress Form\nwait 0.5\n", **data)
        self.assertEqual((report["clip"], report["driven"]), ("night stand", "no"))
        report = self.after("hold D\nwait 1.5\npress Form\nwait 0.5\npress Form\nwait 1.5\n", **data)
        self.assertEqual((report["character"], report["clip"], report["driven"]), ("Somebody", "run", "yes"))

    def test_the_expression_of_that_name_stays_on(self):
        there = self.after("press R\nwait 1\npress Form\n")
        self.assertEqual((there["expression"], there["shape body smile"]), ("night face", "0.9000"))
        self.assertTrue(self.is_on(there, "Face, with any clip - night face"))
        self.assertEqual(self.after("press R\nwait 1\npress Form\nwait 1\npress Form\nwait 1\n")["expression"], "face")
        self.assertEqual(self.after("press R\nwait 1\npress Form\npress R\npress Form\nwait 1\n")["expression"], "that of the clip")

    def test_an_expression_that_is_still_coming_goes_on_coming_by_her_own_clip(self):
        """Her face has a clip to come by, in which her smile waits a tenth of a second and is half there after two. The other's was put on a tenth before she came."""
        coming = clip("night face, coming", EXPRESSION, [track(SHAPE, 0, (0,), (0,), (0.45,), (0.9,))], 4, goes_round=0, then=9, button="")
        (form, blue), script = night(faces=[coming]), "press R\nwait 0.1\npress Form\n"
        smiles = [self.after(f"{script}{wait}", forms={"Night": form}, outfits={"Blue": self.day_blue, "Night.Blue": blue})["shape body smile"] for wait in ("", "wait 0.1\n", "wait 0.2\n")]
        self.assertEqual(smiles, ["0.0000", "0.4500", "0.9000"])

    def test_a_form_that_comes_again_does_not_bring_what_was_asked_of_her_before(self):
        report = self.after("press R\npress 1\nwait 1\npress Form\nwait 0.1\npress R\nwait 3\npress Form\n")
        self.assertEqual((report["clip"], report["moment"].split()[0], report["expression"]), ("stand", "0.0000", "that of the clip"))

    def test_what_hangs_on_her_hangs_as_it_did_wherever_she_comes(self):
        at_rest = self.after("press Form\nwait 3\n")
        far = math.dist(self.at(at_rest, "lantern"), self.at(at_rest, "bell"))
        self.after("hold D\nwait 2\nlet go D\nwait 3\npress Form\n" + "".join(f"report {i}.txt\nwait 0.02\n" for i in range(20)))
        for i in range(20):
            report = self.report(f"{i}.txt")
            lantern, bell = self.at(report, "lantern"), self.at(report, "bell")
            self.assertAlmostEqual(math.dist(lantern, bell), far, delta=0.001)
            self.assertLess(math.hypot(lantern[0] - bell[0], lantern[2] - bell[2]), 0.01, "it hangs straight down")


class Remembered(Forms):
    def kept(self, script, **more):
        return self.after(script, "--choices", "kept.txt", **more)

    def test_the_viewer_starts_with_the_form_that_was_there_last_in_her_outfit(self):
        self.kept("press V\npress Form\npress R\n")
        again = self.kept("")
        self.assertEqual((again["character"], again["outfit"], again["expression"], self.button(again)), ("Night", "Blue", "night face", ("Night", "on")))
        self.assertNotIn("card", again)
        self.kept("press Form\n")
        again = self.kept("")
        self.assertEqual((again["character"], again["outfit"], again["expression"]), ("Somebody", "Blue", "face"))

    def test_what_is_chosen_holds_whichever_form_is_there(self):
        self.kept("press Form\npress H\npress L\n")
        kept = (self.folder / "kept.txt").read_text(encoding="utf-8").splitlines()
        self.assertTrue(all(" of Somebody: " in line for line in kept), kept)
        self.assertIn("form of Somebody: Night", kept)

    def test_one_that_is_gone_is_told_and_they_are_their_own_form(self):
        self.kept("press Form\n")
        without = self.kept("", forms={})
        self.assertEqual((without["character"], self.button(without)), ("Somebody", None))
        for word in ("form Night", "not there any more", "README.md"):
            self.assertIn(word, without["card"])
        self.assertEqual(self.kept("")["character"], "Night", "she is back, and so is the choice")

    def test_a_damaged_one_is_told_and_passed_over(self):
        report = self.after("press Form\n", forms={"Night": self.night[:-1]})
        self.assertEqual((report["game data"], report["character"], self.button(report)), ("found", "Somebody", None))
        for word in ("form Night", "somebody.Night.form", "cut off"):
            self.assertIn(word, report["card"])
        report = self.after("press Form\n", forms={"Night": self.night, "Dark-Night": b""})
        self.assertEqual(report["character"], "Night", "the others are there all the same")
        self.assertIn("form Dark Night", report["card"])

    def test_an_outfit_of_hers_that_is_damaged_leaves_her_the_others(self):
        report = self.after("press V\npress Form\n", outfits={"Blue": self.day_blue, "Night.Blue": self.night_blue[:-1]})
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
        keys = {5: "Form", 11: "V", 17: "Form"}
        script = "press R\nhold D\nwait 0.5\n" + "".join(f"wait 0.02\nreport live {i}.txt\n" + (f"press {keys[i]}\n" if i in keys else "") for i in range(24))
        script += "press Pause\n" + "".join(f"report back {i}.txt\npress Comma\n" for i in reversed(range(24))) + "press End\nwait 0.1\n"
        now = self.after(script)
        for i in range(24):
            self.assertEqual(self.told(f"back {i}"), self.told(f"live {i}"), i)
        self.assertEqual([self.told(f"back {i}")[0]["character"] for i in (5, 6, 17, 18)], ["Somebody", "Night", "Night", "Somebody"])
        self.assertEqual((now["character"], now["outfit"], now["clip"]), ("Somebody", "Blue", "run"))

    def test_a_change_while_another_is_looked_back_at_is_from_the_one_who_is_there(self):
        report = self.after("wait 0.5\npress Form\nwait 0.5\npress Backspace\nwait 0.8\nreport then.txt\npress Form\n")
        self.assertEqual((self.report("then.txt")["character"], report["character"], report["seen"]), ("Somebody", "Somebody", "live"))

    def test_the_buttons_say_what_is_seen_also_of_the_other_form(self):
        self.after("wait 0.5\npress R\nwait 1\npress Form\npress R\nwait 0.5\npress 3\nwait 0.5\npress Backspace\nwait 0.9\nreport then.txt\n")
        then = self.report("then.txt")
        self.assertEqual((then["character"], then["expression"]), ("Somebody", "face"))
        self.assertTrue(self.is_on(then, "Face, with any clip - night face"))
        self.assertTrue(self.is_on(then, "Stand"))


class ByAClip(Forms):
    """The game has clips in which one form leaves while the other comes: they are made for the spot, and each has her part of them in her own file."""
    @classmethod
    def setUpClass(cls):
        (cls.day, cls.day_blue), (cls.night, cls.night_blue) = day(by_clip=True), night(by_clip=True)

    def film(self, script, pictures=60, every=0.02, **more):
        """After that script, what is so at each of so many moments."""
        self.after(script + "".join(f"report {i}.txt\nwait {every}\n" for i in range(pictures)), **more)
        return [self.report(f"{i}.txt") for i in range(pictures)]

    @staticmethod
    def seconds(report, called="moment"):
        return float(report[called].split()[0])

    def test_both_are_at_the_same_moment_of_it_until_the_one_is_gone(self):
        for script, whose, other, name in (("", "Night", "Somebody", "to and fro"), ("press Form\nwait 2\n", "Somebody", "Night", "fro and to"),
                                           ("press 1\nwait 0.33\n", "Night", "Somebody", "to and fro")):  # from standing they need not pass into it, from a dance they do
            with self.subTest(comes=whose, script=script):
                film = [report for report in self.film(script + "press Form\n", 80) if report["clip"] == name]
                self.assertGreater(len(film), 45)
                self.assertEqual({report["character"] for report in film}, {whose})
                for report in film:
                    seconds = self.seconds(report)
                    self.assertEqual("leaving" in report, seconds < 0.4999, seconds)
                    if "leaving" in report:
                        self.assertEqual((report["leaving"], report["she leaves by"], self.seconds(report, "she is at")), (f"{other} in Default", name, seconds))

    def test_both_are_seen_and_then_only_she_who_came(self):
        self.after("press H\nwait 1\npress Form\npicture before.png\nwait 0.35\npicture amid.png\nreport amid.txt\nwait 0.5\npicture after.png\nwait 2\nreport later.txt\n")
        there = {name: [self.picture(f"{name}.png").box_of(lambda *c, colour=colour: c == colour) is not None for colour in (RED, GREEN)] for name in ("before", "amid", "after")}
        self.assertEqual(there, {"before": [True, False], "amid": [True, True], "after": [False, True]})
        self.assertIn("leaving", self.report("amid.txt"))
        self.assertEqual(self.report("later.txt")["clip"], "night stand")

    def test_the_ground_hides_what_is_still_under_it(self):
        """Or whoever comes would be seen before it, wherever the camera looks down on her. She is as high above it as she has come."""
        self.after("press H\nwait 1\npress Form\npicture before.png\nwait 0.35\nreport amid.txt\npicture amid.png\npress Form\nwait 0.5\npress Form\nwait 2\npicture there.png\n")
        self.assertIsNone(self.picture("before.png").box_of(lambda *c: c == GREEN))
        amid, there = (self.picture(f"{name}.png").box_of(lambda *c: c == GREEN) for name in ("amid", "there"))
        self.assertLess(float(self.report("amid.txt")["bone night root"].split()[1]), -0.3)
        self.assertLess(amid[3], there[3] + 25, "as she is a little nearer then")
        self.assertLess(amid[3] - amid[1], 0.8 * (there[3] - there[1]))

    def test_each_wears_her_own_outfit_of_that_name(self):
        report = self.after("press V\npress Form\nwait 0.3\n")
        self.assertEqual((report["character"], report["outfit"], report["leaving"]), ("Night", "Blue", "Somebody in Blue"))
        report = self.after("press Form\nwait 0.2\npress V\nwait 0.1\n")
        self.assertEqual((report["outfit"], report["leaving"]), ("Blue", "Somebody in Default"))

    def test_wherever_they_stand_it_is_done_there_and_the_way_they_face(self):
        go = "hold D\nwait 1\nlet go D\nwait 3\n"
        before, amid, after = self.after(go), self.after(go + "press Form\nwait 0.3\n"), self.after(go + "press Form\nwait 3\n")
        for report in (amid, after):
            for a, b in zip(GoingOn.place(before), GoingOn.place(report)):
                self.assertAlmostEqual(a, b, delta=0.001)
        root, there = ([float(x) for x in report[f"{which}bone {name}"].split()] for report, which, name in ((amid, "her ", "root"), (before, "", "root")))
        self.assertGreater(there[2] - root[2], 0.5, "to her right, as she faces to the right of the picture")
        self.assertAlmostEqual(root[0], there[0], delta=0.01)

    def test_from_a_dance_or_a_mood_they_pass_into_it_without_a_jump(self):
        def far(a, b):
            return max(math.dist(*([float(x) for x in value.split()] for value in (a[name], b[f"her {name}"]))) for name in a if name.startswith("bone "))
        for script, passes in (("press 1\nwait 0.33\n", 0.05), ("press Form\nwait 2\npress 3\nwait 0.4\n", 0.05)):
            before, first = self.after(script), self.after(script + "press Form\n")
            self.assertLess(far(before, first), 0.0005)
            self.assertEqual(self.after(script + f"press Form\nwait {passes}\n")["leaving"], first["leaving"])
            end = self.after(script + "press Form\nwait 4\n")
            self.assertIn(end["clip"], ("stand", "night stand"))

    def test_on_her_way_she_is_there_at_once_and_goes_on(self):
        report = self.after("hold D\nwait 1.5\npress Form\n")
        self.assertEqual((report["character"], report["clip"], report["driven"], "leaving" in report), ("Night", "run", "yes", False))
        report = self.after("hold D\nwait 1.5\nlet go D\nwait 0.1\npress Form\nwait 0.1\n")
        self.assertEqual((report["character"], report["clip"], report["driven"], "leaving" in report), ("Night", "to and fro", "no", True))

    def test_asked_again_amid_it_the_next_form_is_there_at_once(self):
        report = self.after("press Form\nwait 0.3\npress Form\n")
        self.assertEqual((report["character"], report["clip"], "leaving" in report), ("Somebody", "stand", False))
        report = self.after("press Form\nwait 0.7\npress Form\nwait 0.1\n")
        self.assertEqual((report["character"], report["clip"], report["leaving"]), ("Somebody", "fro and to", "Night in Default"), "nobody was leaving any more")

    def test_whatever_is_asked_amid_it_she_who_comes_does_and_the_other_leaves(self):
        report = self.after("press Form\nwait 0.3\npress 3\nwait 0.1\n")
        self.assertEqual((report["clip"], report["leaving"], report["she leaves by"]), ("night nod, start", "Somebody in Default", "to and fro"))
        self.assertNotIn("leaving", self.after("press Form\nwait 0.3\npress 3\nwait 0.5\n"))
        report = self.after("press Form\nwait 0.4\nhold D\nwait 1.5\n")
        self.assertEqual((report["character"], report["clip"], report["driven"]), ("Night", "run", "yes"))

    def test_without_her_part_of_it_she_is_there_at_once(self):
        still, still_blue = night()
        report = self.after("press Form\n", forms={"Night": still}, outfits={"Night.Blue": still_blue})
        self.assertEqual((report["clip"], "leaving" in report), ("night stand", False))

    def test_the_viewer_does_not_begin_with_it(self):
        self.after("press Form\n", "--choices", "kept.txt")
        report = self.after("", "--choices", "kept.txt")
        self.assertEqual((report["character"], report["clip"], "leaving" in report), ("Night", "night stand", False))

    def test_looked_back_at_both_are_as_they_were(self):
        script = "press V\npress Form\n" + "".join(f"wait 0.02\nreport live {i}.txt\npicture live {i}.png\n" for i in range(40))
        script += "press Pause\n" + "".join(f"report back {i}.txt\npicture back {i}.png\npress Comma\n" for i in reversed(range(40)))
        self.after("press H\n" + script)
        amid = 0
        for i in range(40):
            live, back = self.report(f"live {i}.txt"), self.report(f"back {i}.txt")
            of_both = {k: v for k, v in live.items() if k.startswith(("leaving", "she ", "her ", "bone", "character", "outfit", "clip", "moment"))}
            self.assertEqual({k: v for k, v in back.items() if k in of_both}, of_both, i)
            self.assertEqual("leaving" in back, "leaving" in live)
            self.assertEqual(self.picture(f"live {i}.png").rows, self.picture(f"back {i}.png").rows, i)
            amid += "leaving" in live
        self.assertGreater(amid, 20)

    def test_in_slow_motion_both_are_seen_between_two_moments(self):
        """Backwards at a tenth of the speed, so that most of it lies between two pictures: neither stands still."""
        self.after("press Form\n" + "wait 0.02\n" * 20 + "press Minus\npress Minus\npress Minus\npress Backspace\nwait 0.3\n" +
                   "".join(f"report {i}.txt\nwait 0.02\n" for i in range(20)))
        for which in ("bone night root", "her bone root"):
            places = [self.report(f"{i}.txt")[which] for i in range(20)]
            self.assertEqual(len(set(places)), 20, which)

    def test_a_view_of_her_waits_until_the_other_is_gone_and_goes_over_to_her(self):
        """It never follows her under the floor."""
        film = self.film("press F1\nwait 2\npress Form\n", 100)
        first, last = film[0], self.after("press Form\nwait 3\npress F1\nwait 3\n")
        for report in film:
            if "leaving" in report:
                self.assertEqual([report[k] for k in ("camera", "camera looks at")], [first[k] for k in ("camera", "camera looks at")])
            self.assertGreater(float(report["camera looks at"].split()[1]), 0.5)
        end = self.after("press F1\nwait 2\npress Form\nwait 5\n")
        for what in ("camera", "camera looks at"):
            for a, b in zip(end[what].split(), last[what].split()):
                self.assertAlmostEqual(float(a), float(b), delta=0.01)

    def test_the_camera_comes_back_to_the_start_also_amid_it(self):
        start = self.after("wait 1\n")
        end = self.after("press F3\nwait 1\ndrag right 90 50\npress F5\nwait 0.1\npress Home\nwait 0.65\n")
        for what in ("camera", "camera looks at", "view"):
            self.assertEqual(end[what], start[what])

    def test_a_view_that_is_picked_amid_it_waits_as_well(self):
        """Whoever comes is still under the floor when it is picked. Until the other is gone the camera stays as it is, and then goes over to her."""
        for begin, key in (("", "F1"), ("", "F2"), ("", "F3"), ("", "F4"), ("press Form\nwait 2\n", "F2"), ("press Form\nwait 2\n", "F3"), ("press F1\nwait 2\n", "F3")):
            with self.subTest(begin=begin, key=key):
                film = self.film(f"{begin}press Form\nwait 0.1\nreport asked.txt\npress {key}\n", 100)
                asked, end = self.report("asked.txt"), self.after(f"{begin}press Form\nwait 3\npress {key}\nwait 3\n")
                self.assertEqual("leaving" in film[0], True)
                for report in film:
                    if "leaving" in report:
                        self.assertEqual([report[k] for k in ("camera", "camera looks at")], [asked[k] for k in ("camera", "camera looks at")])
                    self.assertGreater(float(report["camera looks at"].split()[1]), 0.5)
                for what in ("camera", "camera looks at"):
                    for a, b in zip(film[-1][what].split(), end[what].split()):
                        self.assertAlmostEqual(float(a), float(b), delta=0.01)
