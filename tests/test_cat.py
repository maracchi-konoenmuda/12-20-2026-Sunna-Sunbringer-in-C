"""The cat that somebody calls by their attacks: a figure of its own, which comes where and when the data say, plays its own clips, and goes once the
fight is over. Both are made up: she is the fighter of test_fighting.py, and the cat a red box, with one leap for each of two of her attacks.
In both of them a second has ten frames."""

import math
import unittest

import made_up
from made_up import OTHER, POSITION, STAND, WAY, bone, box, call, cat, character, clip, leave, material, part, plain, track
from test_character import RED, OnStage
from test_fighting import Fighting, fighter

IDLE, LEAP, POUNCE, COMING_IN = range(4)
AWAY = [0, 0, 0, 0, 0.3, 0.6, 1.0, 1.4, 1.6, 1.6, 1.6]  # so far ahead its leap has taken it at each of its frames
SMALL = (-0.1, -0.1, -0.1), (0.1, 0.1, 0.1)


def the_cat(**more):
    """At 1 m, but for its pounce, in which it is at 1.4 m."""
    def there(height):
        return track(POSITION, 0, (0, height, 0))

    leaps = [track(POSITION, 0, *[(0, 1, way) for way in AWAY]), track(WAY, 0, *[(0, 0, way) for way in AWAY])]
    return character(**{"called": "Cat", "bones": [bone("middle")], "textures": [plain(*RED, 255)], "parts": [part("cat", *box(*SMALL))],
                        "clips": [clip("idle", STAND, [there(1)], 11), clip("leap", OTHER, leaps, 11, goes_round=0),
                                  clip("pounce", OTHER, [there(1.4)], 21, goes_round=0), clip("coming in", OTHER, [there(1)], 6, goes_round=0)], **more})


CALLS = [call("shoot", LEAP, at=2, unseen_from=1, ahead=0.8, into=0.2), call("throw", POUNCE, at=3, unseen_from=2, right=0.5, ahead=1.2, into=0.3)]
LEAVES = [leave(LEAP, 1, IDLE), leave(POUNCE, 1.5, IDLE), leave(COMING_IN, 0.5, IDLE)]


class WithACat(Fighting, OnStage):
    def after(self, script="", size="320 240", **more):
        self.do(f"resize {size}\n{script}picture now.png\nreport now.txt\n", **{"character": fighter(), "cat": cat(the_cat(), CALLS, LEAVES), **more})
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
        self.assertEqual(self.after("press E\nwait 0.19\n")["cat"], "not there")
        self.assertIsNone(self.box_of(self.seen, RED))
        for key, seconds, wanted in (("E", 0.21, (0, 1, 0.8)), ("Z", 0.31, (0.5, 1.4, 1.2))):
            report = self.after(f"press {key}\nwait {seconds}\n")
            self.assertEqual(report["cat"], "there")
            self.assert_near(self.at(report), wanted)
            self.assertIsNotNone(self.box_of(self.seen, RED))

    def test_it_plays_its_own_clip_in_step_with_hers_and_idles_where_that_leaves_it(self):
        """It is as far into its leap as she is into her attack; the leap takes it from 0.8 m to 2.4 m ahead of her."""
        report = self.after("press E\nwait 0.55\n")
        self.assertEqual((report["cat's clip"], report["cat's frame"]), ("leap", "5.50"))
        self.assert_near(self.at(report), (0, 1, 0.8 + 0.8))
        for seconds in (1.5, 40):
            report = self.after(f"press E\nwait {seconds}\n")
            self.assertEqual(report["cat's clip"], "idle")
            self.assert_near(self.at(report), (0, 1, 2.4))

    def test_nothing_else_has_it_come(self):
        for script in ("press F\nwait 0.8\n", "press K\nwait 0.8\n", "press 8\nwait 0.8\n", "press X\nwait 0.8\n", "hold W\nwait 2\n", "press 1\nwait 2\n"):
            self.assertEqual(self.after(script)["cat"], "not there", script)

    def test_it_stands_as_she_faces_wherever_she_has_got_to(self):
        """Turned as she is: the way of its leap leads on ahead of her."""
        report = self.after("hold D\nwait 1\nlet go D\nwait 0.4\npress E\nwait 0.55\n")
        x, z = self.place(report)
        turned = math.radians(float(report["facing"].split()[0]))
        self.assertGreater(abs(turned), 1)
        self.assertEqual(report["cat's facing"], report["facing"])
        self.assert_near(self.at(report), (x + 1.6 * math.sin(turned), 1, z + 1.6 * math.cos(turned)), 0.002)

    def test_called_again_it_is_at_the_new_place_at_once_and_not_seen_just_before(self):
        """There is one cat, and it goes to where the next attack has it come; from the frame before that on it is not seen."""
        before = "press E\nwait 2\npress Z\n"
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
            report = self.after("press E\n" + f"wait {step}\n" * round(1.1 / step) + f"wait {1.65 - step * round(1.1 / step):.6f}\n")
            found.append([report["cat's clip"], report["cat's frame"], *self.at(report)])
        for other in found[1:]:
            self.assertEqual(other, found[0])


class Goes(WithACat):
    CALLED = "press E\nwait 1.5\n"

    def test_once_the_fight_is_over_it_fades_and_is_gone(self):
        """Half a second it takes, whatever ended the fight: the key for that, a dance, a clip of every day from the list, or to stand."""
        for script in ("press 9\n", "press 1\n", "press L\ntype run\npress Enter\npress Escape\npress Escape\n", "press 0\n"):
            self.assertEqual(self.after(self.CALLED + script)["cat"], "there")
            whole = self.after(self.CALLED)
            half = self.after(self.CALLED + script + "wait 0.25\n")
            self.assertEqual((half["in a fight"], half["cat"]), ("no", "fading, 0.50 of it is seen"), script)
            self.assertEqual(self.at(half), self.at(whole))
            self.assertEqual(self.after(self.CALLED + script + "wait 0.51\n")["cat"], "not there", script)

    def test_it_stays_for_as_long_as_the_fight_goes_on(self):
        for script in ("wait 60\n", "press F\nwait 3\n", "hold W\nwait 5\nlet go W\nwait 5\n", "press X\nwait 2\n", "press R\nwait 2\n"):
            report = self.after(self.CALLED + script)
            self.assertEqual((report["in a fight"], report["cat"]), ("yes", "there"), script)

    def test_called_anew_it_is_there_as_before(self):
        self.assertEqual(self.after(self.CALLED + "press 9\nwait 2\npress E\nwait 0.15\n")["cat"], "not there")
        self.assertEqual(self.after(self.CALLED + "press 9\nwait 2\npress E\nwait 0.3\n")["cat"], "there")
        self.assertEqual(self.after(self.CALLED + "press 9\nwait 0.2\npress E\nwait 1\n")["cat"], "there")


class TheFightIsOver(WithACat):
    def test_the_key_and_its_button_have_her_stand_as_every_day_where_she_is(self):
        """She stays where she has got to and faces the way she does; the key for standing has her face the front."""
        fight = "hold D\nwait 1\nlet go D\npress F\nwait 3\n"
        ready = self.after(fight, size="1280 720", buttons=True)
        self.assertEqual((ready["clip"], ready["in a fight"]), ("ready", "yes"))
        name = next(name for name in ready if name.startswith("button Fight - ") and ", key 9," in ready[name])
        left, top, right, bottom = map(int, ready[name].split(",")[0].split())
        for script in ("press 9\n", f"click {(left + right) // 2} {(top + bottom) // 2}\n"):
            over = self.after(fight + script + "wait 1\n", size="1280 720", buttons=True)
            self.assertEqual((over["clip"], over["in a fight"]), ("stand", "no"))
            self.assertEqual((over["place"], over["facing"]), (ready["place"], ready["facing"]))

    def test_with_a_key_held_that_drives_her_she_goes_on_as_every_day(self):
        self.assertEqual(self.after("press F\nwait 1.5\nhold W\nwait 1\n")["clip"], "jog")
        report = self.after("press F\nwait 1.5\nhold W\nwait 1\npress 9\nwait 1\n")
        self.assertEqual((report["clip"], report["driven"]), ("run", "yes"))

    def test_without_a_fight_the_key_does_nothing(self):
        for script in ("", "press 1\nwait 0.4\n", "hold W\nwait 1\n"):
            self.assertEqual(self.after(script + "press 9\nwait 0.1\n")["clip"], self.after(script + "wait 0.1\n")["clip"])


if __name__ == "__main__":
    unittest.main()
