"""The cat goes along with her once she has called it: back to her side after an attack, beside her as she moves, and about her while she stands. Both are made up, as
in test_cat.py: in a fight she jogs at 2 m a second. The cat walks at 1 m a second and runs at 3, and its rules have the numbers that ticket #22 has from the game."""

import math

from made_up import AT, OTHER, POSITION, RUNS, STANDS, TOO_FAR, WALKS, WAY, call, cat, clip, track, way
from test_cat import WithACat, the_cat

IDLE, LEAP, POUNCE, COMING_IN, WALK, RUN, AFTER, BACK, AT_ONCE = range(9)
STATES = [("Idle", 0), ("Leap", 1), ("Pounce", 2), ("ComingIn", 3), ("Walk", 4), ("Run", 5), ("After", 0), ("Back", 3), ("AtOnce", 3)]
WAYS = [way(LEAP, AT, AFTER, at=1), way(POUNCE, AT, AFTER, at=1.5), way(AFTER, AT, BACK, at=1, beside=1), way(BACK, AT, IDLE, at=0.5, blend=0.2),
        *(way(here, TOO_FAR, AT_ONCE, beside=1) for here in (IDLE, WALK, RUN, AFTER)), way(AT_ONCE, AT, IDLE, at=0.5, blend=0.1),
        way(IDLE, RUNS, RUN, blend=0.25), way(IDLE, WALKS, WALK, blend=0.25), way(WALK, RUNS, RUN, in_step=1, blend=0.1), way(RUN, WALKS, WALK, in_step=1, blend=0.1),
        way(WALK, STANDS, IDLE, blend=0.25), way(RUN, STANDS, IDLE, blend=0.25)]
CALLS = [call("shoot", LEAP, at=2, unseen_from=1, ahead=0.8, into=0.2), call("throw", POUNCE, at=3, unseen_from=2, right=0.5, ahead=1.2, into=0.3)]
MOVES = ("Jog", "Evade_Front", "Evade_Back")
CALLED = "press E\nwait 1.2\n"  # its leap is over: since then it idles 2.4 m ahead of her
WITH_HER = "press E\nwait 3.2\n"  # and since 2.7 s it stands at her side, back in its idle clip


def one_that_follows(walks=1, runs=3):
    def goes(name, speed, frames):
        ways = [speed * frame / 10 for frame in range(frames)]
        return clip(name, OTHER, [track(POSITION, 0, *((0, 1, z) for z in ways)), track(WAY, 0, *((0, 0, z) for z in ways))], frames)

    return the_cat([goes("walk", walks, 11), goes("run", runs, 6)])


class Follows(WithACat):
    def after(self, script="", *options, speeds=(1, 3), follows=None, **more):
        there = cat(one_that_follows(*speeds), CALLS, WAYS, states=STATES, moves=MOVES, **(follows or {}))
        return super().after(script, options, **{"cat": there, **more})

    def film(self, script, seconds, step=1 / 60, **more):
        """What is so after the script, and then every so many seconds."""
        count = round(seconds / step)
        self.after(script + "report 0.txt\n" + "".join(f"wait {step:.6f}\nreport {i + 1}.txt\n" for i in range(count)), **more)
        return [self.report(f"{i}.txt") for i in range(count + 1)]

    def seen_by_her(self, report):
        """How far it is to her right, and how far ahead of her, as she faces."""
        (x, z), turned = self.place(report), math.radians(float(report["facing"].split()[0]))
        its_x, its_z = (float(value) for value in report["cat's place"].split())
        right, ahead = its_x - x, its_z - z
        return right * math.cos(turned) - ahead * math.sin(turned), right * math.sin(turned) + ahead * math.cos(turned)

    def apart(self, report):
        return math.hypot(*self.seen_by_her(report))


class AfterAnAttack(Follows):
    def test_it_waits_a_second_and_then_comes_in_at_her_side(self):
        """The leap ends 0.8 s after it came, at 1.0 s. By its controller it idles there until 2.0 s, and then comes in 1 m to her left and 1 m behind her."""
        waits = self.after("press E\nwait 1.89\n")
        self.assertEqual((waits["cat"], waits["cat's state"]), ("there", "After"))
        self.assert_near(self.seen_by_her(waits), (0, 2.4))
        self.assertEqual(self.after("press E\nwait 1.95\n")["cat"], "fading, 0.50 of it is seen")
        there = self.after("press E\nwait 2.01\n")
        self.assertEqual((there["cat"], there["cat's state"], there["cat's clip"]), ("there", "Back", "coming in"))
        self.assert_near(self.seen_by_her(there), (-1, -1))
        self.assertEqual(self.after("press E\nwait 2.6\n")["cat's state"], "Idle")

    def test_that_is_her_side_wherever_she_has_got_to(self):
        report = self.after("press E\nwait 1.1\nhold D\nwait 0.95\n")
        self.assertGreater(math.hypot(*self.place(report)), 0.5)
        x, z = self.seen_by_her(report)
        self.assert_near((x, z), (-1, -1.1), 0.12)

    def test_from_one_place_to_the_other_it_goes_at_once_also_in_slow_motion(self):
        self.after("press E\nwait 1.8\n" + "wait 0.04\n" * 10 + "press Backspace\n" + "".join(f"wait 0.01\nreport {i}.txt\n" for i in range(38)))
        for i in range(38):
            place = self.seen_by_her(self.report(f"{i}.txt"))
            self.assertLess(min(math.dist(place, at) for at in ((0, 2.4), (-1, -1))), 0.001, (i, place))


class AsSheMoves(Follows):
    def test_a_quarter_of_a_second_later_it_goes_along(self):
        reports = self.film(WITH_HER + "hold W\n", 1, follows={"around_after": 1000})
        sets_off = next(i for i, report in enumerate(reports) if report["state"].startswith("Jog"))
        goes = next(i for i, report in enumerate(reports) if report["cat's state"] != "Idle")
        self.assertAlmostEqual((goes - sets_off) / 60, 0.25, delta=0.03)

    def test_it_runs_from_so_far_on_and_walks_nearer(self):
        for report in self.film(WITH_HER + "hold W\nwait 1\n", 9)[1:]:
            apart, state = self.apart(report), report["cat's state"]
            self.assertIn(state, ("Walk", "Run"))
            self.assertTrue(state == "Run" or apart < 3.8, (apart, state))
            self.assertTrue(state == "Walk" or apart > 3.2, (apart, state))

    def test_it_keeps_to_her_side(self):
        """By the game's two curves nothing draws it further to the side or back once it is 2 m to the side."""
        for keys in ("hold W\n", "hold S\n", "hold A\n"):
            report = self.after(WITH_HER + keys + "wait 9\n")
            side, ahead = self.seen_by_her(report)
            self.assertAlmostEqual(abs(side), 2, delta=0.1, msg=keys)
            self.assertLess(self.apart(report), 3.8)


if __name__ == "__main__":
    import unittest

    unittest.main()
