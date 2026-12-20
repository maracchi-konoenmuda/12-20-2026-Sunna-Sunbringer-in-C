"""Driving together with pausing, slowing down and looking back (src/replay.h), with the made-up character of test_driving.py."""

import math
import unittest

from test_driving import Driving

PICTURES = "wait 0.02\n"  # 50 a second


class DrivingInTime(Driving):
    def same(self, one, other):
        """Whether she is the same in two reports: where, in what, and every bone of her."""
        for line in one:
            if line.startswith(("bone ", "part ", "clip", "moment", "place", "facing", "driven", "marks", "their time")):
                self.assertEqual(one[line], other[line], line)

    def test_looked_back_at_she_is_where_she_was_with_her_marks_as_they_were(self):
        for before in (3, 10, 60, 80):  # setting off while the marks come, on her way, stopping, and as they go
            script = "wait 0.02\nhold D\n" + "".join("let go D\n" * (i == 50) + PICTURES + f"report {i}.txt\n" * (i == before) for i in range(200))
            now = self.after(script + "press Space\n" + "press Comma\n" * (199 - before))
            then = self.report(f"{before}.txt")
            self.assertEqual(now["seen"], "paused, looking back")
            self.same(then, now)
            self.assertGreater(float(then["marks on the ground"]), 0)

    def test_the_camera_and_the_ring_go_back_to_her(self):
        script = "hold D\n" + PICTURES * 100 + "let go D\n" + PICTURES * 120 + "press Space\n" + "press Comma\n" * 150 + PICTURES * 50 + "picture then.png\n"
        then = self.after(script)
        self.assertLess(math.dist(self.looks_at(then), self.place(then)), 0.002)
        self.assertGreater(math.dist(self.place(then), self.place(self.after(script + "press End\n"))), 1)
        on_ring = [self.picture("then.png").pixel(x, y) for x, y in ((240, 338), (84, 297), (395, 297))]  # as the one she stands on at first
        for red, green, _ in on_ring:
            self.assertGreater(red - green, 25)

    def test_the_marks_are_seen_again_though_she_has_stopped(self):
        script = "drag 0 170\nscroll -3\nhold D\n" + PICTURES * 100 + "let go D\n" + PICTURES * 120
        for back, seen in ((0, False), (150, True)):
            self.after(script + "press Space\n" + "press Comma\n" * back + "wait 1\npicture now.png\n")
            picture = self.picture("now.png")
            marks = sum(picture.pixel(x, y)[0] < 205 and picture.pixel(x, y)[1] < 182 for y in range(250, 355) for x in range(480))
            self.assertEqual(marks > 15, seen, marks)

    def test_going_live_she_is_driven_on_without_a_jump(self):
        driving = "hold D\n" + PICTURES * 75
        left = self.after(driving)
        live = self.after(driving + "press Space\n" + "press Comma\n" * 40 + "wait 3\npress End\n")
        self.same(left, live)
        self.assertEqual((live["seen"], live["driven"]), ("live", "yes"))
        on = self.after(driving + "press Space\n" + "press Comma\n" * 40 + "wait 3\npress End\n" + PICTURES)
        self.assertAlmostEqual(math.dist(self.place(left), self.place(on)), 4 * 0.02, delta=0.002)
        self.assertEqual(self.place(on), self.place(self.after(driving + PICTURES)))

    def test_slowed_down_she_goes_the_same_way_in_more_time(self):
        usual = self.after("hold S\n" + PICTURES * 60)
        slow = self.after("press Minus\nhold S\n" + PICTURES * 120)
        self.assertEqual((usual["their time"], usual["clip"]), (slow["their time"], slow["clip"]))
        self.assertLess(math.dist(self.place(usual), self.place(slow)), 0.002)
        further = self.after("press Minus\nhold S\n" + PICTURES * 170)
        self.assertAlmostEqual(math.dist(self.place(slow), self.place(further)), 2, delta=0.02)  # in a second

    def test_paused_she_stays_though_the_key_is_held(self):
        driving = "hold D\n" + PICTURES * 75 + "press Space\n"
        paused, later = self.after(driving), self.after(driving + "wait 2\n")
        self.same(paused, later)
        self.assertEqual(later["seen"], "paused, live")
        stopped = self.after(driving + "wait 1\nlet go D\nwait 1\npress End\nwait 3\n")  # it went up meanwhile: so she stops
        self.assertEqual((stopped["driven"], stopped["clip"]), ("no", "stand"))

    def test_stepped_on_she_does_what_the_keys_and_the_camera_ask_by_then(self):
        """Just as she would have, had she not been paused."""
        steps = 90
        for change in ("let go D\n", "let go D\nhold Shift\n", "look 1800 0\n", "look 3600 0\nlook -900 0\n"):
            with self.subTest(change=change):
                driving = "press Tab\nhold D\n" + PICTURES * 75
                live = self.after(driving + change + "wait 0.016666\n" * steps)
                stepped = self.after(driving + "press Space\nwait 1\n" + change + "press Period\n" * steps)
                self.assertEqual(stepped["seen"], "paused, live")
                self.same(live, stepped)

    def test_a_key_for_driving_goes_live(self):
        for paused in ("press Space\nwait 1\n", "press Space\n" + "press Comma\n" * 20):
            script = PICTURES * 40 + paused + "hold D\nwait 1.5\n"
            report = self.after(script)
            self.assertEqual((report["seen"], report["clip"], report["driven"]), ("live", "run", "yes"))
        self.assertEqual(self.after(PICTURES * 40 + "press Space\nhold Shift\nwait 1\n")["seen"], "paused, live")


if __name__ == "__main__":
    unittest.main()
