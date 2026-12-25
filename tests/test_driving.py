"""Driving somebody by keys and mouse, with a made-up character who glides over the stage like a statue: 1 m/s at a walk, 4 at a run and
8 at a sprint. She sets off at a run within half a second, and stops within another."""

import itertools
import math
import unittest

import made_up
from hidden_run import HiddenRun
from made_up import (DANCE, EXPRESSION, OTHER, POSITION, ROTATION, SHAPE, STAND, TURN, WAY, bone, box, character, clip, joint, part, shape,
                     track)

TO_STAND, TO_WALK, TO_RUN, TO_SPRINT, TO_TURN_BACK, TO_TURN = 1, 2, 4, 8, 16, 32 | 64
ALL = 127  # and turning round, either way
STANDS, SETS_OFF, GOES, STOPS, TURNS_BACK, TURNS_ROUND = range(6)
DOWN = 3  # both feet


def going(name, ways, kind_use=OTHER, turns=None, goes_round=0):
    """A clip of so many tenths of a second, at each of which she has got so far ahead."""
    tracks = [track(POSITION, 0, *[(0, 0, way) for way in ways]), track(WAY, 0, *[(0, 0, way) for way in ways])]
    if turns:
        keys = [(0, math.sin(math.radians(turn) / 2), 0, math.cos(math.radians(turn) / 2)) for turn in turns]
        tracks += [track(ROTATION, 0, *keys), track(TURN, 0, *keys)]
    return clip(name, kind_use, tracks, len(ways), goes_round=goes_round)


def walker(driven=True, **more):
    legs = []
    for side in (-0.1, 0.1):
        first = 2 + len(legs)
        legs += [bone(f"thigh {side}", 1, (side, 0, 0)), bone(f"calf {side}", first, (0, -0.4, 0)), bone(f"foot {side}", first + 1, (0, -0.39, 0)),
                 bone(f"ball {side}", first + 2, (0, -0.1, 0.1))]
    still = [track(POSITION, 0, (0, 0, 0))]
    clips = [
        clip("stand", STAND, still, 21),
        going("run, start", [0, 0.1, 0.3, 0.6, 1, 1.4]), going("run", [0, 0.4, 0.8, 1.2, 1.6, 2], goes_round=1), going("run, end", [0, 0.3, 0.5, 0.6, 0.6, 0.6]),
        going("walk", [0, 0.1, 0.2, 0.3, 0.4, 0.5], goes_round=1), going("sprint", [0, 0.8, 1.6, 2.4, 3.2, 4], goes_round=1),
        going("turn back", [0, 0.3, 0.4, 0.3, 0, -0.4], turns=[0, 0, 90, 180, 180, 180]),
        clip("dance", DANCE, [track(POSITION, 1, (0, 0.8, 0), (0, 1, 0), (0, 0.8, 0))], 3),
        clip("face", EXPRESSION, [track(SHAPE, 0, (0.6,))], 2),
    ]
    all_driven = [made_up.driven(0, STANDS, 0, [DOWN] * 20), made_up.driven(1, SETS_OFF, 1, [0] * 6), made_up.driven(2, GOES, 1, [0] * 5),
                  made_up.driven(3, STOPS, 1, [0] * 3 + [DOWN] * 3), made_up.driven(4, GOES, 0, [0] * 5), made_up.driven(5, GOES, 2, [0] * 5),
                  made_up.driven(6, TURNS_BACK, 1, [0] * 6)]
    poses = [20, 6, 5, 6, 5, 5, 6]
    leads = {0: [(TO_RUN, 1), (TO_WALK, 4), (TO_SPRINT, 5)], 1: [(TO_STAND, 3)], 2: [(TO_STAND, 3), (TO_WALK, 4), (TO_SPRINT, 5), (TO_TURN_BACK, 6)],
             3: [(TO_RUN, 1), (TO_WALK, 4), (TO_SPRINT, 5)], 4: [(TO_STAND, 3), (TO_RUN, 2), (TO_SPRINT, 5)], 5: [(TO_STAND, 3), (TO_RUN, 2), (TO_WALK, 4)], 6: []}
    ends = {1: 2, 3: 0, 6: 2}  # what follows at the end of those that do not go round
    crossings = [made_up.crossing(here, 0, when, to, last=poses[here] - 1, blend=0.1) for here in leads for when, to in leads[here]]
    crossings = sorted(crossings + [made_up.crossing(here, poses[here] - 1, ALL, to, exits=1, blend=0.1) for here, to in ends.items()],
                       key=lambda crossing: crossing[:4])
    driving = made_up.driving([[2, 3, 4, 5], [6, 7, 8, 9]], all_driven, crossings) if driven else made_up.NOT_DRIVEN
    body = made_up.box((-0.15, -0.8, -0.1), (0.15, 0.8, 0.1))
    return character(**{"bones": [bone("root"), bone("hips", 0, (0, 0.8, 0)), *legs], "textures": [made_up.plain(90, 60, 200, 255)], "clips": clips,
                        "shapes": [shape("smile", [(0, (0, 0.1, 0))])], "parts": [part("body", *body, joints=[joint(1)])], "driving": driving, **more})


class Driving(HiddenRun):
    def after(self, script, size="480 360", **more):
        self.do(f"resize {size}\n{script}report now.txt\n", **{"character": walker(), **more})
        return self.report("now.txt")

    @staticmethod
    def place(report):
        return [float(x) for x in report["place"].split()]

    def looks_at(self, report):
        x, _, z = map(float, report["camera looks at"].split())
        return x, z


class ByKeys(Driving):
    def test_she_goes_the_way_the_keys_say_as_the_camera_sees_her(self):
        """In the picture she has got to that side of the middle, or looks smaller for being further away, or larger. The camera comes after her."""
        def seen(held):
            self.after("hold Shift\n" + "".join(f"hold {key}\n" for key in held) + "wait 1.6\npicture now.png\n")
            left, top, right, bottom = self.picture("now.png").box_of(lambda r, g, b: b > 120 and r < 150 and g < 110)
            return (left + right) / 2 - 240, bottom - top

        _, standing = seen("")
        for held, side, size in (("W", 0, -1), ("S", 0, 1), ("A", -1, 0), ("D", 1, 0), ("WD", 1, -1), ("SA", -1, 1), ("WAD", 0, -1)):
            with self.subTest(keys=held):
                off, tall = seen(held)
                self.assertTrue(abs(off) < 3 if side == 0 else off * side > 8, off)
                self.assertTrue(abs(tall - standing) <= 4 if size == 0 else (tall - standing) * size > 4, (tall, standing))

    def test_keys_for_opposite_ways_ask_for_nothing(self):
        before, after = (self.after(f"hold W\nwait 1\nhold S\nwait {seconds}\n") for seconds in (2, 3))
        self.assertEqual((before["clip"], before["place"]), ("stand", after["place"]))

    def test_she_walks_runs_and_sprints(self):
        for held, name, speed in (("hold Ctrl\n", "walk", 1), ("", "run", 4), ("hold Shift\n", "sprint", 8), ("hold Ctrl\nhold Shift\n", "sprint", 8)):
            before = self.place(self.after(held + "hold S\nwait 2\n"))
            report = self.after(held + "hold S\nwait 2.5\n")
            self.assertEqual((report["clip"], report["driven"]), (name, "yes"))
            self.assertAlmostEqual(math.dist(before, self.place(report)) / 0.5, speed, delta=0.02)

    def test_she_sets_off_stops_and_turns_back_by_her_own_clips(self):
        names = []
        for script in ("hold S\nwait 0.1\n", "hold S\nwait 1.5\n", "hold S\nwait 1.5\nlet go S\nwait 0.2\n", "hold S\nwait 1.5\nlet go S\nhold W\nwait 0.2\n"):
            names.append(self.after(script)["clip"])
        self.assertEqual(names, ["run, start", "run", "run, end", "turn back"])
        report = self.after("hold S\nwait 1.5\nlet go S\nhold W\nwait 2\n")
        self.assertAlmostEqual(abs(float(report["facing"].split()[0])), 180, delta=0.2)

    def test_let_go_she_stands_in_her_idle_clip_and_stays_there(self):
        stopped = self.after("hold D\nwait 1.5\nlet go D\nwait 2.5\n")
        self.assertEqual((stopped["clip"], stopped["driven"]), ("stand", "no"))
        later = self.after("hold D\nwait 1.5\nlet go D\nwait 2.5\nwait 60\n")
        self.assertEqual((later["clip"], later["place"], later["facing"]), ("stand", stopped["place"], stopped["facing"]))
        self.assertGreater(math.hypot(*self.place(later)), 4)

    def test_no_longer_driven_she_goes_on_in_her_idle_clip_from_where_she_is_in_it(self):
        """Which is half a second after she has come to stand. Begun anew, the clip would have her twitch: the owner saw it in her knees."""
        self.do("resize 64 64\nhold S\nwait 1.5\nlet go S\nwait 0.5\n" + "".join(f"wait 0.02\nreport {i}.txt\n" for i in range(60)), character=walker())
        film = [report for report in (self.report(f"{i}.txt") for i in range(60)) if report["clip"] == "stand"]
        self.assertEqual([driven for driven, _ in itertools.groupby(report["driven"] for report in film)], ["yes", "no"])
        moments = [float(report["moment"].split()[0]) for report in film]
        for before, after in zip(moments, moments[1:]):
            self.assertAlmostEqual(after - before, 0.02, delta=0.0002)

    def test_a_key_changed_for_another_is_no_stop(self):
        report = self.after("hold S\nwait 1.5\nlet go S\nwait 0.04\nhold D\nwait 0.1\n")
        self.assertEqual(report["clip"], "run")

    def test_it_is_the_same_however_often_she_is_looked_at(self):
        at_once = self.after("hold S\nwait 1.03\nlet go S\nhold A\nwait 1.1\n")
        often = self.after("hold S\n" + "wait 0.0103\n" * 100 + "let go S\nhold A\n" + "wait 0.0055\n" * 200)
        for a, b in zip(self.place(at_once), self.place(often)):
            self.assertAlmostEqual(a, b, delta=0.0015)
        self.assertEqual(at_once["clip"], often["clip"])

    def test_what_is_picked_last_is_done_where_she_is(self):
        running = self.place(self.after("hold D\nwait 1.5\n"))
        dancing = self.after("hold D\nwait 1.5\npress 1\nwait 1\n")
        self.assertEqual((dancing["clip"], dancing["driven"]), ("dance", "no"))
        self.assertLess(math.dist(running, self.place(dancing)), 0.01)
        self.assertEqual(self.after("hold D\nwait 1.5\npress 1\nwait 1\nhold S\nwait 0.1\n")["clip"], "run, start")
        standing = self.after("hold D\nwait 1.5\npress 0\nwait 1\n")
        self.assertEqual((standing["clip"], standing["driven"], standing["facing"]), ("stand", "no", "0.0 degrees"))

    def test_her_expression_stays_on_her_way(self):
        report = self.after("hold D\nwait 1\npress R\nwait 1\n")
        self.assertEqual((report["driven"], report["shape body smile"]), ("yes", "0.6000"))

    def test_what_is_typed_does_not_drive_her(self):
        self.assertEqual(self.after("press L\nhold W\nwait 1\n")["driven"], "no")

    def test_who_goes_to_another_window_lets_go(self):
        report = self.after("press Tab\nhold D\nhold Shift\nwait 1\nlook away\nwait 3\n")
        self.assertEqual((report["clip"], report["driven"], report["looking round with the mouse"]), ("stand", "no", "not asked for"))

    def test_who_cannot_be_driven_stays(self):
        report = self.after("hold W\nwait 1\n", character=walker(driven=False))
        self.assertEqual((report["place"], report["driven"]), ("0.0000 0.0000", "no"))
        self.assertFalse([name for name in report if "Drive" in name])


class ByButtons(Driving):
    def test_each_way_has_a_button_that_is_held(self):
        report = self.after("", size="1280 720", buttons=True)
        names = {name.split(" - ")[-1]: value for name, value in report.items() if name.startswith("button Drive")}
        self.assertEqual(sorted(names), ["Mouse", "\u2190", "\u2191", "\u2192", "\u2193"])
        self.assertTrue(names["Mouse"].endswith("key Tab, off"))
        left, top, *_ = map(int, names["\u2192"].split(",")[0].split())
        held = self.after(f"touch {left + 5} {top + 5}\nwait 1\n", size="1280 720", buttons=True)
        self.assertEqual(held["driven"], "yes")
        self.assertTrue(next(value for name, value in held.items() if name.endswith("- \u2192")).endswith("on"))
        let_go = self.after(f"touch {left + 5} {top + 5}\nwait 1\nlet go\nwait 2.5\n", size="1280 720", buttons=True)
        self.assertEqual(let_go["driven"], "no")


    def test_one_that_is_held_is_let_go_by_no_other_key_but_by_another_clip(self):
        report = self.after("", size="1280 720", buttons=True)
        left, top, *_ = map(int, next(value for name, value in report.items() if name.endswith("- \u2192")).split(",")[0].split())
        for key in "RBHLG":
            held = self.after(f"touch {left + 5} {top + 5}\nwait 1\npress {key}\nwait 1\n", size="1280 720", buttons=True)
            self.assertEqual((held["driven"], held["clip"]), ("yes", "run"), key)
        self.assertEqual(self.after(f"touch {left + 5} {top + 5}\nwait 1\npress 1\nwait 1\n", size="1280 720", buttons=True)["clip"], "dance")


class ByMouse(Driving):
    def test_it_looks_round_only_while_it_is_taken(self):
        before, free = self.after(""), self.after("look 900 0\n")
        self.assertEqual((free["looking round with the mouse"], free["camera"]), ("not asked for", before["camera"]))
        taken = self.after("press Tab\nlook 1800 0\n")  # a quarter of the way round: to the right
        self.assertEqual(taken["looking round with the mouse"], "asked for")
        x, _, z = (float(a) - float(b) for a, b in zip(taken["camera looks at"].split(), taken["camera"].split()))
        was_x, _, was_z = (float(a) - float(b) for a, b in zip(before["camera looks at"].split(), before["camera"].split()))
        self.assertAlmostEqual(x * was_x + z * was_z, 0, delta=0.02)
        self.assertGreater(x * was_z - z * was_x, 0)  # in a space whose y is up and which is left-handed, that is to the right

    def test_it_stops_before_the_top(self):
        """A drag goes over it. But whoever is driven would then come towards the camera by the key that has her go ahead."""
        report = self.after("press Tab\nlook 0 9000\n")
        _, up, ahead = (float(x) for x in report["camera"].split())
        self.assertAlmostEqual(up, 0.8 + 4.2 * math.sin(math.radians(85)), delta=0.002)
        self.assertGreater(ahead, 0)
        self.assertEqual(report["camera leans over"], "0.0")

    def test_one_key_gives_the_cursor_back(self):
        for key in ("Tab", "Escape"):
            self.assertEqual(self.after(f"press Tab\npress {key}\n")["looking round with the mouse"], "not asked for")

    def test_ahead_is_where_it_looks(self):
        """She runs ahead, and the owner looks a quarter to the right: so does she go."""
        report = self.after("press Tab\nhold W\nwait 1.5\nlook 1800 0\nwait 1\n")
        self.assertAlmostEqual(float(report["facing"].split()[0]), -90, delta=0.5)


class WhileAViewGlides(Driving):
    """From behind her the camera goes round to her front, or the other way. Ahead is then not what it was."""

    def facing(self, script):
        report = self.after(script)
        self.assertEqual(report["driven"], "yes")
        return float(report["facing"].split()[0])

    def test_a_key_that_is_held_goes_on_meaning_the_way_it_meant(self):
        for key in ("F1", "F2", "F3", "F4"):
            for held in "WD":
                with self.subTest(key=key, held=held):
                    before = f"press Tab\nlook 1200 0\nhold {held}\nwait 1.5\n"
                    self.assertEqual(self.facing(before), self.facing(before + f"press {key}\nwait 0.3\n"))
                    self.assertEqual(self.facing(before), self.facing(before + f"press {key}\nwait 3\n"))

    def test_a_key_pressed_or_the_mouse_moved_means_the_way_as_it_is_seen_then(self):
        glides = "hold S\nwait 1.5\npress F4\nwait 2\n"  # from the front to behind her, as she comes
        self.assertAlmostEqual(self.facing(glides), 0, delta=0.5)
        self.assertAlmostEqual(abs(self.facing(glides + "let go S\nhold S\nwait 2\n")), 180, delta=0.5)
        self.assertAlmostEqual(abs(self.facing(glides + "press Tab\nlook 1 0\nwait 2\n")), 180, delta=0.5)
        self.assertAlmostEqual(abs(self.facing(glides + "drag 1 0\nwait 2\n")), 180, delta=1)


class InTheWindow(Driving):
    def test_several_keys_are_held_and_let_go_one_by_one(self):
        """By way of the real window, which is never shown: Windows says of each key when it goes down and up."""
        def after(script):
            done = self.run_viewer(script + "report now.txt\n", "--window", character=walker())
            self.assertEqual((done.returncode, done.stderr), (0, ""))
            return self.report("now.txt")

        both = after("hold Shift\nhold S\nhold D\nwait 2\n")
        self.assertEqual((both["clip"], both["facing"]), ("sprint", "-45.0 degrees"))
        one = after("hold Shift\nhold S\nhold D\nwait 2\nlet go S\nlet go Shift\nwait 2\n")
        self.assertEqual((one["clip"], one["facing"]), ("run", "-90.0 degrees"))
        self.assertEqual(after("hold D\nwait 2\nlet go D\nwait 3\n")["driven"], "no")
        away = after("press Tab\nhold D\nwait 2\nlook away\nwait 3\n")
        self.assertEqual((away["driven"], away["looking round with the mouse"]), ("no", "not asked for"))
        asked = after("press Tab\nwait 0.1\n")  # by a script the owner's own mouse is left alone
        self.assertEqual((asked["looking round with the mouse"], asked["the window has the mouse"]), ("asked for", "no"))


class WhereSheIs(Driving):
    def test_the_camera_follows_her_and_comes_to_rest_with_her(self):
        on_her_way = self.after("hold D\nwait 2\n")
        self.assertLess(math.dist(self.looks_at(on_her_way), self.place(on_her_way)), 0.7)
        stopped = self.after("hold D\nwait 2\nlet go D\nwait 3\n")
        self.assertLess(math.dist(self.looks_at(stopped), self.place(stopped)), 0.002)

    def picture_after(self, script, **more):
        self.after(script + "picture now.png\n", **more)
        return self.picture("now.png")

    def test_the_ring_and_her_shadow_go_with_her(self):
        """Once she has stopped, and faces the front again, she stands in the picture just as before, and so do the ring and her shadow;
        only the tiles are others."""
        script = "hold Shift\nhold D\nwait 2\nlet go D\nwait 3\npress 0\nwait 2\n"
        before, after = self.picture_after(""), self.picture_after(script)
        self.assertGreater(abs(self.place(self.report("now.txt"))[0]), 10)
        inside = [(x, y) for y in range(280, 320, 4) for x in range(160, 320, 4)]  # on the disc within the ring, where her shadow lies
        off = [max(abs(a - b) for a, b in zip(before.pixel(*at), after.pixel(*at))) for at in inside]
        self.assertLess(max(off), 12)
        self.assertGreater(max(max(before.pixel(*at)) - min(before.pixel(*at)) for at in inside), 20, "there is no shadow to be seen")

    def test_marks_on_the_ground_are_seen_while_she_is_driven_and_only_then(self):
        """Looked at from above, on either stage. On the plain one they are lilac dots, darker than anything that lies there."""
        dark = made_up.stage(made_up.plain(30, 20, 60, 255))
        for stage, press, is_mark in ((None, "", lambda r, g, b: r < 205 and g < 182 and b > 235), (dark, "press B\n", lambda r, g, b: min(r, g, b) > 150)):
            def marks(script):
                """How many pixels of one there are beyond the ring and what stands in it."""
                picture = self.picture_after(f"{press}drag 0 120\nscroll -6\n{script}", stage=stage)
                return sum(is_mark(*picture.pixel(x, y)) for y in range(360) for x in range(480) if abs(x - 240) > 110)

            with self.subTest(stage=press or "plain"):
                self.assertEqual(marks("wait 1\n"), 0)
                self.assertGreater(marks("hold D\nwait 1\n"), 15)
                self.assertEqual(marks("hold D\nwait 1\nlet go D\nwait 3\n"), 0)
                self.assertEqual(marks("hold D\nwait 1\npress 1\nwait 1\n"), 0)

    def test_the_marks_stay_where_they_are(self):
        """There is a dot at each metre, and a star or a heart at each third. Running at 4 m/s she has the same of them about her every 0.75 s, and
        others in between. Looked at from above, so that those before the ring are large."""
        def dots(seconds):
            picture = self.picture_after(f"drag 0 170\nscroll -3\nhold D\nwait {seconds}\n")
            return {(x, y) for y in range(250, 355) for x in range(480) if picture.pixel(x, y)[0] < 205 and picture.pixel(x, y)[1] < 182}

        here, between, again = dots(2), dots(2.125), dots(2.75)
        self.assertGreater(len(here), 15)
        self.assertLess(len(here ^ again), 0.3 * len(here))
        self.assertGreater(len(here ^ between), len(here))


def mixer(crossings):
    """The walker with a head, which is so high in each of her clips: 0.5 m over her hips as she stands, 0.3 at a run and 0.1 at a sprint. She
    is driven by those three, by these crossings."""
    def going_with_head(name, ways, high, use=OTHER):
        tracks = [track(POSITION, 0, *[(0, 0, way) for way in ways]), track(WAY, 0, *[(0, 0, way) for way in ways]), track(POSITION, 10, (0, high, 0))]
        return clip(name, use, tracks, len(ways))
    clips = [going_with_head("stand", [0] * 21, 0.5, STAND), going_with_head("run", [0, 0.4, 0.8, 1.2, 1.6, 2], 0.3),
             going_with_head("sprint", [0, 0.8, 1.6, 2.4, 3.2, 4], 0.1)]
    driven = [made_up.driven(0, STANDS, 0, [DOWN] * 20), made_up.driven(1, GOES, 1, [0] * 5), made_up.driven(2, GOES, 2, [0] * 5)]
    legs = [[2, 3, 4, 5], [6, 7, 8, 9]]
    bones = [bone("root"), bone("hips", 0, (0, 0.8, 0))]
    for side in (-0.1, 0.1):
        at = len(bones)
        bones += [bone(f"thigh {side}", 1, (side, 0, 0)), bone(f"calf {side}", at, (0, -0.4, 0)), bone(f"foot {side}", at + 1, (0, -0.39, 0)),
                  bone(f"ball {side}", at + 2, (0, -0.1, 0.1))]
    body = made_up.box((-0.15, -0.8, -0.1), (0.15, 0.8, 0.1))
    return character(bones=[*bones, bone("head", 1, (0, 0.5, 0))], textures=[made_up.plain(90, 60, 200, 255)], clips=clips,
                     parts=[part("body", *body, joints=[joint(1)])], driving=made_up.driving(legs, driven, crossings))


class HandOvers(Driving):
    """Where one clip is left for another it is as the game's controller has it (character.h, Crossing): taken at once or as a pose is
    passed, into so far into the next, and the two mixed over a time."""

    def head(self, script, crossings):
        report = self.after(script, character=mixer(crossings))
        return float(report["bone head"].split()[1]) - float(report["bone hips"].split()[1]), report

    def test_two_clips_are_mixed_evenly_over_the_time_of_the_crossing(self):
        crossings = [made_up.crossing(0, 0, TO_RUN, 1, last=19, blend=1)]
        for seconds, high in ((0.25, 0.45), (0.5, 0.4), (0.75, 0.35), (1.5, 0.3)):
            with self.subTest(seconds=seconds):
                self.assertAlmostEqual(self.head(f"hold S\nwait {seconds}\n", crossings)[0], high, delta=0.006)

    def test_the_clip_they_leave_plays_on_meanwhile(self):
        """Over the second they are mixed she goes from the 4 m/s of the run she left, which plays on, to the 8 of the sprint, evenly."""
        crossings = [made_up.crossing(0, 0, TO_RUN, 1, last=19), made_up.crossing(1, 0, TO_SPRINT, 2, last=4, blend=1)]
        def place(script):
            return self.place(self.after(script, character=mixer(crossings)))
        went = math.dist(place("hold S\nwait 1\nhold Shift\nwait 1\n"), place("hold S\nwait 1\n"))
        self.assertAlmostEqual(went, 4 + (8 - 4) / 2, delta=0.15)

    def test_one_cut_short_is_mixed_on_from_how_she_was(self):
        """Asked to sprint half way through the mixing into the run, she goes from what is mixed then, held, into the sprint."""
        crossings = [made_up.crossing(0, 0, TO_RUN, 1, last=19, blend=1), made_up.crossing(1, 0, TO_SPRINT, 2, last=4, blend=1)]
        for seconds, high in ((0.5, 0.25), (1, 0.1)):
            with self.subTest(seconds=seconds):
                self.assertAlmostEqual(self.head(f"hold S\nwait 0.5\nhold Shift\nwait {seconds}\n", crossings)[0], high, delta=0.006)

    def test_one_that_exits_is_taken_only_as_its_pose_is_passed(self):
        """Let go of in the fifth pose of the run, she runs on until its fourth comes round again."""
        crossings = [made_up.crossing(0, 0, TO_RUN, 1, last=19), made_up.crossing(1, 3, TO_STAND, 0, exits=1)]
        for seconds, clip_then in ((0.75, "run"), (0.85, "stand")):
            with self.subTest(seconds=seconds):
                report = self.head(f"hold S\nwait 0.42\nlet go S\nwait {seconds - 0.42:.2f}\n", crossings)[1]
                self.assertEqual(report["clip"], clip_then)

    def test_she_goes_into_the_next_as_far_as_it_says(self):
        """So far in as she was in the one she left, or from where it says."""
        for by, start, moment in ((1, 0, 0.38), (0, 0.2, 0.25)):
            crossings = [made_up.crossing(0, 0, TO_RUN, 1, last=19), made_up.crossing(1, 0, TO_SPRINT, 2, last=4, start=start, by=by)]
            with self.subTest(by=by, start=start):
                report = self.head("hold S\nwait 0.33\nhold Shift\nwait 0.05\n", crossings)[1]
                self.assertEqual(report["clip"], "sprint")
                self.assertAlmostEqual(float(report["moment"].split()[0]), moment, delta=0.02)


class TurningRound(Driving):
    """The mixer walks, and a clip of 2 s turns her right round where she stands. Asked to walk back the way she came, she sets off once the clip has
    turned her, or from the pose on that her crossing names, whichever way she then still has to turn."""

    def seconds_until_she_walks(self, first, script="hold Ctrl\nhold W\n", for_keys=()):
        still = [track(POSITION, 0, (0, 0, 0))]
        ways = [0, 0.1, 0.2, 0.3, 0.4, 0.5]
        clips = [clip("stand", STAND, still, 21), going("walk", ways, goes_round=1), going("turn", [0] * 21, turns=[9 * i for i in range(21)])]
        driven = [made_up.driven(0, STANDS, 0, [DOWN] * 20), made_up.driven(1, GOES, 0, [0] * 5), made_up.driven(2, TURNS_ROUND, 0, [DOWN] * 21)]
        crossings = [made_up.crossing(0, 0, TO_TURN, 2, last=19), made_up.crossing(0, 0, TO_WALK, 1, last=19), made_up.crossing(1, 0, TO_STAND, 0, last=4),
                     *for_keys, made_up.crossing(2, first, TO_WALK, 1, last=20)]
        driving = made_up.driving([[2, 3, 4, 5], [6, 7, 8, 9]], driven, crossings)
        self.do("resize 64 64\n" + script + "".join(f"wait 0.05\nreport {i}.txt\n" for i in range(60)), character=walker(clips=clips, driving=driving))
        names = [self.report(f"{i}.txt")["clip"] for i in range(60)]
        return 0.05 * (names.index("walk") + 1)

    def test_she_walks_on_from_the_pose_her_crossing_names(self):
        self.assertAlmostEqual(self.seconds_until_she_walks(8), 0.85, delta=0.1)

    def test_that_she_could_attack_from_any_pose_makes_no_difference(self):
        attacks = made_up.crossing(2, 0, ALL, 1, last=20, pressed=1)
        self.assertAlmostEqual(self.seconds_until_she_walks(8, for_keys=[attacks]), 0.85, delta=0.1)

    def test_she_walks_on_once_she_is_turned_if_it_names_none(self):
        self.assertAlmostEqual(self.seconds_until_she_walks(0), 2, delta=0.1)

    def test_a_key_pressed_after_that_pose_is_answered_at_once(self):
        self.assertLess(self.seconds_until_she_walks(8, "hold Ctrl\nhold W\nwait 0.1\nlet go W\nwait 1.2\nhold D\n"), 0.11)


class DamagedDriving(Driving):
    def test_what_makes_no_sense_is_refused(self):
        legs = [[2, 3, 4, 5], [6, 7, 8, 9]]
        stand = made_up.driven(0, STANDS, 0, [DOWN] * 20)
        runs = [made_up.driven(clip, GOES, 1, [0] * 5) for clip in (2, 5)]
        for what, driving in {
            "a leg that does not hang together": made_up.driving([[2, 4, 3, 5], [6, 7, 8, 9]], [stand], []),
            "a clip that is not there": made_up.driving(legs, [stand, made_up.driven(99, GOES, 1, [0] * 5)], []),
            "nobody stands": made_up.driving(legs, [made_up.driven(2, GOES, 1, [0] * 5)], []),
            "more poses than frames": made_up.driving(legs, [made_up.driven(0, STANDS, 0, [DOWN] * 99)], []),
            "a crossing to nowhere": made_up.driving(legs, [stand], [made_up.crossing(0, 0, TO_RUN, 1)]),
            "a crossing from a pose that is not there": made_up.driving(legs, [stand], [made_up.crossing(0, 0, TO_RUN, 0, last=20)]),
            "a crossing that ends before it begins": made_up.driving(legs, [stand], [made_up.crossing(0, 3, TO_RUN, 0, last=2)]),
            "a crossing for nothing": made_up.driving(legs, [stand], [made_up.crossing(0, 0, 0, 0)]),
            "an exit of more than one pose": made_up.driving(legs, [stand], [made_up.crossing(0, 2, TO_RUN, 0, last=3, exits=1)]),
            "a blend without end": made_up.driving(legs, [stand], [made_up.crossing(0, 2, TO_RUN, 0, blend=float("inf"))]),
            "an entry that cannot be": made_up.driving(legs, [stand], [made_up.crossing(0, 2, TO_RUN, 0, start=float("nan"))]),
            "crossings out of their order": made_up.driving(legs, [stand, *runs], [made_up.crossing(1, 3, TO_RUN, 0), made_up.crossing(0, 2, TO_RUN, 0)]),
            "more time than it has poses": made_up.driving(legs, [stand, made_up.driven(2, GOES, 1, [0] * 3)], []),
            "two clips that lead to one another at once": made_up.driving(legs, [stand, *runs], [
                made_up.crossing(1, 2, TO_RUN, 2, 0.3), made_up.crossing(2, 3, TO_RUN | TO_WALK, 1, 0.2)]),
            "the same by way of turning": made_up.driving(legs, [stand, *runs], [
                made_up.crossing(1, 2, TO_RUN, 2, 0.3), made_up.crossing(2, 3, TO_TURN_BACK, 1, 0.2)]),
            "a clip that leads to itself": made_up.driving(legs, [stand, *runs], [made_up.crossing(1, 2, TO_RUN, 1, 0.2)]),
            "the same, from as far into it as they are": made_up.driving(legs, [stand, *runs], [made_up.crossing(1, 0, TO_RUN, 1, last=4, by=1)]),
            "a number that cannot be": made_up.driving(legs, [stand], [], quickly=(0, 1, 1, 1)),
            "one of her body that cannot be": made_up.driving(legs, [stand], [], body=(0.2, 0.8, 0.05, 0.09, 0.004, 0.04, 0.06, 0.05, 0.015, 0.1, 0.3, 2, 0)),
            "the file ends in it": made_up.driving(legs, [stand], [])[:-8],
        }.items():
            with self.subTest(what=what):
                self.assertEqual(self.after("", character=walker(driving=driving))["game data"], "refused")

    def test_clips_that_lead_to_one_another_in_turn_are_taken_if_time_passes_or_something_else_is_asked(self):
        legs = [[2, 3, 4, 5], [6, 7, 8, 9]]
        clips = [made_up.driven(0, STANDS, 0, [DOWN] * 20), *(made_up.driven(clip, GOES, 1, [0] * 5) for clip in (2, 5))]
        for there, back_at, back in ((TO_RUN, 4, TO_RUN), (TO_RUN, 3, TO_SPRINT), (TO_RUN, 3, TO_WALK)):
            crossings = [made_up.crossing(0, 0, TO_RUN, 1, last=19), made_up.crossing(1, 2, there, 2, 0.3), made_up.crossing(2, back_at, back, 1, 0.2)]
            with self.subTest(back_at=back_at, back=back):
                report = self.after("hold S\nwait 2\nhold Shift\nwait 1\n", character=walker(driving=made_up.driving(legs, clips, crossings)))
                self.assertEqual((report["game data"], report["driven"]), ("found", "yes"))


if __name__ == "__main__":
    unittest.main()
