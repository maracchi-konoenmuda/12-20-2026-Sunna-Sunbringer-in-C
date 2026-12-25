"""The tools by which a change is held against what was: try_faults.py, compare_dance.py and gently.py."""

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

import hidden_run
from hidden_run import ROOT
from test_forms import Dancers, small


def tool(name, *given):
    return subprocess.run([sys.executable, ROOT / "tools" / name, *given], capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="utf-8"))


class Faults(unittest.TestCase):
    """In a small project made up here: two words, and a test that reads the first of them."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="sunna tools ")
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)
        (self.folder / "src").mkdir()
        (self.folder / "tests").mkdir()
        (self.folder / "src/words.txt").write_bytes(b"one\r\ntwo\r\nthree\r\n")
        (self.folder / "tests/test_words.py").write_text("import unittest\nclass Words(unittest.TestCase):\n    def test_first(self): self.assertEqual(open('src/words.txt').readline(), 'one\\n')\n", encoding="utf-8")

    def tried(self, faults, name="first"):
        (self.folder / "faults.txt").write_text(faults, encoding="utf-8")
        return tool("try_faults.py", "--of", self.folder, self.folder / "faults.txt", name)

    def test_it_says_which_fault_no_test_notices(self):
        done = self.tried("= The first is wrong\nsrc/words.txt\n-one\n+eins\n\n= The first is missing\nsrc/words.txt\n-one\n-two\n\n= The second is wrong\nsrc/words.txt\n-two\n+zwei\n")
        self.assertEqual(done.stdout.splitlines(), ["noticed  The first is wrong  (test_first)", "noticed  The first is missing  (test_first)", "NOT NOTICED  The second is wrong", "2 of 3 faults are noticed."])
        self.assertEqual(done.returncode, 1)
        self.assertEqual((self.folder / "src/words.txt").read_bytes(), b"one\r\ntwo\r\nthree\r\n")
        self.assertEqual(self.tried("= The first is wrong\nsrc/words.txt\n-one\n+eins\n").returncode, 0)

    def test_what_proves_nothing_is_not_taken_for_noticed(self):
        fault = "= The first is wrong\nsrc/words.txt\n-one\n+eins\n"
        self.assertIn("no test ran", self.tried(fault, "nothing has this name").stderr)
        self.assertIn("not once", self.tried("= Of no line\nsrc/words.txt\n-on\n").stderr)
        self.assertIn("no file", self.tried("= Of no file\n").stderr)
        (self.folder / "src/words.txt").write_bytes(b"uno\none\n")
        done = self.tried(fault)
        self.assertIn("prove nothing", done.stderr)
        self.assertEqual(done.returncode, 1)


class Gently(unittest.TestCase):
    def test_it_ends_as_the_command_does_which_has_low_priority_and_not_all_processors(self):
        asks = ("import ctypes, os, sys; k = ctypes.WinDLL('kernel32'); k.GetCurrentProcess.restype = ctypes.c_void_p; a, b = ctypes.c_size_t(), ctypes.c_size_t(); "
                "k.GetProcessAffinityMask(ctypes.c_void_p(k.GetCurrentProcess()), ctypes.byref(a), ctypes.byref(b)); "
                "print(k.GetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess())), a.value.bit_count()); sys.exit(7)")
        done = tool("gently.py", sys.executable, "-c", asks)
        self.assertEqual((done.returncode, done.stdout.split()), (7, ["16384", str(min(6, os.cpu_count()))]))


    def test_it_finds_a_command_in_the_folder_one_is_in(self):
        with tempfile.TemporaryDirectory(prefix="sunna tools ") as folder:
            (pathlib.Path(folder) / "says.cmd").write_text("@echo %1\n@exit /b 3\n")
            done = subprocess.run([sys.executable, ROOT / "tools/gently.py", "says.cmd", "two words"], cwd=folder, capture_output=True, text=True, env=dict(os.environ, NoDefaultCurrentDirectoryInExePath="1"))
        self.assertEqual((done.returncode, done.stdout.strip()), (3, '"two words"'))


class CompareDances(Dancers):
    """Two checkouts, of which the later has the dance further on in the song and something in front of it."""
    RISES = [(0, 0.003 * i, 0) for i in range(301)]

    def checkout(self, called, song, rises):
        folder = self.folder / called
        characters = folder / "assets/characters"
        characters.mkdir(parents=True)
        (folder / "build").mkdir()
        shutil.copy(hidden_run.VIEWER, folder / "build")
        (characters / "Somebody.character").write_bytes(small("Somebody", 1.6))
        for name, form in self.dancers(rises, rate=60, goes_round=0).items():
            (characters / f"Somebody.{name.replace(' ', '-')}.form").write_bytes(form)
        (characters / "Somebody.together").write_text(self.TOGETHER + song, encoding="utf-8")
        return folder

    def test_only_what_is_the_same_at_the_same_time_of_the_song_is_the_same(self):
        before, same = self.checkout("before", "song 3 12\n", self.RISES), self.checkout("same", "song 3 20\n", self.RISES)
        later, other = self.checkout("later", "song 3.5 12\n", self.RISES), self.checkout("other", "song 3 12\n", [*self.RISES[:200], (0.01, 0.6, 0), *self.RISES[201:]])
        done = tool("compare_dance.py", "--of=Somebody", before, same)
        self.assertEqual((done.returncode, done.stderr, done.stdout.splitlines()[-1]), (0, "", "They are the same."))
        self.assertEqual(tool("compare_dance.py", "--of=Somebody", before, later).returncode, 1)
        there = 3 + 200 / 60
        done = tool("compare_dance.py", "--of=Somebody", before, other, f"{there:.6f}", f"{there + 1:.6f}", "0.5")
        self.assertEqual(done.returncode, 1)
        self.assertIn("0.0100 apart", done.stdout.splitlines()[0])
        self.assertIn("the same", done.stdout.splitlines()[1])


if __name__ == "__main__":
    unittest.main()
