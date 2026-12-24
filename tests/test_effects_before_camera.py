"""Effects that go with the camera that looks, with made-up ones: a flat box before it, wherever it stands and however it leans."""

import math
import unittest

from made_up import CAMERA, bone, camera, track
from made_up_effects import AS_MESH, TO_STAGE, WITH_NODE, Effects
from test_effects import RED, Seen, is_green, is_red, sheet
from test_fighting import BEGIN, SMASH, fighter
from test_forms import changing, night
from test_shot import SEEN_FROM, in_a_shot

BESIDE = (0.2, 0.3, 2)  # to the right of the middle of the picture, above it, and ahead
ALL = {"before", "on her", "behind her"}
WAYS = ["", "drag 300 0\n", "drag 100 60\nscroll 3\n", "hold D\nwait 0.7\nlet go\nwait 1\n"]


def before_camera(clip="strike one", begins=None, faces=WITH_NODE, **more):
    """One effect with one red box, twice as wide as it is high."""
    effects = Effects()
    source = effects.source(effects.material(nearer=0), meshes=(effects.box((-0.2, -0.1, -0.01), (0.2, 0.1, 0.01)),), drawn=AS_MESH, faces=faces, size=1,
                            tints={"colour": RED}, lasts=9, **more)
    begins = {"seconds": 0.1, "on_camera": 1, "from_there": BESIDE, **(begins or {})}
    effects.begin(effects.effect("before", source, seconds=9, with_place=1, with_turn=1), clip, **begins)
    return effects


def numbers(words):
    return [float(word) for word in words.split() if word != "degrees"]


class BeforeCamera(Seen):
    def box_after(self, script, effects=None, **more):
        report, picture = self.after(script, effects or before_camera(), "480 360", **more)
        self.assertIsNone(report.get("card"))
        return report, picture.box_of(is_red)

    def test_it_is_at_the_same_place_in_the_picture_wherever_the_camera_is(self):
        """And that place is to the right, above and ahead, as far as it says."""
        found = [self.box_after(f"{way}press Attack\nwait 0.2\n") for way in WAYS]
        high = 180 / math.tan(math.radians(35 / 2)) / 2  # pixels to the metre, 2 m ahead
        (left, top, right, bottom) = found[0][1]
        self.assertAlmostEqual((left + right) / 2, 240 + 0.2 * high, delta=3)
        self.assertAlmostEqual((top + bottom) / 2, 180 - 0.3 * high, delta=3)
        self.assertAlmostEqual(right - left, 0.4 * high, delta=6)
        self.assertEqual({box for _, box in found}, {found[0][1]})
        self.assertGreater(len({report["camera"] for report, _ in found}), 3)
        for report, _ in found:
            (one,) = self.effects_of(report).values()
            self.assertAlmostEqual(math.dist(one["place"], numbers(report["camera"])), math.hypot(*BESIDE), delta=0.002)

    def test_it_leans_over_as_the_camera_does(self):
        """That of a shot leans over more and more. What stands on the stage does not lean with it."""
        for faces, wide in ((WITH_NODE, 2), (TO_STAGE, None)):
            with self.subTest(faces=faces):
                report, (left, top, right, bottom) = self.box_after("press Ultimate\nwait 0.7\n", before_camera("begin", faces=faces), character=in_a_shot())
                self.assertEqual(report["seen through"], "the game's camera")
                self.assertGreater(numbers(report["camera leans over"])[0], 15)
                if wide:
                    self.assertAlmostEqual((right - left) / (bottom - top), wide, delta=0.15)
                else:
                    self.assertNotAlmostEqual((right - left) / (bottom - top), 2, delta=0.3)

    def test_looked_back_at_it_is_before_the_camera_that_looks_then(self):
        live = self.box_after("press Attack\nwait 0.3\n")[1]
        back = "press Attack\n" + "wait 0.05\n" * 6 + "wait 0.05\n" * 12 + "press Pause\n" + "press Comma\n" * 12
        self.assertEqual(self.box_after(back)[1], live)
        self.assertEqual(self.box_after(f"{back}drag 200 30\n")[1], live)

    def test_its_particles_fly_as_they_would_elsewhere(self):
        """Away from the camera, at any rate of pictures: also if there was none before."""
        flying = before_camera(shape=8, angle=0, radius=0, length=0, speed=1)
        for waits in ([1.1], [0.0173] * 63 + [1.1 - 0.0173 * 63]):
            _, (left, _, right, _) = self.box_after("press Attack\n" + "".join(f"wait {wait}\n" for wait in waits), flying)
            self.assertAlmostEqual(right - left, 0.4 * 180 / math.tan(math.radians(35 / 2)) / 3, delta=4)

    def test_one_of_a_clip_without_a_camera_is_there_also_out_of_the_list(self):
        for script in ("press Attack\n", "press L\ntype strike one\npress Enter\npress L\npress H\n"):
            self.assertIsNotNone(self.box_after(f"{script}wait 0.2\n")[1], script)

    def test_one_that_cannot_go_with_the_camera_is_told(self):
        for effects in (before_camera(begins={"on_bone": "hand"}), before_camera(on_stage=1), before_camera(begins={"on_camera": 2})):
            report, _ = self.after("wait 0.1\n", effects, "900 600")
            self.assertIn("beginning 0", report["card"])


HAND = bone("hand", 0, (0.5, 1, 0))


class OfAShot(Seen):
    """What the clip with the game's camera has, all of it for long: a red box before that camera, light on her hand, and light behind her."""

    def film(self, script, stays=(), character=None, **more):
        """Each report of the script, and each picture: whether anything red is in it."""
        effects = before_camera("begin", begins={"seconds": 0, "stays": stays})
        source = effects.source(effects.material(nearer=0), tints={"colour": (0, 0, 4, 1)}, size=0.2, lasts=9)
        effects.begin(effects.effect("on her", source, seconds=9, goes=2, with_place=1), "begin", 0, on_bone="hand")
        effects.begin(effects.effect("behind her", source, seconds=9), "begin", 0, stays=("begin",), from_there=(0, 1, -2))
        lines, count = [], 0
        for line in script.splitlines():
            if line == "look":
                line, count = f"report {count}.txt\npicture {count}.png", count + 1
            lines.append(line)
        self.do("resize 320 240\n" + "\n".join(lines) + "\n", character=character or in_a_shot(SEEN_FROM, bones=[HAND]), effects=effects.file(), **more)
        return [(self.report(f"{i}.txt"), {one["called"] for one in self.effects_of(self.report(f"{i}.txt")).values() if one["shows"]}, self.picture(f"{i}.png").box_of(is_red) is not None)
                for i in range(count)]

    def test_left_before_its_end_nothing_of_it_is_there_any_more(self):
        """By whatever way, and at once; nor does it come back with the next."""
        for way in ("press Town\n", "press Town\npress 0\n", "press Town\npress 1\n", "press L\ntype strike one\npress Enter\npress L\npress H\n"):
            with self.subTest(way=way):
                before, *after = self.film(f"press Ultimate\nwait 0.4\nlook\n{way}look\nwait 0.05\nlook\nwait 0.5\nlook\npress Attack\nwait 0.1\nlook\n")
                self.assertEqual((before[0]["seen through"], *before[1:]), ("the game's camera", ALL, True))
                self.assertEqual([seen for _, *seen in after], [[set(), False]] * 4)

    def test_at_its_end_what_hangs_on_her_goes_on_with_the_fight(self):
        """As in the game, where one always follows the other. With that it ends."""
        shot, *next_one, over = self.film("press Ultimate\nwait 0.85\nlook\nwait 0.06\nlook\nwait 0.5\nlook\npress Town\nwait 0.02\nlook\n")
        self.assertEqual((shot[0]["clip"], *shot[1:]), ("begin", ALL, True))
        self.assertEqual([(report["clip"], *seen) for report, *seen in next_one], [("smash", {"on her"}, False)] * 2)
        self.assertEqual(over[1:], (set(), False))

    def test_it_goes_on_for_as_long_as_the_game_looks_also_into_the_next_clip_and_no_longer(self):
        """A shot of two clips that is over in the midst of the second: whatever the effect says of the clips it stays in, it goes when that camera does. The next shot has one of its own."""
        looks = [camera((2, 1, 1), yaw=-117, view=20 if frame < 5 else 0) for frame in range(10)]
        both = fighter(own={BEGIN: [track(CAMERA, 0, *SEEN_FROM)], SMASH: [track(CAMERA, 0, *looks)]}, bones=[HAND])
        for stays in ((), ("begin", "smash")):
            with self.subTest(stays=stays):
                film = self.film("press Ultimate\nwait 0.85\nlook\nwait 0.1\nlook\nwait 0.3\nlook\nwait 0.25\nlook\nwait 0.2\nlook\nwait 0.5\npress Ultimate\nwait 0.2\nlook\n", stays, both)
                self.assertEqual([(report["clip"], report["seen through"], red) for report, _, red in film],
                                 [("begin", "the game's camera", True), ("smash", "the game's camera", True), ("smash", "the game's camera", True), ("smash", "the owner's camera", False),
                                  ("smash", "the owner's camera", False), ("begin", "the game's camera", True)])
                self.assertEqual([sum(one["called"] == "before" for one in self.effects_of(report).values()) for report, *_ in film], [1, 1, 1, 0, 0, 1])

    def test_as_another_form_comes_nothing_of_it_is_before_the_owner_s_camera(self):
        """Also if she is there at once, without a clip for it; and looked back at it is there again."""
        for by_clip in (True, False):
            with self.subTest(by_clip=by_clip):
                one = in_a_shot(SEEN_FROM, bones=[HAND], clips=changing("Night", True) if by_clip else ())
                film = self.film("press Ultimate\n" + "wait 0.05\n" * 8 + "look\npress Form\nlook\n" + "wait 0.05\nlook\n" * 3 + "press Pause\n" + "press Comma\n" * 4 + "look\n",
                                 character=one, forms={"Night": night(by_clip)[0]})
                self.assertEqual([(report["character"], report["seen through"], red) for report, _, red in film],
                                 [("Somebody", "the game's camera", True), *[("Night", "the owner's camera", False)] * 4, ("Somebody", "the game's camera", True)])

    def test_what_began_about_her_goes_with_the_shot_as_another_form_comes_and_stays_once_the_shot_was_over(self):
        """She leaves in the midst of it, and then after the game's camera left off in the same clip."""
        effects = Effects()
        effects.begin(effects.effect("about her", sheet(effects, (0, 2.2, 0)), seconds=9), "begin", 0)
        looks = [camera((0, 1, 5), yaw=180, view=40 if frame < 5 else 0) for frame in range(10)]
        for wait, there in ((0.3, False), (0.7, True)):
            with self.subTest(wait=wait):
                self.do(f"resize 320 240\npress Ultimate\nwait {wait}\npicture before.png\npress Form\nwait 0.02\npicture after.png\n", character=in_a_shot(looks), forms={"Night": night()[0]}, effects=effects.file())
                self.assertEqual([self.picture(f"{name}.png").box_of(is_red) is not None for name in ("before", "after")], [True, there])

    def test_out_of_the_list_there_is_only_what_hangs_on_her(self):
        """Nobody looks through that camera then."""
        for report, *seen in self.film("press L\ntype begin\npress Enter\npress L\npress H\nwait 0.4\nlook\nwait 0.2\nlook\n"):
            self.assertEqual((report["clip"], report["seen through"], *seen), ("begin", "the owner's camera", {"on her"}, False))

    def test_what_lies_behind_her_fills_a_window_however_wide_it_is(self):
        """A sheet that goes with the camera, for as long as that clip, and reaches as far to the sides as a window of 21 to 9 sees. Up to there it is as large as it was made; and the other
        things that go with the camera, such as writing, are that in any window."""
        view = camera((0, 1.2, 3), yaw=180, pitch=0, roll=0, view=30)
        half = 4 * math.tan(math.radians(15)) * 21 / 9 + 0.02
        for size, larger in (("320 180", 1), ("420 180", 1), ("640 180", 640 / 420), ("960 180", 960 / 420)):
            with self.subTest(size=size):
                effects = before_camera("begin", begins={"seconds": 0, "from_there": (0, 0.2, 1)})
                far = effects.source(effects.material(nearer=0), meshes=(effects.box((-half, -0.1, 0), (half, 0.1, 0.01)),), drawn=AS_MESH, faces=WITH_NODE, size=1, tints={"colour": (0, 1, 0, 1)}, lasts=9)
                effects.begin(effects.effect("far", far, seconds=9, with_place=1, with_turn=1), "begin", 0, stays=("begin",), on_camera=1, from_there=(0, 0, 4))
                _, picture = self.after("press Ultimate\nwait 0.8\n", effects, size, character=in_a_shot((view,)))
                left, top, right, bottom = picture.box_of(is_green)
                self.assertEqual((left, right), (0, picture.width))
                metre = 90 / math.tan(math.radians(15))  # so many pixels are one, a metre before the camera
                self.assertAlmostEqual(bottom - top, 0.2 / 4 * metre * larger, delta=4)
                left, _, right, _ = picture.box_of(is_red)
                self.assertAlmostEqual(right - left, 0.4 * metre, delta=5)

    def test_looked_back_at_it_begins_and_ends_with_the_shot(self):
        """From before the key was pressed until after she left it, picture by picture and also between them, as slowly as it goes."""
        shot = "wait 0.5\npress Ultimate\n" + "wait 0.016667\n" * 12 + "press Town\n" + "wait 0.016667\n" * 6 + "press Pause\n"
        for how in (shot + "press Comma\nlook\n" * 22, shot + "press Comma\n" * 18 + "press Minus\n" * 3 + "press Pause\n" + "wait 0.03\nlook\n" * 90):
            film = self.film(how)
            through = [report["seen through"] == "the game's camera" for report, *_ in film]
            self.assertGreater(sum(through), 8)
            self.assertGreater(len(film) - sum(through), 5)
            for (report, names, red), is_shot in zip(film, through):
                self.assertEqual((names, red), (ALL, True) if is_shot else (set(), False), report["time"])


if __name__ == "__main__":
    unittest.main()
