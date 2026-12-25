"""The effects of the cat's own clips: they begin by what it does, and hang on its bones or stand where it stands. And the trails that the game has
at its tail: a band that is left on the stage. All of it is made up, with the cat of test_cat.py and the effects of test_effects.py."""

import math
import re
import time
import unittest

import made_up_effects
from made_up import OTHER, POSITION, ROTATION, SCALE, STAND, bone, call, cat, clip, leave, track
from made_up_effects import NOT_DRAWN, PLACE, Effects
from test_cat import WithACat, the_cat
from test_effects import RED as RED_LIGHT
from test_effects import Seen, is_red, sheet


def trail(effects, node, ribbon=0.2, wide=0.2, on_stage=1, **more):
    """A band left by a node: of its one particle, which stays at the node, nothing is seen but where it has been in the last while."""
    stuff = effects.material(nearer=0)
    return effects.source(stuff, node=node, drawn=NOT_DRAWN, has_ribbon=1, ribbon_on_stage=on_stage, ribbon_material=stuff, ribbon=ribbon, size=wide,
                          **{"lasts": 1, "tints": {"colour": RED_LIGHT, "ribbon_colour": RED_LIGHT}, **more})


class Trails(Seen):
    def across(self, source=trail, **more):
        """Its node goes from 0.8 m on one side to 0.8 m on the other in 0.4 s."""
        effects = Effects()
        nodes = [bone("root", position=(0, 0, 0)), bone("tip", 0, (-0.8, 1.5, 0))]
        moves = [(1, PLACE, 0, [(0, -0.8), (0.4, 0.8), (5, 0.8)])]
        effects.begin(effects.effect("trail", source(effects, 1, **more), nodes=nodes, moves=moves, seconds=3), "strike one", 0)
        return effects

    def width_after(self, seconds, **more):
        _, picture = self.after(f"press Attack\nwait {seconds}\n", self.across(**more))
        box = picture.box_of(is_red)
        return box and box[2] - box[0]

    def test_a_trail_stays_where_its_node_has_been_for_a_while(self):
        """In 0.2 s it goes half of its way; once it stands still, what it left goes."""
        whole, half = self.width_after(0.4, ribbon=1), self.width_after(0.4)
        self.assertGreater(whole, 60)
        self.assertAlmostEqual(half / whole, 0.5, delta=0.08)
        self.assertIsNone(self.width_after(0.7))

    def test_a_trail_never_goes_beyond_where_its_node_has_been(self):
        """That goes 0.8 m in a step, and then stands or creeps on for a millimetre each step: a curve through such places is not to swing out over the last, or the band would
        fold over itself there and show as spikes."""
        def far_edge(make, moves=()):
            effects = Effects()
            nodes = [bone("root", position=(0, 0, 0)), bone("tip", 0, (-0.8, 1.5, 0))]
            effects.begin(effects.effect("trail", make(effects), nodes=nodes, moves=moves, seconds=3), "strike one", 0)
            _, picture = self.after("press Attack\nwait 0.37\n", effects, size="960 720")
            return picture.box_of(is_red)[0]

        ends = far_edge(lambda effects: sheet(effects, (0.7, 1.5, 0), RED_LIGHT, material=effects.material(nearer=0), size=0.2))
        for creeps in (0, 0.0625):
            there = 0.8 - 0.05 * creeps
            moves = [(1, PLACE, 0, [(0, -0.8), (0.288, -0.8), (0.32, there), (5, there + 4.68 * creeps)])]
            self.assertAlmostEqual(far_edge(lambda effects: trail(effects, 1, ribbon=0.5), moves), ends, delta=2, msg=creeps)

    def test_a_trail_is_whole_though_its_node_stood_still_on_the_way(self):
        """Also if it leaves a place at each step, however near, and so many at the same spot."""
        def box(**more):
            effects = Effects()
            nodes = [bone("root", position=(0, 0, 0)), bone("tip", 0, (-0.6, 1, 0))]
            moves = [(1, PLACE, 0, [(0, -0.6), (0.2, 0), (0.5, 0), (0.7, 0.6), (5, 0.6)])]
            effects.begin(effects.effect("trail", trail(effects, 1, ribbon=1, **more), nodes=nodes, moves=moves, seconds=3), "strike one", 0)
            return self.after("press Attack\nwait 0.72\n", effects, size="480 360")[1].box_of(is_red)

        self.assertEqual(box(ribbon_least=0), box())

    def test_a_trail_covers_no_place_twice_as_it_goes_round_a_corner(self):
        """It is wider than the corner is round, and light shows through it: where its inner edge ran back and forth again, it would show as spikes. Behind it all is black."""
        effects = Effects()
        nodes = [bone("root", position=(0, 0, 0)), bone("tip", 0, (0.6, 1, 0))]
        moves = [(1, PLACE, 0, [(0, 0.6), (0.2, 0), (5, 0)]), (1, PLACE, 1, [(0, 1), (0.2, 1), (0.4, 1.6), (5, 1.6)])]
        cover = effects.source(effects.material(own=made_up_effects.ONE, there=made_up_effects.ZERO, nearer=0, queue=2000), tints={"colour": (0, 0, 0, 1)}, size=50, lasts=9)
        band = trail(effects, 1, ribbon=1, wide=0.4, tints={"colour": RED_LIGHT, "ribbon_colour": (0.3, 0, 0, 0.5)})
        effects.begin(effects.effect("trail", cover, band, nodes=nodes, moves=moves, seconds=3), "strike one", 0)
        _, picture = self.after("press Attack\nwait 0.4\n", effects, size="480 360")
        reds = [row[x] for row in picture.rows for x in range(0, len(row), 3)]
        once = max(set(reds) - {0}, key=reds.count)
        self.assertTrue(20 < once < 200, once)
        self.assertGreater(reds.count(once), 3000)
        self.assertLess(sum(red > once + 8 for red in reds), 40, once)

    def test_one_that_does_not_stay_on_the_stage_goes_with_its_node(self):
        self.assertIsNone(self.width_after(0.4, ribbon=1, on_stage=0))

    def test_some_bear_particles_for_each_metre_they_go(self):
        """Ten for each: half of the way has eight, all of it sixteen, and none come once it stands."""
        def specks(effects, node, **more):
            stuff = effects.material(nearer=0)
            return effects.source(stuff, (0, 0), node=node, on_stage=1, a_metre=10, lasts=5, size=0.04, tints={"colour": RED_LIGHT}, **more)

        for seconds, many in ((0.2, 8), (0.4, 16), (0.9, 16)):
            report, picture = self.after(f"press Attack\nwait {seconds}\n", self.across(specks))
            (one,) = self.effects_of(report).values()
            self.assertAlmostEqual(one["particles"], many, delta=1)
        left, _, right, _ = picture.box_of(is_red)
        columns = [any(is_red(*row[3 * x:3 * x + 3]) for row in picture.rows) for x in range(left, right + 1)]
        bands = sum(now and not was for was, now in zip([False, *columns], columns))
        self.assertAlmostEqual(bands, many, delta=1)  # each apart from the next
        (one,) = self.effects_of(self.after("press Attack\nwait 0.9\n", self.across(specks, seconds=0.2))[0]).values()
        self.assertAlmostEqual(one["particles"], 8, delta=1)


class OfTheCat(WithACat):
    """Pressed E, she has it come 0.8 m ahead of her at 0.2 s, that far into its leap; at 0.4 s it is 0.3 m further, and at 0.6 s 1 m."""

    @staticmethod
    def with_one(on_bone="middle", when=0.4, clip="leap", begins=None, **more):
        effects = Effects()
        source = effects.source(effects.material(nearer=0), tints={"colour": RED_LIGHT}, size=0.3, lasts=5)
        effects.begin(effects.effect("puff", source, **{"seconds": 3, **more}), clip, when, figure="Cat", on_bone=on_bone, **(begins or {}))
        effects.begin(0, "menu")  # one of hers: a file without any is somebody else's
        return effects

    def places(self, script, effects, **more):
        """Of each of the cat's effects that is seen: when it began, and where it is."""
        report = self.after(script, effects=effects.file(), **more)
        found = {}
        for line, says in report.items():
            if re.fullmatch(r"cat's effect \d+", line):
                began, *place = map(float, re.fullmatch(r".*, began at (\S+) s,.*, at (\S+) (\S+) (\S+)", says).groups())
                found[began] = place
        return found

    def test_it_begins_by_what_the_cat_does_and_where_the_cat_has_that_bone(self):
        effects = self.with_one()
        self.assertEqual(self.places("press Special\nwait 0.39\n", effects), {})
        for seconds in (0.41, 0.6, 2):
            ((began, place),) = self.places(f"press Special\nwait {seconds}\n", effects).items()
            self.assertEqual(began, 0.4)
            self.assert_near(place, (0, 1, 1.1))
        self.assertEqual(self.places("press ExSpecial\nwait 0.8\n", effects), {})

    def test_it_goes_with_the_bone_if_it_is_to(self):
        for seconds, ahead in ((0.41, 1.13), (0.6, 1.8), (2, 2.4)):
            ((_, place),) = self.places(f"press Special\nwait {seconds}\n", self.with_one(with_place=1)).items()
            self.assert_near(place, (0, 1, ahead), 0.002)

    def test_without_a_bone_it_is_where_the_cat_stands(self):
        ((_, place),) = self.places("press Special\nwait 0.41\n", self.with_one(on_bone="")).items()
        self.assert_near(place, (0, 0, 1.1))

    def test_it_is_turned_as_the_cat_as_it_began_or_all_the_time(self):
        """She faces another way, so the cat does too: the effect is 0.5 m beside it."""
        report = self.after("hold D\nwait 1\nlet go D\nwait 0.4\npress Special\nwait 0.41\n")
        turned, (x, _, z) = math.radians(float(report["cat's facing"].split()[0])), self.at(report)
        self.assertGreater(abs(turned), 1)
        for on_bone, height in (("middle", 1), ("", 0)):
            effects = self.with_one(on_bone=on_bone, begins={"from_there": (0.5, 0, 0)}, with_place=1, with_turn=1)
            ((_, place),) = self.places("hold D\nwait 1\nlet go D\nwait 0.4\npress Special\nwait 0.41\n", effects).items()
            self.assert_near(place, (x + 0.5 * math.cos(turned), height, z - 0.5 * math.sin(turned)), 0.002)

    def test_some_are_turned_as_the_bone_and_as_large_as_it_is(self):
        """The bone lies on its side from 0.4 s into the leap on, a quarter turn to the right, and is three times as large; the cat stands as ever."""
        half = math.sqrt(0.5)
        its = the_cat(clips=[clip("idle", STAND, [track(POSITION, 0, (0, 1, 0))], 11), clip("leap", OTHER, [
            track(POSITION, 0, (0, 1, 0)), track(ROTATION, 0, *[(0, 0, 0, 1)] * 4, *[(0, half, 0, half)] * 7), track(SCALE, 0, *[(1, 1, 1)] * 4, *[(3, 3, 3)] * 7)], 11, goes_round=0)])
        for as_bone, seconds, place in ((0, 0.45, (0.5, 1, 0.8)), (1, 0.45, (0, 1, 0.8 - 1.5))):
            effects = self.with_one(when=0.3, begins={"from_there": (0.5, 0, 0)}, with_place=1, with_turn=1, as_bone=as_bone)
            ((_, at),) = self.places(f"press Special\nwait {seconds}\n", effects, cat=cat(its, [call("shoot", 1, at=2, ahead=0.8, into=0.2)], [leave(1, 1, 0)])).items()
            self.assert_near(at, place)

    def green(self, script, on_stage=0):
        """How much light there is of a green sheet that hangs on a bone of the cat's, or was let go there into the room."""
        effects = Effects()
        green = sheet(effects, (0.4, 0.5, 0), (0, 1, 0, 1), material=effects.material(nearer=0), size=0.3, lasts=9, on_stage=on_stage)
        effects.begin(effects.effect("puff", green, seconds=9, goes=2, with_place=1), "leap", 0.3, figure="Cat", on_bone="middle")
        effects.begin(0, "menu")
        self.after(script, effects=effects.file())
        return self.strength_of_green()

    def strength_of_green(self):
        """How much more light of it than of any other colour there is, where that is most. The floor alone has 0.06."""
        light = [((value / 255 + 0.055) / 1.055) ** 2.4 for value in range(256)]
        pixels = {bytes(row[x:x + 3]) for row in self.seen.rows for x in range(0, len(row), 3)}
        return max(light[green] - max(light[red], light[blue]) for red, green, blue in pixels)

    def test_what_hangs_on_the_cat_fades_and_goes_with_it_and_what_was_let_go_stays(self):
        """It fades for half a second, whatever has it go. What is in the room ends as that effect does, in two seconds."""
        whole = self.green("press Special\nwait 0.7\n")
        self.assertGreater(whole, 0.6)
        for go in ("press Town\npress 0\n", "press Town\n", "press Town\npress 1\n", "press L\ntype dance\npress Enter\npress L\npress H\n"):
            with self.subTest(go=go):
                self.assertAlmostEqual(self.green(f"press Special\nwait 0.7\n{go}wait 0.25\n") / whole, 0.5, delta=0.1)
                self.assertLess(self.green(f"press Special\nwait 0.7\n{go}wait 0.6\n"), 0.07)
                self.assertEqual(self.report("now.txt")["cat"], "not there")
                self.assertGreater(self.green(f"press Special\nwait 0.7\n{go}wait 0.6\n", on_stage=1), whole * 0.8)
                self.assertLess(self.green(f"press Special\nwait 0.7\n{go}wait 2.6\n", on_stage=1), 0.07)

    def test_as_the_cat_comes_anew_elsewhere_what_hung_on_it_is_gone(self):
        """At 0.3 s into the next attack."""
        for wait, on_stage, there in ((0.1, 0, True), (0.32, 0, False), (0.32, 1, True)):
            green = self.green(f"press Special\nwait 1.3\npress ExSpecial\nwait {wait}\n", on_stage)
            self.assertEqual((green > 0.6, green < 0.07), (there, not there), (wait, on_stage, green))

    def test_looked_back_at_it_fades_with_the_cat_as_it_did(self):
        go = "press Special\nwait 0.7\npress Town\npress 0\nwait 0.256\n"
        then = self.green(go)
        self.assertTrue(0.3 < then < 0.6, then)
        self.assertAlmostEqual(self.green(f"{go}picture then.png\n" + "wait 0.05\n" * 20 + "press Pause\n" + "press Comma\n" * 20), then, delta=0.01)

    def test_what_hangs_on_the_cat_is_left_out_with_it_near_the_camera(self):
        """The cat stands still before the camera, nearer each time, and is all left out in the end; the sheet hangs before it."""
        begin = "press ExSpecial\nwait 0.5\n"
        eye, at = ([float(x) for x in self.after(begin)[name].split()] for name in ("camera", "camera looks at"))
        ahead = [(b - a) / math.dist(eye, at) for a, b in zip(eye, at)]
        effects = Effects()
        green = sheet(effects, (0, 0, 0.12), (0, 1, 0, 1), material=effects.material(nearer=0), size=0.04, lasts=9, on_stage=0)
        effects.begin(effects.effect("puff", green, seconds=9, with_place=1), "idle", 0, figure="Cat", on_bone="middle")
        effects.begin(0, "menu")
        seen = []
        for away in (1, 0.35, 0.12):
            x, y, z = (e + away * a for e, a in zip(eye, ahead))
            there = the_cat(clips=[clip("idle", STAND, [track(POSITION, 0, (0, y, 0))], 11)])
            report = self.after(begin, cat=cat(there, [call("throw", 0, at=3, right=x, ahead=z)]), effects=effects.file())
            seen.append((1 - float(report["cat's share left out for the camera"]), self.strength_of_green()))
        (whole, strong), (some, less), (none, gone) = seen
        self.assertEqual((whole, none), (1, 0))
        self.assertGreater(strong, 0.6)
        self.assertAlmostEqual(less / strong, some, delta=0.1)
        self.assertLess(gone, 0.07)

    def test_as_the_cat_comes_anew_elsewhere_what_was_where_it_stood_stays_there(self):
        """Also if it goes with it, but on no bone: at 0.3 s into the next attack the cat is at 0.5 m beside her."""
        effects = self.with_one(on_bone="", with_place=1)
        for seconds in (0.29, 0.31, 1):
            ((began, place),) = self.places(f"press Special\nwait 1.3\npress ExSpecial\nwait {seconds}\n", effects).items()
            self.assertEqual(began, 0.4)
            self.assert_near(place, (0, 0, 2.4))

    def test_gone_it_leaves_them_where_it_was(self):
        ((_, place),) = self.places("press Special\nwait 0.7\npress Town\npress 0\nwait 1.5\nwait 0.3\n", self.with_one(on_bone="", with_place=1)).items()
        self.assertEqual(self.report("now.txt")["cat"], "not there")
        self.assertGreater(place[2], 2)

    def test_a_long_gap_passes_at_once_with_the_cat_there(self):
        """As after a day minimised. The cat idles by then, which begins one each second: those of the last while are there."""
        effects = self.with_one(clip="idle", when=0.5, seconds=2.5)
        before = time.perf_counter()
        found = self.places("press Special\nwait 1.5\nwait 86400\n", effects)
        self.assertLess(time.perf_counter() - before, 5)
        self.assertEqual(len(found), 3)

    def test_the_switch_for_effects_holds_for_them_and_a_hidden_cat_has_none(self):
        effects, script = self.with_one(), "press Special\nwait 0.6\n"
        self.assertEqual(len(self.places(script, effects)), 1)
        for key in ("N", "Cat"):
            self.assertEqual(self.places(f"{script}press {key}\n", effects), {}, key)
            self.assertEqual(len(self.places(f"{script}press {key}\nwait 0.1\npress {key}\n", effects)), 1, key)

    def test_they_are_the_same_at_any_rate_of_pictures_and_looked_back_at(self):
        """A band behind the cat's leap, and specks that go along with it, some of them drawn by lot. Behind them is black: the stage and she go on or stand
        still by rules of their own."""
        effects = self.with_one(when=0.33)
        stuff = effects.material(nearer=0)
        specks = effects.source(stuff, (0, 20), on_stage=1, shape=made_up_effects.BALL, radius=0.2, speed=(0.2, 1), size=(0.02, 0.05), lasts=(0.3, 2),
                                tints={"colour": RED_LIGHT}, a_second=30)
        band = trail(effects, 0, ribbon=0.4, wide=0.1)
        cover = effects.source(effects.material(own=made_up_effects.ONE, there=made_up_effects.ZERO, nearer=0, queue=2000), tints={"colour": (0, 0, 0, 1)}, size=50, lasts=9)
        effects.begin(effects.effect("cover", cover, seconds=9), "leap", 0.25, figure="Cat")
        effects.begin(effects.effect("both", specks, band, seconds=2, with_place=1, with_turn=1), "leap", 0.27, figure="Cat", on_bone="middle")

        def after(script):
            self.after(f"wait 1.003\npress Special\n{script}", effects=effects.file())
            says = {line: says for line, says in self.report("now.txt").items() if line.startswith("cat's effect ")}
            box = self.seen.box_of(is_red)
            return says, (self.folder / "now.png").read_bytes(), box and (box[2] - box[0]) * (box[3] - box[1])

        whole = after("wait 0.57\n")
        self.assertEqual(len(whole[0]), 3)
        self.assertGreater(whole[2], 100)
        for waits in ([0.019] * 30, [0.0057] * 100, [0.0333, 0.0167, 0.1, 0.0071, 0.0329, 0.09, 0.29]):
            self.assertAlmostEqual(sum(waits), 0.57)
            self.assertEqual(after("".join(f"wait {wait}\npicture on the way.png\n" for wait in waits)), whole, len(waits))
        self.assertEqual(after("wait 0.57\npicture then.png\n" + "wait 0.05\n" * 20 + "press Pause\n" + "press Comma\n" * 20), whole)

    def test_one_that_hangs_on_no_bone_of_the_cat_is_told_and_hers_are_there(self):
        report = self.after("press Special\nwait 0.6\n", effects=self.with_one(on_bone="nowhere").file(), size="900 600")
        self.assertIn("nowhere", report["card"])
        self.assertIn("The cat's effects cannot be shown", report["card"])
        self.assertIn("so it has none", report["card"])
        self.assertNotIn("so there are none", report["card"])
        self.assertEqual((report["effects"], report["cat"]), ("on", "there"))
        self.assertRegex(report["cat's effects"], "^cannot be used: .*nowhere")

    def test_the_report_says_whether_the_cat_has_any(self):
        self.assertEqual(self.after("press Special\nwait 0.6\n", effects=self.with_one().file())["cat's effects"], "on")
        self.assertEqual(self.after("press Special\nwait 0.6\npress N\n", effects=self.with_one().file())["cat's effects"], "off")
        self.assertEqual(self.after("press Special\nwait 0.6\n", effects=None)["cat's effects"], "none")
        damaged = self.after("press Special\nwait 0.6\n", effects=self.with_one().file()[:-9], size="900 600")
        self.assertRegex(damaged["effects"], "^cannot be used: ")
        self.assertIn("so there are none", damaged["card"])


if __name__ == "__main__":
    unittest.main()
