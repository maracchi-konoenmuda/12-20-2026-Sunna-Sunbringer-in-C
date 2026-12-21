"""What the owner is told when there is no game data to show."""

import re
import unittest

import made_up
from hidden_run import ROOT, HiddenRun


class VersionOfTheData(unittest.TestCase):
    def test_all_who_write_and_read_a_character_have_the_same(self):
        """The viewer reads what the extraction writes, and what the tests make up."""
        def number(name, before):
            return int(re.search(before + r" = (\d+)", (ROOT / name).read_text(encoding="utf-8")).group(1))
        read = number("src/character.h", "CHARACTER_VERSION")
        self.assertEqual(number("tools/extract_character/Program.cs", "const uint Version"), read)
        self.assertEqual(made_up.VERSION, read)


class MissingGameData(HiddenRun):
    def test_the_report_says_what_is_missing_and_how_to_get_it(self):
        self.do("report report.txt\n", game_data=False)
        report = self.report("report.txt")
        self.assertEqual(report["game data"], "missing")
        for word in ("*.character", str(self.folder / "without data" / "characters"), "Zenless Zone Zero", "README.md"):
            self.assertIn(word, report["told"])

    def test_the_readme_has_what_the_message_sends_to(self):
        self.assertIn("\n## Game data\n", (ROOT / "README.md").read_text(encoding="utf-8"))

    def test_it_is_written_on_the_stage_for_the_owner_to_read(self):
        """At every size of the window: dark letters, with some of the stage left free all round."""
        for width, height in ((640, 480), (480, 360), (900, 400)):
            with self.subTest(width=width, height=height):
                self.do(f"resize {width} {height}\npicture told.png\n", game_data=False)
                left, top, right, bottom = self.picture("told.png").box_of(lambda *colour: max(colour) < 150)
                self.assertGreater(right - left, width // 3)
                self.assertGreater(bottom - top, 60)
                self.assertGreater(min(left, top, width - right, height - bottom), 10)

    def test_with_game_data_nothing_is_in_the_way(self):
        self.do("resize 640 480\npicture stage.png\nreport report.txt\n")
        self.assertIsNone(self.picture("stage.png").box_of(lambda *colour: max(colour) < 150))
        report = self.report("report.txt")
        self.assertEqual(report["game data"], "found")
        self.assertNotIn("told", report)

    def test_a_folder_that_is_not_there_is_no_different(self):
        self.do("report report.txt\n", game_data=False)
        (self.folder / "without data" / "characters").rmdir()
        (self.folder / "without data").rmdir()
        done = self.run_viewer("report report.txt\n", "--assets", "nowhere at all")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual(self.report("report.txt")["game data"], "missing")


if __name__ == "__main__":
    unittest.main()
