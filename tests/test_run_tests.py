"""What runs the tests (tools/run_tests.py), over small tests made up here: a failure is never taken for a success."""

import pathlib
import subprocess
import sys
import tempfile
import unittest

RUNNER = pathlib.Path(__file__).resolve().parent.parent / "tools" / "run_tests.py"

PASSES = """
import unittest
class Passes(unittest.TestCase):
    def test_one(self): pass
    def test_two(self): pass
    @unittest.skip("there is nothing to see")
    def test_three(self): pass
"""
FAILS = """
import unittest
class Fails(unittest.TestCase):
    def test_wrong(self): self.assertEqual(1, 2)
    def test_right(self): pass
"""
PREPARES = """
import os, unittest
class Prepares(unittest.TestCase):
    seen = []
    @classmethod
    def setUpClass(cls): cls.seen.append(os.getpid())
    def test_a(self): self.assertEqual(self.seen, [os.getpid()])
    def test_b(self): self.assertEqual(self.seen, [os.getpid()])
"""


class RunTests(unittest.TestCase):
    def run_tests(self, *names, **files):
        with tempfile.TemporaryDirectory(prefix="sunna tests ") as folder:
            for name, text in files.items():
                (pathlib.Path(folder) / f"test_{name}.py").write_text(text, encoding="utf-8")
            done = subprocess.run([sys.executable, RUNNER, "--in", folder, *names], capture_output=True, text=True, timeout=60)
            return done.returncode, done.stdout + done.stderr

    def test_all_that_pass_are_a_success_and_what_is_skipped_is_told(self):
        ended, said = self.run_tests(passes=PASSES)
        self.assertEqual(ended, 0, said)
        self.assertIn("Ran 3 tests", said)
        self.assertIn("Skipped 1: there is nothing to see", said)

    def test_one_that_fails_among_others_is_a_failure_and_is_named(self):
        ended, said = self.run_tests(passes=PASSES, fails=FAILS)
        self.assertEqual(ended, 1, said)
        self.assertIn("FAILED:\n    test_fails.Fails.test_wrong", said)
        self.assertIn("1 != 2", said)
        self.assertIn("Ran 5 tests", said)

    def test_a_file_that_cannot_be_read_is_a_failure(self):
        ended, said = self.run_tests(passes=PASSES, broken="import nothing_of_that_name\n")
        self.assertEqual(ended, 1, said)
        self.assertIn("nothing_of_that_name", said)

    def test_a_process_that_dies_is_a_failure(self):
        ended, said = self.run_tests(dies=PASSES.replace("def test_one(self): pass", "def test_one(self): __import__('os')._exit(0)"))
        self.assertNotEqual(ended, 0, said)

    def test_no_test_at_all_is_a_failure(self):
        ended, said = self.run_tests("no_such_name", passes=PASSES)
        self.assertNotEqual(ended, 0, said)

    def test_a_name_picks_those_that_have_it_and_lists_them(self):
        ended, said = self.run_tests("two", passes=PASSES, fails=FAILS)
        self.assertEqual(ended, 0, said)
        self.assertIn("ok  test_passes.Passes.test_two", said)
        self.assertIn("Ran 1 tests", said)

    def test_what_a_class_prepares_is_prepared_once(self):
        ended, said = self.run_tests(prepares=PREPARES)
        self.assertEqual(ended, 0, said)


if __name__ == "__main__":
    unittest.main()
