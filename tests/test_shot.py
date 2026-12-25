"""A shot: a clip that is seen through the game's own camera while she is driven by it, such as the beginning of her ultimate."""

import math
import unittest

import made_up
from made_up import CAMERA, camera, track
from made_up_effects import Effects
from test_effects import is_body, is_red, sheet
from test_fighting import BEGIN, Fighting, fighter
from test_forms import changing, night

# From the right of her, a little below her head, and ever higher; it leans over more and more, and sees more and more.
SEEN_FROM = [camera((2, 0.5 + 0.1 * frame, 1), yaw=-117, pitch=5, roll=3 * frame, view=20 + frame) for frame in range(10)]


def in_a_shot(keys=tuple(SEEN_FROM), **more):
    return fighter(own={BEGIN: [track(CAMERA, 0, *keys)]}, **more)


def numbers(words):
    return [float(x) for x in words.split()]


class Shot(Fighting):
    def after(self, script, **more):
        return super().after(script, **{"character": in_a_shot(), **more})

    def test_she_is_seen_from_where_the_clip_has_it_wherever_she_stands_and_faces(self):
        """The clip takes her ahead as it goes on, 40 cm by then: the camera counts from where she stood as it began. That is one of her steps of 8 ms after the key, in which
        she may have run on by 3 cm."""
        for before in ("", "hold D\nwait 1.5\n", "hold S\nwait 0.7\nlet go\nwait 1\n"):
            with self.subTest(before=before):
                self.do(f"resize 480 360\n{before}report before.txt\npress Ultimate\nwait 0.4\nreport shot.txt\n", character=in_a_shot())
                before_it, shot = self.report("before.txt"), self.report("shot.txt")
                self.assertEqual((before_it["seen through"], shot["seen through"]), ("the owner's camera", "the game's camera"))
                (x, z), faces = numbers(before_it["place"]), math.radians(numbers(before_it["facing"].split()[0])[0])
                there = (x + 2 * math.cos(faces) + math.sin(faces), 0.9, z - 2 * math.sin(faces) + math.cos(faces))
                self.assertLess(math.dist(numbers(shot["camera"]), there), 0.035)
                yaw, pitch = faces + math.radians(-117), math.radians(5)
                ahead = (math.sin(yaw) * math.cos(pitch), math.sin(pitch), math.cos(yaw) * math.cos(pitch))
                looks = [b - a for a, b in zip(numbers(shot["camera"]), numbers(shot["camera looks at"]))]
                self.assertLess(math.dist([a / math.hypot(*looks) for a in looks], ahead), 0.003)
                self.assertAlmostEqual(numbers(shot["height of view"].split()[0])[0], 24, delta=0.1)
                self.assertAlmostEqual(numbers(shot["camera leans over"].split()[0])[0], 12, delta=0.3)


    def test_after_it_the_owner_looks_at_her_from_behind(self):
        """At once, and not from inside of her; ahead is then where that camera looks. The game's stands 15 degrees to one side of straight behind her."""
        for before in ("", "drag 200 40\nscroll 8\n", "hold D\nwait 1.5\nlet go\nwait 0.5\n"):
            with self.subTest(before=before):
                self.do(f"resize 480 360\n{before}press Ultimate\nwait 0.85\nreport shot.txt\nwait 0.06\nreport after.txt\nwait 2\nreport ready.txt\nhold W\nwait 1\nreport goes.txt\n", character=in_a_shot())
                shot, after, ready, goes = (self.report(f"{name}.txt") for name in ("shot", "after", "ready", "goes"))
                self.assertEqual((shot["clip"], shot["seen through"], after["clip"], after["seen through"]), ("begin", "the game's camera", "smash", "the owner's camera"))
                self.assertEqual((after["camera leans over"], after["height of view"]), ("0.0", "35.0 degrees"))
                (x, z), (at_x, up, at_z) = numbers(after["place"]), numbers(after["camera"])
                faces, looks = numbers(after["facing"].split()[0])[0], math.degrees(math.atan2(x - at_x, z - at_z))
                self.assertAlmostEqual((looks - faces + 180) % 360 - 180, -15, delta=1)
                self.assertGreater(math.hypot(x - at_x, z - at_z), 2)
                self.assertTrue(0.8 < up < 2.5, up)
                (from_x, from_z), (to_x, to_z) = numbers(ready["place"]), numbers(goes["place"])
                self.assertAlmostEqual((math.degrees(math.atan2(to_x - from_x, to_z - from_z)) - looks + 180) % 360 - 180, 0, delta=3)


    def test_while_it_lasts_the_camera_cannot_be_moved_and_all_else_can_be_done(self):
        """How the mouse is moved, and what is dragged, scrolled or picked by then, does nothing afterwards either. Left before its end, the owner has the camera back where it was."""
        moves = "scroll 5\npress Home\npress F3\nlook 300 200\nlook away\ndrag 200 100\ndrag right 0 80\nscroll right 5\nscroll left 5\nwait 0.1\n"
        self.do("resize 480 360\ndrag 60 10\nwait 0.1\nreport owner.txt\npress Ultimate\nwait 0.2\nreport one.txt\nwait 0.1\n" + "press Ultimate\n" + moves + "report two.txt\npress H\npress Town\nwait 0.1\nreport left.txt\n",
                character=in_a_shot())
        owner, one, two, left = (self.report(f"{name}.txt") for name in ("owner", "one", "two", "left"))
        self.assertEqual((one["seen through"], two["seen through"], left["seen through"]), ("the game's camera", "the game's camera", "the owner's camera"))
        self.assertAlmostEqual(numbers(two["camera"])[1] - numbers(one["camera"])[1], 0.2, delta=0.02)
        self.assertEqual(owner["view"], left["view"])
        (x, y, z), (seen_x, seen_y, seen_z) = ([a - b for a, b in zip(numbers(report["camera"]), numbers(report["camera looks at"]))] for report in (owner, left))
        self.assertLess(math.dist((x, y, z), (seen_x, seen_y, seen_z)), 0.01)

    def test_the_game_may_leave_off_before_her_clip_is_over(self):
        """From that frame on the owner has the camera, and until then it sees as much as before."""
        ends = [camera((2, 1, 1), yaw=-117, view=20 if frame < 5 else 0) for frame in range(10)]
        self.do("press Ultimate\nwait 0.47\nreport shot.txt\nwait 0.08\nreport after.txt\n", character=in_a_shot(ends))
        shot, after = self.report("shot.txt"), self.report("after.txt")
        self.assertEqual((shot["clip"], shot["seen through"], shot["height of view"]), ("begin", "the game's camera", "20.0 degrees"))
        self.assertEqual((after["clip"], after["seen through"], after["height of view"]), ("begin", "the owner's camera", "35.0 degrees"))

    def test_out_of_the_list_the_clip_is_seen_through_the_owners_camera(self):
        """There one looks at her from all sides."""
        report = self.after("press L\ntype begin\npress Enter\nwait 0.3\n")
        self.assertEqual((report["clip"], report["seen through"]), ("begin", "the owner's camera"))

    def test_once_another_form_comes_the_owner_has_the_camera_back(self):
        """Where it was, and it goes on from there; and there is ground again, which hides what is still under it. Looked back at it is the shot."""
        what = ("clip", "seen through", "camera", "camera looks at", "height of view")
        two = {"character": in_a_shot(clips=changing("Night", True)), "forms": {"Night": night(by_clip=True)[0]}, "effects": Effects().file()}
        self.do("resize 480 360\npress H\ndrag 60 10\nwait 0.1\nreport owner.txt\npress Ultimate\n" + "wait 0.05\n" * 8 + "report shot.txt\npress Form\nreport comes.txt\n" +
                "wait 0.05\n" * 7 + "picture amid.png\n" + "wait 0.05\n" * 20 + "report there.txt\npicture there.png\npress Pause\n" + "press Comma\n" * 27 + "report back.txt\n", **two)
        owner, shot, comes, there, back = (self.report(f"{name}.txt") for name in ("owner", "shot", "comes", "there", "back"))
        self.assertEqual((shot["seen through"], comes["seen through"], there["seen through"]), ("the game's camera", "the owner's camera", "the owner's camera"))
        self.assertEqual((comes["character"], "leaving" in comes, there["character"], "leaving" in there), ("Night", True, "Night", False))
        self.assertEqual([owner[name] for name in ("view", "height of view")], [there[name] for name in ("view", "height of view")])
        away, still = ([a - b for a, b in zip(numbers(report["camera"]), numbers(report["camera looks at"]))] for report in (owner, comes))
        self.assertLess(math.dist(away, still), 0.01)
        self.assertEqual(back["character"], "Somebody")
        self.assertEqual({name: back[name] for name in what}, {name: shot[name] for name in what})
        amid, there = (self.picture(f"{name}.png").box_of(lambda red, green, blue: green > 90 and max(red, blue) < 70) for name in ("amid", "there"))
        self.assertLess(amid[3] - amid[1], 0.65 * (there[3] - there[1]), "she is not all out of the ground yet")

    def test_paused_slowed_down_stepped_and_looked_back_at_it_is_the_same_shot(self):
        """Long after it as well, and the owner's camera is where it was when they go on."""
        what = ("clip", "moment", "place", "seen through", "camera", "camera looks at", "camera leans over", "height of view")
        self.do("press Ultimate\n" + "wait 0.02\n" * 20 + "report live.txt\npicture live.png\n" + "wait 0.02\n" * 100 + "report later.txt\npress Pause\n" + "press Comma\n" * 100 +
                "report back.txt\npicture back.png\npress End\nreport on.txt\n", character=in_a_shot(), effects=Effects().file())
        live, later, back, on = (self.report(f"{name}.txt") for name in ("live", "later", "back", "on"))
        self.assertEqual((live["seen through"], later["seen through"]), ("the game's camera", "the owner's camera"))
        self.assertEqual({name: back[name] for name in what}, {name: live[name] for name in what})
        self.assertEqual({name: on[name] for name in what}, {name: later[name] for name in what})
        slow = "press Minus\n" * 2  # a quarter as fast
        self.do(f"press Ultimate\nwait 0.4\nreport whole.txt\n", character=in_a_shot())
        self.do(f"{slow}press Ultimate\nwait 1.6\nreport slow.txt\nwait 0.4\npress Pause\nreport paused.txt\nwait 1\nreport still.txt\n" + "press Comma\npress Period\nreport stepped.txt\n" +
                "press Period\nreport further.txt\n", character=in_a_shot())
        whole, slow, paused, still, stepped, further = (self.report(f"{name}.txt") for name in ("whole", "slow", "paused", "still", "stepped", "further"))
        self.assertLess(math.dist(numbers(slow["camera"]), numbers(whole["camera"])), 0.02)
        self.assertEqual({name: still[name] for name in what}, {name: paused[name] for name in what})
        self.assertEqual({name: stepped[name] for name in what}, {name: paused[name] for name in what})
        self.assertGreater(numbers(further["camera"])[1], numbers(paused["camera"])[1])

    def test_stepped_out_of_it_the_owner_looks_at_her_from_behind_too(self):
        film = "".join(f"press Period\nreport {i}.txt\n" for i in range(20))
        self.do(f"press Ultimate\nwait 0.8\npress Pause\n{film}", character=in_a_shot())
        reports = [self.report(f"{i}.txt") for i in range(20)]
        first = next(report for report in reports if report["clip"] == "smash")
        self.assertEqual(first["seen through"], "the owner's camera")
        (x, z), (at_x, _, at_z) = numbers(first["place"]), numbers(first["camera"])
        self.assertAlmostEqual(math.degrees(math.atan2(x - at_x, z - at_z)), -15, delta=1)

    def test_looked_back_at_slowly_it_goes_evenly(self):
        """Between two moments that were seen it is between them, as she is."""
        self.do("press Ultimate\n" + "wait 0.04\n" * 20 + "press Pause\n" + "press Comma\n" * 12 + "press Minus\n" * 2 + "press Pause\n" +
                "".join(f"wait 0.016\nreport {i}.txt\n" for i in range(24)), character=in_a_shot())
        heights = [numbers(self.report(f"{i}.txt")["camera"])[1] for i in range(24)]
        for before, after in zip(heights, heights[1:]):
            self.assertAlmostEqual(after - before, 0.004, delta=0.0015)


GREEN, YELLOW = (0, 255, 0), (255, 255, 0)


def in_bands():
    """A background that is green in the middle half of its height, and yellow above it and below."""
    return made_up.stage(made_up.texture(b"".join(bytes([*(GREEN if 4 <= row < 12 else YELLOW), 255]) * 16 for row in range(16)), 16, 16), high=math.tan(math.radians(20)))


class InThePicture(Fighting):
    def seen(self, keys, size="320 240", before="", press="Ultimate", **more):
        self.do(f"resize {size}\n{before}press {press}\nwait 0.2\npicture seen.png\n", character=in_a_shot(keys), **{"effects": Effects().file(), **more})
        return self.picture("seen.png")

    def test_the_background_of_the_ultimate_is_behind_her_and_no_ground_beneath(self):
        """Whichever stage is chosen, and also from under the ground. As much of it is seen as the camera sees, but never beyond its edge."""
        for view, green in ((40, 120), (20, 240 * 0.5 * math.tan(math.radians(20)) / math.tan(math.radians(10))), (60, 120)):
            for eye, pitch in (((0, 1.2, 4), 0), ((0, 3, 4), -20), ((0, -1, 4), 20)):
                for before in ("", "press B\n"):
                    with self.subTest(view=view, eye=eye, before=before):
                        seen = self.seen([camera(eye, yaw=180, pitch=pitch, view=view)], "240 240", before=before, stage=in_bands())
                        column = [seen.pixel(4, y) for y in range(240)]
                        self.assertEqual({(g, b) for _, g, b in column}, {(255, 0)})
                        self.assertAlmostEqual(sum(red < 188 for red, _, _ in column), min(green, 240), delta=4)  # where one band goes over into the other half of it is red light

    def test_without_a_background_it_is_dark_about_her(self):
        seen = self.seen([camera((0, 3, 4), yaw=180, pitch=-20)])
        self.assertEqual({seen.pixel(x, y) for x in (3, 316) for y in (3, 120, 236)}, {(0, 0, 0)})
        self.assertGreater(max(max(seen.pixel(160, y)) for y in range(240)), 100)

    def test_where_the_game_keeps_its_place_so_does_the_stage(self):
        """Only for as long as the game has it dark the stage is gone."""
        lit = self.seen([camera((0, 3, 4), yaw=180, pitch=-20, dark=int(frame < 5)) for frame in range(10)], before="", stage=in_bands())
        self.assertEqual(lit.pixel(3, 120)[2], 0)
        self.do("resize 320 240\npress Ultimate\nwait 0.7\npicture seen.png\nreport seen.txt\n", character=in_a_shot([camera((0, 3, 4), yaw=180, pitch=-20, dark=int(frame < 5)) for frame in range(10)]),
                effects=Effects().file(), stage=in_bands())
        self.assertEqual(self.report("seen.txt")["seen through"], "the game's camera")
        red, green, blue = self.picture("seen.png").pixel(3, 236)
        self.assertLess(max(red, green, blue) - min(red, green, blue), 40, "it is the ground, and no coloured background")
        self.assertGreater(min(red, green, blue), 10)

    def test_as_the_camera_leans_over_she_does_so_the_other_way(self):
        """She is a tall box. And an effect above her head is where that has gone to: to the left of the middle, as the camera leans to its right."""
        effects = Effects()
        effects.begin(effects.effect("flash", sheet(effects, (0, 1.9, 0))), "begin", 0.0)
        for roll in (0, 90, -90):
            with self.subTest(roll=roll):
                seen = self.seen([camera((0, 0.8, 6), yaw=180, view=35, roll=roll)], effects=effects.file())
                left, top, right, bottom = seen.box_of(is_body)
                self.assertGreater((bottom - top) / (right - left) if not roll else (right - left) / (bottom - top), 2)
                left, top, right, bottom = seen.box_of(is_red)
                across, down = (left + right) / 2 - 160, (top + bottom) / 2 - 120
                far = 1.1 / 6 / math.tan(math.radians(17.5)) * 120
                for found, wanted in ((across, {0: 0, 90: -far, -90: far}[roll]), (down, {0: -far, 90: 0, -90: 0}[roll])):
                    self.assertAlmostEqual(found, wanted, delta=4)



if __name__ == "__main__":
    unittest.main()
