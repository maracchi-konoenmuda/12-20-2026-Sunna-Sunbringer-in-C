"""The viewer's real window, opened for a script and never shown."""

import ctypes
import re
import subprocess
import time
import unittest
from ctypes import wintypes

from hidden_run import VIEWER, HiddenRun


def windows_seen_of(process_id):
    """The windows of a process that can be seen, and whether it has the focus, as Windows itself says."""
    user = ctypes.WinDLL("user32")
    user.GetForegroundWindow.restype = wintypes.HWND
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.IsWindowVisible.argtypes = [wintypes.HWND]

    def is_its_own(window):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(window, ctypes.byref(owner))
        return owner.value == process_id

    seen = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def look(window, _):
        if user.IsWindowVisible(window) and is_its_own(window):
            seen.append(window)
        return True

    user.EnumWindows(look, 0)
    return seen, is_its_own(user.GetForegroundWindow())


class RealWindow(HiddenRun):
    def late(self, report):
        """How many pictures came late, of how many, and the longest in milliseconds."""
        count, of, longest = re.fullmatch(r"(\d+) of (\d+), longest (\S+) ms", self.report(report)["pictures late"]).groups()
        return int(count), int(of), float(longest)

    def do_in_window(self, script, **more):
        done = self.run_viewer(script, "--window", **more)
        self.assertEqual((done.returncode, done.stderr), (0, ""))

    def assert_window(self, report, size, fills_screen):
        """What Windows says of the window, and that the picture is of its size."""
        now = self.report(report)
        self.assertEqual((now["window fills its screen"], now["window shown"]), (fills_screen, "no"), report)
        self.assertEqual(now["window size"], now["picture size"], report)
        if size:
            self.assertEqual(now["window size"], size, report)

    def test_it_is_resized(self):
        self.do_in_window("report begin.txt\nresize 640 480\nreport small.txt\nresize 8192 8192\nreport large.txt\n")
        self.assert_window("begin.txt", "1280 x 720", "no")
        self.assert_window("small.txt", "640 x 480", "no")
        self.assert_window("large.txt", "8192 x 8192", "no")

    def test_a_size_the_window_does_not_take_is_refused(self):
        done = self.run_viewer("resize 100 100\nreport done.txt\n", "--window")
        self.assertEqual(done.returncode, 1)
        self.assertIn("100 x 100", done.stderr)
        self.assertFalse((self.folder / "done.txt").exists())

    def test_it_goes_full_screen_and_back_to_its_old_size(self):
        self.do_in_window("resize 640 480\nreport before.txt\npress F11\nreport full.txt\npress F11\nreport back.txt\n"
                          "press F11\npress Escape\nreport left.txt\n")
        self.assert_window("full.txt", None, "yes")
        self.assert_window("back.txt", "640 x 480", "no")
        self.assert_window("left.txt", "640 x 480", "no")
        places = [self.report(name)["window place"] for name in ("before.txt", "back.txt", "left.txt")]
        self.assertEqual(places[1:], places[:1] * 2, "it came back somewhere else")

    def test_a_key_sent_to_it_reaches_the_viewer(self):
        """By the numbers Windows documents for the keys: 0x7A is F11, 0x1B is Escape."""
        self.do_in_window("report before.txt\nsend 0x7A\nreport after.txt\nsend 0x1B\nreport last.txt\n")
        asked = [self.report(name)["full screen"] for name in ("before.txt", "after.txt", "last.txt")]
        self.assertEqual(asked, ["no", "yes", "no"])

    def test_pictures_that_come_late_are_counted_and_told_in_its_title(self):
        """By the clock, on the processor alone: so large a picture takes far longer there than the screen waits for it."""
        self.do_in_window("resize 3840 2160\nreport before.txt\nplay 3\nreport after.txt\n")
        self.assertEqual(self.late("before.txt"), (0, 0, 0))
        self.assertNotIn("late", self.report("before.txt")["window title"])
        count, of, longest = self.late("after.txt")
        self.assertGreater(count, 0)  # how many there are goes by the machine: with one or two processors, four pictures in all were seen
        self.assertLess(count, of)  # there is nothing the first could be late after
        self.assertGreater(longest, 25)
        self.assertRegex(self.report("after.txt")["window title"], rf"{count} of {of} pictures came late")

    def test_by_the_clock_as_much_time_passes_for_them_as_for_the_owner(self):
        self.do_in_window("resize 640 480\nwait 5\nplay 0.5\nreport after.txt\n")
        passed, slowest = float(self.report("after.txt")["time"].split()[0]), self.late("after.txt")[2] / 1000
        self.assertGreaterEqual(passed, 5.5)
        self.assertLess(passed, 5.6 + slowest)  # it ends with a picture, and on a busy machine one takes seconds

    def test_its_picture_is_that_of_a_run_without_it(self):
        """So a scaled screen has no part in it either, as the letters of the notice would show."""
        script = "resize 640 480\nwait 0.5\npicture {0}.png\n"
        self.do_in_window(script.format("with"), game_data=False)
        self.do(script.format("without"), game_data=False)
        self.assertEqual(*((self.folder / name).read_bytes() for name in ("with.png", "without.png")))

    def test_time_passes_only_as_the_script_says(self):
        self.do_in_window("wait 1.5\nresize 640 480\npress F11\nreport report.txt\n")
        self.assertEqual(self.report("report.txt")["time"], "1.500 s")

    def test_nothing_is_seen_of_it(self):
        (self.folder / "long.txt").write_text("press F11\npress F11\nresize 640 480\nresize 900 600\n" * 30)
        running = subprocess.Popen([VIEWER, "--script", "long.txt", "--window", "--processor", "--assets", "none"],
                                   cwd=self.folder)
        self.addCleanup(running.wait)
        self.addCleanup(running.kill)
        ends = time.monotonic() + 180  # with few processors, as on GitHub, it takes over a minute
        looked = 0
        while running.poll() is None:
            self.assertLess(time.monotonic(), ends, "it hangs")
            self.assertEqual(windows_seen_of(running.pid), ([], False))
            looked += 1
            time.sleep(0.02)  # looking without a pause takes a processor away from it
        self.assertEqual(running.returncode, 0)
        self.assertGreater(looked, 10)


class ResizingFullScreen(HiddenRun):
    def test_is_refused_with_and_without_a_window(self):
        for options in ([], ["--window"]):
            with self.subTest(options=options):
                done = self.run_viewer("press F11\nresize 640 480\n", *options)
                self.assertEqual(done.returncode, 1)
                self.assertIn("full screen", done.stderr)


if __name__ == "__main__":
    unittest.main()
