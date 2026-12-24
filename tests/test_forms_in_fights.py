"""Attacks and evades by key that lead from one form of somebody into another, with made-up characters: a crossing of the one names the other and the state in which she is then."""

import itertools
import math
import struct
import unittest

import made_up
from made_up import EXPRESSION, OTHER, POSITION, SEEN, WAY, box, character, clip, joint, part, plain, track
from made_up_effects import Effects
from test_driving import ALL, DOWN, GOES, STANDS, TO_STAND
from test_fighting import ACTS, ATTACK, COUNTER, EVADE, HEAVY_BLOW, SPECIAL, Fighting
from test_fighting import MOVING as TO_GO

TO_STAND_HOLDING, TO_SPRINT = 128, 8
MOVING = TO_GO & ~TO_STAND_HOLDING
STILL = TO_STAND | TO_STAND_HOLDING
IDLE, RUN, READY, EVADES, STRIKES, DASHES = range(6)


def one(called, colour, ways_out=(), by_bone="hand", partners=(), blend=0, start=0.2, strikes_as_the_other=False, there=(1,), strikes_there=(1,), faces=(), ways=(), **more):
    """Of two forms: she evades, strikes and dashes, 1, 0 and 6 m a second. At the third pose of her evade she goes into another form, if a way out says so: while evading is still asked for. In the clip that is only for being
    seen beside another she is a metre to her right, and there tells how much of her is seen in each of its frames; and strikes_there, in each frame of her strike. With any faces
    she has a head too that can look at something, and each of them lifts her brow so many metres. There may be more
    ways from one clip into another, which are tried first."""
    legs = [made_up.bone("root"), made_up.bone("hips", 0, (0, 0.8, 0))]
    for side in (-0.1, 0.1):
        at = len(legs)
        legs += [made_up.bone(f"thigh {side}", 1, (side, 0, 0)), made_up.bone(f"calf {side}", at, (0, -0.4, 0)), made_up.bone(f"foot {side}", at + 1, (0, -0.39, 0)),
                 made_up.bone(f"ball {side}", at + 2, (0, -0.1, 0.1))]
    legs.append(made_up.bone(by_bone, 1, (0.3, 0, 0)))
    neck = len(legs)
    if faces:
        legs += [made_up.bone("neck", 1, (0, 0.8, 0)), made_up.bone("head", neck, (0, 0.1, 0)), *(made_up.bone(f"eye {side}", neck + 1, (side, 0.05, 0.1)) for side in (-0.03, 0.03)),
                 made_up.bone("nose", neck + 1, (0, 0, 1)), made_up.bone("brow", neck + 1, (0, 0.1, 0))]
        more = {"looks": made_up.gaze(neck, neck + 1, (neck + 2, neck + 3)), **more}

    def going(name, speed, frames, fights=1, **more):
        ways = [(0, 0, speed * i / 10) for i in range(frames)]
        return clip(f"{called} {name}", more.pop("use", OTHER), [track(POSITION, 0, *ways), track(WAY, 0, *ways), *more.pop("more_tracks", [])], frames, fights=fights, **more)

    clips = [going("stands", 0, 21, 0, use=made_up.STAND), going("runs", 4, 6, 0), going("is ready", 0, 21), going("evades", 1, 11, goes_round=0), going("strikes", 0, 11, goes_round=0, more_tracks=[track(SEEN, 0, *[(share,) for share in strikes_there])]), going("dashes", 6, 11),
             clip(f"{called} follows", OTHER, [track(POSITION, 0, *[(1, 0, i / 10) for i in range(11)]), track(WAY, 0, *[(0, 0, i / 10) for i in range(11)]),
                  track(SEEN, 0, *[(share,) for share in there])], 11, fights=1, goes_round=0),
             *(clip(f"{called} {face}", EXPRESSION, [track(POSITION, neck + 5, (0, 0.1 + lifts, 0))], 2, plain=face, button=face) for face, lifts in faces)]
    if "over" in more:  # an outfit of hers
        clips = [made_up.worn(one_of_them) for one_of_them in clips]
    kinds = [(STANDS, 0, 20), (GOES, 1, 5), (STANDS, 0, 20), (ACTS, 0, 11), (ACTS, 0, 11), (GOES, 2, 10)]
    names = ["Idle", "Run", "Ready", "Evade", "Strike", "Dash"]
    driven = [made_up.driven(i, kind, pace, [0 if kind == GOES else DOWN] * poses, names[i]) for i, (kind, pace, poses) in enumerate(kinds)]

    def leaves(here, to, when=ALL | TO_STAND_HOLDING, first=0, last=None, exits=0, pressed=0, start=0, blend=0.1):
        return made_up.crossing(here, first, when, to, last=first if exits else kinds[here][2] - 1 if last is None else last, exits=exits, blend=blend, pressed=pressed, start=start)

    acts = lambda here: [leaves(here, EVADES, pressed=EVADE), leaves(here, len(kinds) if strikes_as_the_other else STRIKES, pressed=ATTACK)]
    out = [leaves(EVADES, len(kinds) + i, TO_SPRINT | TO_STAND_HOLDING, 3, exits=1, start=start, blend=blend) for i in range(len(ways_out))]
    crossings = [*acts(IDLE), leaves(IDLE, RUN, MOVING), *acts(RUN), leaves(RUN, IDLE, TO_STAND), *acts(READY), leaves(READY, DASHES, MOVING), *out, leaves(EVADES, READY, first=10, exits=1),
                 *acts(STRIKES), leaves(STRIKES, READY, first=10, exits=1), *acts(DASHES), leaves(DASHES, READY, STILL, 5)]
    crossings = sorted([*(made_up.crossing(**way) for way in ways), *crossings], key=lambda each: struct.unpack_from("<I", each))
    return character(called, legs, [plain(*colour, 255)], parts=[part("body", *box((-0.15, -0.8, -0.1), (0.15, 0.8, 0.1)), joints=[joint(1)])], clips=clips,
                     driving=made_up.driving([[2, 3, 4, 5], [6, 7, 8, 9]], driven, crossings, ways_out=ways_out, partners=partners), **more)


OUT = made_up.way_out("Night", "Dash")


class IntoAnotherForm(Fighting):
    day, night = one("Somebody", (255, 0, 0), [OUT]), one("Night", (0, 255, 0), by_bone="claw")
    both = {"character": day, "forms": {"Night": night}}

    def seen(self, script, seconds=1.0, step=0.02, **more):
        return self.film(script, seconds, step, **{**self.both, "effects": Effects().file(), **more})

    def test_an_evade_that_is_held_leads_into_her_at_its_pose_and_one_that_is_let_go_does_not(self):
        """0.3 s into it, and 0.2 s into her state: there at once, where the other had got to, and she goes on from there."""
        film = self.seen("hold W\nwait 0.5\nhold Evade\nwait 0.001\n")
        self.assertEqual(self.in_turn(film, "character"), ["Somebody", "Night"])
        self.assertEqual(self.in_turn(film), ["Somebody evades", "Night dashes"])
        came = next(i for i, report in enumerate(film) if report["character"] == "Night")
        self.assertAlmostEqual(came * 0.02, 0.3, delta=0.021)
        self.assertIn("state: Dash, since", "state: " + film[came]["state"])
        self.assertIn("from frame 2.0", film[came]["state"])
        ahead = [float(report["place"].split()[1]) for report in film]
        steps = [b - a for a, b in zip(ahead, ahead[1:])]
        self.assertLess(max(map(abs, steps)), 6 * 0.02 + 0.01)
        self.assertEqual(self.in_turn(self.seen("hold W\nwait 0.5\npress Evade\n"), "character"), ["Somebody"])

    def test_standing_it_is_held_too_and_a_way_that_is_not_there_is_none(self):
        self.assertEqual(self.in_turn(self.seen("wait 0.2\nhold Evade\n", 0.6), "character"), ["Somebody", "Night"])
        self.assertEqual(self.in_turn(self.seen("wait 0.2\nhold Evade\n", 0.6, forms={}), "character"), ["Somebody"])
        nowhere = one("Somebody", (255, 0, 0), [made_up.way_out("Night", "Nothing"), made_up.way_out("Nobody", "Dash")])
        self.assertEqual(self.in_turn(self.seen("wait 0.2\nhold Evade\n", 0.6, character=nowhere), "character"), ["Somebody"])

    def test_a_key_that_leads_into_her_is_answered_once(self):
        """Though she would go back by the same key, out of the clip she is in by then."""
        day, night = (one(who, colour, [made_up.way_out(other, "Strike")], strikes_as_the_other=True) for who, colour, other in (("Somebody", (255, 0, 0), "Night"), ("Night", (0, 255, 0), "Somebody")))
        script = "hold W\nwait 0.5\npress Attack\n"
        self.assertEqual(self.in_turn(self.seen(script, character=day, forms={"Night": night}), "character"), ["Somebody", "Night"])
        self.assertEqual(self.in_turn(self.seen(script + "wait 0.3\npress Attack\n", character=day, forms={"Night": night}), "character"), ["Night", "Somebody"])

    def test_another_key_that_waits_as_a_held_one_leads_into_her_is_answered_by_her(self):
        """Her strike leads into the other's from its seventh pose on while the key is kept down; the evade that was asked for before that comes there, from the third pose on. The key that is held does not wait there itself."""
        day = one("Somebody", (255, 0, 0), [STRIKE], ways=[dict(of_driven=STRIKES, at=6, last=9, when=ALL | TO_STAND_HOLDING, to=6, only=1), dict(of_driven=STRIKES, at=9, when=ALL, to=EVADES, pressed=SPECIAL)])
        night = one("Night", (0, 255, 0), by_bone="claw", ways=[dict(of_driven=STRIKES, at=2, last=9, when=ALL, to=EVADES, pressed=SPECIAL)])
        for waits, expected in (("press Special\n", ["Somebody strikes", "Night strikes", "Night evades"]), ("", ["Somebody strikes", "Night strikes"])):
            with self.subTest(waits=waits):
                self.assertEqual(self.in_turn(self.seen(f"hold Attack\nwait 0.3\n{waits}", 0.9, character=day, forms={"Night": night})), expected)

    def test_a_heavy_blow_that_waits_as_she_comes_in_counts_as_the_counter_unless_she_meets_heavy_ones_too(self):
        """Both keys have the one strike, which leads into the other's at its seventh pose; and there the key that was pressed again meanwhile leads on, from the sixth pose on."""
        def there(*pressed):
            return one("Night", (0, 255, 0), by_bone="claw", ways=[dict(of_driven=STRIKES, at=5, last=9, when=ALL | TO_STAND_HOLDING, to=to, pressed=key) for key, to in pressed])

        day = one("Somebody", (255, 0, 0), [STRIKE], ways=[*(dict(of_driven=here, at=0, last=19, when=ALL | TO_STAND_HOLDING, to=STRIKES, pressed=key) for here in (IDLE, READY) for key in (COUNTER, HEAVY_BLOW)),
                                                          dict(of_driven=STRIKES, at=6, when=ALL | TO_STAND_HOLDING, to=6, exits=1)])
        both_strikes, only, both = ["Somebody strikes", "Night strikes"], there((COUNTER, EVADES)), there((COUNTER, EVADES), (HEAVY_BLOW, DASHES))
        for blow, night, then in (("Counter", only, "Night evades"), ("HeavyBlow", only, "Night evades"), ("HeavyBlow", both, "Night dashes")):
            with self.subTest(blow=blow, then=then):
                pair = {"character": day, "forms": {"Night": night}, "effects": Effects().file()}
                script = f"resize 800 700\npress {blow}\nwait 0.3\npress {blow}\n"

                def is_lit(report):  # the button of either
                    return any(report.get(f"button Fight - {name}", "").endswith(", on") for name in ("Counter", "Heavy blow"))

                later = self.after(script + "hold W\nwait 3\n", "800 700", **pair)  # going on, she is still driven, and nothing that waits is forgotten
                self.assertEqual(is_lit(later), later["clip"] == "Night dashes" and night is both)  # that dash is what the key asked for
                self.do(script + "".join(f"wait 0.02\nreport {i}.txt\n" for i in range(60)) + "press Pause\n" + "".join(f"report back {i}.txt\npress Comma\n" for i in reversed(range(60))), **pair)
                live, back = ([self.report(f"{name}{i}.txt") for i in range(60)] for name in ("", "back "))
                self.assertEqual(self.in_turn(live)[:3], [*both_strikes, then])
                self.assertEqual([(report["clip"], is_lit(report)) for report in back], [(report["clip"], is_lit(report)) for report in live])
                while_waiting = [is_lit(report) for report in live if report["clip"] in both_strikes]
                self.assertTrue(all(while_waiting), while_waiting)

    def test_shift_holds_it_as_well(self):
        self.assertEqual(self.in_turn(self.seen("press Tab\nhold W\nwait 0.5\nhold Shift\n"), "character"), ["Somebody", "Night"])

    def test_the_buttons_are_hers_and_she_does_what_is_asked_next(self):
        report = self.after("hold Evade\nwait 0.6\nlet go Evade\npress Attack\nwait 0.1\n", "800 700", buttons=True, **self.both)
        self.assertEqual((report["clip"], report["character"]), ("Night strikes", "Night"))
        self.assertTrue(report["button Form"].startswith("Night: "))

    def test_it_is_the_same_at_any_rate_and_looked_back_at(self):
        script = "hold W\nwait 0.5\nhold Evade\n"
        at_once = self.after(script + "wait 0.7\n", **self.both)
        often = self.after(script + "wait 0.007\n" * 100, **self.both)
        for what in ("character", "clip", "place", "state"):
            self.assertEqual(at_once[what], often[what])
        back = self.after(script + "wait 0.02\n" * 20 + "press Pause\n" + "press Comma\n" * 10, **self.both)
        self.assertEqual((back["character"], back["clip"]), ("Somebody", "Somebody evades"))

    def test_the_effects_of_each_begin_with_her_and_none_when_they_are_off(self):
        """Each form has her own, on bones that the other has not."""
        made = Effects()
        day, night = (made.effect(called, made.source(made.material(), size=0.1, lasts=0.6), seconds=0.6, with_place=1) for called in ("day spark", "night spark"))
        made.begin(day, "Somebody evades", 0.1, figure="Somebody")
        made.begin(night, "Night dashes", 0.3, figure="Night", on_bone="claw")

        def sparks(film):
            return {(report["character"], value.split(",")[0]) for report in film for key, value in report.items() if key.startswith("effect ")}

        script = "hold W\nwait 0.5\nhold Evade\n"
        self.assertEqual(sparks(self.seen(script, effects=made.file())), {("Somebody", "day spark"), ("Night", "night spark")})
        self.assertEqual(sparks(self.seen("press N\n" + script, effects=made.file())), set())


def numbers(words):
    return [float(x) for x in words.split()]


STRIKE = made_up.way_out("Night", "Strike")


class BesideAnother(Fighting):
    """She strikes as the other form, and is seen beside herself in it, until 0.7 of the 1 s that takes."""
    script = "hold W\nwait 0.5\nhold Evade\n"

    def pair(self, partners=(("Somebody", "Somebody follows", 0.7),), **more):
        return {"character": one("Somebody", (255, 0, 0), [STRIKE], **more),
                "forms": {"Night": one("Night", (0, 255, 0), by_bone="claw", partners=[made_up.partner(STRIKES, *each) for each in partners])}}

    def seen(self, seconds=1.4, step=0.02, script=None, **more):
        return self.film(script or self.script, seconds, step, **{**self.pair(), "effects": Effects().file(), **more})

    def test_she_is_beside_her_by_her_own_clip_for_as_long_as_it_says(self):
        film = [report for report in self.seen() if report["character"] == "Night"]
        beside = [report for report in film if "beside 1" in report]
        self.assertEqual({(report["beside 1"], report["beside 1 plays"]) for report in beside}, {("Somebody in Default", "Somebody follows")})
        self.assertEqual(beside, film[:len(beside)], "she is there from the first, and once she is gone she does not come back")
        self.assertAlmostEqual(len(beside) * 0.02, 0.5, delta=0.021)
        for report in beside:
            self.assertAlmostEqual(numbers(report["beside 1 is at"].split()[0])[0], float(report["moment"].split()[0]), delta=0.0002)

    def test_she_is_where_that_has_her_from_where_the_other_stood_and_faced_as_it_began(self):
        """Whichever way that was: a metre to the right, and as far ahead as the clip has got."""
        for way in "WDS":
            with self.subTest(way=way):
                for report in self.seen(script=f"hold {way}\nwait 1.5\nhold Evade\n"):
                    if "beside 1" not in report:
                        continue
                    (x, z), faces, ahead = numbers(report["place"]), math.radians(float(report["facing"].split()[0])), numbers(report["beside 1 is at"].split()[0])[0]
                    there = (x + math.cos(faces) + math.sin(faces) * ahead, z - math.sin(faces) + math.cos(faces) * ahead)
                    is_x, _, is_z = numbers(report["beside 1 bone root"])
                    self.assertLess(math.dist((is_x, is_z), there), 0.01)

    def test_both_are_in_the_picture_and_afterwards_one(self):
        self.do("resize 320 240\n" + self.script + "wait 0.5\npicture both.png\nwait 0.5\npicture one.png\n", effects=Effects().file(), **self.pair())
        is_red, is_green = (lambda red, green, blue: red > green + 150), (lambda red, green, blue: green > red + 150)
        both, alone = self.picture("both.png"), self.picture("one.png")
        self.assertTrue(both.box_of(is_red) and both.box_of(is_green))
        self.assertTrue(alone.box_of(is_green) and not alone.box_of(is_red))

    def test_she_dissolves_as_her_clip_says(self):
        """All of her, then a half and a quarter of her points, and nothing: each from its frame on."""
        self.do("resize 320 240\n" + self.script + "wait 0.35\n" + "".join(f"wait 0.1\npicture {i}.png\nreport {i}.txt\n" for i in range(4)), effects=Effects().file(),
                **self.pair((("Somebody", "Somebody follows", 1),), start=0, there=(1, 1, 0.5, 0.25, 0, 0, 0, 0, 0, 0, 0)))
        points = []
        for i, share in enumerate(("seen", "seen, 0.50 of it", "seen, 0.25 of it", "not seen")):
            self.assertEqual(self.report(f"{i}.txt")["beside 1 part body"], share)
            points.append(sum(red > green + 150 for row in self.picture(f"{i}.png").rows for red, green in zip(row[::3], row[1::3])))
        self.assertGreater(points[0], 500)
        self.assertAlmostEqual(points[1] / points[0], 0.5, delta=0.1)
        self.assertAlmostEqual(points[2] / points[0], 0.25, delta=0.1)
        self.assertEqual(points[3], 0)

    def test_who_comes_does_so_as_her_clip_says(self):
        """Nothing of her, a quarter, and all."""
        pair = self.pair(start=0)
        pair["forms"]["Night"] = one("Night", (0, 255, 0), by_bone="claw", strikes_there=(0, 0, 0.25, 1, 1, 1, 1, 1, 1, 1, 1))
        self.do(self.script + "wait 0.35\n" + "".join(f"wait 0.1\nreport {i}.txt\n" for i in range(3)), **pair)
        self.assertEqual([(self.report(f"{i}.txt")["shown parts"], self.report(f"{i}.txt").get("body is seen")) for i in range(3)], [("", None), ("body", "0.25 of it"), ("body", None)])

    def test_who_goes_over_into_it_does_so_over_the_blend_of_the_way_out(self):
        """The other is where the clip has her at once: a metre aside. She gets there within a fifth of a second."""
        film = [report for report in self.seen(script="wait 0.3\nhold Evade\n", **self.pair(blend=0.2, start=0)) if "beside 1" in report]
        aside = [abs(numbers(report["beside 1 bone root"])[0]) for report in film]
        self.assertLess(aside[0], 0.3)
        self.assertLess(max(b - a for a, b in zip(aside, aside[1:])), 0.3)
        self.assertAlmostEqual(aside[11], 1, delta=0.01)

    def test_she_is_gone_as_the_other_does_something_else_or_changes(self):
        attacks = self.script + "wait 0.4\nreport beside.txt\npress {}\nwait 0.05\nreport after.txt\n"
        for key in ("ExSpecial", "Town", "Form"):
            with self.subTest(key=key):
                self.do(attacks.format(key), **self.pair())
                self.assertIn("beside 1", self.report("beside.txt"))
                after = self.report("after.txt")
                self.assertEqual("beside 1" in after, key == "ExSpecial", "a key that she does not answer changes nothing")

    def test_two_can_be_beside_her_and_one_who_is_not_there_is_not(self):
        third = one("Third", (0, 0, 255), by_bone="tail")
        who = (("Somebody", "Somebody follows", 0.7), ("Third", "Third follows", 0.4), ("Nobody", "Nobody follows", 0.7), ("Somebody", "Somebody does nothing", 0.7))
        two = self.pair(who)
        two["forms"]["Third"] = third
        film = [report for report in self.seen(**two) if report["character"] == "Night"]
        self.assertEqual((film[2]["beside 1"], film[2]["beside 2"]), ("Somebody in Default", "Third in Default"))
        self.assertAlmostEqual(sum("beside 2" in report for report in film) * 0.02, 0.2, delta=0.021)
        self.assertEqual({key.split()[1] for report in film for key in report if key.startswith("beside")}, {"1", "2"})
        alone = self.seen(**self.pair(who[2:]))
        self.assertFalse([report for report in alone if "beside 1" in report])

    def test_she_can_come_in_the_midst_of_it_by_a_clip_that_began_later_and_beside_where_the_other_stood(self):
        """From half a second on, by a clip that began at three tenths, two metres to the right and one behind."""
        film = [report for report in self.seen(**self.pair((("Somebody", "Somebody follows", 0.9, 0.5, 0.3, 2, -1),))) if report["character"] == "Night"]
        beside = [report for report in film if "beside 1" in report]
        moments = [float(report["moment"].split()[0]) for report in beside]
        self.assertAlmostEqual(moments[0], 0.5, delta=0.021)
        self.assertAlmostEqual(moments[-1], 0.9, delta=0.021)
        faces = math.radians(float(film[0]["facing"].split()[0]))
        for report, moment in zip(beside, moments):
            x, z = numbers(report["place"])
            into = numbers(report["beside 1 is at"].split()[0])[0]
            self.assertAlmostEqual(into, moment - 0.3, delta=0.0002)
            is_x, _, is_z = numbers(report["beside 1 bone root"])
            self.assertLess(math.dist((is_x, is_z), (x + math.cos(faces) * 3 + math.sin(faces) * (into - 1), z - math.sin(faces) * 3 + math.cos(faces) * (into - 1))), 0.04)  # which way she faces is told in whole degrees

    def test_she_can_go_over_from_one_clip_into_another_in_the_midst_of_it(self):
        film = self.seen(**self.pair((("Somebody", "Somebody follows", 0.5), ("Somebody", "Somebody strikes", 0.8, 0.5, 0.5))))
        self.assertEqual([name for name, _ in itertools.groupby(report.get("beside 1 plays") for report in film if report["character"] == "Night")], ["Somebody follows", "Somebody strikes", None])
        later = next(report for report in film if report.get("beside 1 plays") == "Somebody strikes")
        self.assertLess(numbers(later["beside 1 is at"].split()[0])[0], 0.021)

    def test_it_is_the_same_at_any_rate_slowed_down_and_looked_back_at(self):
        what = ("beside 1", "beside 1 plays", "beside 1 is at", "beside 1 bone root", "beside 1 bone hand")
        at_once = self.after(self.script + "wait 0.6\n", **self.pair(blend=0.2))
        often = self.after(self.script + "wait 0.006\n" * 100, **self.pair(blend=0.2))
        self.assertEqual({name: at_once[name] for name in what}, {name: often[name] for name in what})
        self.do(self.script + "wait 0.02\n" * 30 + "report live.txt\npicture live.png\n" + "wait 0.02\n" * 60 + "report later.txt\npress Pause\n" + "press Comma\n" * 60 + "report back.txt\npicture back.png\n",
                **self.pair(blend=0.2))
        live, later, back = (self.report(f"{name}.txt") for name in ("live", "later", "back"))
        self.assertNotIn("beside 1", later)
        self.assertEqual({name: live[name] for name in what}, {name: back[name] for name in what})

    def test_the_face_and_the_gaze_that_the_owner_picks_are_hers_too(self):
        """Hers of the same name; one that only the other has takes off what she wore. And both look where the camera goes, whether that was asked for before she came or since."""
        def faces(called):
            return [("glad", 0.2), ("cross", 0.4)] if called == "Night" else [("glad", 0.3)]

        pair = self.pair((("Somebody", "Somebody follows", 1),), start=0, faces=faces("Somebody"))
        pair["forms"]["Night"] = one("Night", (0, 255, 0), by_bone="claw", faces=faces("Night"), partners=[made_up.partner(STRIKES, "Somebody", "Somebody follows", 1)])

        def lifts(report, whose=""):
            return numbers(report[f"{whose}bone brow"])[1] - numbers(report[f"{whose}bone head"])[1] - 0.1

        def looks(report, whose=""):
            (x, _, z), (to_x, _, to_z) = (numbers(report[f"{whose}bone {bone}"]) for bone in ("head", "nose"))
            return math.degrees(math.atan2(to_x - x, to_z - z))

        begins, pick = "press H\nwait 0.3\nhold Evade\nwait 0.35\n", "press L\ntype {}\npress Enter\npress L\npress H\n".format
        for script, hers, others in ((f"{begins}{pick('glad')}", 0.3, 0.2), (f"{begins}{pick('glad')}wait 0.2\n{pick('glad')}", 0, 0), (f"press R\n{begins}{pick('cross')}", 0, 0.4)):
            with self.subTest(script=script):
                report = self.after(f"{script}wait 0.4\n", **pair)
                self.assertEqual((report["character"], report["beside 1"]), ("Night", "Somebody in Default"))
                self.assertAlmostEqual(lifts(report, "beside 1 "), hers, delta=0.01)
                self.assertAlmostEqual(lifts(report), others, delta=0.01)
        for before, amid in (("press G\n", ""), ("", "press G\n")):
            with self.subTest(before=before):
                self.do(f"resize 360 360\n{before}{begins}{amid}drag -120 0\nwait 0.35\nreport one.txt\ndrag 240 0\nwait 0.25\nreport other.txt\n", effects=Effects().file(), **pair)
                one_side, other_side = self.report("one.txt"), self.report("other.txt")
                self.assertTrue(numbers(one_side["camera"])[0] < -3 and numbers(other_side["camera"])[0] > 3)
                for whose in ("", "beside 1 "):  # a head comes round softly: it is on its way to the other side by then
                    self.assertLess(looks(one_side, whose), -10)
                    self.assertGreater(looks(other_side, whose) - looks(one_side, whose), 10)

    def test_what_her_clip_begins_hangs_on_her(self):
        made = Effects()
        spark = made.effect("spark", made.source(made.material(), size=0.1, lasts=0.3), seconds=0.3, with_place=1)
        made.begin(spark, "Somebody follows", 0.3, figure="Somebody", on_bone="hand")
        film = self.seen(effects=made.file())
        shown = [report for report in film if "beside 1 effect 0" in report]
        self.assertAlmostEqual(numbers(shown[0]["beside 1 is at"].split()[0])[0], 0.3, delta=0.021)
        self.assertTrue(all("beside 1" in report for report in shown))
        off = self.seen(script="press N\n" + self.script, effects=made.file())
        self.assertFalse([report for report in off if "beside 1 effect 0" in report])


class Damaged(Fighting):
    def test_a_partner_that_makes_no_sense_is_told(self):
        for of, form, clip_of_hers, until in ((99, "Night", "x", 1), (STRIKES, "", "x", 1), (STRIKES, "Night", "", 1), (STRIKES, "Night", "x", 0), (STRIKES, "Night", "x", math.nan),
                                                 *((STRIKES, "Night", "x", (1, *rest)) for rest in ((1,), (-1,), (0.5, 0.6), (0.5, -1), (0.5, 0.5, math.nan)))):
            with self.subTest(of=of, form=form, clip=clip_of_hers, until=until):
                self.do("wait 0.1\nreport now.txt\n", character=one("Somebody", (255, 0, 0), partners=[made_up.partner(of, form, clip_of_hers, *(until if isinstance(until, tuple) else (until,)))]))
                self.assertEqual(self.report("now.txt")["game data"], "refused")

    def test_a_way_out_that_makes_no_sense_is_told(self):
        for ways in ([struct.pack("<64s64s", b"", b"Dash")], [struct.pack("<64s64s", b"x" * 64, b"Dash")]):
            done = self.run_viewer("wait 0.1\nreport now.txt\n", character=one("Somebody", (255, 0, 0), ways))
            self.assertEqual(done.returncode, 0)
            self.assertEqual(self.report("now.txt")["game data"], "refused")

    def test_an_outfit_whose_ways_out_are_not_those_of_the_default_one_is_told_and_passed_over(self):
        """They are opened in all of her outfits at once. One that leads to nobody would bring the viewer down as she takes it."""
        default, night = one("Somebody", (255, 0, 0), [OUT]), one("Night", (0, 255, 0), by_bone="claw")
        for ways, good in (([OUT], True), ([made_up.way_out("Nobody", "Dash")], False), ([made_up.way_out("Night", "Nothing")], False), ([], False), ([OUT, OUT], False)):
            with self.subTest(ways=[way.replace(b"\0", b" ").split() for way in ways]):
                blue = one("Somebody", (0, 0, 255), ways, outfit="Blue", over=(default, [range(11), [-1], [], range(7)]))
                self.do("resize 640 480\npress V\nreport worn.txt\nhold W\nwait 0.5\nhold Evade\nwait 0.5\nreport now.txt\n", character=default, outfits={"Blue": blue}, forms={"Night": night},
                        effects=Effects().file())
                worn, now = self.report("worn.txt"), self.report("now.txt")
                self.assertEqual((worn["outfit"], now["character"]), ("Blue" if good else "Default", "Night"))
                self.assertEqual("driven otherwise" in worn.get("card", ""), not good)


if __name__ == "__main__":
    unittest.main()
