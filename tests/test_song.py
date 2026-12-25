"""The song of the dance of three (src/song.c): it is heard where they are in it, and is still when it is to be. By a made-up sound card (made_up_card.c) and a made-up song."""

import shutil
import struct
import subprocess
import tempfile
import pathlib
import unittest

from hidden_run import ROOT

COMPILER = shutil.which("x86_64-w64-mingw32-clang")
RATE, LENGTH = 1000, 60  # samples a second, and seconds


@unittest.skipUnless(COMPILER, "the compiler is on the path only if build.cmd runs the tests")
class TheSong(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(prefix="sunna song ")
        cls.addClassCleanup(folder.cleanup)
        cls.folder = pathlib.Path(folder.name)
        cls.song = cls.folder / "assets/songs/Together_ReDreamingAngel.wav"
        cls.card = cls.folder / "build/made_up_card.exe"
        cls.song.parent.mkdir(parents=True)
        cls.card.parent.mkdir()
        subprocess.run([COMPILER, "-std=c23", "-O1", ROOT / "tests/made_up_card.c", "-o", cls.card], check=True)

    def setUp(self):
        self.write_song()

    def write_song(self, form=1):
        """Of silence. A form other than 1 is packed in some way."""
        sound = bytes(2 * RATE * LENGTH)
        self.song.write_bytes(struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + len(sound), b"WAVE", b"fmt ", 16, form, 1, RATE, 2 * RATE, 2, 16, b"data", len(sound)) + sound)

    def heard(self, late, *stretches):
        """Of each stretch (from where in the song, by which beginning, for so long) how often it was set, and how far off it was at the most and at last; None if nothing was heard at its end."""
        done = subprocess.run([self.card, str(late), *(str(x) for stretch in stretches for x in stretch)], capture_output=True, text=True, check=True)
        return [None if line == "nothing" else tuple(float(x) for x in line.split()) for line in done.stdout.splitlines()]

    def test_it_is_heard_from_wherever_they_begin_and_set_once(self):
        for late in (0.02, 0.1, 0.18):
            for begins in (0, 0.1, 23.4, 50):
                with self.subTest(late=late, begins=begins):
                    (often, most, _), = self.heard(late, (begins, 1, 8))
                    self.assertEqual(often, 1)
                    self.assertLess(most, 0.1)

    def test_begun_anew_near_by_it_does_not_run_ahead(self):
        """On to the next part just before it would have come by itself, or back by as little."""
        for leap in (0.05, 0.15, 0.4, -0.15, -0.4, 20):
            with self.subTest(leap=leap):
                _, (often, most, _) = self.heard(0.1, (10, 1, 5), (15 + leap, 2, 5))
                self.assertEqual(often, 1)
                self.assertLess(most, 0.03)

    def test_a_card_that_is_very_late_is_made_up_for(self):
        (_, _, last), (often, most, _) = self.heard(0.4, (0, 1, 8), (30, 2, 5))
        self.assertLess(last, 0.1)
        self.assertEqual(often, 1)
        self.assertLess(most, 0.1, "it is known by then how late it is")

    def test_it_is_still_when_it_is_to_be_and_goes_on_from_where_they_are_then(self):
        _, still, (often, most, _) = self.heard(0.1, (10, 1, 5), (-1, 1, 3), (15, 1, 5))
        self.assertIsNone(still)
        self.assertEqual(often, 1)
        self.assertLess(most, 0.03)

    def test_after_its_end_and_without_it_nothing_is_heard(self):
        """Nor if it is no sound that can be played as it is: that would be noise."""
        self.assertEqual(self.heard(0.1, (LENGTH - 2, 1, 4), (LENGTH + 5, 2, 1)), [None, None])
        self.write_song(form=85)
        self.assertEqual(self.heard(0.1, (0, 1, 4)), [None])
        self.song.unlink()
        self.assertEqual(self.heard(0.1, (0, 1, 4)), [None])
        self.song.write_bytes(b"RIFF    WAVEno song")
        self.assertEqual(self.heard(0.1, (0, 1, 4)), [None])


if __name__ == "__main__":
    unittest.main()
