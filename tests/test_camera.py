"""Where the camera goes by one key, that it stays outside who is looked at, and that it changes nothing about what they do."""

import math
import pathlib
import subprocess
import unittest

from hidden_run import ROOT as PROJECT, Picture
from made_up import (DANCE, MOOD, OTHER, POSITION, ROTATION, STAND, bone, box, character, clip, joint, material, part, plain, shape, track)
from test_character import OnStage

RED, GREEN, BLUE, YELLOW, BLACK = (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (0, 0, 0)
PURPLE = (255, 0, 255)
COLOURS = [BLACK, RED, GREEN, BLUE, YELLOW]  # of all but the arm
ROOT, HEAD, ARM = range(3)
SIZE = (480, 360)


def turn(degrees):
    """Round y, seen from above to the right of who is turned."""
    return (0, math.sin(math.radians(degrees) / 2), 0, math.cos(math.radians(degrees) / 2))


def somebody():
    """1.6 m high and black: a chest yellow before and blue behind, and a head green before and red behind, which turns with a bone of its
    own; and a purple arm, 5 cm thick and 80 cm long, which in her second dance goes round her at the height of her face."""
    faces = [(0, 24, 0)]
    vertices = {
        "legs": box((-0.15, 0, -0.1), (0.15, 0.8, 0.1)),
        "chest": box((-0.15, 0.8, -0.1), (0.15, 1.4, 0.1)),
        "head": box((-0.1, 1.4, -0.1), (0.1, 1.6, 0.1), joints=(0, 0, 0, 0)),
        "arm": box((0.25, 1.48, -0.025), (0.8, 1.53, 0.025)),
    }
    at_bone = [joint(HEAD), joint(ARM)]
    parts = [
        part("legs", *vertices["legs"]),
        part("chest", *vertices["chest"], sections=[*faces, (24, 6, 3), (30, 6, 4)]),
        part("head", *vertices["head"], sections=[*faces, (24, 6, 1), (30, 6, 2)], joints=at_bone[:1], head=HEAD),
        part("arm", *vertices["arm"], sections=[(0, 36, 5)], joints=at_bone[1:]),
    ]
    still = [track(POSITION, ROOT, (0, 0, 0))]
    round_ = [tuple(turn(a)) for a in range(0, 361, 10)]
    clips = [
        clip("Stand", STAND, still, 2),
        clip("Turned", DANCE, [track(ROTATION, ROOT, turn(100)), track(ROTATION, HEAD, turn(60)), track(POSITION, ROOT, (0.5, 0, 0.3))], 2),
        clip("Arm round", DANCE, [track(ROTATION, ARM, *round_)], 37, rate=20),
        clip("Sideways", MOOD, [track(POSITION, ROOT, *((0.8 * math.sin(math.radians(a)), 0, 0) for a in range(0, 361, 10)))], 37, rate=10),
        clip("Nod", MOOD, [track(POSITION, HEAD, (0, 0, 0), (0, 0.02, 0.05))], 2, goes_round=0, then=5),
        clip("Nodding", OTHER, [track(POSITION, HEAD, (0, 0.02, 0.05), (0, 0, 0), (0, 0.02, 0.05))], 3, then=6, button=""),
        clip("Nodded", OTHER, [track(POSITION, HEAD, (0, 0.02, 0.05), (0, 0, 0))], 2, goes_round=0, button=""),
    ]
    return character(bones=[bone("root"), bone("head", ROOT), bone("arm", ROOT)], textures=[plain(*c, 255) for c in (*COLOURS, PURPLE)],
                     materials=[material(i) for i in range(len(COLOURS) + 1)], parts=parts,
                     shapes=[shape("smile", [(0, (0, 0, 0))], of_part=2)], clips=clips)


class Seen(OnStage):
    def report_of(self, script, name="seen.txt"):
        self.do(f"resize {SIZE[0]} {SIZE[1]}\n{script}report {name}\n", character=somebody())
        return self.report(name)

    @staticmethod
    def place(text):
        return [float(x) for x in text.split()]

    def boxes(self, report):
        """Of each part: its lower and its upper corner."""
        return {name: [self.place(corner) for corner in about.split(" to ")] for name, about in report.items() if name.startswith("part ")}


class OneKeyViews(Seen):
    def after(self, script):
        return self.see(somebody(), script, SIZE)

    def assert_within(self, found, least_height, most_height=0.95):
        self.assertIsNotNone(found)
        left, top, right, bottom = found
        self.assertTrue(0 < left and 0 < top and right < SIZE[0] and bottom < SIZE[1], found)
        self.assertTrue(least_height * SIZE[1] < bottom - top < most_height * SIZE[1], found)
        self.assertAlmostEqual((left + right) / 2, SIZE[0] / 2, delta=0.08 * SIZE[0])

    def test_the_whole_body_the_upper_body_the_face_and_the_back(self):
        """Also if they have turned, and stand elsewhere, and look over their shoulder."""
        for turned in ("", "press 1\nwait 1\n"):
            with self.subTest(turned=bool(turned)):
                whole = self.after(turned + "press F1\nwait 1\n")
                self.assert_within(whole.box_of(lambda *c: c in COLOURS), 0.5)
                self.assertGreater(self.width(whole, YELLOW), 36, "it is seen from the side")
                self.assertIsNone(self.box_of(whole, BLUE))

                upper = self.after(turned + "press F2\nwait 1\n")
                self.assert_within(upper.box_of(lambda *c: c in (YELLOW, GREEN)), 0.6)
                self.assertGreater(self.width(upper, YELLOW), 90, "it is seen from the side")

                face = self.after(turned + "press F3\nwait 1\n")
                self.assert_within(self.box_of(face, GREEN), 0.35, 0.8)
                left, top, right, bottom = self.box_of(face, GREEN)
                self.assertAlmostEqual(right - left, bottom - top, delta=12, msg="it is seen from the side")
                self.assertIsNone(self.box_of(face, RED))

                back = self.after(turned + "press F4\nwait 1\n")
                self.assert_within(back.box_of(lambda *c: c in COLOURS), 0.5)
                self.assertGreater(self.width(back, BLUE), 36, "it is seen from the side")
                self.assertIsNone(self.box_of(back, YELLOW))

    def width(self, picture, colour):
        left, _, right, _ = self.box_of(picture, colour)
        return right - left

    def test_all_of_them_is_seen_in_a_narrow_window_too(self):
        seen = self.see(somebody(), "press F1\nwait 1\n", (120, 360))
        left, top, right, bottom = seen.box_of(lambda *c: c in COLOURS)
        self.assertTrue(0 < left and right < 120 and 0 < top and bottom < 360, (left, top, right, bottom))

    def test_the_camera_glides_there(self):
        """From before them to behind them, from far to near, and the same at any number of pictures a second."""
        for key in ("F3", "F4"):
            film = "".join(f"report {i}.txt\nwait 0.02\n" for i in range(50))
            last = self.report_of(f"press {key}\n{film}")["camera"]
            places = [self.place(self.report(f"{i}.txt")["camera"]) for i in range(50)]
            ways = [math.dist(a, b) for a, b in zip(places, places[1:])]
            self.assertEqual(self.place(self.report_of("")["camera"]), places[0], "it jumps")
            self.assertGreater(sum(way > 0.01 for way in ways), 12, "it is there at once")
            self.assertLess(max(ways), 4 * sum(ways) / len(ways), "it jerks")
            self.assertEqual(ways[-5:], [0] * 5, "it does not come to rest")
            self.assertEqual(self.report_of(f"press {key}\nwait 1\n")["camera"], last)

    def test_the_way_round_is_the_short_one(self):
        film = "".join(f"report {i}.txt\nwait 0.05\n" for i in range(20))
        self.report_of(f"drag 300 0\nwait 1\npress F1\n{film}")  # 150 degrees round, on their right
        for i in range(20):
            x, _, _ = self.place(self.report(f"{i}.txt")["camera"])
            self.assertGreater(x, -0.01)

    def test_it_stays_with_the_face_while_they_move(self):
        script = "press 3\nwait 0.5\npress F3\nwait 1\n" + "".join(f"picture {i}.png\nwait 0.3\n" for i in range(12))
        self.report_of(script)
        for i in range(12):
            left, top, right, bottom = self.box_of(self.picture(f"{i}.png"), GREEN)
            self.assertTrue(0 < left and right < SIZE[0] and 0 < top and bottom < SIZE[1], (i, left, right))
            self.assertLess(abs((left + right) / 2 - SIZE[0] / 2), 0.2 * SIZE[0])

    def test_the_mouse_takes_it_on_from_there(self):
        there = self.report_of("press F3\nwait 1\n")
        self.assertEqual(there["view"], "face")
        for mouse in ("drag 90 0", "drag right 0 30", "scroll 1"):
            moved = self.report_of(f"press F3\nwait 1\n{mouse}\n")
            self.assertEqual(moved["view"], "the owner's own")
            self.assertTrue(0.02 < math.dist(self.place(there["camera"]), self.place(moved["camera"])) < 0.8, mouse)
            self.assertEqual(self.report_of(f"press F3\nwait 1\n{mouse}\nwait 2\n")["camera"], moved["camera"], f"after {mouse} it goes on")


class OutsideOfHer(Seen):
    """However near the wheel brings the camera. Her parts are boxes, and the report says where each of them is."""

    NEAREST = 0.04  # metres, with a little for what is rounded off

    @staticmethod
    def from_box(place, low, high):
        return math.hypot(*(max(a - x, x - b, 0) for x, a, b in zip(place, low, high)))

    def distance(self, report):
        camera = self.place(report["camera"])
        return min(self.from_box(camera, *corners) for corners in self.boxes(report).values())

    def test_it_comes_as_near_as_a_hand_and_no_nearer_from_every_side(self):
        script, names = "", []
        for view in ("F1", "F2", "F3", "F4"):
            for round_ in range(0, 360, 45):
                for down in (-40, 0, 60, 120):
                    name = f"{view} {round_} {down}.txt"
                    script += f"press {view}\nwait 1\ndrag {round_ * 2} {down}\nscroll 200\nreport {name}\n"
                    names.append(name)
        self.report_of(script)
        for name in names:
            with self.subTest(name):
                distance = self.distance(self.report(name))
                self.assertGreater(distance, self.NEAREST)
                self.assertLess(distance, 0.3, "it could be nearer")

    def test_from_nearest_the_face_is_seen_and_not_what_is_behind_it(self):
        seen = self.see(somebody(), "press F3\nwait 1\nscroll 200\n", SIZE)
        self.assertEqual({seen.pixel(x, y) for x in (0, 240, 479) for y in (0, 180, 359)}, {GREEN})

    def test_it_gives_way_to_an_arm_without_a_jump_and_comes_back(self):
        """The arm goes round once in 1.8 s, its end at 2.8 m/s: between two pictures it moves by 1.2 cm."""
        film = "".join(f"report {i}.txt\nwait 0.004166667\n" for i in range(432))
        self.report_of(f"press 2\nwait 1\npress F3\nwait 1\nscroll 200\nwait 1\n{film}")
        reports = [self.report(f"{i}.txt") for i in range(432)]
        places = [self.place(report["camera"]) for report in reports]
        away = [math.dist(place, self.place(report["camera looks at"])) for place, report in zip(places, reports)]
        self.assertLess(min(away), 0.25, "it stays away")
        self.assertGreater(max(away), 0.7, "the arm goes through it")
        self.assertLess(max(math.dist(a, b) for a, b in zip(places, places[1:])), 0.035, "it jumps")

    def test_the_wheel_takes_it_back_from_where_it_is(self):
        """However far on the wheel was turned after it could come no nearer."""
        near = self.report_of("press F3\nwait 1\nscroll 200\n")
        back = self.report_of("press F3\nwait 1\nscroll 200\nscroll -3\n")
        distances = [math.dist(self.place(r["camera"]), self.place(r["camera looks at"])) for r in (near, back)]
        self.assertAlmostEqual(distances[1] / distances[0], 0.88 ** -3, delta=0.02)


class WhileInspected(Seen):
    MOVES = ["press F3", "wait 0.4", "drag 200 30", "scroll 8", "wait 0.4", "drag right 0 -60", "press F4", "wait 0.4", "press F2", "wait 0.4", "press F1",
             "wait 0.4"]

    def what_they_do(self, begin, moves):
        """Their part of the report, at each moment a little time has passed."""
        script = begin + "".join(f"{move}\nreport {i}.txt\n" if move.startswith("wait") else f"{move}\n" for i, move in enumerate(moves))
        self.report_of(script)
        return [{name: about for name, about in self.report(f"{i}.txt").items() if not name.startswith(("camera", "view", "button Camera"))}
                for i, move in enumerate(moves) if move.startswith("wait")]

    def test_nothing_the_camera_does_changes_what_they_do(self):
        """Standing, dancing, between two clips, and in a gesture that is held."""
        waits = [move for move in self.MOVES if move.startswith("wait")]
        for begin in ("", "press 3\nwait 1.3\n", "press 1\nwait 0.05\n", "hold 4\nwait 0.5\n"):
            with self.subTest(begin=begin):
                inspected, left_alone = self.what_they_do(begin, self.MOVES), self.what_they_do(begin, waits)
                self.assertGreater(len({now["time"] for now in inspected}), 3)
                self.assertEqual(inspected, left_alone)

    def test_a_gesture_held_by_a_key_goes_on_while_the_mouse_moves_the_camera(self):
        for options in ((), ("--window",)):
            done = self.run_viewer("resize 640 480\nreport before.txt\nhold 4\nwait 1\ndrag 100 0\nwait 3\nreport held.txt\n", *options,
                                   character=somebody())
            self.assertEqual((done.returncode, done.stderr), (0, ""))
            self.assertEqual(self.report("held.txt")["clip"], "Nodding")
            self.assertNotEqual(self.report("held.txt")["camera"], self.report("before.txt")["camera"])

    def test_a_gesture_held_by_the_mouse_goes_on_while_a_view_is_picked(self):
        self.run_viewer("resize 640 480\nreport before.txt\n", character=somebody(), buttons=True)
        left, top, right, bottom = (int(x) for x in self.report("before.txt")["button Mood  \u00b7  hold to go on - Nod"].split(",")[0].split())
        for options in ((), ("--window",)):
            done = self.run_viewer(f"resize 640 480\ntouch {(left + right) // 2} {(top + bottom) // 2}\nwait 1\npress F3\nwait 4\n"
                                   "report held.txt\nlet go\nwait 4\nreport left.txt\n", *options, character=somebody(), buttons=True)
            self.assertEqual((done.returncode, done.stderr), (0, ""))
            self.assertEqual((self.report("held.txt")["clip"], self.report("left.txt")["clip"]), ("Nodding", "Stand"))


class SavedPictures(Seen):
    SCRIPT = "resize 640 480\nwait 1\npress L\n{0}\npicture seen.png\nreport seen.txt\n"

    def save(self, script, *options):
        done = self.run_viewer(script, *options, character=somebody(), buttons=True)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return self.report("seen.txt")

    def saved(self):
        return sorted(path.name for path in (self.folder / "kept").iterdir())

    def test_one_key_saves_what_is_seen_without_anything_laid_over_it(self):
        self.save(self.SCRIPT.format("press Escape\npress H"))
        bare = self.picture("seen.png").rows
        for options in ((), ("--window",)):
            with self.subTest(options=options):
                report = self.save(self.SCRIPT.format("press F12"), "--pictures", "kept", *options)
                path = self.folder / "kept" / self.saved()[-1]
                self.assertTrue(Picture(path).rows == bare, "it is another picture than what is seen without the buttons")
                self.assertEqual(pathlib.Path(report["saved picture"]).resolve(), path.resolve())

    def test_the_owner_is_told_where_it_is_for_a_while(self):
        self.save(self.SCRIPT.format("press Escape"))
        before = self.picture("seen.png").rows
        self.save(self.SCRIPT.format("press Escape\npress F12\npicture told.png\nwait 30"), "--pictures", "kept")
        self.assertNotEqual(self.picture("told.png").rows, before)
        left = [i for i, row in enumerate(self.picture("told.png").rows) if row[300 * 3:] != before[i][300 * 3:]]  # beside the buttons
        self.assertGreater(len(left), 40, "there is no card")
        after = [row[300 * 3:] for row in self.picture("seen.png").rows]
        self.assertTrue(after == [row[300 * 3:] for row in before], "the card stays for good")

    def test_the_card_stays_within_the_window_and_clear_of_buttons_and_list(self):
        """Whatever of these comes or goes while it is seen."""
        for size in ("1920 1080 2.25", "1280 720", "640 480", "480 360"):
            width, height, scale = (*map(float, size.split()), 1)[:3]
            self.do(f"resize {size}\npress L\npress F12\nwait 0.1\nreport 0.txt\npress Escape\nreport 1.txt\npress H\nreport 2.txt\n"
                    f"point 20 {height / 2:.0f}\nreport 3.txt\npress H\nreport 4.txt\n", character=somebody(), buttons=True)
            for number in range(5):
                with self.subTest(size=size, number=number):
                    report = self.report(f"{number}.txt")
                    left, top, right, bottom = map(int, report["card"].split(",")[0].split())
                    self.assertTrue(0 <= left < right <= width and 0 <= top < bottom <= height, report["card"])
                    areas = [list(map(int, value.split(",")[0].split())) for name, value in report.items() if name.startswith("button ")]
                    beside = max((area[2] for area in areas if area[2]), default=0)
                    if number != 2 and report["list"] == "shut" and width - beside >= 240 * scale:  # else it lies over them; and in 2 they are hidden
                        self.assertGreaterEqual(left, beside)

    def test_no_picture_takes_the_place_of_another(self):
        for wanted in (["Somebody 1.png"], ["Somebody 1.png", "Somebody 2.png"]):
            self.save(self.SCRIPT.format("press F12"), "--pictures", "kept")
            self.assertEqual(self.saved(), wanted)
        (self.folder / "kept" / "Somebody 1.png").unlink()
        (self.folder / "kept" / "Somebody 2.png").write_bytes(b"mine")
        self.save(self.SCRIPT.format("press F3\nwait 1\npress F12"), "--pictures", "kept")
        self.assertEqual(self.saved(), ["Somebody 2.png", "Somebody 3.png"])
        self.assertEqual((self.folder / "kept" / "Somebody 2.png").read_bytes(), b"mine")

    def test_a_script_that_does_not_say_where_saves_nothing(self):
        own = PROJECT / "pictures"
        before = sorted(own.iterdir()) if own.exists() else None
        for options in ((), ("--window",)):
            self.assertIn("--pictures", self.save(self.SCRIPT.format("press F12"), *options)["no picture saved"])
        self.assertEqual(sorted(own.iterdir()) if own.exists() else None, before)

    def test_if_it_cannot_be_saved_the_owner_is_told_so_and_she_goes_on(self):
        (self.folder / "kept").write_bytes(b"a file, not a folder")
        report = self.save(self.SCRIPT.format("press F12"), "--pictures", "kept")
        self.assertIn("kept", report["no picture saved"])
        self.assertNotIn("saved picture", report)
        self.assertEqual(report["clip"], "Stand")

    def test_git_passes_over_them(self):
        done = subprocess.run(["git", "check-ignore", "pictures/Somebody 1.png"], cwd=PROJECT, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, "a saved picture could be committed")


if __name__ == "__main__":
    unittest.main()
