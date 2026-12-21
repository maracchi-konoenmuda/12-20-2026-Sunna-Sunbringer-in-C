"""What hangs on a character: where a clip moves it, it stays as keyed; where a clip leaves it still, it swings by its settings."""

import math
import unittest

from hidden_run import HiddenRun
from made_up import (DANCE, NO_BONE, POSITION, ROTATION, STAND, body, bone, box, character, clip, cloth, joint, part, point, spring, sway,
                     track)

LONG = 0.3  # metres, of the pendant


def turn(degrees):
    """About z: what hangs down goes to +x."""
    half = math.radians(degrees) / 2
    return (0, 0, math.sin(half), math.cos(half))


def still(called="stand", use=STAND, seconds=20, tracks=()):
    """A clip of so many seconds in which nothing moves but what these tracks move."""
    return clip(called, use, [track(POSITION, 0, (0, 0, 0)), track(ROTATION, 1, turn(0)), *tracks], 2, rate=1 / seconds)


def jerk(called="jerk", use=DANCE, far=0.4, tracks=()):
    """Within a fifth of a second she goes so far along x, and then stands there for 9.8 s."""
    return clip(called, use, [track(POSITION, 0, (0, 0, 0), (far / 2, 0, 0), *[(far, 0, 0)] * 99), *tracks], 101)


def pendant(clips, points=None, **more):
    """Somebody with a pendant: it hangs from her hip, 1.5 m up, and a small box on a bone of its own is at its lower end."""
    bones = [bone("hip"), bone("strap", 0, (0, 1.5, 0)), bone("bell", 1, (0, -LONG, 0))]
    small = box((-0.02, -0.02, -0.02), (0.02, 0.02, 0.02))
    points = points or [point(1), point(1, 0, (0, -LONG, 0))]
    felt = more.pop("felt", (NO_BONE, 0, 0))
    return character(bones=bones, parts=[part("body", *small), part("bell", *small, joints=[joint(2)])], clips=clips,
                     cloths=[cloth("pendant", points, **more)], felt=felt)


class Swing(HiddenRun):
    def after(self, script, who):
        self.do(f"resize 64 64\n{script}report now.txt\n", character=who)
        return self.report("now.txt")

    def along(self, script, times, who):
        """The reports at those moments, in seconds after the script."""
        steps, at = "resize 64 64\n" + script, 0
        for i, time in enumerate(times):
            steps, at = steps + f"wait {time - at:.6f}\nreport {i}.txt\n", time
        self.do(steps, character=who)
        return [self.report(f"{i}.txt") for i in range(len(times))]

    @staticmethod
    def place(report, called="bone bell"):
        return [float(x) for x in report[called].split()]

    def aside(self, report):
        """How far the pendant's lower end is along x from where it hangs at rest."""
        return self.place(report)[0] - self.place(report, "bone strap")[0]


class WhatSwings(Swing):
    def test_what_a_clip_keys_stays_as_keyed_and_what_it_leaves_still_swings(self):
        keyed = jerk(tracks=[track(ROTATION, 1, *[turn(10 * (i % 2)) for i in range(101)])])
        who = pendant([still(), keyed, jerk("loose")])
        report = self.after("press 1\nwait 0.55\n", who)
        self.assertEqual((report["keyed"], report["swings"]), ("strap", ""))
        half = math.radians(5)  # half way between two frames
        self.assertAlmostEqual(self.aside(report), LONG * math.sin(half), delta=0.0002)
        report = self.after("press 2\nwait 0.06\n", who)
        self.assertEqual((report["keyed"], report["swings"]), ("", "strap"))
        self.assertLess(self.aside(report), -0.04)  # it lags behind

    def test_what_a_keyed_bone_hangs_on_is_not_swung_either(self):
        """It would be moved off where the animators had it, were the bone above it to swing."""
        chain = [point(1), point(2, 0), point(2, 1, (0, -0.1, 0))]
        report = self.after("press 1\nwait 0.06\n", pendant([still(), jerk(tracks=[track(ROTATION, 2, *[turn(10 * (i % 2)) for i in range(101)])])],
                                                            chain))
        self.assertEqual((report["keyed"], report["swings"]), ("strap, bell", ""))
        self.assertAlmostEqual(self.aside(report), 0, delta=0.0002)

    def test_below_what_is_keyed_the_rest_of_a_line_swings(self):
        chain = [point(1), point(2, 0), point(2, 1, (0, -0.1, 0))]
        sway = track(ROTATION, 1, *[turn(min(i, 3) * 20) for i in range(101)])
        early, late = self.along("press 1\n", (0.06, 6), pendant([still(), jerk(far=0, tracks=[sway])], chain))
        self.assertEqual((early["keyed"], early["swings"]), ("strap", "bell"))
        for report, degrees in ((early, 12), (late, 60)):
            self.assertAlmostEqual(self.aside(report), LONG * math.sin(math.radians(degrees)), delta=0.0002)
        along = [self.place(report, "end of bell")[0] - self.place(report)[0] for report in (early, late)]
        self.assertLess(along[0], 0.1 * math.sin(math.radians(6)))
        self.assertAlmostEqual(along[1], 0.1 * math.sin(math.radians(60)), delta=0.0002)


class HowItSwings(Swing):
    def test_it_settles_after_she_stops(self):
        who = pendant([still(), jerk()])
        reports = self.along("press 1\n", [i / 100 for i in range(800)], who)
        aside = [self.aside(report) for report in reports]
        self.assertLess(min(aside), -0.04)  # it was thrown back,
        self.assertGreater(max(aside), 0.02)  # and came forward when she stopped
        self.assertLess(max(map(abs, aside[300:])), 0.001)
        self.assertEqual(len({report["bone bell"] for report in reports[600:]}), 1)  # and does not tremble

    def test_nothing_stretches_or_flies_off(self):
        """Neither as she moves, nor as clips begin suddenly, nor after the viewer was held up for half a minute, or an hour."""
        whirl = clip("whirl", DANCE, [track(ROTATION, 0, *[turn(170 * i) for i in range(21)]),
                                      track(POSITION, 0, *[(5 * (i % 2), 0, 0) for i in range(21)])], 21)
        script = "press 1\nwait 0.033\nreport {}.txt\npress 2\nwait 0.1\nreport {}.txt\nwait {}\nreport {}.txt\n"
        steps = [script.format(3 * i, 3 * i + 1, wait, 3 * i + 2) for i, wait in enumerate([0.01, 0.25, 31, 3600] * 5)]
        self.do("resize 64 64\n" + "".join(steps), character=pendant([still(), jerk(), whirl], weight=1))
        for i in range(60):
            report = self.report(f"{i}.txt")
            self.assertAlmostEqual(math.dist(self.place(report), self.place(report, "bone strap")), LONG, delta=0.0003)

    def test_when_a_clip_begins_it_hangs_as_it_did(self):
        """She is to be 3 m further and turned round: what hangs on her passes there with her, and then comes to rest."""
        there = [track(POSITION, 0, (3, 0, 0)), track(ROTATION, 0, (0, 1, 0, 0))]
        who = pendant([still(), jerk(), clip("there", DANCE, there, 2, rate=0.1)])
        before = self.after("press 1\nwait 0.06\n", who)
        after, *others, late = self.along("press 1\nwait 0.06\npress 2\n", [i / 500 for i in range(250)] + [5], who)
        self.assertLess(self.aside(before), -0.04)
        self.assertEqual(self.place(after), self.place(before))
        self.assert_goes_evenly([after, *others])
        self.assertAlmostEqual(self.aside(late), 0, delta=0.0002)
        self.assertAlmostEqual(self.place(late)[0], 3, delta=0.0002)

    def test_what_was_keyed_goes_over_from_where_it_was(self):
        held = clip("held", DANCE, [track(ROTATION, 1, turn(40), turn(40.5), turn(40))], 3)
        who = pendant([still(), held])
        before = self.after("press 1\nwait 1\n", who)
        begun, *others, late = self.along("press 1\nwait 1\npress 0\n", [i / 500 for i in range(250)] + [5], who)
        self.assertGreater(self.aside(before), LONG * math.sin(math.radians(39.9)))
        self.assertEqual(self.place(begun), self.place(before))
        self.assertTrue(0 < self.aside(others[20]) < self.aside(begun))
        self.assert_goes_evenly([begun, *others])
        self.assertAlmostEqual(self.aside(late), 0, delta=0.0002)

    def test_what_swung_goes_over_to_where_it_is_keyed(self):
        keyed = clip("keyed", DANCE, [track(ROTATION, 1, turn(30), turn(31), turn(30))], 3, rate=1)
        who = pendant([still(), jerk(), keyed])
        before = self.after("press 1\nwait 0.06\n", who)
        after, *others = self.along("press 1\nwait 0.06\npress 2\n", [i / 500 for i in range(250)], who)
        self.assertLess(self.aside(before), -0.04)
        self.assertEqual(self.place(after), self.place(before))
        self.assertEqual(after["keyed"], "strap")
        self.assert_goes_evenly([after, *others])
        self.assertGreater(self.aside(others[-1]), LONG * math.sin(math.radians(29.9)))

    def assert_goes_evenly(self, reports):
        """2 ms lie between two reports: the pendant's end goes at no more than 15 m/s from one to the next."""
        for before, after in zip(reports, reports[1:]):
            self.assertLess(math.dist(self.place(before), self.place(after)), 0.03, after["time"])

    def test_it_is_the_same_whatever_the_rate_of_pictures(self):
        alike = set()
        for waits in ([1234567], [33333] * 37 + [1246], [6944] * 177 + [5479], [1, 500000, 16667, 17, 700000, 17882]):
            self.assertEqual(sum(waits), 1234567)
            report = self.after("press 1\n" + "".join(f"wait {wait / 1e6:.6f}\n" for wait in waits), pendant([still(), jerk()]))
            alike.add((report["bone bell"], report["end of strap"]))
        self.assertEqual(len(alike), 1)

    def test_from_picture_to_picture_it_goes_evenly(self):
        """However few of its own steps lie between them: at 1000 pictures a second there are eight to each."""
        places = [self.aside(r) for r in self.along("press 1\nwait 0.1\n", [i / 1000 for i in range(60)], pendant([still(), jerk()]))]
        ways = [b - a for a, b in zip(places, places[1:])]
        self.assertLess(max(abs(b - a) for a, b in zip(ways, ways[1:])), 0.0004)


class SwaysByItself(Swing):
    """The pendant hangs down along -y, and its flat side faces +z: up is that way, and sideways along x."""

    def angles(self, clips, script="", **sways):
        """Every 50 ms for two rounds of a second and a half, how many degrees it is up and sideways."""
        who = pendant(clips, [point(1), point(1, 0, (0, -LONG, 0), to_pose=0.95)], sways=[sway(0, 1.5, **sways)])
        found = []
        for report in self.along(script, [i / 20 for i in range(60)], who):
            x, y, z = [a - b for a, b in zip(self.place(report), self.place(report, "bone strap"))]
            found.append([math.degrees(math.atan2(z, -y)), math.degrees(math.asin(x / LONG))])
        return [list(way) for way in zip(*found)]

    def test_it_goes_to_and_fro_between_its_angles_again_and_again(self):
        up, sideways = self.angles([still()], up=(20, 0))
        self.assertAlmostEqual(max(up), 20, delta=0.7)
        self.assertAlmostEqual(min(up), 0, delta=0.7)
        self.assertLess(max(map(abs, sideways)), 0.05)
        for first, second in zip(up, up[30:]):
            self.assertAlmostEqual(first, second, delta=0.05)
        turns = [b - a for a, b in zip(up[:31], up[1:31])]
        self.assertEqual(sum(a * b < 0 for a, b in zip(turns, turns[1:] + turns[:1])), 2)  # once there and once back in a round

    def test_sideways_it_goes_by_itself_and_when_it_is_to(self):
        up, sideways = self.angles([still()], sideways=(15, -5))
        self.assertLess(max(map(abs, up)), 0.05)
        self.assertAlmostEqual(max(map(abs, sideways)), 15, delta=0.7)
        self.assertAlmostEqual(min(max(sideways), -min(sideways)), 5, delta=0.7)
        half_later = self.angles([still()], sideways=(15, -5), starts=(0, 0.5))[1]
        for now, later in zip(half_later, sideways[15:]):
            self.assertAlmostEqual(now, later, delta=0.05)

    def test_what_is_keyed_does_not_sway(self):
        """Nor does it throw about what swings below it."""
        keyed = clip("keyed", DANCE, [track(ROTATION, 1, *[turn(0.01 * (i % 2)) for i in range(101)])], 101)
        chain = [point(1), point(2, 0), point(2, 1, (0, -0.1, 0))]
        who = pendant([still(), keyed], chain, sways=[sway(0, 1.5, up=(20, 0), sideways=(20, 0))])
        for report in self.along("press 1\nwait 2\n", [i / 20 for i in range(30)], who):
            self.assertEqual((report["keyed"], report["swings"]), ("strap", "bell"))
            for name, below, most in (("bone bell", LONG, 0.00005), ("end of bell", LONG + 0.1, 0.00015)):  # measured: 0 and 0.0001, the last figure of a report
                self.assertLess(math.dist(self.place(report, name), (0, 1.5 - below, 0)), most, name)

    def test_it_goes_on_evenly_as_a_clip_begins(self):
        """It is not thrown by it: it is where it would be if she had gone on standing, but for a step of the swinging, and goes no faster than its sway does."""
        fastest = LONG * math.radians(20) * math.tau / 1.5 / 100
        for before, most, faster in ((0.4, 0.00035, 1.05), (0.75, 0.0009, 1.08)):  # up, and half way; measured: 0.0003 and 1.038, 0.00086 and 1.075; undisturbed 1.025
            films = []
            for pick in ("", "press 1\n"):
                who = pendant([still(), still("too", DANCE)], [point(1), point(1, 0, (0, -LONG, 0), to_pose=0.5)], sways=[sway(0, 1.5, up=(40, 0))])
                films.append([self.place(r) for r in self.along(f"wait {before}\n{pick}", [i / 100 for i in range(50)], who)])
            for stands, passes in zip(*films):
                self.assertLess(math.dist(stands, passes), most)
            for one, next_one in zip(films[1], films[1][1:]):
                self.assertLess(math.dist(one, next_one), faster * fastest)


class SideBySide(Swing):
    """Two hang beside one another, 20 cm apart, and a ball comes against one of them."""

    def beside(self, springs, at=(0, 1.2, 0.02)):
        bones = [bone("hip"), bone("strap", 0, (0, 1.5, 0)), bone("bell", 1, (0, -LONG, 0)), bone("other strap", 0, (0.2, 1.5, 0)),
                 bone("other bell", 3, (0, -LONG, 0))]
        small = box((-0.02, -0.02, -0.02), (0.02, 0.02, 0.02))
        points = [point(1), point(1, 0, (0, -LONG, 0)), point(3), point(3, 2, (0, -LONG, 0))]
        who = character(bones=bones, parts=[part("bell", *small, joints=[joint(2)]), part("other bell", *small, joints=[joint(4)])],
                        clips=[still()], cloths=[cloth("two", points, [body(0, at, 0.1, at, 0.1)], springs=springs)])
        report = self.after("wait 3\n", who)
        return self.place(report), self.place(report, "bone other bell")

    def test_one_that_is_pushed_takes_the_other_along(self):
        (_, _, pushed), (_, _, free) = self.beside([])
        self.assertLess(pushed, -0.05)
        self.assertAlmostEqual(free, 0, delta=0.0002)
        (_, _, pushed), (x, _, taken_along) = self.beside([spring(1, 3, 0.9, 0.9)])
        self.assertLess(pushed, -0.05)
        self.assertLess(x, 0.198)

    def test_they_stay_as_far_apart_as_they_are_to(self):
        """Pushed towards the other, one pushes it on; pushed away, it draws it along: each by its own share."""
        towards, away = (-0.05, 1.2, 0), (0.05, 1.2, 0)
        alone = self.beside([], towards)[1][0]
        self.assertAlmostEqual(alone, 0.2, delta=0.0002)
        self.assertGreater(self.beside([spring(1, 3, 0, 0.9)], towards)[1][0], 0.215)
        self.assertAlmostEqual(self.beside([spring(1, 3, 0.9, 0)], towards)[1][0], 0.2, delta=0.0002)
        self.assertLess(self.beside([spring(1, 3, 0.9, 0)], away)[1][0], 0.185)
        self.assertAlmostEqual(self.beside([spring(1, 3, 0, 0.9)], away)[1][0], 0.2, delta=0.0002)


class BySettings(Swing):
    """What a setting does, as it is written down in src/character.h."""

    def settled(self, points=None, lean=0, **more):
        """Where the end hangs at last, seen from the bone, in a clip that has it aside by so many degrees."""
        stand = clip("stand", STAND, [track(ROTATION, 1, turn(lean))], 2)
        report = self.after("wait 3\n", pendant([stand], points, **more))
        return [a - b for a, b in zip(self.place(report), self.place(report, "bone strap"))]

    def test_its_weight_draws_it_down(self):
        as_keyed = self.settled(lean=60)
        self.assertAlmostEqual(as_keyed[1], -LONG * math.cos(math.radians(60)), delta=0.0002)
        heavy = self.settled(lean=60, weight=1)
        self.assertLess(heavy[1], as_keyed[1] - 0.003)
        self.assertGreater(self.settled(lean=60, weight=-1)[1], as_keyed[1] + 0.003)
        half = self.settled([point(1), point(1, 0, (0, -LONG, 0), drop=0.5)], lean=60, weight=1)
        self.assertTrue(heavy[1] < half[1] < as_keyed[1])
        firm = self.settled([point(1), point(1, 0, (0, -LONG, 0), to_pose=0.9)], lean=60, weight=1)
        self.assertTrue(half[1] < firm[1] < as_keyed[1])

    def test_it_stays_out_of_her(self):
        """A ball of 10 cm stands where it would hang."""
        at = self.settled(bodies=[body(0, (-0.02, 1.2, -0.3), 0.1, (-0.02, 1.2, 0.3), 0.1)])
        self.assertGreater(math.hypot(at[0] + 0.02, at[1] + LONG), 0.11 - 0.0005)  # its own centimetre, too
        self.assertGreater(at[0], 0)

    def test_it_is_turned_back_where_it_is_turned_too_far(self):
        end = dict(to_pose=0.01)
        free = self.settled([point(1), point(1, 0, (0, -LONG, 0), **end)], lean=90, weight=1)
        held = self.settled([point(1), point(1, 0, (0, -LONG, 0), furthest=math.radians(20), turn_back=0.95, **end)], lean=90, weight=1)
        self.assertGreater(math.degrees(math.atan2(-free[1], free[0])), 40)
        self.assertAlmostEqual(math.degrees(math.atan2(-held[1], held[0])), 20, delta=2)

    def swung(self, *points, facing=(0, 0, 1), **more):
        """How far the pendant is thrown aside as she is jerked away."""
        return self.after("press 1\nwait 0.06\n", pendant([still(), jerk()], [point(1, facing=facing), *points], **more))

    def test_it_goes_along_with_her_as_far_as_it_is_to(self):
        end = point(1, 0, (0, -LONG, 0))
        alone, shared, all_the_way = [self.aside(self.swung(end, carried=(share, 0))) for share in (0, 0.5, 1)]
        self.assertTrue(alone < shared < all_the_way - 0.01, (alone, shared, all_the_way))
        self.assertAlmostEqual(all_the_way, 0, delta=0.0005)

    def test_it_turns_along_with_her_as_far_as_it_is_to(self):
        """It stands out from her to the side, and she turns on the spot: how far behind it is, in degrees."""
        out = track(ROTATION, 1, turn(90))
        spin = clip("spin", DANCE, [out, track(ROTATION, 0, *[(0, math.sin(i / 10), 0, math.cos(i / 10)) for i in range(60)])], 60)
        behind = []
        for share in (0, 0.5, 1):
            report = self.after("press 1\nwait 0.06\n", pendant([clip("stand", STAND, [out], 2), spin], carried_turn=share))
            at = [a - b for a, b in zip(self.place(report), self.place(report, "bone strap"))]
            behind.append(math.degrees(0.12 - math.atan2(-at[2], at[0])))
        self.assertGreater(behind[0], 2.5)
        self.assertTrue(0.3 * behind[0] < behind[1] < 0.7 * behind[0], behind)
        self.assertAlmostEqual(behind[2], 0, delta=0.1)

    def test_it_is_slowed(self):
        """By so much of the speed it has over against her, for which her own movement counts as far as it is to."""
        def way(**more):
            ends = [point(1), point(1, 0, (0, -LONG, 0), to_pose=0.2, **more)]
            return [self.aside(report) for report in self.along("press 1\n", [0.06 + i / 50 for i in range(50)], pendant([still(), jerk()], ends))]
        freely, slowly = way(slowing=0), way(slowing=0.6)
        self.assertLess(max(slowly[8:]) - min(slowly[8:]), (max(freely[8:]) - min(freely[8:])) / 2)
        self.assertLess(way(slowing=0.6, follows=0)[0], way(slowing=0.6, follows=1)[0] - 0.01)

    def test_of_two_neighbours_the_lighter_gives_way(self):
        """The lower end hangs by its weight alone and bends the upper half, which is held: the more the heavier it is."""
        sunk = []
        for mass in (0.1, 1):
            chain = [point(1), point(2, 0, drop=0, to_pose=0.2, mass=0.3), point(2, 1, (0, -0.3, 0), to_pose=0, straight=0.3, mass=mass)]
            sunk.append(self.settled(chain, lean=60, weight=1)[1])
        self.assertLess(sunk[1], sunk[0] - 0.005)

    def test_a_flat_one_swings_the_way_its_side_faces_only(self):
        """She goes along x: one that faces x gives way, one that faces z does not."""
        facing_x, facing_z = [self.aside(self.swung(point(1, 0, (0, -LONG, 0), flat=0.95), facing=facing))
                              for facing in ((1, 0, 0), (0, 0, 1))]
        self.assertLess(facing_x, -0.04)
        self.assertGreater(facing_z, facing_x / 4)

    def test_a_line_is_held_straight(self):
        bent = []
        for share in (0, 0.9):
            chain = [point(1), point(2, 0), point(2, 1, (0, -0.3, 0), to_pose=0, straight=share)]
            most = 0
            for report in self.along("press 1\n", [i / 50 for i in range(50)], pendant([still(), jerk()], chain)):
                strap, bell, end = [self.place(report, name) for name in ("bone strap", "bone bell", "end of bell")]
                most = max(most, abs(math.atan2(bell[0] - strap[0], strap[1] - bell[1]) - math.atan2(end[0] - bell[0], bell[1] - end[1])))
            bent.append(most)
        self.assertLess(bent[1], bent[0] / 3)

    def test_of_a_movement_too_great_it_feels_no_more_than_it_is_to(self):
        end = point(1, 0, (0, -LONG, 0))
        freely, way = [self.aside(self.swung(end, felt=felt)) for felt in ((NO_BONE, 0, 0), (0, 0.01, 10))]
        self.assertTrue(freely / 4 < way < freely / 10, (freely, way))  # she goes 7 cm in a thirtieth of a second
        whirl = clip("whirl", DANCE, [track(ROTATION, 0, *[turn(60 * i) for i in range(7)])], 7)
        freely, slowly = [self.after("press 1\nwait 0.06\n", pendant([still(), whirl], [point(1), end], felt=(0, 10, most)))
                          for most in (10, 0.01)]
        along = [math.atan2(*[a - b for a, b in zip(self.place(r), self.place(r, "bone strap"))][:2]) for r in (freely, slowly)]
        as_keyed = math.radians(180 + 36)
        self.assertGreater(abs(math.remainder(along[0] + as_keyed, math.tau)), 4 * abs(math.remainder(along[1] + as_keyed, math.tau)))


if __name__ == "__main__":
    unittest.main()
