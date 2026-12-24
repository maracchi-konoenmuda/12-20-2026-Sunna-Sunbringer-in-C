"""The stage she stands on: shadows, what glows, and the choice of two stages.

How dark or bright any of it is has been set by eye, so nothing here asks for its colour: each test holds one picture against another."""

import math
import struct
import unittest

import made_up
from made_up import DRAWN, box, character, material, part, plain, stuff, texture
from test_character import RED, OnStage
from test_drawn_look import DULL, EVEN, ball, made_of

SIZE = (320, 240)


def light(value):
    return ((value / 255 + 0.055) / 1.055) ** 2.4


class OnTheGround(OnStage):
    """A red post, and what is different on the ground about it from when nobody is there."""

    FROM_ABOVE = "drag 0 60\n"

    def post(self, above=0.0, script=FROM_ABOVE):
        body = character(textures=[plain(*RED, 255)], parts=[part("post", *box((-0.1, above, -0.1), (0.1, above + 0.8, 0.1)))])
        return self.see(body, script, SIZE)

    def darkened(self, seen, script=FROM_ABOVE):
        """Where the ground is darker, and by how much."""
        empty = self.see(made_up.speck(), script, SIZE)
        return {(x, y): sum(empty.pixel(x, y)) - sum(seen.pixel(x, y)) for y in range(SIZE[1]) for x in range(SIZE[0])
                if all(seen.pixel(*near)[1] > 80 for near in ((x, y), (max(x - 2, 0), y), (min(x + 2, SIZE[0] - 1), y), (x, max(y - 2, 0)))) and sum(empty.pixel(x, y)) - sum(seen.pixel(x, y)) > 6}

    def test_her_shadow_is_bright_tinted_and_soft(self):
        seen = self.post()
        shadow = self.darkened(seen)
        self.assertGreater(len(shadow), 400)
        for place in shadow:
            colour = seen.pixel(*place)
            self.assertGreater(max(colour), 170, f"dark at {place}: {colour}")
            if shadow[place] > 40:
                self.assertGreater(max(colour) - min(colour), 8, f"grey at {place}: {colour}")
        for (x, y), amount in shadow.items():
            if (x + 1, y) in shadow and abs(shadow[x + 1, y] - amount) > 40:
                self.fail(f"a hard edge at {x}, {y}")

    def test_it_falls_to_the_side_away_from_the_light(self):
        """The light comes from before her and from her right, which is on the left as seen from the front."""
        shadow = self.darkened(self.post())
        far = [x for (x, y), amount in shadow.items() if abs(x - 160) > 20]
        self.assertGreater(sum(x > 160 for x in far), 5 * sum(x < 160 for x in far) + 20)

    def test_it_holds_her_to_the_ground(self):
        """The ground before her, where the light falls, is darkened at her feet; not when she is in the air."""
        def before(seen):
            foot = max(y for y in range(SIZE[1]) if seen.pixel(160, y)[1] < 80) if seen else 0
            return max((amount for (x, y), amount in self.darkened(seen).items() if abs(x - 160) < 8 and foot < y < foot + 8), default=0)

        standing, floating = before(self.post()), before(self.post(above=0.4))
        self.assertGreater(standing, 60)
        self.assertLess(floating, standing / 3)


class OnHerself(OnStage):
    def test_what_is_before_her_casts_a_shadow_on_her_in_the_hue_of_her_own(self):
        """A plate before a wall, both facing the camera."""
        wall = part("wall", *box((-0.6, 0.2, -0.6), (0.6, 1.4, -0.5)))
        plate = part("plate", *box((-0.1, 0.9, 0.1), (0.3, 1.3, 0.12)), sections=[(0, 36, 1)])
        shade = (1, 0.55, 0.75)
        drawn = material(0, look=DRAWN, normals=1, made_of=2, finish=3, line_width=0, stuffs=[stuff(shade, shadow=shade)] * 5)
        textures = [plain(220, 220, 220, 255), EVEN, made_of(shine=0), DULL, plain(*RED, 255)]
        seen = [self.see(character(textures=textures, materials=[drawn, material(4)], parts=parts), "", SIZE)
                for parts in ([wall], [wall, plate])]
        # The light comes from as far aside and above as 0.63 of the way it goes back: so the shadow lies 0.38 m to the right of the plate and below it.
        lit, shadowed, beside = seen[0].pixel(184, 130), seen[1].pixel(184, 130), seen[1].pixel(130, 130)
        self.assertLess(max(lit) - min(lit), 12)
        self.assertGreater(shadowed[0] - shadowed[1], 25, f"no shadow in its hue: {shadowed}, lit it is {lit}")
        self.assertGreater(shadowed[0], 180, "it is dark")
        self.assertLess(max(abs(a - b) for a, b in zip(beside, seen[0].pixel(130, 130))), 4, "there is shadow on the other side too")


class Glow(OnStage):
    """A ball before a black wall, on which every bit of light is seen."""

    def wall(self, **more):
        textures = [plain(255, 255, 255, 255), EVEN, made_of(shine=0), plain(255, 64, 255, 255, form=made_up.RGBA8), plain(0, 0, 0, 255)]
        body = character(textures=textures, materials=[material(0, **{"normals": 1, "made_of": 2, "finish": 3, **more}), material(4)],
                         parts=[part("ball", *ball(radius=0.2)),
                                part("wall", *box((-1.5, 0, -0.4), (1.5, 1.8, -0.3)), sections=[(0, 36, 1)])])
        seen = self.see(body, "", SIZE)
        return [seen.pixel(x, 120)[1] for x in (160 - 24, 160 - 34, 160 - 80)]  # the ball is 18 pixels either way

    def test_what_shines_by_itself_glows_about_it_and_less_so_further_off(self):
        near, further, far = self.wall(look=DRAWN, glows=1, stuffs=[stuff(glow=(6, 6, 6))] * 5)
        self.assertGreater(near, further)
        self.assertGreater(further, far)
        self.assertTrue(20 < near < 110, near)

    def test_what_is_only_bright_does_not(self):
        """Her face is drawn as it is painted, and the stage is bright throughout: were they to glow, all would be washed out."""
        self.assertLess(max(self.wall()), 8)


    def test_it_can_be_left_out(self):
        script = "resize 320 240\npress B\npicture seen.png\n"
        bright = made_up.stage(texture((bytes([40, 0, 0, 255]) * 8 + bytes([255, 255, 255, 0]) * 8) * 16, 16, 16))
        pixels = []
        for options in ((), ("--without-glow",)):
            done = self.run_viewer(script, *options, stage=bright)
            self.assertEqual((done.returncode, done.stderr), (0, ""))
            pixels.append(self.picture("seen.png").pixel(120, 10))
        self.assertGreater(pixels[0][1], 3)
        self.assertEqual(pixels[1], (40, 0, 0))


class TwoStages(OnStage):
    CORNERS = bytes([255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 0, 255])  # red and green above, blue and yellow below

    def background(self):
        rows = [self.CORNERS[:4] * 8 + self.CORNERS[4:8] * 8] * 8 + [self.CORNERS[8:12] * 8 + self.CORNERS[12:] * 8] * 8
        return made_up.stage(texture(b"".join(rows), 16, 16))

    def test_the_key_goes_from_one_to_the_other_and_back(self):
        self.do("report 0.txt\npicture 0.png\npress B\nreport 1.txt\npicture 1.png\npress B\nreport 2.txt\npicture 2.png\n", stage=self.background())
        self.assertEqual([self.report(f"{i}.txt")["stage"] for i in range(3)], ["dream world", "ultimate background", "dream world"])
        self.assertEqual(self.report("0.txt")["ultimate background"], "found")
        pictures = [self.picture(f"{i}.png").rows for i in range(3)]
        self.assertEqual(pictures[0], pictures[2])
        self.assertNotEqual(pictures[0], pictures[1])

    def test_the_key_reaches_it_in_the_real_window(self):
        """0x42 is the number Windows documents for the key B."""
        done = self.run_viewer("send 0x42\nreport seen.txt\n", "--window", stage=self.background())
        self.assertEqual((done.returncode, self.report("seen.txt")["stage"]), (0, "ultimate background"))

    def test_the_ultimates_background_fills_the_view_the_right_way_up_wherever_the_camera_is(self):
        """In windows of any shape, and from behind her and near the ground as well. Its middle stays in the middle."""
        for size in ((320, 240), (500, 120), (120, 300)):
            for script in ("", "drag 200 -40\n", "drag right 0 -100\nscroll 3\n"):
                with self.subTest(size=size, script=script):
                    self.do(f"resize {size[0]} {size[1]}\npress B\n{script}picture seen.png\n", stage=self.background())
                    seen, (width, height) = self.picture("seen.png"), size
                    self.assertEqual([seen.pixel(x, 2) for x in (2, width // 3, 2 * width // 3, width - 3)], [(255, 0, 0)] * 2 + [(0, 255, 0)] * 2)

    def test_the_ultimates_background_keeps_its_shape(self):
        """A green square in its middle is one in the picture, too. The ground covers what of it lies below."""
        rows = [bytes([0, 0, 0, 255]) * 16] * 6 + [bytes([0, 0, 0, 255] * 6 + [0, 255, 0, 255] * 4 + [0, 0, 0, 255] * 6)] * 4 + [bytes([0, 0, 0, 255]) * 16] * 6
        for size in ((320, 240), (500, 120), (120, 300)):
            with self.subTest(size=size):
                self.do(f"resize {size[0]} {size[1]}\npress B\ndrag 0 -300\npicture seen.png\n", stage=made_up.stage(texture(b"".join(rows), 16, 16)))
                left, top, right, _ = self.picture("seen.png").box_of(lambda red, green, blue: green > 188 and red < 40)
                across = min(max(size) / 4, size[0])
                self.assertAlmostEqual(right - left, across, delta=max(size) / 30)
                self.assertAlmostEqual(size[1] / 2 - top, min(max(size) / 8, size[1] / 2), delta=max(size) / 30)

    def test_she_stands_on_a_ground_there_too(self):
        feet = part("feet", *box((-0.1, 0, -0.1), (0.1, 0.5, 0.1)))
        body = character(textures=[plain(*RED, 255)], parts=[feet])
        grey = made_up.stage(texture(bytes([90, 60, 70, 255]) * 16, 4, 4))
        self.do("resize 320 240\npress B\npicture with.png\n", character=body, stage=grey)
        self.do("resize 320 240\npress B\npicture without.png\n", stage=grey)
        seen, empty = self.picture("with.png"), self.picture("without.png")
        below = max(y for y in range(240) if seen.pixel(160, y) == RED) + 2
        self.assertGreater(sum(empty.pixel(160, below)), sum(empty.pixel(160, 5)) + 60, "there is no ground")
        self.assertLess(sum(seen.pixel(160, below)), sum(empty.pixel(160, below)) - 30, "she casts no shadow on it")

    def test_without_it_there_is_only_the_plain_one(self):
        self.do("press B\nreport seen.txt\n")
        report = self.report("seen.txt")
        self.assertEqual((report["stage"], report["ultimate background"]), ("dream world", "missing"))

    def test_one_that_is_not_whole_is_refused_and_she_is_there_all_the_same(self):
        good = self.background()
        size_wrong = made_up.name("x") + struct.pack("<5I", made_up.RGBA8_SRGB, 4, 4, 1, 60) + bytes(60)
        for what, damaged in {"cut off": good[:-9], "its checksum": good[:-1] + b"\x01", "version": made_up.stage(b"", 9), "more in it": good + b"x",
                              "not a stage": made_up.speck(), "no picture": made_up.stage(b"short"), "no picture ": made_up.stage(size_wrong), "no size": made_up.stage(texture(bytes(4), 1, 1), high=0), "no size ": made_up.stage(texture(bytes(4), 1, 1), high=math.nan),
                              "not a stage's": b""}.items():
            with self.subTest(what=what):
                self.do("press B\npicture seen.png\nreport seen.txt\n", stage=damaged)
                report = self.report("seen.txt")
                self.assertRegex(report["ultimate background"], f"refused: .*{what.strip()}")
                self.assertEqual((report["stage"], report["character"]), ("dream world", "Somebody"))

    def test_the_owner_is_told_on_a_card_why_one_is_refused_for_a_while(self):
        script = "resize 640 480\nwait 1\npicture {0}.png\nreport {0}.txt\nwait 60\npicture {0} later.png\nreport {0} later.txt\n"
        self.do(script.format("bad"), stage=self.background()[:-9])
        self.do(script.format("missing"))
        told = self.report("bad.txt")["card"]
        for words in ("somebody.stage", "cut off", "README.md"):
            self.assertIn(words, told)
        for name in ("missing", "bad later"):
            self.assertNotIn("card", self.report(f"{name}.txt"))
        self.do("resize 640 480\nwait 60\npress B\nreport asked.txt\n", stage=self.background()[:-9])
        self.assertEqual(self.report("asked.txt")["card"], told, "who asks for it is not told again")
        dark = [self.picture(f"{name}.png").box_of(lambda *colour: max(colour) < 150) for name in ("bad", "missing", "bad later")]
        self.assertIsNotNone(dark[0])
        self.assertEqual(dark[1:], [None, None])


if __name__ == "__main__":
    unittest.main()
