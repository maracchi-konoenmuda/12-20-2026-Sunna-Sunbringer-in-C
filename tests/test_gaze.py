"""Looking at the camera, at the press of a button: how far, how fast, and that nothing else of a clip is touched."""

import math
import unittest

from hidden_run import HiddenRun
from made_up import (BLINK, DANCE, EXPRESSION, NO_GAZE, POSITION, ROTATION, SHAPE, STAND, bone, box, character, clip, cloth, gaze, joint, part,
                     point, shape, track)

HIP, NECK, HEAD, LEFT, RIGHT, NAPE, NOSE, LEFT_SIGHT, RIGHT_SIGHT, HAIR, PENDANT = range(11)
EYES_FURTHEST = 6.75  # degrees from where her head looks: 0.075 of the quarter of a turn up to which they do not give way


def about(axis, degrees):
    half = math.radians(degrees) / 2
    return tuple(math.sin(half) * x for x in axis) + (math.cos(half),)


def somebody(looks=None, clips=None, **more):
    """Her eyes are 1.093 m up, as high as the camera is to begin with. From her neck, her head and each eye a bone points a metre to where it
    faces: so far that the report tells its way to a hundredth of a degree."""
    ahead = (0, 0, 1)
    bones = [bone("hip", -1, (0, 0.7, 0)), bone("neck", 0, (0, 0.2, 0), about((0, 1, 0), 90)), bone("head", 1, (0, 0.1, 0), about((0, 1, 0), -90)),
             bone("left eye", 2, (-0.03, 0.093, 0.05)), bone("right eye", 2, (0.03, 0.093, 0.05)), bone("nape", 1, (-1, 0, 0)),
             bone("nose", 2, ahead), bone("left sight", 3, ahead), bone("right sight", 4, ahead), bone("hair", 2, (0, 0.05, -1)),
             bone("pendant", 2, (0, 0, -0.5))]
    looks = gaze(NECK, HEAD, (LEFT, RIGHT)) if looks is None else looks
    clips = clips or [clip("stand", STAND, [track(POSITION, 0, (0, 0.7, 0))], 2)]
    return character(**{"bones": bones, "parts": [part("body", *box((-0.1, 0, -0.1), (0.1, 0.5, 0.1)))], "clips": clips, "looks": looks, **more})


class Gaze(HiddenRun):
    def after(self, script, who=None, **more):
        self.do(f"resize 360 360\n{script}report now.txt\n", character=who or somebody(), **more)
        return self.report("now.txt")

    def along(self, script, seconds, steps, who=None):
        report = "".join(f"report {i}.txt\nwait {seconds / steps:.6f}\n" for i in range(steps + 1))
        self.do(f"resize 360 360\n{script}{report}", character=who or somebody())
        return [self.report(f"{i}.txt") for i in range(steps + 1)]

    @staticmethod
    def at(report, called):
        return [float(x) for x in report[called if called == "camera" else f"bone {called}"].split()]

    def way(self, report, of, to):
        """The direction from one bone to another: degrees round, seen from above to the right as she sees it, and degrees up."""
        x, y, z = (b - a for a, b in zip(self.at(report, of), self.at(report, to)))
        return math.degrees(math.atan2(x, z)), math.degrees(math.atan2(y, math.hypot(x, z)))

    def faces(self, report):
        return {what: self.way(report, what, tip) for what, tip in (("neck", "nape"), ("head", "nose"), ("left eye", "left sight"),
                                                                    ("right eye", "right sight"))}

    def bones(self, report):
        return {k: v for k, v in report.items() if k.startswith(("bone", "shape", "end of"))}


# Dragged so many degrees round her: half a turn for the height of the picture. The mouse goes left, and the camera to her left.
def round_her(degrees):
    return f"drag {round(-degrees * 2)} 0\n"


class WhereSheLooks(Gaze):
    def test_neck_head_and_eyes_each_take_their_share_of_the_way(self):
        """The camera is 60 degrees round. Her neck takes 0.3 of that: 18. Between there and the camera, at 0.3, lies 12.3 further for her head,
        of which it takes 0.3: 21.7. Her eyes take 0.075 of the 38.3 that are left: 24.6."""
        for side in (1, -1):
            faces = self.faces(self.after(round_her(60 * side) + "press G\nwait 5\n"))
            for what, degrees in (("neck", 18), ("head", 21.7), ("left eye", 24.6), ("right eye", 24.6)):
                self.assertAlmostEqual(abs(faces[what][0]), degrees, delta=0.3, msg=what)
                self.assertGreater(faces[what][0] * self.camera(side), 0, what)

    def camera(self, side):
        x, _, _ = self.at(self.report("now.txt"), "camera")
        self.assertGreater(abs(x), 3)
        return x

    def test_she_looks_up_and_down_too(self):
        for down in (60, -20):
            report = self.after(f"drag 0 {down}\npress G\nwait 5\n")
            self.assertGreater(abs(self.faces(report)["head"][1]), 2)
            self.assertGreater(self.faces(report)["head"][1] * self.way(report, "head", "camera")[1], 0)

    def test_from_behind_she_looks_ahead(self):
        for what, (aside, up) in self.faces(self.after(round_her(180) + "drag 0 -8\npress G\nwait 5\n")).items():
            self.assertAlmostEqual(aside, 0, delta=0.5, msg=what)
            self.assertLess(abs(up), 3, what)

    def test_all_the_way_round_her_head_turns_no_further_than_is_natural_and_never_jumps(self):
        script = "press G\nwait 2\n" + "".join(f"drag 4 0\nwait 0.02\nreport {i}.txt\n" for i in range(181))  # in 3.6 s
        self.do(f"resize 360 360\n{script}", character=somebody())
        head = [self.faces(self.report(f"{i}.txt"))["head"][0] for i in range(181)]
        self.assertGreater(max(head), 25)
        self.assertGreater(-min(head), 25)
        self.assertLess(max(map(abs, head)), 45)
        self.assertLess(max(abs(b - a) for a, b in zip(head, head[1:])), 1.8)

    def test_she_follows_the_camera(self):
        there = self.after(round_her(60) + "press G\nwait 5\n")
        came = self.after("press G\nwait 1\n" + round_her(60) + "wait 5\n")
        self.assertEqual(self.bones(came), self.bones(there))


class SeenFromTheFront(Gaze):
    def test_the_camera_comes_to_her_front_and_not_to_where_she_has_turned_her_head(self):
        """By one key, from the side, while she looks at the camera; also where she is looked back at."""
        with_face = dict(parts=[part("head", *box((-0.1, 0.9, -0.1), (0.1, 1.1, 0.1)), joints=[joint(HEAD, (1, 0, 0, 0, 0, 1, 0, -1, 0, 0, 1, 0))], head=HEAD)],
                         shapes=[shape("smile", [(0, (0, 0.01, 0))])])
        for aside, then, key in ((60, "", "F3"), (80, "press Pause\n", "F3"), (-80, "", "F3"), (80, "", "F1"), (80, "", "F2"), (80, "press Pause\n", "F2")):
            with self.subTest(aside=aside, then=then, key=key):
                report = self.after(round_her(aside) + f"press G\nwait 3\n{then}press {key}\nwait 3\n", somebody(**with_face))
                x, _, z = (a - b for a, b in zip(self.at(report, "camera"), map(float, report["camera looks at"].split())))
                self.assertAlmostEqual(math.degrees(math.atan2(x, z)), 0, delta=0.5)


class HowSheBeginsAndEnds(Gaze):
    def test_her_eyes_go_first_and_her_head_comes_after(self):
        reports = self.along(round_her(60) + "press G\n", 2, 100)
        head = [abs(self.faces(report)["head"][0]) for report in reports]
        eyes = [abs(self.faces(report)["left eye"][0]) - turned for report, turned in zip(reports, head)]
        self.assertEqual(head[0], 0)
        self.assertGreater(eyes[8], 4)  # after 0.16 s
        self.assertLess(head[8], 7)
        self.assertAlmostEqual(max(eyes), EYES_FURTHEST, delta=0.3)
        self.assertAlmostEqual(eyes[-1], 2.9, delta=0.2)
        self.assertGreater(head[-1], 21)

    def test_it_comes_and_goes_softly_also_when_it_is_taken_back_midway(self):
        for script in ("press G\n", "press G\nwait 3\npress G\n", "press G\nwait 0.2\npress G\n"):
            reports = self.along(round_her(60) + script, 1, 250)  # 4 ms apart
            for what, fastest in (("head", 0.3), ("left eye", 0.6)):
                with self.subTest(script=script, what=what):
                    way = [self.faces(report)[what][0] for report in reports]
                    steps = [b - a for a, b in zip(way, way[1:])]
                    self.assertGreater(max(map(abs, steps)), 0.02)
                    self.assertLess(max(map(abs, steps)), fastest)
                    self.assertLess(max(abs(b - a) for a, b in zip(steps, steps[1:])), 0.08)  # nor does it set out or stop at once

    def test_it_is_the_same_whatever_the_rate_of_pictures(self):
        alike = set()
        for waits in ([600000], [16667] * 35 + [16655], [6944] * 86 + [2816], [1, 599999]):
            self.assertEqual(sum(waits), 600000)
            some = "".join(f"wait {wait / 1e6:.6f}\n" for wait in waits)
            report = self.after(round_her(60) + "press G\n" + some + round_her(30) + some)
            alike.add(tuple(self.bones(report).items()))
        self.assertEqual(len(alike), 1)


class WhatItLeavesAlone(Gaze):
    def dancer(self, **more):
        """Her head is keyed, she blinks half way through, and something hangs on her head."""
        sway = [about((0, 1, 0), -90 + 10 * (i % 2)) for i in range(11)]
        blinks = [(0,)] * 5 + [(1,)] + [(0,)] * 5
        hip = track(POSITION, 0, (0, 0.7, 0))
        keys = [track(ROTATION, HEAD, *sway), track(SHAPE, 0, *blinks), track(BLINK, 0, *blinks)]
        aside = track(ROTATION, LEFT, about((0, 1, 0), -10))  # where her eye looks with that face
        clips = [clip("stand", STAND, [hip], 2), clip("dance", DANCE, [hip, *keys], 11),
                 clip("face", EXPRESSION, [track(SHAPE, 0, (0.2,)), track(SHAPE, 1, (0.6,)), aside], 2, then=3),
                 clip("face, blinking", EXPRESSION, [track(SHAPE, 0, (0.2,), (0.9,)), track(BLINK, 0, (0,), (1,))], 2, goes_round=0, button="")]
        shapes = [shape("eyes", [(0, (0, 0.1, 0))]), shape("brow", [(1, (0, 0.1, 0))])]
        hangs = cloth("pendant", [point(PENDANT), point(PENDANT, 0, (0, -0.1, 0))])
        return somebody(clips=clips, shapes=shapes, cloths=[hangs], **more)

    def test_off_is_how_she_begins_whatever_was_chosen_last(self):
        self.assertEqual(self.after("")["looks at the camera"], "no")
        self.assertEqual(self.after("press G\n")["looks at the camera"], "yes")
        kept = self.folder / "choices.txt"
        self.assertNotIn("look", kept.read_text(encoding="utf-8"))
        done = self.run_viewer("report again.txt\n", character=somebody())
        self.assertEqual((done.returncode, self.report("again.txt")["looks at the camera"]), (0, "no"))

    def test_while_it_is_off_every_clip_plays_as_it_does_for_one_who_cannot_look(self):
        script = round_her(60) + "press 1\n"
        for off in ("", "press G\nwait 0.5\npress G\nwait 3\n"):
            with self.subTest(off=off):
                asked = self.along(script + (off or "wait 0.001\n"), 1.5, 30, self.dancer())
                plain = self.along(script + (off.replace("press G\n", "") or "wait 0.001\n"), 1.5, 30, self.dancer(looks=NO_GAZE))
                self.assertEqual([self.bones(report) for report in asked], [self.bones(report) for report in plain])

    def test_her_blinks_and_her_expression_stay(self):
        for face in ("", "press R\n"):
            script = round_her(60) + face + "press 1\nwait 1\n"
            plain, looking = ([{k: v for k, v in report.items() if k.startswith("shape")} for report in
                               self.along(script + look, 1.5, 30, self.dancer())] for look in ("", "press G\n"))
            self.assertEqual(looking, plain)
            self.assertGreater(max(float(report["shape body eyes"]) for report in looking), 0.5)

    def test_her_eyes_look_there_whatever_her_expression_does_with_them(self):
        script = round_her(60) + "press R\nwait 1\n"
        self.assertAlmostEqual(self.faces(self.after(script, self.dancer()))["left eye"][0], -10, delta=0.1)
        faces = self.faces(self.after(script + "press G\nwait 5\n", self.dancer()))
        self.assertAlmostEqual(faces["left eye"][0], faces["right eye"][0], delta=0.1)

    def test_what_is_keyed_on_her_head_goes_along_and_what_hangs_there_feels_it(self):
        script = round_her(60) + "wait 1\npress G\n"
        hair, off = [], []
        for report in self.along(script, 3, 150, self.dancer()):
            head = self.faces(report)["head"][0]
            hair.append(abs(math.remainder(self.way(report, "hair", "head")[0] - head, 360)))
            below = [b - a for a, b in zip(self.at(report, "pendant"), map(float, report["end of pendant"].split()))]
            off.append(math.hypot(below[0], below[2]))
        self.assertLess(max(hair), 0.05)
        self.assertGreater(max(off), 0.003)  # metres, of 0.1
        self.assertLess(off[-1], 0.002)


class TheButton(Gaze):
    def shown(self, script, who):
        done = self.run_viewer(f"resize 480 360\n{script}report now.txt\n", character=who, buttons=True)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return {k: v for k, v in self.report("now.txt").items() if k.startswith("button") and "camera" in k}

    def test_it_has_a_key_and_shows_whether_it_is_on(self):
        (button, off), = self.shown("", somebody()).items()
        self.assertTrue(off.endswith("key G, off"))
        left, top, *_ = map(int, off.split(",")[0].split())
        for script in ("press G\n", f"click {left + 5} {top + 5}\n"):
            self.assertTrue(self.shown(script, somebody())[button].endswith("key G, on"))
            self.assertTrue(self.shown(script * 2, somebody())[button].endswith("key G, off"))

    def test_who_has_no_settings_for_it_has_no_button_either(self):
        who = somebody(looks=NO_GAZE)
        self.assertEqual(self.shown("", who), {})
        self.assertEqual(self.after("press G\nwait 1\n", who)["looks at the camera"], "no")


if __name__ == "__main__":
    unittest.main()
