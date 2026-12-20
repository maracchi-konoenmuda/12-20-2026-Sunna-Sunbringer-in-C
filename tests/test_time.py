"""Her time: pausing, slowing and stepping it, and looking back over the last while, with a made-up character."""

import math
import unittest

import test_gaze
from hidden_run import HiddenRun
from made_up import (BLINK, DANCE, EXPRESSION, MOOD, OTHER, POSITION, ROTATION, SHAPE, STAND, bone, box, character, clip, cloth, joint, part,
                     point, shape, track)

LONG = 0.3  # metres, of the pendant
SEEN = ("bone", "shape", "part", "end of", "clip", "moment", "expression", "facing", "passing", "keyed", "swings", "looks")


def somebody(**more):
    """She dances up and down and to the side, with a pendant that swings, a face to wear, and a mood that can be held."""
    def way(*keys):
        return track(POSITION, 0, *[(x, 1 + y, 0) for x, y in keys])
    small = box((-0.02, -0.02, -0.02), (0.02, 0.02, 0.02))
    blink = [(0,), (1,), (0,), (0,), (0,)]
    points = [point(1), point(1, 0, (0, -LONG, 0))]
    clips = [
        clip("stand", STAND, [way((0, 0)), track(ROTATION, 0, (0, 0, 0, 1))], 2),
        clip("dance", DANCE, [way((0, 0), (0.3, 0.1), (0, 0.3), (-0.2, 0.1), (0, 0)), track(SHAPE, 1, *blink), track(BLINK, 0, *blink)], 5),
        clip("glad, start", MOOD, [way((0, 0), (0, 0.2))], 2, goes_round=0, then=3, button="glad"),
        clip("glad, loop", OTHER, [way((0, 0.2), (0.1, 0.2), (0, 0.2))], 3, then=4),
        clip("glad, end", OTHER, [way((0, 0.2), (0, 0))], 2, goes_round=0),
        clip("face", EXPRESSION, [track(SHAPE, 0, (0.6,)), track(SHAPE, 1, (0.2,))], 2),
    ]
    return character(**{
        "bones": [bone("hip"), bone("strap", 0, (0, 0.5, 0)), bone("bell", 1, (0, -LONG, 0))],
        "parts": [part("body", *box((-0.1, -0.1, -0.1), (0.1, 0.1, 0.1))), part("bell", *small, joints=[joint(2)])],
        "shapes": [shape("brow", [(0, (0, 0.1, 0))]), shape("eyes", [(1, (0, 0.1, 0))])],
        "cloths": [cloth("pendant", points)], "clips": clips, **more})


class Time(HiddenRun):
    def after(self, script, *options, size="480 360", buttons=False, who=None):
        done = self.run_viewer(f"resize {size}\n{script}report now.txt\n", *options, character=who or somebody(), buttons=buttons)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return self.report("now.txt")

    @staticmethod
    def her(report):
        """All that can be seen of her."""
        return {name: value for name, value in report.items() if name.startswith(SEEN)}

    @staticmethod
    def seconds(report):
        return float(report["their time"].split()[0])

    @staticmethod
    def at(report, called="hip"):
        return [float(x) for x in report[f"bone {called}"].split()]


class PauseAndSpeed(Time):
    def test_paused_she_stays_as_she_is_and_then_goes_on_from_there(self):
        for options in ((), ("--window",)):
            with self.subTest(options=options):
                left = self.after("press 1\nwait 0.35\n", *options)
                paused = self.after("press 1\nwait 0.35\npress Space\nwait 5\n", *options)
                self.assertEqual(self.her(paused), self.her(left))
                self.assertEqual((paused["time"], paused["their time"], paused["seen"]), ("5.350 s", "0.350000 s", "paused, live"))
                on = self.after("press 1\nwait 0.35\npress Space\nwait 5\npress Space\nwait 0.2\n", *options)
                self.assertEqual(self.her(on), self.her(self.after("press 1\nwait 0.35\nwait 0.2\n", *options)))
                self.assertEqual(on["seen"], "live")

    def test_she_can_be_slowed_to_a_half_a_quarter_and_a_tenth(self):
        for options in ((), ("--window",)):
            for presses, named, seconds in ((1, "1/2", 0.5), (2, "1/4", 0.25), (3, "1/10", 0.1), (9, "1/10", 0.1)):
                with self.subTest(options=options, speed=named):
                    slow = self.after("press Minus\n" * presses + "press 1\nwait 1\n", *options)
                    self.assertEqual((slow["speed"], slow["their time"]), (named, f"{seconds:.6f} s"))
                    self.assertEqual(self.her(slow), self.her(self.after(f"press 1\nwait {seconds}\n", *options)))
        faster = self.after("press Minus\n" * 3 + "press Equals\n" * 2 + "wait 1\npress Equals\npress Equals\nwait 1\n")
        self.assertEqual((faster["speed"], faster["their time"]), ("1", "1.500000 s"))

    def test_slowed_she_is_the_same_whatever_the_rate_of_pictures(self):
        """What is left over of a tenth of a picture's time is not lost."""
        slow = "press 1\npress Minus\npress Minus\npress Minus\n"
        self.assertEqual(self.her(self.after(slow + "wait 0.006944\n" * 720 + "wait 0.00032\n")), self.her(self.after(slow + "wait 5\n")))

    def test_neither_lets_go_of_a_mood_that_is_held(self):
        for options in ((), ("--window",)):
            held = self.after("hold 3\nwait 1\npress Minus\npress Space\nwait 1\npress Space\nwait 4\n", *options)
            self.assertEqual(held["clip"], "glad, loop")


DONE = "press R\nwait 0.1\npress 1\n"  # she puts on a face, and begins to dance in the middle of that


class LookingBack(Time):
    def lived(self, pictures=40):
        """The script in which she is seen live in so many pictures, and the reports of them."""
        return DONE + "".join(f"wait 0.02\nreport live {i}.txt\n" for i in range(pictures))

    def told(self, name, pictures=40):
        return [self.her(self.report(f"{name} {i}.txt")) for i in range(pictures)]

    def test_what_is_seen_again_is_just_what_was_seen_played_either_way(self):
        """Her bones, what swings on her, her face and her clip, in all 40 pictures."""
        back = "press Backspace\n" + "".join(f"report back {i}.txt\nwait 0.02\n" for i in reversed(range(40)))
        ahead = "press Comma\n" * 39 + "press Space\n" + "".join(f"report ahead {i}.txt\nwait 0.02\n" for i in range(40))
        # Right after one of them she is asked for something else, which is not seen before the next.
        lived = self.lived().replace("report live 29.txt\n", "report live 29.txt\npress 3\n")
        self.after(lived + back + "press End\npress Space\n" + ahead)
        live = self.told("live")
        self.assertGreater(len({report["bone bell"] for report in live}), 35)
        self.assertGreater(len({report["shape body eyes"] for report in live}), 3)
        self.assertEqual(self.told("back"), live)
        self.assertEqual(self.told("ahead"), live)

    def test_so_is_the_picture(self):
        done = self.run_viewer("resize 480 360\n" + DONE + "wait 0.1\npicture live.png\nwait 0.3\npicture later.png\npress Comma\npicture again.png\n",
                               character=somebody())
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        live, later, again = (self.picture(f"{name}.png").rows for name in ("live", "later", "again"))
        self.assertTrue(live == again)
        self.assertFalse(live == later)

    def test_paused_she_goes_one_picture_back_or_on_at_a_time(self):
        for options in ((), ("--window",)):
            steps = ("Space", "Comma", "Comma", "Comma", "Period", "Period")
            self.after(self.lived() + "".join(f"press {key}\nreport step {i}.txt\n" for i, key in enumerate(steps)), *options)
            live = self.told("live")
            self.assertEqual(self.told("step", 6), [live[i] for i in (39, 38, 37, 36, 37, 38)])

    def test_one_picture_on_from_the_last_goes_on_by_a_sixtieth_and_stays_there(self):
        on = self.after(DONE + "wait 0.2\npress Space\npress Period\npress Period\nwait 3\n")
        self.assertEqual((on["their time"], on["seen"]), ("0.333332 s", "paused, live"))
        self.assertEqual(self.her(on), self.her(self.after(DONE + "wait 0.233332\n")))
        back = self.after(DONE + "wait 0.2\npress Space\npress Period\npress Period\npress Comma\npress Comma\n")
        self.assertEqual(self.her(back), self.her(self.after(DONE + "wait 0.2\n")))

    def test_before_the_first_picture_there_is_none(self):
        self.assertEqual(self.after("wait 0.1\n" + "press Comma\n" * 5)["their time"], "0.000000 s")

    def test_slowed_it_is_seen_between_two_pictures_and_paused_just_as_it_was(self):
        slow = self.lived() + "press Minus\npress Minus\npress Backspace\nwait 0.02\n"  # a quarter of the way back to the last but one
        seen = [self.at(self.after(slow + more)) for more in ("", "press Space\n")]
        before, last = (self.at(self.told("live")[i]) for i in (38, 39))
        for x, was, will in zip(seen[0], before, last):
            self.assertAlmostEqual(x, was + (will - was) * 0.75, delta=0.00011)
        self.assertEqual(seen[1], last)

    def test_it_ends_at_either_end_and_goes_on_from_there(self):
        end = self.after(self.lived() + "press Comma\npress Comma\npress Space\nwait 1\n")
        self.assertEqual((end["their time"], end["seen"]), ("0.900000 s", "paused, live"))
        begin = self.after(self.lived() + "press Backspace\nwait 9\n")
        self.assertEqual((begin["their time"], begin["seen"]), ("0.000000 s", "paused, looking back"))
        again = self.after(self.lived() + "press Backspace\nwait 9\npress Backspace\nwait 0.1\n")
        self.assertEqual((again["their time"], again["seen"]), ("0.800000 s", "backwards, looking back"))
        paused = self.after(self.lived() + "press Backspace\nwait 0.1\npress Space\nwait 1\n")
        self.assertEqual((paused["their time"], paused["seen"]), ("0.800000 s", "paused, looking back"))

    def test_live_again_she_goes_on_from_where_she_was_left(self):
        """As if nobody had looked back: also what swings on her, though half a minute went by."""
        looked = "press Backspace\nwait 0.31\npress Space\nwait 30\npress Comma\n"
        for back in ("press End\n", "press 1\n"):
            with self.subTest(back=back):
                pictures = "".join(f"wait 0.02\nreport after {i}.txt\n" for i in range(20))
                self.after(self.lived() + looked + back + pictures)
                after = self.told("after", 20)
                self.after(self.lived() + back.replace("press End\n", "") + pictures)
                self.assertEqual(after, self.told("after", 20))

    def test_the_camera_moves_freely_meanwhile(self):
        for options in ((), ("--window",)):
            script = self.lived() + "press Comma\npress Comma\n"
            before = self.after(script, *options)
            after = self.after(script + "drag 150 40\ndrag right 0 60\nscroll 2\n", *options)
            self.assertNotEqual(before["camera"], after["camera"])
            self.assertNotEqual(before["camera looks at"], after["camera looks at"])
            self.assertEqual(self.her(before), self.her(after))

    def test_she_looks_where_she_looked_then_wherever_the_camera_is_now(self):
        """The camera goes round her while she looks at it. Looked back at from elsewhere, also for long, she does not look there; nor paused."""
        lived = "press G\n" + "".join(f"drag 8 -2\nwait 0.02\nreport live {i}.txt\n" for i in range(40))
        away = "press Space\ndrag -400 60\nwait 2\nreport paused.txt\n"
        back = "press Backspace\n" + "".join(f"report back {i}.txt\nwait 0.02\n" for i in reversed(range(40)))
        for options in ((), ("--window",)):
            self.after(lived + away + back + "drag 300 0\npress End\nreport again.txt\nwait 3\n", *options, who=test_gaze.somebody())
            live = self.told("live")
            self.assertEqual(len({report["bone nose"] for report in live}), 40)
            self.assertEqual(self.her(self.report("paused.txt")), live[39])
            self.assertEqual(self.told("back"), live)
            self.assertEqual(self.her(self.report("again.txt")), live[39], "she is where she was left")
            self.assertNotEqual(self.her(self.report("now.txt")), live[39], "and looks at the camera again")

    def test_a_camera_that_glides_adds_no_picture(self):
        """Within the wait it comes to where it goes: her time then passes in two parts, but is seen once."""
        self.assertIn(" 3 pictures", self.after("press F3\nwait 4\npress F1\nwait 4\n")["recorded"])

    def test_asked_to_look_at_the_camera_she_is_live_again(self):
        now = self.after("wait 0.5\nwait 0.5\npress Comma\npress G\n", who=test_gaze.somebody())
        self.assertEqual((now["seen"], now["looks at the camera"], now["their time"]), ("live", "yes", "1.000000 s"))

    def test_whatever_she_is_asked_for_is_asked_of_her_now(self):
        """While she is paused or looked back at: it has her go live, and she does it from where she was left."""
        looked = self.lived() + "press Comma\npress Comma\n"
        for asked, name, value in (("press 1", "clip", "dance"), ("press 3", "clip", "glad, start"), ("press R", "expression", "that of the clip"),
                                   ("press 0", "clip", "stand"), ("press L\ntype loop\npress Enter", "clip", "glad, loop")):
            with self.subTest(asked=asked):
                now = self.after(looked + asked + "\n")
                self.assertEqual((now["seen"], now["their time"], now[name]), ("live", "0.900000 s", value))
                self.assertEqual(self.at(now), self.at(self.told("live")[39]))
        for other in ("press B", "press L", "press H", "press Minus", "press F11"):
            now = self.after(looked + other + "\n")
            self.assertEqual((now["seen"], self.her(now)), ("paused, looking back", self.told("live")[37]))


class TheBar(Time):
    """Along the lower edge: buttons for all that the keys do, and a track that reaches from the earliest picture to the last."""

    sizes = ((1280, 720, 1), (480, 360, 1), (960, 720, 2), (720, 540, 1.5), (1920, 1080, 1), (2560, 1440, 1.5), (3840, 2160, 2), (3840, 2160, 3))

    def shown(self, script, *options, size="1280 720", who=None):
        return self.after(script, *options, size=size, buttons=True, who=who)

    @staticmethod
    def bar(report):
        """Where each part of it is, and whether it is on."""
        found = {}
        for name, about in report.items():
            if name.startswith("replay bar "):
                where, on = about.split(", ")
                found[name.removeprefix("replay bar ")] = ([int(x) for x in where.split()], on == "on")
        return found

    def click(self, part, bar):
        left, top, right, bottom = bar[part][0]
        return f"click {(left + right) // 2} {(top + bottom) // 2}\n"

    def test_each_button_does_what_its_key_does(self):
        bar = self.bar(self.shown(""))
        lived = DONE + "wait 0.02\n" * 20
        for part, key, before in (("pause", "Space", ""), ("pause", "Space", "press Space\n"), ("pause", "Space", "press Backspace\nwait 0.1\n"),
                                  ("backwards", "Backspace", ""), ("backwards", "Backspace", "press Backspace\nwait 0.1\n"),
                                  ("one back", "Comma", "press Space\n"), ("one on", "Period", "press Comma\npress Comma\n"),
                                  ("one on", "Period", "press Space\n"), ("speed", "Minus", ""), ("speed", "Minus", "press Minus\n"),
                                  ("live", "End", "press Comma\n")):
            for options in ((), ("--window",)):
                with self.subTest(part=part, before=before, options=options):
                    away, then = "point 600 100\n", "wait 0.06\n"
                    by_key = self.shown(lived + before + f"press {key}\n" + away + then, *options)
                    by_mouse = self.shown(lived + before + self.click(part, bar) + away + then, *options)
                    self.assertEqual(by_key, by_mouse)
                    self.assertNotEqual(by_key, self.shown(lived + before + away + then, *options))
        slowest = self.shown("press Minus\npress Minus\npress Minus\n" + self.click("speed", bar))
        self.assertEqual(slowest["speed"], "1")

    def test_it_lets_go_of_no_mood_that_a_key_holds(self):
        bar = self.bar(self.shown(""))
        for options in ((), ("--window",)):
            held = self.shown("hold 3\nwait 1\n" + self.click("track", bar) + self.click("live", bar) + "wait 4\n", *options)
            self.assertEqual((held["seen"], held["clip"]), ("live", "glad, loop"))

    def test_it_is_dragged_to_any_moment(self):
        left, top, right, bottom = self.bar(self.shown(""))["track"][0]
        middle = (top + bottom) // 2
        for options in ((), ("--window",)):
            script = DONE + "".join(f"wait 0.05\nreport live {i}.txt\n" for i in range(18)) + f"touch {left + 5} {middle}\n"
            shares = (0.5, 0.2, 0.9, 1)
            script += "".join(f"point {left + round((right - 1 - left) * share)} {middle - 300}\nreport there {i}.txt\n" for i, share in enumerate(shares))
            now = self.shown(script + f"point {left - 100} {middle}\nlet go\npoint {right - 5} {middle}\nwait 1\n", *options)
            for i, share in enumerate(shares):
                there = self.report(f"there {i}.txt")
                self.assertAlmostEqual(self.seconds(there), share, delta=0.026)
                number = round((self.seconds(there) - 0.15) / 0.05)
                self.assertEqual(self.her(there), self.her(self.report(f"live {number}.txt")))
            self.assertEqual((now["their time"], now["seen"]), ("0.000000 s", "paused, looking back"))
            self.assertEqual(now["camera"], self.shown("", *options)["camera"])

    def test_what_is_so_is_seen_on_it(self):
        self.assertEqual({part for part, (_, on) in self.bar(self.shown("wait 1\n")).items() if on}, {"live"})
        for script, on in (("press Space\n", {"pause"}), ("press Backspace\nwait 0.01\n", {"backwards"}), ("press Minus\n", {"speed", "live"})):
            self.assertEqual({part for part, (_, lit) in self.bar(self.shown("wait 0.5\nwait 0.5\n" + script)).items() if lit}, on)
        left, top, right, bottom = self.bar(self.shown("wait 1\n"))["all"][0]
        self.run_viewer("wait 0.5\nwait 0.5\npicture live.png\npress Comma\npicture back.png\npress Comma\npicture begin.png\n", buttons=True)
        bars = [[row[left * 3 : right * 3] for row in self.picture(f"{name}.png").rows[top:bottom]] for name in ("live", "back", "begin")]
        self.assertTrue(bars[0] != bars[1] != bars[2] != bars[0])

    def test_it_is_whole_and_beside_the_buttons_at_any_size_and_scale(self):
        who = self.with_many_buttons()
        for width, height, scale in self.sizes:
            with self.subTest(size=(width, height), scale=scale):
                now = self.shown("", size=f"{width} {height} {scale}", who=who)
                parts = {part: where for part, (where, _) in self.bar(now).items()}
                left, top, right, bottom = parts.pop("all")
                self.assertTrue(0 < left < right < width and height * 0.75 < top < bottom <= height, (left, top, right, bottom))
                self.assertGreater(parts["track"][2] - parts["track"][0], 100 * scale)
                areas = list(parts.values())
                for i, area in enumerate(areas):
                    self.assertTrue(left <= area[0] < area[2] <= right and top <= area[1] < area[3] <= bottom, (area, parts))
                    self.assertGreaterEqual(area[3] - area[1], 20 * scale)
                buttons = [[int(x) for x in about.split(",")[0].split()] for name, about in now.items() if name.startswith("button ")]
                self.assertGreater(len(buttons), 14)
                for i, one in enumerate(areas + buttons):
                    self.assertGreater(one[2], one[0])
                    for other in (areas + buttons)[:i]:
                        self.assertTrue(one[2] <= other[0] or one[0] >= other[2] or one[3] <= other[1] or one[1] >= other[3], (one, other))

    @staticmethod
    def with_many_buttons():
        still = [track(POSITION, 0, (0, 1, 0))]
        clips = [clip("Stand", STAND, still, 2), *(clip(f"Dance {i}", DANCE, still, 2) for i in (1, 2)),
                 *(clip(x, MOOD, still, 2) for x in ("Happy", "Sad", "Shy", "Surprised", "Thinking")),
                 *(clip(x, EXPRESSION, still, 2) for x in ("Angry", "Happy", "Idle", "Sad", "Shy", "Surprised", "Thinking"))]
        return somebody(clips=clips, cloths=[])

    def test_the_list_lies_beside_it(self):
        for size in ("1280 720", "800 600", "480 360"):
            now = self.shown("press L\n", size=size, who=self.with_many_buttons())
            bar, listed = self.bar(now).get("all"), [int(x) for x in now["list fills"].split()]
            if size == "1280 720":
                self.assertTrue(bar)
            if bar and bar[0][2]:
                self.assertLessEqual(bar[0][2], listed[0])

    def test_it_is_hidden_with_the_buttons_and_then_nothing_is_there_to_be_pressed(self):
        bar = self.bar(self.shown(""))
        hidden = self.shown("wait 1\npress H\n" + self.click("pause", bar) + self.click("track", bar))
        self.assertEqual((hidden["seen"], self.bar(hidden)["all"][0]), ("live", [0, 0, 0, 0]))

    def test_what_is_typed_sets_off_none_of_it(self):
        for options in ((), ("--window",)):
            now = self.shown("wait 1\npress L\ntype dance\n" + "".join(f"press {key}\n" for key in ("Space", "Comma", "Period", "Minus", "Backspace")),
                             *options)
            self.assertEqual((now["seen"], now["speed"]), ("live", "1"))


class HowFarBack(Time):
    def test_it_reaches_back_over_two_minutes(self):
        now = self.after("press 1\n" + "wait 0.5\n" * 400 + "press Space\n")
        self.assertTrue(now["recorded"].startswith("80.000000 to 200.000000 s, 241 pictures, "), now["recorded"])
        first = self.after("press 1\n" + "wait 0.5\n" * 400 + "press Backspace\nwait 500\n")
        self.assertEqual(self.her(first), self.her(self.after("press 1\n" + "wait 0.5\n" * 160)))

    def test_it_takes_no_more_than_256_mb(self):
        """With 4000 bones a picture of her takes nearly 200 KB, and there is room for some 1380 of them."""
        bones = [bone("hip"), *(bone(f"bone {i}", 0) for i in range(3999))]
        who = character(bones=bones, parts=[part("body", *box((-0.1, -0.1, -0.1), (0.1, 0.1, 0.1)))],
                        clips=[clip("stand", STAND, [track(POSITION, 0, (0, 0, 0), (0, 9, 0))], 2, rate=0.01)])
        now = self.after("wait 0.01\n" * 2000 + "report live.txt\n" + "wait 0.01\n" * 700 + "press Space\n" + "press Comma\n" * 700, who=who)
        first, last = (float(x) for x in now["recorded"].split(" s, ")[0].split(" to "))
        taken = int(now["recorded"].split(", ")[-1].split()[0])
        self.assertEqual(last, 27)
        self.assertTrue(200e6 < taken <= 256 * 1024 * 1024, taken)
        self.assertGreater(last - first, 13)
        self.assertEqual(self.at(now), self.at(self.report("live.txt")))


if __name__ == "__main__":
    unittest.main()
