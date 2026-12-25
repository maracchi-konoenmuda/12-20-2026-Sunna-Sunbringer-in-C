"""The effects of somebody's clips, with made-up ones: sheets of plain light beside or before a fighter made of boxes. What is seen of them is
looked for in the pictures of a hidden run, and what the report says of them in its lines."""

import math
import re
import struct
import time
import unittest

import made_up
import made_up_effects
from hidden_run import HiddenRun
from made_up import bone
from made_up_effects import ONE, Effects
from test_fighting import fighter

RED, GREEN = (4, 0, 0, 1), (0, 4, 0, 1)
PLAIN = (1, 0, 0, 1)  # red that does not spread
FACES = {"on_stage": 1, "shape": made_up_effects.BOX, "shape_scale": (0, 0, 0)}


def is_red(red, green, blue):
    return red > 200 and green < 120 and blue < 120


def is_green(red, green, blue):
    return green > 200 and red < 120 and blue < 120


def is_body(red, green, blue):
    return blue > 120 and red < 150 and green < 110


def sheet(effects, place=(0, 1.2, 0), tint=RED, material=None, **more):
    """A plain sheet half a metre large that faces the camera, a little above her head."""
    return effects.source(effects.material() if material is None else material, tints={"colour": tint}, shape_place=place,
                          **{"size": 0.5, "lasts": 5, **FACES, **more})


FROM_THE_LIST = "press L\ntype strike one\npress Enter\npress L\npress H\n"  # there they stay in the middle


def with_sheet(clip="strike one", when=0.2, begins=None, place=(0, 1.2, 0), source=None, **of_effect):
    """One effect with one red sheet, from that time of the clip on."""
    effects = Effects()
    effects.begin(effects.effect("flash", sheet(effects, place, **(source or {})), **of_effect), clip, when, **(begins or {}))
    return effects


class Seen(HiddenRun):
    def after(self, script, effects, size="320 240", character=None, **more):
        """The report and the picture after that."""
        self.do(f"resize {size}\n{script}picture seen.png\nreport seen.txt\n", character=character or fighter(), effects=effects and effects.file(), **more)
        return self.report("seen.txt"), self.picture("seen.png")

    def bytes_after(self, script, effects, **more):
        self.after(script, effects, **more)
        return (self.folder / "seen.png").read_bytes()

    @staticmethod
    def effects_of(report, whose="effect"):
        """Of each effect that is seen: its name, when it began and since when, how much of it shows, how many particles, and where."""
        found = {}
        for line, says in report.items():
            if re.fullmatch(whose + r" \d+", line):
                called, began, ago, shows, particles, *place = re.fullmatch(
                    r"(.*), began at (\S+) s, (\S+) s ago, shows (\S+), (\d+) particles, at (\S+) (\S+) (\S+)", says).groups()
                found[int(line.split()[-1])] = {"called": called, "began": float(began), "ago": float(ago), "shows": float(shows),
                                               "particles": int(particles), "place": [float(x) for x in place]}
        return found

    def assertPlace(self, place, wanted, delta=0.002, msg=None):
        for one, other in zip(place, wanted, strict=True):
            self.assertAlmostEqual(one, other, delta=delta, msg=f"{place} and not {wanted}, {msg}")


class Beginnings(Seen):
    def test_an_effect_begins_at_its_time_of_the_clip_and_not_before(self):
        for how in ("press Attack\n", FROM_THE_LIST):
            for wait, there in ((0.19, False), (0.21, True), (0.4, True)):
                with self.subTest(how=how, wait=wait):
                    report, picture = self.after(f"{how}wait {wait}\n", with_sheet())
                    self.assertEqual(picture.box_of(is_red) is not None, there)
                    self.assertEqual([one["began"] for one in self.effects_of(report).values()], [0.2] if there else [])

    def test_a_node_is_turned_about_z_first_then_x_then_y(self):
        """A sheet beside it by 0.7 m goes up by the first, towards the camera by the second, and to the other side by the third: in any other order elsewhere."""
        nodes = [bone("root"), bone("arc", 0, (0, 1.2, 0))]
        for degrees, place in (((0, 0, 90), (0, 1.9)), ((90, 0, 90), (0, 1.2)), ((90, 90, 90), (0.7, 1.2)), ((0, 180, 0), (-0.7, 1.2))):
            with self.subTest(degrees=degrees):
                effects = Effects()
                moves = [(1, made_up_effects.TURN, axis, [(0, by), (1, by)]) for axis, by in enumerate(degrees)]
                at = sheet(effects, (0.7, 0, 0), node=1, on_stage=0, material=effects.material(nearer=0))
                effects.begin(effects.effect("turned", at, nodes=nodes, moves=moves), "strike one", 0)
                beside = Effects()
                beside.begin(beside.effect("there", sheet(beside, (*place, 0), material=beside.material(nearer=0))), "strike one", 0)
                boxes = [self.after("press Attack\nwait 0.1\n", one)[1].box_of(is_red) for one in (effects, beside)]
                middles = [((a + c) / 2, (b + d) / 2) for a, b, c, d in boxes]
                self.assertLess(math.dist(*middles), 12, boxes)

    def test_in_a_clip_that_goes_round_it_begins_each_time(self):
        report, _ = self.after("press L\ntype ready\npress Enter\nwait 4.5\n", with_sheet("ready", 0.3, seconds=9))
        self.assertEqual([one["began"] for one in self.effects_of(report).values()], [0.3, 2.3, 4.3])

    def test_what_lies_before_the_moment_at_which_they_enter_a_clip_does_not_begin(self):
        """Out of an evade they come into the second attack 0.2 s late: what it has before that is over, and the rest comes so much sooner."""
        effects = with_sheet("strike two", 0.1, seconds=9)
        for when in (0.2, 0.3):
            effects.begin(0, "strike two", when)
        report, _ = self.after("press Evade\nwait 0.4\npress Attack\nwait 0.2\n", effects, character=fighter(late=0.2))
        since = float(re.search(r"since (\S+) s", report["state"])[1])
        self.assertPlace([one["began"] for one in self.effects_of(report).values()], [since, since + 0.1])

    def test_a_key_pressed_at_any_time_begins_those_of_the_first_moment(self):
        """What they do goes on in steps of 8 ms, and hardly ever is a key pressed at one of them."""
        for clip, press in (("evade back", "press Evade\n"), ("strike one", "press Attack\n")):
            for wait in (1, 1.0001, 1.004, 1.0079, 1.012, 1.0159):
                with self.subTest(clip=clip, wait=wait):
                    report, picture = self.after(f"wait {wait}\n{press}wait 0.1\n", with_sheet(clip, 0, place=(0.7, 1.2, 0)))
                    (one,) = self.effects_of(report).values()
                    self.assertAlmostEqual(one["began"], wait, delta=0.0081)
                    self.assertIsNotNone(picture.box_of(is_red))

    def test_in_the_same_attack_again_too(self):
        """Each time an attack goes over into another, or into itself, its first moment is seen once."""
        effects = with_sheet("strike one", 0, seconds=9)
        effects.begin(0, "strike two", 0)
        report, _ = self.after("wait 1.003\npress Attack\nwait 0.401\npress Attack\nwait 0.403\npress Attack\nwait 0.402\npress Attack\nwait 0.1\n", effects)
        film = [one["began"] for one in self.effects_of(report).values()]
        self.assertEqual(len(film), 4, film)
        self.assertEqual(sorted(set(film)), film)

    def test_those_of_somebody_else_do_not_begin(self):
        """A file can have the effects of another who is on the stage with them."""
        effects = with_sheet()
        effects.figure = "Another"
        effects.begin(0, "strike one", 0.1)
        report, _ = self.after("press Attack\nwait 0.3\n", effects)
        self.assertEqual([one["began"] for one in self.effects_of(report).values()], [0.2])


class Endings(Seen):
    def test_it_is_let_go_after_its_seconds_and_fades(self):
        shown = {wait: self.after(f"press Attack\nwait {wait}\n", with_sheet(seconds=0.3, goes=0.2)) for wait in (0.49, 0.6, 0.71)}
        self.assertEqual([[one["shows"] for one in self.effects_of(report).values()] for report, _ in shown.values()], [[1], [0.5], []])
        self.assertEqual([picture.box_of(is_red) is not None for _, picture in shown.values()], [True, False, False])

    def test_it_ends_early_where_the_game_says_so_and_only_there(self):
        """She evades 0.3 s into her attack, which counts from the step before, at 0.296 s; or goes on into its end by herself."""
        def shows(stays, script):
            report, _ = self.after(script, with_sheet(seconds=5, goes=0.2, begins={"stays": stays}))
            return [one["shows"] for one in self.effects_of(report).values()]
        evades = "press Attack\nwait 0.3\npress Evade\nwait 0.1\n"
        self.assertEqual(shows(["strike one", "strike, end"], evades), [0.48])
        self.assertEqual(shows((), evades), [1])
        self.assertEqual(shows(["strike one", "strike, end"], "press Attack\nwait 1.3\n"), [1])
        self.assertEqual(shows(["strike one"], "press Attack\nwait 1.3\n"), [])


    def test_the_early_end_is_when_they_leave_the_clip_whenever_the_key_is_pressed(self):
        for wait in (0.3, 0.3001, 0.304, 0.3079):
            report, _ = self.after(f"press Attack\nwait {wait}\npress Evade\nwait 0.1\n", with_sheet(seconds=5, goes=0.2, begins={"stays": ["strike one"]}))
            since = float(re.search(r"since (\S+) s", report["state"])[1])
            (one,) = self.effects_of(report).values()
            self.assertAlmostEqual(one["shows"], 1 - (wait + 0.1 - since) / 0.2, delta=0.006, msg=f"{wait}, {since}")


class Places(Seen):
    def test_it_goes_with_her_or_stays_where_she_was(self):
        """Her first attack takes her 0.6 m ahead."""
        def at(turn="", **of_effect):
            report, _ = self.after(f"{turn}press Attack\nwait 0.05\nlet go D\nwait 0.65\n", with_sheet(begins={"from_there": (0, 0.5, 1)}, **of_effect))
            place = [float(x) for x in report["place"].split()]
            return self.effects_of(report)[0]["place"], place, float(report["facing"].split()[0])
        place, her, _ = at(with_place=1)
        self.assertAlmostEqual(her[1], 0.55, delta=0.01)
        self.assertPlace(place, (0, 0.5, her[1] + 1))
        self.assertPlace(at()[0], (0, 0.5, 1.15), 0.005)  # where she was 0.2 s into the clip
        place, her, facing = at("hold D\n", with_place=1, with_turn=1)
        self.assertAlmostEqual(facing, -90, delta=2)
        self.assertPlace(place, (her[0] - 1, 0.5, her[1]), 0.05)
        place, her, facing = at("hold D\n", with_place=1)  # as she was turned when it began, which is halfway round
        self.assertAlmostEqual(math.dist((place[0], place[2]), her), 1, delta=0.005)
        self.assertLess(place[0], her[0] - 0.3)
        self.assertGreater(place[2], her[1] + 0.3)

    def test_it_begins_ahead_of_her_and_flies(self):
        """From two metres ahead, at 3 m/s and 2 m/s slower each second, for half a second: 1.25 m."""
        effects = with_sheet(begins={"from_there": (0, 0, 2), "flies": 3, "slows": 2, "flight": 0.5})
        for ago, far in ((0, 0), (0.1, 0.29), (0.5, 1.25), (0.7, 1.25)):
            report, _ = self.after(f"press Attack\nwait {0.2 + ago}\n", effects)
            self.assertPlace(self.effects_of(report)[0]["place"], (0, 0, 2.15 + far), 0.005)


def lively(covered=False):
    """All that could depend on the steps: what is drawn by lot, speed, weight, brakes, noise, orbits, ribbons, sheets that stay behind, and a node that
    moves."""
    effects = Effects()
    if covered:  # by a black sheet over the stage and them, which go on or stand still by rules of their own
        cover = sheet(effects, tint=(0, 0, 0, 1), material=effects.material(own=ONE, there=made_up_effects.ZERO, nearer=0, queue=2000), size=50)
        effects.begin(effects.effect("cover", cover, seconds=9), "strike one", 0)
    stuff = effects.material()
    many = effects.source(stuff, (0, 6), (0.1, (2, 6)), on_stage=1, shape=made_up_effects.CONE, angle=30, radius=0.3, a_second=40,
                          tints={"colour": (0.4, 0.05, 0.05, 0.7)},
                          lasts=(0.2, 0.6), speed=(1, 5), size=(0.02, 0.2), falls=0.5, damp=0.4, fastest=1.5, octaves=2, noise=0.6, often=2, turns=(1, 4),
                          has_ribbon=1, ribbon_material=stuff, ribbon=0.3, along=[(0, 1), (1, 0)], carried=0.5)
    with_her = effects.source(stuff, (0, 4), shape=made_up_effects.BALL, radius=0.4, tints={"colour": [(0, (0.1, 0.4, 0.1, 1)), (1, (0.4, 0.4, 0.1, 0))]},
                              lasts=0.7, speed=0.5, size=0.2, orbit_y=(2, 6), away=0.4, grows=[(0, 1), (1, 0.2)], node=1,
                              drawn=made_up_effects.STRETCHED, by_speed=0.1)
    nodes = [bone("root", position=(0, 1, 0)), bone("arm", 0)]
    turns = [(1, made_up_effects.TURN, 1, [(0, 0), (0.6, 300)]), (1, made_up_effects.PLACE, 0, [(0, 0), (0.6, 0.5)])]
    effects.begin(effects.effect("sparks", many, with_her, seconds=1, goes=0.3, with_place=1, with_turn=1, nodes=nodes, moves=turns), "strike one", 0.05)
    return effects


class TheSameEachTime(Seen):
    def test_whatever_the_rate_of_pictures(self):
        whole = self.bytes_after("press Attack\nwait 0.48\n", lively())
        self.assertNotEqual(whole, self.bytes_after("press Attack\nwait 0.48\n", None))
        for waits in ([0.04] * 12, [0.016] * 30, [0.006] * 80, [0.0333, 0.0167, 0.1, 0.0071, 0.0329, 0.09, 0.2]):
            with self.subTest(first=waits[0], pictures=len(waits)):
                self.assertAlmostEqual(sum(waits), 0.48)
                steps = "".join(f"wait {wait}\npicture on the way.png\n" for wait in waits[:-1])
                self.assertEqual(self.bytes_after(f"press Attack\n{steps}wait {waits[-1]}\n", lively()), whole)

    def test_looked_back_at_as_live(self):
        """Paused, a picture back, forwards again, backwards, and from the bar: always as it was."""
        waits = [f"wait 0.1\npicture live {i}.png\n" for i in range(6)]
        back = "press Comma\n"
        self.do(f"resize 320 240\n{FROM_THE_LIST}" + "".join(waits) + "press Pause\npicture paused 5.png\nwait 1\npicture paused 5 still.png\n"
                + back + "picture back 4.png\n" + back * 2 + "picture back 2.png\n" + back + "picture back 1.png\npress Period\npicture on 2.png\n"
                + "press Period\npicture on 3.png\n" + "press Backspace\nwait 0.1\npicture backwards 2.png\nwait 0.1\npicture backwards 1.png\n",
                character=fighter(), effects=lively(covered=True).file())
        live = {i: (self.folder / f"live {i}.png").read_bytes() for i in range(6)}
        self.assertEqual(len(set(live.values())), 6)
        for name in ("paused 5", "paused 5 still", "back 4", "back 2", "back 1", "on 2", "on 3", "backwards 2", "backwards 1"):
            with self.subTest(name=name):
                self.assertEqual((self.folder / f"{name}.png").read_bytes(), live[int(re.search(r"\d", name)[0])])

    def test_slowed_down_and_live_again(self):
        """At a quarter of her speed 0.4 s are 0.1 s."""
        effects = lively(covered=True)
        quick = self.bytes_after(f"{FROM_THE_LIST}wait 0.4\n", effects)
        self.assertEqual(self.bytes_after(f"{FROM_THE_LIST}wait 0.3\npress Minus\npress Minus\nwait 0.4\npress Equals\npress Equals\n", effects), quick)
        self.assertEqual(self.bytes_after(f"{FROM_THE_LIST}wait 0.3\npress Pause\npress Comma\nwait 1\npress End\nwait 0.1\n", effects), quick)

    def test_by_the_same_script_but_no_two_blows_are_alike(self):
        effects = with_sheet(place=(0.7, 1.2, 0), source={"size": (0.1, 0.9)})
        def width(script):
            _, picture = self.after(script, effects)
            left, _, right, _ = picture.box_of(is_red)
            return right - left
        again = "press Attack\nwait 6\npress Town\npress 0\nwait 3\npress Attack\nwait 0.3\n"
        self.assertEqual(width(again), width(again))
        self.assertNotIn(width("press Attack\nwait 0.3\n") - width(again), (-1, 0, 1))


class Drawn(Seen):
    """At their place in the middle of the stage, 0.2 s into a clip from the list; the camera is before them."""

    def drawn(self, *sheets, effects):
        """The picture of these, each of which is one source."""
        effects.begin(effects.effect("drawn", *sheets, seconds=9), "strike one", 0)
        return self.after(f"{FROM_THE_LIST}wait 0.2\n", effects)[1]

    def cover(self, effects, tint=(0, 0, 0, 1)):
        """A sheet over all that is there."""
        return sheet(effects, tint=tint, material=effects.material(own=ONE, there=made_up_effects.ZERO, nearer=0, queue=2000), size=50)

    def assertSeenAs(self, source, place, wide, high, after=0.2, **of_effect):
        """What this makes looks, so long after it began, as a plain sheet of that size which stands there."""
        def box(make, **more):
            effects = Effects()
            effects.begin(effects.effect("drawn", make(effects), seconds=9, **more), "strike one", 0)
            return self.after(f"{FROM_THE_LIST}wait {after}\n", effects)[1].box_of(is_red)
        wanted = box(lambda effects: sheet(effects, place, PLAIN, size=wide, size_y=high, sized_apart=1))
        found = box(source, **of_effect)
        self.assertIsNotNone(found, "nothing is seen")
        self.assertLessEqual(max(abs(a - b) for a, b in zip(found, wanted)), 2, f"{found} and not {wanted}")

    def test_a_mesh_stands_as_its_node_is_turned_and_as_large_as_that_is(self):
        """A bar half a metre long that points to the side, on a node that is turned upwards and twice as long."""
        def bar(effects):
            mesh = effects.box((0, -0.05, -0.05), (0.5, 0.05, 0.05))
            return effects.source(effects.material(), node=1, drawn=made_up_effects.AS_MESH, faces=made_up_effects.WITH_NODE, meshes=(mesh,), lasts=5,
                                  tints={"colour": PLAIN})
        half = math.sqrt(0.5)
        for turned, moves in (((0, 0, half, half), ()), ((0, 0, 0, 1), [(1, made_up_effects.TURN, 2, [(0, 90), (1, 90)])])):
            with self.subTest(by_a_clip=bool(moves)):
                nodes = [bone("root"), bone("arm", 0, (1, 0.3, 0), turned, (2, 1, 1))]
                self.assertSeenAs(bar, (1, 0.8, 0), 0.1, 1, nodes=nodes, moves=moves)

    def test_particles_fall_and_leave_ribbons_and_are_stretched_the_way_they_came(self):
        """One that falls freely for 0.4 s is 0.8 m further down. Two fly to the side at 2 m/s, for 0.2 s."""
        self.assertSeenAs(lambda effects: sheet(effects, (1, 1.6, 0), PLAIN, size=0.1, falls=1), (1, 0.8, 0), 0.1, 0.1, after=0.4)
        self.assertSeenAs(lambda effects: sheet(effects, (0, 1.2, 0.5), PLAIN, size=0.1, push=2, drawn=made_up_effects.STRETCHED, by_length=2, by_speed=0.3),
                          (0, 1.2, 0.5), 0.8, 0.1)

        def ribbon(effects):
            stuff = effects.material()
            return effects.source(stuff, **FACES, shape_place=(0, 1.2, 0.5), lasts=5, size=0.1, push=2, drawn=made_up_effects.NOT_DRAWN, has_ribbon=1,
                                  ribbon_material=stuff, ribbon=1, tints={"ribbon_colour": PLAIN})
        self.assertSeenAs(ribbon, (0.2, 1.2, 0.5), 0.4, 0.1)

    def test_noise_blows_them_about(self):
        def middle(**more):
            effects = Effects()
            left, top, right, bottom = self.drawn(sheet(effects, (0.7, 1.2, 0), PLAIN, size=0.1, **more), effects=effects).box_of(is_red)
            return (left + right) / 2, (top + bottom) / 2
        self.assertGreater(math.dist(middle(), middle(octaves=1, noise=2, noise_moves=1)), 4)

    def test_of_a_sheet_of_pictures_each_shows_its_own(self):
        """They go from the upper left on, line by line. The rows of a texture begin at the lower edge; the stage counts to the left."""
        first, second, third, fourth = colours = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]
        effects = Effects()
        stuff = effects.material("painted_ps", painting=made_up.texture(b"".join(bytes((*one, 255)) for one in (third, fourth, first, second)), 2, 2))
        picture = self.drawn(*[sheet(effects, (0.6 - 0.4 * i, 0.8, 0.6), (1, 1, 1, 1), stuff, size=0.3, across=2, down=2, picture=(i + 0.5) / 4)
                               for i in range(4)], effects=effects)
        boxes = [picture.box_of(lambda *seen, wanted=wanted: max(abs(a - b) for a, b in zip(seen, wanted)) < 5) for wanted in colours]
        self.assertNotIn(None, boxes)
        self.assertEqual(sorted(boxes), boxes)

    def test_what_is_behind_them_is_hidden_and_what_is_before_them_is_not(self):
        for ahead, seen in ((0.5, True), (-0.5, False)):
            effects = Effects()
            picture = self.drawn(sheet(effects, (0, 0.9, ahead), size=0.1), effects=effects)
            self.assertEqual(picture.box_of(is_red) is not None, seen, ahead)

    def test_light_adds_up_and_what_is_brighter_than_white_spreads(self):
        def middle_and_beside(tint, times=1):
            effects = Effects()
            light = effects.material(own=ONE, there=ONE)
            picture = self.drawn(self.cover(effects), *[sheet(effects, (0, 0.8, 0.5), tint, light) for _ in range(times)], effects=effects)
            return [picture.pixel(160, 120)[0], picture.pixel(160 + 32, 120)[0]]
        dim = (0.25, 0.25, 0.25, 1)
        for times, wanted in ((1, 137), (2, 188)):  # a quarter and a half of white, as a picture has them
            middle, beside = middle_and_beside(dim, times)
            self.assertAlmostEqual(middle, wanted, delta=1)
            self.assertEqual(beside, 0)
        middle, beside = middle_and_beside((4, 4, 4, 1))
        self.assertEqual(middle, 255)
        self.assertGreater(beside, 10)

    def test_they_are_laid_over_each_other_in_the_order_of_their_materials_and_from_the_furthest_on(self):
        for queues, over in (((3000, 3001), is_green), ((3001, 3000), is_red)):
            effects = Effects()
            red = sheet(effects, (0, 0.8, 0.5), RED, effects.material(queue=queues[0]))
            green = sheet(effects, (0, 0.8, 0.6), GREEN, effects.material(queue=queues[1]))
            self.assertTrue(over(*self.drawn(red, green, effects=effects).pixel(160, 120)), queues)
        for far in (0.4, 0.6):
            effects = Effects()
            stuff = effects.material()
            picture = self.drawn(sheet(effects, (0, 0.8, 0.5), RED, stuff), sheet(effects, (0, 0.8, far), GREEN, stuff), effects=effects)
            self.assertTrue((is_green if far > 0.5 else is_red)(*picture.pixel(160, 120)), far)

    def test_nothing_is_seen_that_is_behind_who_looks_on(self):
        """Also if its program has it 0.5 m nearer, and so on their other side."""
        report, _ = self.after("press Attack\nwait 0.1\n", None)
        eye, at = ([float(x) for x in report[name].split()] for name in ("camera", "camera looks at"))
        ahead = [(b - a) / math.dist(eye, at) for a, b in zip(eye, at)]
        for away, seen in ((1.2, True), (-0.3, False), (-0.6, False)):
            with self.subTest(away=away):
                effects = Effects()
                there = sheet(effects, [e + away * a for e, a in zip(eye, ahead)], material=effects.material(nearer=0, corners="nearer_vs"), size=0.1)
                self.assertEqual(self.drawn(there, effects=effects).box_of(is_red) is not None, seen)

    def test_one_that_hides_has_what_is_behind_it_hidden(self):
        for hides, seen in ((1, is_red), (0, is_green)):
            effects = Effects()
            red = sheet(effects, (0, 0.8, 0.8), RED, effects.material(hides=hides, queue=2900))
            green = sheet(effects, (0, 0.8, 0.4), GREEN, effects.material(queue=3000))
            self.assertTrue(seen(*self.drawn(red, green, effects=effects).pixel(160, 120)), hides)

    def test_the_programs_are_told_what_is_behind_a_sheet_and_how_far_the_camera_is(self):
        """One shows only where nothing is within a metre behind it, as smoke fades out at the floor; one only from two metres before the camera."""
        effects = Effects()
        picture = self.drawn(sheet(effects, (0, 0.8, 0.4), material=effects.material("far_from_all_ps")), effects=effects)
        self.assertTrue(is_body(*picture.pixel(160, 120)))
        self.assertTrue(is_red(*picture.pixel(178, 110)))
        for ahead, seen in ((1.8, True), (2.6, False)):  # the camera is 4.2 m away
            effects = Effects()
            picture = self.drawn(sheet(effects, (0, 0.8, ahead), size=0.3, material=effects.material("near_not_ps")), effects=effects)
            self.assertEqual(is_red(*picture.pixel(160, 120)), seen, ahead)

    def test_the_floor_hides_what_is_below_it_and_smoke_fades_out_above_it(self):
        for stage, press in ((None, ""), (None, "scroll left 18\n"), (None, "scroll left -9\n"), (made_up.stage(made_up.texture(bytes((230, 230, 230, 255)) * 4, 2, 2)), "press B\n")):
            for high, function, seen in ((0.1, "flat_ps", True), (-0.1, "flat_ps", False), (0.1, "far_from_all_ps", False), (1.6, "far_from_all_ps", True),
                                         (0.1, "far_by_its_place_ps", False), (1.6, "far_by_its_place_ps", True)):
                with self.subTest(high=high, function=function, press=press):
                    effects = Effects()
                    effects.begin(effects.effect("low", sheet(effects, (0.7, high, 0), material=effects.material(function), size=0.1)), "strike one", 0)
                    picture = self.after(f"{press}{FROM_THE_LIST}wait 0.2\n", effects, stage=stage)[1]
                    self.assertEqual(picture.box_of(is_red) is not None, seen)

    def test_a_bend_moves_what_is_behind_it_and_nothing_else(self):
        """One over all the picture moves the body to the right by a tenth of the width, or up by one of the height, if it is before it, and
        never the buttons. The light of an effect is moved too."""
        def seen(bend=None, buttons=False, way=(1, 0, 0, 1)):
            effects = Effects()
            sources = [self.cover(effects) if buttons else sheet(effects, (0, 1.8, -1), size=0.2)]
            if bend is not None:
                bends = effects.material("bends_ps", kind=made_up_effects.BENDS)
                sources.append(sheet(effects, (0, 0.8, bend), way, bends, size=9))
            effects.begin(effects.effect("bent", *sources, seconds=9), "strike one", 0)
            script = "press L\ntype strike one\npress Enter\npress L\n" if buttons else FROM_THE_LIST
            return self.after(f"{script}wait 0.2\n", effects, "960 720" if buttons else "320 240", buttons=buttons)[1]
        still, moved, before = (seen(bend) for bend in (None, 1, -1))
        up = seen(1, way=(0, 1, 0, 1))
        for thing in (is_body, is_red):
            left, top, right, bottom = still.box_of(thing)
            self.assertEqual(moved.box_of(thing), (left + 32, top, right + 32, bottom))
            self.assertEqual(up.box_of(thing), (left, top - 24, right, bottom - 24))
        self.assertEqual(before.box_of(is_body), still.box_of(is_body))
        plain, bent = seen(buttons=True), seen(1, buttons=True)  # over black alone, which looks the same bent
        self.assertIsNotNone(plain.box_of(lambda *colour: max(colour) > 100), "no button is seen")
        self.assertEqual(plain.rows, bent.rows)


class WornLight(Seen):
    """A part of the figure that is drawn as an effect is, such as a flag of light on a weapon: a red box above the head, there from the fourth frame of an attack on."""
    LOW, HIGH = (-0.2, 1.0, -0.1), (0.2, 1.3, 0.1)

    def wearer(self, **more):
        flag = made_up.part("flag", *made_up.box(self.LOW, self.HIGH), sections=[(0, 36, 0xFFFFFFFF)], joints=[made_up.joint(1)], shown=4)
        return fighter(parts=[flag], own={3: [made_up.track(made_up.SEEN, 2, *[(max(0, frame - 3) / 6,) for frame in range(10)])]}, **more)

    def effects(self, **more):
        effects = Effects()
        effects.wear("flag", effects.box(self.LOW, self.HIGH, colour=RED), effects.material("worn_ps"), **more)
        return effects

    def red(self, script, effects=None, **more):
        report, picture = self.after(script, effects or self.effects(), character=self.wearer(), **more)
        box = picture.box_of(lambda red, green, blue: red > green + 60 and red > blue + 60)
        return report.get("worn by Somebody"), box

    def test_it_is_seen_in_the_frames_that_the_clip_says_and_as_much_as_it_says(self):
        self.assertEqual(self.red("press Attack\nwait 0.2\n"), (None, None))
        for seconds, shows in ((0.65, "0.500"), (0.95, "1.000")):
            told, box = self.red(f"press Attack\nwait {seconds}\n")
            self.assertEqual(told, f"flag, shows {shows}")
            self.assertIsNotNone(box, seconds)

    def test_it_goes_with_the_bone_it_hangs_on(self):
        """In the attack she is taken ahead, and the picture with her; so against the box that hangs there without being light."""
        _, light = self.red("press Attack\nwait 0.95\n")
        boxed = fighter(parts=[made_up.part("flag", *made_up.box(self.LOW, self.HIGH), joints=[made_up.joint(1)], sections=[(0, 36, 1)])], materials=[made_up.material(0), made_up.material(-1, colour=(1, 0, 0, 1))])
        _, picture = self.after("press Attack\nwait 0.95\n", Effects(), character=boxed)
        solid = picture.box_of(lambda red, green, blue: red > green + 60 and red > blue + 60)
        for one, other in zip(light, solid):
            self.assertAlmostEqual(one, other, delta=3)

    def test_out_of_a_fight_with_the_effects_off_or_in_another_outfit_there_is_none(self):
        self.assertEqual(self.red(""), (None, None))
        self.assertEqual(self.red("press Attack\nwait 0.9\npress N\n"), (None, None))
        self.assertEqual(self.red("press Attack\nwait 0.9\n", self.effects(outfit="Other")), (None, None))

    def test_looked_back_at_it_is_as_it_was(self):
        """Once the camera, which goes after her by itself, has caught up with her."""
        self.after("press Attack\nwait 0.65\npress Pause\nwait 3\n", self.effects(), character=self.wearer())
        live = (self.folder / "seen.png").read_bytes()
        report, _ = self.after("press Attack\nwait 0.65\n" + "wait 0.1\n" * 3 + "press Pause\n" + "press Comma\n" * 3 + "wait 3\n", self.effects(), character=self.wearer())
        self.assertEqual(report["worn by Somebody"], "flag, shows 0.500")
        self.assertEqual((self.folder / "seen.png").read_bytes(), live)


class HeldUp(Seen):
    def test_however_long_the_viewer_was_held_up_it_goes_on_at_once(self):
        """As after a day minimised. What came in the last seconds of that is there, and what is long over is not."""
        effects = with_sheet("ready", 0.3, seconds=1.9)
        for script in ("press L\ntype ready\npress Enter\n", "press Attack\n"):
            with self.subTest(script=script):
                began = time.monotonic()
                report, _ = self.after(f"{script}wait 4\nwait 86400\n", effects)
                self.assertLess(time.monotonic() - began, 10)
                now, into = float(report["their time"].split()[0]), float(report["moment"].split()[0])  # of a clip two seconds long
                (one,) = self.effects_of(report).values()
                self.assertAlmostEqual(one["began"], now - (into - 0.3) % 2, delta=0.002)


class TheButton(Seen):
    def test_it_switches_them_off_and_on_and_is_remembered(self):
        choices = ("--choices", "kept.txt")
        def after(script, effects=with_sheet(), options=choices):
            done = self.run_viewer(f"resize 480 720\n{script}report now.txt\n", *options, character=fighter(), effects=effects and effects.file(), buttons=True)
            self.assertEqual((done.returncode, done.stderr), (0, ""))
            return self.report("now.txt")
        def button(report):
            return report.get("button Fight - Effects", "none").split(", ", 1)[-1]
        report = after("press Attack\nwait 0.3\n")
        self.assertEqual((button(report), report["effects"], len(self.effects_of(report))), ("key N, on", "on", 1))
        report = after("press Attack\nwait 0.3\npress N\n")
        self.assertEqual((button(report), report["effects"], len(self.effects_of(report))), ("key N, off", "off", 0))
        self.assertIn("effects of Somebody: off", (self.folder / "kept.txt").read_text(encoding="utf-8").splitlines(), "a choice of her own")
        report = after("press Attack\nwait 0.3\n")  # another time
        self.assertEqual((button(report), report["effects"], len(self.effects_of(report))), ("key N, off", "off", 0))
        report = after("press Attack\nwait 0.3\npress N\n")  # on again they are as if they had been on all along
        self.assertEqual((button(report), report["effects"], len(self.effects_of(report))), ("key N, on", "on", 1))
        self.assertEqual(button(after("", None)), "none")

    def test_without_them_they_look_as_if_there_were_none(self):
        script = "wait 21\npress Attack\nwait 0.3\n"  # without any the owner is told so for a while
        with_none, without = self.after(script, None)[0], self.bytes_after(script, None)
        self.assertNotEqual(self.bytes_after(script, with_sheet()), without)
        for off in (script + "press N\n", "press N\n" + script):
            self.assertEqual(self.bytes_after(off, with_sheet()), without)
            moment = {name: value for name, value in self.report("seen.txt").items() if name.startswith(("bone", "place", "facing", "clip"))}
            self.assertEqual(moment, {name: value for name, value in with_none.items() if name in moment})


class Faults(Seen):
    def told(self, effects, script="", **more):
        self.do(f"resize 640 480\npress Attack\nwait 0.3\n{script}picture seen.png\nreport seen.txt\n",
                character=more.pop("character", None) or fighter(), effects=effects)
        report = self.report("seen.txt")
        self.assertEqual((report["character"], report["clip"]), ("Somebody", "strike one"))
        self.assertIsNotNone(self.picture("seen.png").box_of(is_body))
        return report

    def test_a_damaged_file_is_told_with_what_is_wrong_and_they_are_seen_without_it(self):
        good, others = with_sheet().file(), with_sheet()
        others.lists["beginnings"].clear()
        others.figure = "Another"
        others.begin(0, "strike one", 0.1)
        for damaged, why in ((good[:-9], "cut off"), (good[:200] + b"?" + good[201:], "damaged"),
                             (with_sheet().file(version=made_up_effects.VERSION + 1), "version"),
                             (others.file(), "Another")):
            with self.subTest(why=why):
                report = self.told(damaged)
                self.assertRegex(report["effects"], f"cannot be used: .*{why}")
                for words in ("somebody.effects", why, "README.md"):
                    self.assertIn(words, report["card"])
                self.assertNotIn("button Fight - Effects", report)

    def test_one_that_points_at_what_is_not_there_is_told_too(self):
        def with_number(kind, at, number):
            """The file, with another number at that byte of the first of that kind."""
            effects = with_sheet()
            effects.box((0, 0, 0), (1, 1, 1))
            whole = bytearray(effects.lists[kind][0])
            struct.pack_into("<I", whole, at if at >= 0 else len(whole) + at, number)
            effects.lists[kind][0] = bytes(whole)
            return effects.file()
        moving = 64 + 12 + 176  # in a pass: behind its head, that of its first buffer, and the numbers of that. Kind, place and how many
        for damaged, why in ((with_number("meshes", -4, 24), "mesh 0 makes no sense"), (with_sheet(source={"meshes": (0,)}).file(), "source 0 of effect flash"),
                             (with_number("passes", 40, 2), "a program that is not there"), (with_number("passes", moving, 12), "a number that is not known"),
                             (with_number("passes", moving + 4, 2), "a number that is not known"),
                             (with_number("passes", moving + 4, 116), "a number that is not known"),
                             (with_number("passes", moving + 8, 17), "a number that is not known"),
                             (with_sheet(source={"loops": 1, "seconds": 0.0001}).file(), "source 0 of effect flash")):
            with self.subTest(why=why):
                self.assertRegex(self.told(damaged)["effects"], f"cannot be used: .*{why}")

    def test_a_missing_one_is_told_if_they_can_fight(self):
        self.assertIn("somebody.effects", self.told(None)["card"])
        self.assertNotIn("card", self.told(with_sheet().file()))
        self.do("report seen.txt\n")
        self.assertNotIn("card", self.report("seen.txt"))

    def test_a_program_the_graphics_card_does_not_take_is_told_and_all_else_is_seen(self):
        effects = with_sheet()
        whole = effects.program(made_up_effects.program("painted_ps"))
        packed = effects.lists["programs"][whole]
        broken = sheet(effects, (0.7, 1.2, 0), GREEN, effects.material("painted_ps", painting=made_up.plain(255, 255, 255, 255), called="broken"))
        effects.lists["programs"][whole] = packed[:4] + bytes(len(packed) - 4)
        effects.begin(effects.effect("other", broken, seconds=9), "strike one", 0)
        report = self.told(effects.file(), "wait 0.1\npicture first.png\n")
        self.assertIn("broken", report["card"])
        self.assertIsNotNone(self.picture("seen.png").box_of(is_red))
        self.assertIsNone(self.picture("seen.png").box_of(is_green))

    def test_what_is_left_out_stands_in_the_report(self):
        effects = with_sheet()
        effects.leave_out("A lamp in the flash", "It would have to light the stage.")
        effects.leave_out("The camera shakes", "Nothing here does that yet.")
        report, _ = self.after("", effects)
        self.assertEqual([value for name, value in report.items() if name.startswith("left out")],
                         ["A lamp in the flash: It would have to light the stage.", "The camera shakes: Nothing here does that yet."])


if __name__ == "__main__":
    unittest.main()
