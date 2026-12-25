"""The cat that somebody calls by their attacks: a figure of its own, which comes where and when the data say, plays its own clips, and goes once the
fight is over. Both are made up: she is the fighter of test_fighting.py, and the cat a red box, with one leap for each of two of her attacks.
In both of them a second has ten frames."""

import math
import random
import runpy
import subprocess
import unittest

import made_up
from made_up import AT, CAMERA, OTHER, POSITION, ROTATION, STAND, WAY, bone, box, call, camera, cat, character, clip, joint, leave, material, part, plain, track, way
from hidden_run import ROOT, VIEWER, HiddenRun
from made_up_effects import Effects
from test_character import GREEN, RED, OnStage
from test_fighting import BEGIN, Fighting, fighter
from test_forms import changing, night

IDLE, LEAP, POUNCE, COMING_IN = range(4)
AWAY = [0, 0, 0, 0, 0.3, 0.6, 1.0, 1.4, 1.6, 1.6, 1.6]  # so far ahead its leap has taken it at each of its frames
SMALL = (-0.1, -0.1, -0.1), (0.1, 0.1, 0.1)


def the_cat(more_clips=(), **more):
    """At 1 m, but for its pounce, in which it is at 1.4 m."""
    def there(height):
        return track(POSITION, 0, (0, height, 0))

    leaps = [track(POSITION, 0, *[(0, 1, way) for way in AWAY]), track(WAY, 0, *[(0, 0, way) for way in AWAY])]
    return character(**{"called": "Cat", "bones": [bone("middle")], "textures": [plain(*RED, 255)], "parts": [part("cat", *box(*SMALL))],
                        "clips": [clip("idle", STAND, [there(1)], 11), clip("leap", OTHER, leaps, 11, goes_round=0),
                                  clip("pounce", OTHER, [there(1.4)], 21, goes_round=0), clip("coming in", OTHER, [there(1)], 6, goes_round=0), *more_clips], **more})


CALLS = [call("shoot", LEAP, at=2, unseen_from=1, ahead=0.8, into=0.2), call("throw", POUNCE, at=3, unseen_from=2, right=0.5, ahead=1.2, into=0.3)]
LEAVES = [leave(LEAP, 1, IDLE), leave(POUNCE, 1.5, IDLE), leave(COMING_IN, 0.5, IDLE)]
OWN_CAT = 12  # the bone it hangs on


def her(**more):
    """The fighter with a green cat in her own model. Two clips show it, one of a fight, which has another come a second after it, and one of every day; it is on her
    left then. All others leave it on her right."""
    def left(way):
        return track(POSITION, OWN_CAT, (way, 1.2, 0))

    still = track(POSITION, 1, (0, 0.8, 0))
    return fighter(**{"bones": [bone("own cat", 0)], "textures": [plain(90, 60, 200, 255), plain(*GREEN, 255)], "materials": [material(0), material(1)], "moves": [left(0.6)],
                      "parts": [part("own cat", *box(*SMALL), sections=[(0, 36, 1)], joints=[joint(OWN_CAT)], shown=3)],
                      "clips": [clip("ride", OTHER, [still, left(-0.6)], 11, goes_round=0, fights=1, shows_cat=1), clip("menu", OTHER, [still, left(-0.6)], 11, shows_cat=1)], **more})


def pick(name):
    return f"press L\ntype {name}\npress Enter\npress L\npress H\n"


class WithACat(Fighting, OnStage):
    def after(self, script="", options=(), size="320 240", **more):
        done = self.run_viewer(f"resize {size}\n{script}picture now.png\nreport now.txt\n", *options, **{"character": fighter(), "cat": cat(the_cat(), CALLS, LEAVES), "effects": Effects().file(), **more})
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.seen = self.picture("now.png")
        return self.report("now.txt")

    @staticmethod
    def at(report, called="middle"):
        return [float(x) for x in report[f"cat's bone {called}"].split()]

    def assert_near(self, found, wanted, delta=0.0006, msg=None):
        self.assertLess(math.dist(found, wanted), delta, msg or f"{found}, not {wanted}")


class Called(WithACat):
    def test_it_comes_at_the_frame_and_the_place_of_the_attack_that_calls_it(self):
        self.assertEqual(self.after()["cat"], "not there")
        self.assertEqual(self.after("press Special\nwait 0.19\n")["cat"], "not there")
        self.assertIsNone(self.box_of(self.seen, RED))
        for key, seconds, wanted in (("Special", 0.21, (0, 1, 0.8)), ("ExSpecial", 0.31, (0.5, 1.4, 1.2))):
            report = self.after(f"press {key}\nwait {seconds}\n")
            self.assertEqual(report["cat"], "there")
            self.assert_near(self.at(report), wanted)
            self.assertIsNotNone(self.box_of(self.seen, RED))

    def test_it_plays_its_own_clip_in_step_with_hers_and_idles_where_that_leaves_it(self):
        """It is as far into its leap as she is into her attack; the leap takes it from 0.8 m to 2.4 m ahead of her."""
        report = self.after("press Special\nwait 0.55\n")
        self.assertEqual((report["cat's clip"], report["cat's frame"]), ("leap", "5.50"))
        self.assert_near(self.at(report), (0, 1, 0.8 + 0.8))
        for seconds in (1.5, 40):
            report = self.after(f"press Special\nwait {seconds}\n")
            self.assertEqual(report["cat's clip"], "idle")
            self.assert_near(self.at(report), (0, 1, 2.4))

    def test_coming_into_the_midst_of_a_clip_it_goes_only_the_way_that_is_left_of_it(self):
        """The leap has taken it 1.4 m by then; it is 0.8 m ahead as it comes all the same, and has 0.2 m to go."""
        calls = [call("shoot", LEAP, at=2, ahead=0.8, into=0.7)]
        for seconds, ahead in ((0.2, 0.8), (0.25, 0.9), (0.6, 1)):
            report = self.after(f"press Special\nwait {seconds}\n", cat=cat(the_cat(), calls, LEAVES))
            self.assert_near(self.at(report), (0, 1, ahead))
        report = self.after("hold D\nwait 1\nlet go D\nwait 0.4\npress Special\nwait 0.6\n", cat=cat(the_cat(), calls, LEAVES))
        turned, (x, z) = math.radians(float(report["facing"].split()[0])), self.place(report)
        self.assert_near(self.at(report), (x + math.sin(turned), 1, z + math.cos(turned)), 0.002)

    def test_one_of_its_clips_goes_over_into_the_next_little_by_little(self):
        """It pounces at 1.4 m until 1.5 s into that, which is 1.5 s after she threw it, and idles at 1 m."""
        leaves = [leave(LEAP, 1, IDLE), leave(POUNCE, 1.5, IDLE, blend=0.4)]
        for seconds, height in ((1.45, 1.4), (1.6, 1.3), (1.8, 1.1), (1.95, 1)):
            report = self.after(f"press ExSpecial\nwait {seconds}\n", cat=cat(the_cat(), CALLS, leaves))
            self.assert_near(self.at(report), (0.5, height, 1.2), 0.002)

    def test_nothing_else_has_it_come(self):
        for script in ("press Attack\nwait 0.8\n", "press SecondExSpecial\nwait 0.8\n", "press Counter\nwait 0.8\n", "press Evade\nwait 0.8\n", "hold W\nwait 2\n", "press 1\nwait 2\n"):
            self.assertEqual(self.after(script)["cat"], "not there", script)

    def test_it_stands_as_she_faces_wherever_she_has_got_to(self):
        """Turned as she is: the way of its leap leads on ahead of her."""
        report = self.after("hold D\nwait 1\nlet go D\nwait 0.4\npress Special\nwait 0.55\n")
        x, z = self.place(report)
        turned = math.radians(float(report["facing"].split()[0]))
        self.assertGreater(abs(turned), 1)
        self.assertEqual(report["cat's facing"], report["facing"])
        self.assert_near(self.at(report), (x + 1.6 * math.sin(turned), 1, z + 1.6 * math.cos(turned)), 0.002)

    def test_called_again_it_is_at_the_new_place_at_once_and_not_seen_just_before(self):
        """There is one cat, and it goes to where the next attack has it come; from the frame before that on it is not seen."""
        before = "press Special\nwait 2\npress ExSpecial\n"
        waits = self.after(before + "wait 0.19\n")
        self.assert_near(self.at(waits), (0, 1, 2.4))
        self.assertIsNotNone(self.box_of(self.seen, RED))
        self.assertEqual(self.after(before + "wait 0.25\n")["cat"], "not seen for a moment")
        self.assertIsNone(self.box_of(self.seen, RED))
        there = self.after(before + "wait 0.31\n")
        self.assertEqual((there["cat"], there["cat's clip"]), ("there", "pounce"))
        self.assert_near(self.at(there), (0.5, 1.4, 1.2))
        self.assertIsNotNone(self.box_of(self.seen, RED))

    def test_it_does_the_same_at_any_rate_of_pictures(self):
        found = []
        for step in (0.005, 0.0166, 0.1, 1.1):
            report = self.after("press Special\n" + f"wait {step}\n" * round(1.1 / step) + f"wait {1.65 - step * round(1.1 / step):.6f}\n")
            found.append([report["cat's clip"], report["cat's frame"], *self.at(report)])
        for other in found[1:]:
            self.assertEqual(other, found[0])


class Goes(WithACat):
    CALLED = "press Special\nwait 1.5\n"

    def test_once_the_fight_is_over_it_fades_and_is_gone(self):
        """Half a second it takes, whatever ended the fight: the key for that, a dance, a clip of every day from the list, or to stand."""
        for script in ("press Town\n", "press Town\npress 1\n", "press L\ntype run\npress Enter\npress L\n", "press Town\npress 0\n"):
            self.assertEqual(self.after(self.CALLED + script)["cat"], "there")
            whole = self.after(self.CALLED)
            half = self.after(self.CALLED + script + "wait 0.25\n")
            self.assertEqual((half["in a fight"], half["cat"]), ("no", "fading, 0.50 of it is seen"), script)
            self.assertEqual(self.at(half), self.at(whole))
            self.assertEqual(self.after(self.CALLED + script + "wait 0.51\n")["cat"], "not there", script)

    def test_it_begins_to_fade_as_the_key_is_pressed_and_goes_evenly(self):
        """Also while she is still on her way into the next clip: here that is another way to hold herself, and takes her a while."""
        bent = clip("bent", OTHER, [track(ROTATION, 1, (0, 0, math.sqrt(0.5), math.sqrt(0.5))), track(POSITION, 1, (0, 1.4, 0), (0, 1.4, 0))], 2)
        for after in (0.02, 0.1, 0.25, 0.4, 0.48):
            report = self.after(self.CALLED + pick("bent") + f"wait {after}\n", character=fighter(clips=[bent]))
            self.assertEqual(report["cat"], f"fading, {1 - 2 * after:.2f} of it is seen")

    def test_it_stays_for_as_long_as_the_fight_goes_on(self):
        for script in ("wait 60\n", "press Attack\nwait 3\n", "hold W\nwait 5\nlet go W\nwait 5\n", "press Evade\nwait 2\n", "press R\nwait 2\n"):
            report = self.after(self.CALLED + script)
            self.assertEqual((report["in a fight"], report["cat"]), ("yes", "there"), script)
        self.assertEqual(self.after(self.CALLED + pick("strike one") + "wait 0.3\npress Attack\nwait 0.3\n")["cat"], "there")

    def test_called_anew_it_is_there_as_before(self):
        self.assertEqual(self.after(self.CALLED + "press Town\nwait 2\npress Special\nwait 0.15\n")["cat"], "not there")
        self.assertEqual(self.after(self.CALLED + "press Town\nwait 2\npress Special\nwait 0.3\n")["cat"], "there")
        self.assertEqual(self.after(self.CALLED + "press Town\nwait 0.2\npress Special\nwait 1\n")["cat"], "there")


class WithBoth(WithACat):
    """She has one in her own model too, and rides on that."""

    RIDDEN = call("ride", COMING_IN, after=1, right=0.3, ahead=0.4)

    def after(self, script="", *options, **more):
        return super().after(script, options, **{"character": her(), "cat": cat(the_cat(), [*CALLS, self.RIDDEN], LEAVES), **more})


class TheOneInHerOwnModel(WithBoth):

    def test_it_is_seen_in_the_clips_that_show_it_and_in_no_other(self):
        for script, wanted in (("", False), ("press Attack\nwait 0.2\n", False), ("press 1\nwait 0.5\n", False), (pick("ride") + "wait 0.5\n", True), (pick("menu") + "wait 5\n", True),
                               (pick("ride") + "wait 0.5\npress Attack\nwait 0.2\n", False), (pick("menu") + "wait 0.5\npress 1\n", False)):
            report = self.after(script)
            self.assertEqual(self.box_of(self.seen, GREEN) is not None, wanted, script)
            self.assertEqual("part own cat fills" in report, wanted, script)
            self.assertEqual(report["cat"], "in their own model" if wanted else "not there", script)

    def test_it_is_where_its_clip_has_it_from_the_first(self):
        """She goes over into the clip little by little, and it does not come flying from where it lay."""
        for script in ("", "press Attack\nwait 0.2\n"):
            report = self.after(script + pick("ride") + "wait 0.02\n")
            own, root = ([float(x) for x in report[f"bone {name}"].split()] for name in ("own cat", "root"))
            self.assert_near([a - b for a, b in zip(own, root)], (-0.6, 1.2, 0), msg=script)

    def test_the_other_goes_at_once_for_that(self):
        for name in ("ride", "menu"):
            report = self.after("press Special\nwait 2\n" + pick(name))
            self.assertEqual(report["cat"], "in their own model")
            self.assertIsNone(self.box_of(self.seen, RED))
        self.assertEqual(self.after("press Special\nwait 2\n" + pick("menu") + "press Town\npress 1\n")["cat"], "not there")

    def test_so_long_after_it_one_comes_to_her_side(self):
        """She attacks out of it, so that the fight goes on; that attack calls none."""
        ridden = pick("ride") + "wait 0.4\npress Attack\n"
        self.assertEqual(self.after(ridden + "wait 0.95\n")["cat"], "not there")
        report = self.after(ridden + "wait 1.05\n")
        self.assertEqual((report["cat"], report["cat's clip"]), ("there", "coming in"))
        x, z = self.place(report)
        self.assert_near(self.at(report), (x + 0.3, 1, z + 0.4), 0.01)
        self.assertEqual(self.after(ridden + "wait 3\n")["cat's clip"], "idle")

    def test_none_comes_if_there_is_one_or_the_fight_is_over_or_it_is_ridden_again(self):
        ridden = pick("ride") + "wait 0.4\npress Attack\n"
        self.assertEqual(self.after(pick("ride") + "wait 0.4\npress Special\nwait 1.7\n")["cat's clip"], "idle")
        for script in (ridden + "wait 0.5\npress Town\nwait 0.4\npress Attack\nwait 1\n", pick("ride") + "wait 4\n", ridden + "wait 0.5\npress Town\npress 1\nwait 3\n"):
            self.assertEqual(self.after(script)["cat"], "not there", script)
        again = ridden + "wait 0.5\n" + ridden
        self.assertEqual(self.after(again + "wait 0.9\n")["cat"], "not there")
        self.assertEqual(self.after(again + "wait 1.1\n")["cat"], "there")


class HiddenAndShown(WithBoth):
    CALLED = "press Special\nwait 0.4\n"

    def test_a_button_and_its_key_hide_and_show_it(self):
        shown = self.after(self.CALLED, buttons=True, size="1280 720")
        self.assertRegex(shown["button Fight - Cat"], "key T, on$")
        left, top, right, bottom = map(int, shown["button Fight - Cat"].split(",")[0].split())
        for script in ("press Cat\n", f"click {(left + right) // 2} {(top + bottom) // 2}\n"):
            hidden = self.after(self.CALLED + script, buttons=True, size="1280 720")
            self.assertEqual(hidden["cat"], "hidden")
            self.assertRegex(hidden["button Fight - Cat"], "key T, off$")
            self.assertIsNone(self.box_of(self.seen, RED))
            again = self.after(self.CALLED + script * 2, buttons=True, size="1280 720")
            self.assertEqual(again["cat"], "there")
            self.assertIsNotNone(self.box_of(self.seen, RED))

    def test_it_is_remembered(self):
        for script, wanted in (("press Cat\n", "hidden"), ("", "hidden"), ("press Cat\n", "there"), ("", "there")):
            self.assertEqual(self.after(self.CALLED + script, "--choices", "kept.txt")["cat"], wanted)

    def test_hidden_it_leaves_her_as_she_is_without_it(self):
        """The picture is the same to the last bit, also in the clips that show the one in her own model, and so is all that is known of her."""
        without_any = fighter(bones=[bone("own cat", 0)], textures=[plain(90, 60, 200, 255), plain(*GREEN, 255)], moves=[track(POSITION, OWN_CAT, (0.6, 1.2, 0))],
                              clips=[clip(name, OTHER, [track(POSITION, 1, (0, 0.8, 0))], 11, goes_round=0, fights=1) for name in ("ride", "menu")])
        for script in (self.CALLED, "press Special\nwait 2\npress Town\nwait 0.2\n", pick("ride") + "wait 0.5\n"):
            alone = self.after(script, character=without_any, cat=None), self.seen.rows
            hidden = self.after("press Cat\n" + script), self.seen.rows
            self.assertTrue(hidden[1] == alone[1], script)
            of_her = [{name: value for name, value in report.items() if name.split()[0] in ("bone", "part", "camera", "clip", "place", "facing") and "own cat" not in name}
                      for report in (hidden[0], alone[0])]
            self.assertEqual(*of_her)
            shown = self.after(script), self.seen.rows
            self.assertTrue(shown[1] != alone[1], script)

    def test_it_goes_on_while_it_is_hidden(self):
        for script, wanted in (("press Cat\npress Special\nwait 0.55\npress Cat\n", ("leap", "5.50")), ("press Cat\npress Special\nwait 0.4\npress Cat\nwait 0.15\n", ("leap", "5.50"))):
            report = self.after(script)
            self.assertEqual((report["cat"], report["cat's clip"], report["cat's frame"]), ("there", *wanted))


class HowItIsDrawn(WithACat):
    CALLED = "press Special\nwait 0.5\n"  # 0.6 m on from where it came: 1.4 m ahead of her, at 1 m

    def test_it_is_seen_on_both_stages(self):
        for script, stage in (("", None), ("press B\n", made_up.stage(plain(200, 200, 200, 255)))):
            self.after(script + self.CALLED, stage=stage)
            left, top, right, bottom = self.box_of(self.seen, RED)
            self.assertAlmostEqual((left + right) / 2, 160, delta=3)
            self.assertAlmostEqual(right - left, 0.2 * 90.7 * 4 / 2.5, delta=6)

    def darker(self, script):
        """Where the picture with it is darker than the one without, and there is nothing of it."""
        self.after(script)
        with_it = self.seen
        self.after(script + "press Cat\n")
        return sum(1 for y in range(240) for x in range(320)
                   if min(with_it.pixel(x, y)[1:]) > 80 and sum(with_it.pixel(x, y)) < sum(self.seen.pixel(x, y)) - 10)

    def test_it_casts_a_shadow_and_that_fades_with_it(self):
        whole = self.darker("drag 0 60\n" + self.CALLED)
        self.assertGreater(whole, 100)
        fading = self.darker("drag 0 60\n" + self.CALLED + "press Town\nwait 0.4\n")
        self.assertLess(fading, whole / 2)

    def test_fading_more_and_more_of_it_is_left_out(self):
        """As the game has it: some pixels of it are gone, evenly, and through them one sees what is behind it. The others are as they were."""
        ends = "press Special\nwait 2\n"
        def red(script):
            self.after(ends + script)
            return {(x, y) for y in range(240) for x in range(320) if self.seen.pixel(x, y)[0] > 150 and max(self.seen.pixel(x, y)[1:]) < 120}
        whole = red("")
        self.assertGreater(len(whole), 200)
        before = whole
        for seconds in (0.125, 0.25, 0.375):
            now = red(f"press Town\nwait {seconds}\n")
            self.assertAlmostEqual(len(now) / len(whole), 1 - seconds / 0.5, delta=0.08)
            self.assertLessEqual(now, before)
            before = now


class WithTheCamera(WithBoth):
    def test_the_views_have_her_as_without_it(self):
        for begin in ("press Special\nwait 1\n", pick("menu")):
            for view in ("F1", "F2", "F3", "F4"):
                script = begin + f"press {view}\nwait 1\n"
                seen = [{name: value for name, value in self.after(before + script).items() if name.startswith("camera")} for before in ("", "press Cat\n")]
                self.assertEqual(*seen, (begin, view))

    def share_in_the_middle(self, colour):
        """Of the picture, which it would fill."""
        return sum(self.seen.pixel(x, y) == colour for y in range(100, 140) for x in range(140, 180)) / 1600

    def test_what_comes_near_the_camera_is_left_out_so_that_nobody_sees_it_from_inside(self):
        """More and more of it, until nothing is left as the camera gets to it; and the camera stays where it is. The box reaches 0.1 m from its middle."""
        begin = "press ExSpecial\nwait 0.5\n"
        eye, at = ([float(x) for x in self.after(begin)[name].split()] for name in ("camera", "camera looks at"))
        ahead = [(b - a) / math.dist(eye, at) for a, b in zip(eye, at)]
        shares = []
        for away in (1, 0.7, 0.5, 0.35, 0.25, 0.12, 0, -0.08):
            x, y, z = (e + away * a for e, a in zip(eye, ahead))
            there = the_cat(clips=[clip("idle", STAND, [track(POSITION, 0, (0, y, 0))], 11)])
            report = self.after(begin, cat=cat(there, [call("throw", 0, at=3, right=x, ahead=z)]))
            self.assertEqual([float(x) for x in report["camera"].split()], eye)
            shares.append(1 - float(report["cat's share left out for the camera"]))
            self.assertAlmostEqual(self.share_in_the_middle(RED), shares[-1], delta=0.07 if away < 0.7 else 1, msg=away)
        self.assertEqual((shares[:2], shares[-3:]), ([1, 1], [0, 0, 0]))
        self.assertEqual(shares, sorted(shares, reverse=True))
        self.assertTrue(0 < shares[4] < shares[3] < shares[2], shares)

    def test_the_one_in_her_own_model_too(self):
        nothing_near = self.after(pick("menu") + "wait 0.5\n")
        self.assertIsNotNone(self.box_of(self.seen, GREEN))
        x, y, z = (float(x) for x in nothing_near["camera"].split())
        near = her(clips=[clip("menu", OTHER, [track(POSITION, 1, (0, 0.8, 0)), track(POSITION, OWN_CAT, (x, y, z - 0.35))], 11, shows_cat=1)])
        report = self.after(pick("menu") + "wait 0.5\n", character=near, cat=cat(the_cat()))
        self.assertEqual(report["cat"], "in their own model")
        self.assertAlmostEqual(self.share_in_the_middle(GREEN), (0.25 - 0.05) / 0.45, delta=0.07)

    def test_and_so_is_what_she_left_behind_of_it(self):
        """Her after-images show as much as she does here, and are where she is: what is left out of the cat is left out of them."""
        left = Effects()
        left.leave_images("menu", 0, 9, 0.1, 5, [(0, 1), (1, 1)])
        x, y, z = (float(x) for x in self.after(pick("menu") + "wait 0.5\n")["camera"].split())
        for away, share in ((0.6, 1), (0.35, (0.25 - 0.05) / 0.45), (0.12, 0)):
            near = her(clips=[clip("menu", OTHER, [track(POSITION, 1, (0, 0.8, 0)), track(POSITION, OWN_CAT, (x, y, z - away))], 11, shows_cat=1)])
            report = self.after(pick("menu") + "wait 0.1\n" * 5, character=near, cat=cat(the_cat()), effects=left.file())
            self.assertIn("after-image 3", report)
            self.assertAlmostEqual(self.share_in_the_middle(GREEN), share, delta=0.07)

    def test_but_a_shot_shows_all_of_it_however_near_it_is(self):
        """The game's camera is where it is to be. The cat goes as fast ahead as she does back in that clip."""
        ways = [track(CAMERA, 0, camera((0, 1.2, 3), yaw=180, view=40)), track(POSITION, OWN_CAT, *[(0, 1.2, 2.65 - 0.1 * frame) for frame in range(10)])]
        report = self.after("press Ultimate\nwait 0.3\n", character=her(own={BEGIN: ways}, shows=(BEGIN,)))
        self.assertEqual((report["seen through"], report["cat"]), ("the game's camera", "in their own model"))
        self.assertEqual(self.share_in_the_middle(GREEN), 1)


class TogetherWithHer(WithBoth):
    def test_it_pauses_slows_down_and_steps_with_her(self):
        for script in ("press Special\nwait 0.55\npress Pause\nwait 0.3\n", "press Minus\npress Special\nwait 1.1\n", "press Special\nwait 0.5\npress Pause\n" + "press Period\n" * 3):
            report = self.after(script)
            self.assertEqual((report["cat"], report["cat's frame"]), ("there", "5.50"), script)
            self.assert_near(self.at(report), (0, 1, 1.6))

    def test_looked_back_at_it_is_as_it_was_seen_and_then_it_goes_on(self):
        """Through all of it: called, called anew, faded, and the one in her own model; also in between two pictures nothing of it is left from another time."""
        asked = {0: "press Special\n", 60: "press ExSpecial\n", 85: "press Town\n", 110: pick("ride"), 125: "press Attack\n"}
        film = "".join(asked.get(i, "") + f"wait {0.017 + i % 3 / 100}\nreport was {i}.txt\n" for i in range(180))
        back = "press Pause\n" + "".join(f"press Comma\nreport back {i}.txt\n" for i in reversed(range(179)))
        self.after(film + back + "picture early.png\npress End\nwait 0.1\n")
        seen = set()
        for i in range(179):
            was, now = self.report(f"was {i}.txt"), self.report(f"back {i}.txt")
            self.assertEqual(now["their time"], was["their time"])
            seen.add(was["cat"].split(",")[0])
            self.assertEqual({name: value for name, value in now.items() if name.startswith(("cat", "part own cat"))},
                             {name: value for name, value in was.items() if name.startswith(("cat", "part own cat"))}, i)
        self.assertEqual(seen, {"not there", "not seen for a moment", "there", "fading", "in their own model"})
        self.assertIsNone(self.box_of(self.picture("early.png"), RED))
        self.assertEqual(self.report("now.txt")["cat"], "there")
        self.assertGreater(float(self.report("now.txt")["cat's frame"]), float(self.report("was 179.txt")["cat's frame"]))

    def test_between_two_pictures_it_is_between(self):
        """Played back slower than it was seen; but from one place to another it goes at once."""
        self.after("press Special\n" + "wait 0.04\n" * 14 + "press Backspace\nwait 0.02\n")
        self.assert_near(self.at(self.report("now.txt")), (0, 1, 0.8 + 0.76), 0.001)
        script = "press Special\nwait 2\npress ExSpecial\n" + "wait 0.04\n" * 10 + "press Backspace\n" + "".join(f"wait 0.01\nreport {i}.txt\n" for i in range(30))
        self.after(script)
        for i in range(30):
            report = self.report(f"{i}.txt")
            self.assertLess(min(math.dist(self.at(report), at) for at in ((0, 1, 2.4), (0.5, 1.4, 1.2))), 0.001)

    def test_both_are_kept_within_the_limit_of_memory(self):
        """With 4000 bones a picture of it takes nearly 200 KB: there is room for some 1380 of them, though she alone takes little."""
        bones = [bone("middle"), *(bone(f"b{i}", 0) for i in range(3999))]
        report = self.after("press Special\nwait 2\nreport early.txt\n" + "wait 0.01\n" * 1700 + "press Pause\n", cat=cat(the_cat(bones=bones), CALLS, LEAVES))
        first, last = (float(x) for x in report["recorded"].split(" s, ")[0].split(" to "))
        taken = int(report["recorded"].split(", ")[-1].split()[0])
        self.assertTrue(200e6 < taken <= 256 * 2 ** 20, taken)
        self.assertGreater(last - first, 10)
        self.assertLess(last - first, 14)


class WithAnotherForm(WithACat):
    """She has another form besides, who comes by a clip in which she leaves: with the fight over, her cat fades meanwhile."""
    CHANGED = "press Special\nwait 0.6\npress Town\npress Form\n"

    def after(self, script="", *options, **more):
        given = {"character": fighter(clips=changing("Night", True)), "forms": {"Night": night(by_clip=True)[0]}, "cat": cat(the_cat(), CALLS, LEAVES, fades=1)}
        return super().after(script, options, **{**given, **more})

    def test_looked_back_at_all_three_are_as_they_were(self):
        self.after(self.CHANGED + "".join(f"wait 0.03\nreport was {i}.txt\n" for i in range(50)) +
                   "press Pause\n" + "".join(f"report back {i}.txt\npress Comma\n" for i in reversed(range(50))))
        seen = []
        for i in range(50):
            was, now = ({what: value for what, value in self.report(f"{when} {i}.txt").items() if what.startswith(("cat", "leaving", "she ", "her ", "bone", "character", "clip", "moment"))}
                        for when in ("was", "back"))
            self.assertEqual(now, was, i)
            seen.append((was["character"], was["cat"].split(",")[0], "leaving" in was))
        self.assertEqual(list(dict.fromkeys(seen)), [("Night", "fading", True), ("Night", "fading", False), ("Night", "not there", False)])

    def test_the_memory_it_takes_to_look_back_at_them_is_given_back(self):
        """Once all of that is too long ago to be kept, there is as much of it as where neither a cat nor somebody leaving ever was."""
        still = night()[0]
        kept = [self.after(script + "wait 0.03\n" * 20 + "wait 1\n" * 130, **more)["recorded"].split(" s, ")[1] for script, more in ((self.CHANGED, {}), ("press Form\n", {"forms": {"Night": still}, "cat": None}))]
        self.assertEqual(*kept)

    def test_who_leaves_by_a_clip_of_a_fight_has_her_weapon_meanwhile(self):
        """Though she who comes is in no fight. The weapon reaches 80 cm to her left, and she herself 15."""
        wide = []
        for fights in (0, 1):
            leaves = clip("to and fro", OTHER, [track(POSITION, 1, (0, 0.8, 0))], 11, goes_round=0, becomes="Night", gone_at=0.5, fights=fights)
            self.assertIn("leaving", self.after("press H\nwait 1\npress Form\nwait 0.1\n", character=fighter(clips=[leaves]), cat=None))
            left, _, right, _ = self.box_of(self.seen, (90, 60, 200))
            wide.append(right - left)
        self.assertAlmostEqual(wide[1] / wide[0], 95 / 30, delta=0.2)


class WhatCannotBeUsed(WithBoth):
    def alone(self, wrong, why):
        report = self.after("press Special\nwait 0.4\n", cat=wrong, buttons=True, size="900 600")
        self.assertEqual(report["game data"], "found")
        self.assertRegex(report["cat"], "^refused: ")
        self.assertIn(why, report["card"])
        self.assertIn("The cat cannot be shown", report["card"])
        self.assertIn("somebody.cat", report["card"])
        self.assertFalse([name for name in report if name.startswith("button") and name.endswith(" Cat")])
        self.assertEqual(self.after(pick("ride") + "wait 0.3\n", cat=wrong)["clip"], "ride")
        self.assertIsNone(self.box_of(self.seen, GREEN))

    def test_without_its_file_the_viewer_says_so_and_she_is_alone(self):
        self.alone(None, "it is not there")

    def test_with_a_damaged_one_too(self):
        good, inner = cat(the_cat(), CALLS, LEAVES), the_cat()
        no_such = len(CALLS) + 20
        for wrong, why in ((good[:-7], "cut off"), (good[:50] + b"\x55" + good[51:], "damaged"), (b"nonsense", "not a cat's data file"),
                           (cat(the_cat(), version=99), "version 99"), (cat(the_cat(), [call("shoot", no_such)]), "when it comes makes no sense"),
                           (cat(the_cat(), [call("shoot", LEAP, right=math.nan)]), "when it comes makes no sense"), (cat(the_cat(), CALLS, [leave(LEAP, 0, LEAP)]), "no sense"),
                           (cat(the_cat(), fades=math.inf), "no sense"), (cat(inner[:-9], CALLS), "cut off"), (cat(b"", CALLS), "not a character's data file")):
            self.alone(wrong, why)

    def test_who_has_none_is_there_without_a_word(self):
        report = self.after("press Special\nwait 0.4\n", character=fighter(), cat=None, buttons=True, size="900 600")
        self.assertEqual(report["cat"], "none")
        self.assertNotIn("card", report)
        self.assertFalse([name for name in report if name.startswith("button") and name.endswith(" Cat")])

    def test_one_whose_clips_follow_one_another_without_end_is_refused(self):
        """Into a clip where it is left for the next already, or no earlier than that: time would never go on. It is so too if it is as far into it as into the one before."""
        self.alone(cat(the_cat(), CALLS, [way(LEAP, AT, LEAP, at=0.5, into=0.8)]), "how its clips follow one another makes no sense, in number 0")
        self.alone(cat(the_cat(), CALLS, [way(LEAP, AT, POUNCE, at=0.5, into=1), way(POUNCE, AT, LEAP, at=0.5, into=0.8)]), "how its clips follow one another makes no sense, in number 0")
        self.alone(cat(the_cat(), CALLS, [way(LEAP, AT, POUNCE, at=0.5, in_step=1), way(POUNCE, AT, LEAP, at=0.5, in_step=1)]), "how its clips follow one another makes no sense, in number 0")
        self.assertEqual(self.after("press Special\nwait 0.6\n", cat=cat(the_cat(), CALLS, [way(LEAP, AT, LEAP, at=0.5, into=0.4)]))["cat"], "there")

    def test_the_names_in_it_are_words_that_can_be_shown(self):
        for wrong in ("", "two\nlines"):
            states = [("Idle", 0), (wrong, 1), ("Pounce", 2), ("ComingIn", 3)]
            self.alone(cat(the_cat(), CALLS, LEAVES, states=states), "what it does makes no sense, in number 1")
            self.alone(cat(the_cat(), CALLS, LEAVES, moves=["Jog", wrong]), "when they move makes no sense, in number 1")

    def test_what_is_wrong_with_both_the_cat_and_the_stage_is_told(self):
        report = self.after(cat=b"nonsense", stage=b"nonsense", size="900 700")
        self.assertIn("not a cat's data file", report["card"])
        self.assertIn("not a stage's data file", report["card"])

    def test_many_damaged_ones_never_crash_it(self):
        lots, good = random.Random(20261222), cat(the_cat(), [*CALLS, self.RIDDEN], LEAVES)
        for number in range(60):
            body = bytearray(good[made_up.HEAD.size:])
            for _ in range(lots.randint(1, 3)):
                at = lots.randrange(0, len(body) - 4) & ~3 if number % 3 else lots.randrange(0, 196 + 3 * 160 + 4 * 68 + 3 * 32) & ~3
                body[at:at + 4] = lots.choice([b"\0\0\0\0", b"\xff\xff\xff\xff", b"\xff\xff\xff\x7f", b"\0\0\xc0\x7f", bytes(lots.randrange(256) for _ in range(4))])
            report = self.after("press Special\nwait 0.6\npress ExSpecial\nwait 2.2\n" + pick("ride") + "wait 0.2\npress Attack\nwait 1.2\n", cat=made_up.sealed(bytes(body), 2, b"CAT FILE"))
            self.assertEqual(report["game data"], "found")


class TheFightIsOver(WithACat):
    def test_the_key_and_its_button_have_her_stand_as_every_day_where_she_is(self):
        """She stays where she has got to and faces the way she does; the key for standing has her face the front."""
        fight = "hold D\nwait 1\nlet go D\npress Attack\nwait 3\n"
        ready = self.after(fight, size="1280 720", buttons=True)
        self.assertEqual((ready["clip"], ready["in a fight"]), ("ready", "yes"))
        name = "button Drive  \u00b7  Ctrl walk - Leave combat"
        left, top, right, bottom = map(int, ready[name].split(",")[0].split())
        for script in ("press Town\n", f"click {(left + right) // 2} {(top + bottom) // 2}\n"):
            over = self.after(fight + script + "wait 1\n", size="1280 720", buttons=True)
            self.assertEqual((over["clip"], over["in a fight"]), ("stand", "no"))
            self.assertEqual((over["place"], over["facing"]), (ready["place"], ready["facing"]))

    def test_with_a_key_held_that_drives_her_she_goes_on_as_every_day(self):
        self.assertEqual(self.after("press Attack\nwait 1.5\nhold W\nwait 1\n")["clip"], "jog")
        report = self.after("press Attack\nwait 1.5\nhold W\nwait 1\npress Town\nwait 1\n")
        self.assertEqual((report["clip"], report["driven"]), ("run", "yes"))

    def test_without_a_fight_the_key_does_nothing(self):
        for script in ("", "press 1\nwait 0.4\n", "hold W\nwait 1\n"):
            self.assertEqual(self.after(script + "press Town\nwait 0.1\n")["clip"], self.after(script + "wait 0.1\n")["clip"])


HERS = ROOT / "assets" / "cats" / "Sunna.cat"


@unittest.skipUnless(HERS.exists(), "there is no game data here")
class HerOwnCat(HiddenRun):
    """The real one, which only those have who took it out of their own game."""

    CLIPS = "Avatar_Female_Size01_Summer_Ani_"

    def after(self, script):
        (self.folder / "script.txt").write_text(f"resize 320 240\npress H\n{script}report now.txt\n", encoding="utf-8")
        done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--character", "Sunna"], cwd=self.folder, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return self.report("now.txt")

    def test_it_comes_at_the_frames_and_places_of_the_games_settings(self):
        """Each by the one table that ticket #21 has of them. Where it stands then is as far ahead of her as it says."""
        for key, clip_name, frame, ahead in (("Special", "Attack_Special_01", 7, 0.79), ("ExSpecial", "Attack_ExSpecial_01", 9, 1.24), ("SecondExSpecial", "Attack_ExSpecial_02", 25, 1.24)):
            films = f"press {key}\n" + "".join(f"report {key}{i}.txt\nwait {1 / 240:.6f}\n" for i in range(140))
            self.after(films)
            seen = [self.report(f"{key}{i}.txt") for i in range(140)]
            came = next(report for report in seen if report["cat"] != "not there")
            self.assertEqual(came["cat"], "there")
            self.assertIn(self.CLIPS + clip_name, came["state"] + came["clip"])
            self.assertAlmostEqual(float(came["moment"].split()[0]) * 60, frame, delta=0.3)
            her_place, its = ([float(x) for x in came[name].split()] for name in ("place", "cat's place"))
            self.assertAlmostEqual(math.dist(her_place, its), ahead, delta=0.03)

    def test_the_tool_that_holds_it_against_blender_finds_it_in_its_file(self):
        tool = runpy.run_path(str(ROOT / "tools" / "compare_with_blender.py"))
        tool["cat_alone"]("Sunna", self.folder)
        tool["run_viewer"]("Sunna.cat", self.folder, "report now.txt\n")
        self.assertEqual(self.report("now.txt")["game data"], "found")

    def test_as_her_fight_is_over_it_fades_evenly_from_the_key_on(self):
        """She takes up to a third of a second into the clip of every day, and it does not wait for that."""
        moments = (0.02, 0.1, 0.2, 0.3, 0.34, 0.36, 0.45)
        for key in ("Town", "Town\npress 0", "Town\npress 1", "Town\npress 3"):
            self.after(f"press Special\nwait 3\npress {key}\n" + "".join(f"wait {b - a:.6f}\nreport {b}.txt\n" for a, b in zip((0, *moments), moments)) + "wait 0.06\n")
            for moment in moments:
                self.assertRegex(self.report(f"{moment}.txt")["cat"], "^fading, ", (key, moment))
                self.assertAlmostEqual(float(self.report(f"{moment}.txt")["cat"].split()[1]), 1 - moment / 0.5, delta=0.011, msg=(key, moment))
            self.assertEqual(self.report("now.txt")["cat"], "not there", key)

    def test_once_her_fight_is_over_none_comes_any_more(self):
        """After her chain attack one is to come a second later: by then the fight is over."""
        self.after(f"press L\ntype SwitchIn_Attack\npress Enter\npress L\nwait 0.4\npress Attack\nwait 0.8\npress Town\n" + "".join(f"wait 0.05\nreport {i}.txt\n" for i in range(30)))
        reports = [self.report(f"{i}.txt") for i in range(30)]
        self.assertEqual({(report["in a fight"], report["cat"]) for report in reports}, {("no", "not there")})

    def test_the_one_in_her_own_model_is_seen_in_the_clips_that_show_it_and_in_no_others(self):
        shows = ("UI_CharacterSelect_Start", "UI_CharacterSelect_Loop", "UI_MainPage_02", "UI_Equipment", "UI_DtoE", "UI_StoE", "UI_EtoD", "UI_EtoS", "Gacha_Start", "Gacha_Loop", "Gacha_Loop_02",
                 "QuestStart", "SwitchIn_Attack_Ex_Start", "SwitchIn_Attack_Ex", "SwitchIn_Attack")
        self.after("press L\ntype _\n")
        rows = [value.split(" | ") for name, value in self.report("now.txt").items() if name.startswith("row ")]
        clips = [row[2] for row in rows if len(row) == 4 and not row[3] and "Fac_" not in row[2]]
        self.assertGreater(len(clips), 100)
        for first in range(0, len(clips), 30):  # not all in one go: that takes long on a busy machine
            self.after("".join(pick(name) + f"wait 0.4\nreport {first + i}.txt\n" for i, name in enumerate(clips[first:first + 30])))
        found = {name for i, name in enumerate(clips) if self.report(f"{i}.txt")["cat"] == "in their own model"}
        parts = {name: self.report(f"{i}.txt")["shown parts"] for i, name in enumerate(clips)}
        self.assertEqual(found, {self.CLIPS + name for name in shows})
        self.assertFalse([name for name in clips if "Summer_FX" in parts[name] and name not in found])
        self.assertGreater(len([name for name in found if "Summer_FX" in parts[name]]), 10)

    def test_it_does_not_jump_as_its_attacks_go_over_into_its_idle_clip(self):
        """At 240 pictures a second from the end of each attack on: its wings go at up to 23 m/s for the tenth of a second in which the clips are mixed, and nothing faster than 6 m/s after that. Two bones that
        nothing is drawn by are left out: in an attack they stay behind as it goes on."""
        for key, ends in (("Special", 1.5), ("ExSpecial", 1.7), ("SecondExSpecial", 2.5)):
            self.after(f"press {key}\nwait {ends}\n" + "".join(f"report {i}.txt\nwait {1 / 240:.6f}\n" for i in range(240)))
            before, mixed = None, 0
            for i in range(240):
                report = self.report(f"{i}.txt")
                bones = {name: [float(x) for x in value.split()] for name, value in report.items() if name.startswith("cat's bone") and not name.endswith("_Root")}
                idles = "Idle" in report["cat's clip"]
                mixed += idles and float(report["cat's frame"]) < 6.3
                if before and idles:
                    for name, at in bones.items():
                        self.assertLess(math.dist(at, before[name]), 0.1 if float(report["cat's frame"]) < 6.3 else 0.025, (key, i, name))
                before = bones
            self.assertGreater(mixed, 20, f"{key}: nothing is mixed in that second")


if __name__ == "__main__":
    unittest.main()
