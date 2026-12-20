"""What the viewer gives back when it is run hidden, with a script of what the owner does."""

import unittest

from hidden_run import HiddenRun


class PictureAndReport(HiddenRun):
    def test_the_stage_is_bright(self):
        self.do("resize 320 180\npicture stage.png\n")
        stage = self.picture("stage.png")
        self.assertEqual((stage.width, stage.height), (320, 180))
        pixels = [stage.pixel(x, y) for y in range(180) for x in range(320)]
        self.assertGreater(min(max(p) for p in pixels), 230, "something on the stage is dull")
        self.assertGreater(len(set(pixels)), 50, "there is nothing to see")

    def test_the_ground_passes_into_the_distance_without_a_line(self):
        self.do("picture stage.png\n")
        stage = self.picture("stage.png")
        for x in (10, 640, 1200):
            column = [stage.pixel(x, y) for y in range(450)]  # all that is above the ring
            steps = [max(abs(a - b) for a, b in zip(one, next_)) for one, next_ in zip(column, column[1:])]
            self.assertLessEqual(max(steps), 3, f"a line at {x}, {steps.index(max(steps))}")

    def test_a_report_says_what_is_so_at_its_moment(self):
        self.do("resize 320 180\nwait 1.5\nreport early.txt\nwait 0.25\nresize 400 300\nreport late.txt\n")
        early, late = self.report("early.txt"), self.report("late.txt")
        self.assertEqual((early["time"], early["picture size"]), ("1.500 s", "320 x 180"))
        self.assertEqual((late["time"], late["picture size"]), ("1.750 s", "400 x 300"))

    def test_a_picture_is_of_its_moment(self):
        self.do("resize 320 180\npicture before.png\nresize 200 180\npicture after.png\n")
        self.assertEqual(self.picture("before.png").width, 320)
        self.assertEqual(self.picture("after.png").width, 200)

    def test_the_same_script_gives_the_same_twice(self):
        script = "resize 640 360\nwait 0.7\npress F11\nwait 0.1\npicture {0}.png\nreport {0}.txt\n"
        self.do(script.format("once"), game_data=False)
        self.do(script.format("again"), game_data=False)
        for kind in ("png", "txt"):
            once, again = ((self.folder / f"{name}.{kind}").read_bytes() for name in ("once", "again"))
            self.assertEqual(once, again)

    def test_it_draws_on_the_processor_alone(self):
        self.do("report report.txt\n")
        self.assertEqual(self.report("report.txt")["drawn by"], "the processor")

    def test_names_may_hold_blanks_and_any_letters(self):
        self.do("# a comment, and an empty line\n\nresize 64 64\npicture Sunna 琉音 ü.png\n")
        self.assertEqual(self.picture("Sunna 琉音 ü.png").width, 64)


class SizeAndFullScreen(HiddenRun):
    """What the owner sees at each size. The window itself is tried in test_window.py."""

    @staticmethod
    def is_ring(red, green, blue):
        """The pink ring on the ground: the only thing on the stage of so deep a colour."""
        return red - green > 40

    def ring(self, width, height):
        self.do(f"resize {width} {height}\npicture ring.png\n")
        left, top, right, bottom = self.picture("ring.png").box_of(self.is_ring)
        self.assertAlmostEqual((left + right) / 2, width / 2, delta=1, msg="the ring is not in the middle")
        return right - left, bottom - top

    def test_resizing_does_not_stretch_the_picture(self):
        across, deep = self.ring(400, 240)
        self.assertGreater(across, 100)
        for size, larger in (((640, 240), 1), ((300, 240), 1), ((480, 480), 2)):
            with self.subTest(size=size):
                now_across, now_deep = self.ring(*size)
                self.assertAlmostEqual(now_across, across * larger, delta=2)
                self.assertAlmostEqual(now_deep, deep * larger, delta=2)

    def test_full_screen_and_back(self):
        self.do(
            "resize 640 360\npress F11\nreport full.txt\npress F11\nreport back.txt\n"
            "press F11\npress Escape\nreport left.txt\npress Escape\nreport still.txt\n"
        )
        full = self.report("full.txt")
        self.assertEqual((full["full screen"], full["picture size"]), ("yes", "1920 x 1080"))
        for name in ("back.txt", "left.txt", "still.txt"):
            now = self.report(name)
            self.assertEqual((now["full screen"], now["picture size"]), ("no", "640 x 360"), name)


class Refusals(HiddenRun):
    def refused(self, script, *because):
        done = self.run_viewer(script)
        self.assertEqual(done.returncode, 1, done.stderr)
        for word in because:
            self.assertIn(word, done.stderr)

    def test_a_line_it_does_not_understand_is_named_and_nothing_is_done(self):
        for wrong in ("dance", "press Nothing", "wait", "wait -1", "wait nan", "wait 1 2", "resize 0 100",
                      "resize 100", "resize 99999 100", "picture", "report", "send", "send F11", "send 0", "send 0x7A 1", "send 256"):
            with self.subTest(wrong=wrong):
                self.refused(f"report done.txt\n{wrong}\n", "line 2", wrong)
                self.assertFalse((self.folder / "done.txt").exists())

    def test_a_picture_or_report_that_cannot_be_saved(self):
        self.refused("picture nowhere/stage.png\n", "nowhere/stage.png")
        self.refused("report nowhere/report.txt\n", "nowhere/report.txt")

    def test_a_key_code_without_a_window_to_send_it_to(self):
        self.refused("send 0x7A\n", "--window")

    def test_an_option_it_does_not_know(self):
        self.assertIn("--sing", self.run_viewer("", "--sing").stderr)


if __name__ == "__main__":
    unittest.main()
