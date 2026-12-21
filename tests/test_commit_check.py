"""The check that keeps game data out of commits, through git itself, in a repository made for the test."""

import base64
import os
import pathlib
import random
import re
import shutil
import subprocess
import tempfile
import unittest

from hidden_run import ROOT


class CommitCheck(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="sunna commit ", ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)
        # When git itself runs these tests, what it says of its own repository must not lead here.
        self.surroundings = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        self.git("init", "--quiet")
        for name, value in (("user.name", "Nobody"), ("user.email", "nobody@example.invalid"),
                            ("core.hooksPath", ".githooks"), ("core.autocrlf", "false"), ("commit.gpgsign", "false")):
            self.git("config", name, value)
        shutil.copytree(ROOT / ".githooks", self.folder / ".githooks")
        (self.folder / "tools").mkdir()
        shutil.copy(ROOT / "tools" / "check_commit.py", self.folder / "tools")

    def git(self, *arguments):
        return subprocess.run(["git", *arguments], cwd=self.folder, env=self.surroundings, capture_output=True, text=True,
                              encoding="utf-8")

    def commit(self, name, content):
        """Tries to commit one file, even one .gitignore names, and gives what git said and whether it is committed."""
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode())
        self.assertEqual(self.git("add", "--force", "--", name).returncode, 0)
        done = self.git("commit", "--quiet", "-m", "Try")
        committed = self.git("cat-file", "-e", f"HEAD:{name}").returncode == 0
        self.git("rm", "--quiet", "--cached", "--force", "--", name)
        return done.stderr, committed

    def assert_refused(self, name, content, because):
        said, committed = self.commit(name, content)
        self.assertFalse(committed, f"{name} was committed")
        self.assertIn(name, said)
        self.assertIn(because, said)

    def test_a_limit_changed_in_a_test_is_told_in_the_message(self):
        """With both numbers, each on a line of its own; whatever else changes in a test needs none."""
        limits = "self.assertLess(rough, {}, f'row {{row}}')  # {}\nself.assertAlmostEqual(high, 0.5, delta={})\nwait = {}\n"
        path = self.folder / "tests" / "test_her.py"
        path.parent.mkdir()

        def commit(message, *numbers):
            path.write_text(limits.format(*numbers))
            self.git("add", "tests/test_her.py")
            done = self.git("commit", "--quiet", "-m", message)
            return done.returncode == 0, done.stderr

        self.assertTrue(commit("Begin", 0.03, "so", 0.1, 5)[0])
        self.assertTrue(commit("Wait longer, and say more", 0.03, "for 7 reasons", 0.1, 6)[0])
        taken, said = commit("Look away", 0.05, "so", 0.1, 6)
        self.assertFalse(taken)
        self.assertIn("Limit: 0.03 -> 0.05", said)
        self.assertFalse(commit("Limit: 0.03 to something looser", 0.05, "so", 0.1, 6)[0])
        self.assertFalse(commit("Two\n\nLimit: 0.03 -> 0.05, for a reason", 0.05, "so", 0.2, 6)[0])
        self.assertTrue(commit("Two\n\nLimit: 0.03 -> 0.05, for a reason\nLimit: 0.1 -> 0.2, for another", 0.05, "so", 0.2, 6)[0])

    def test_a_limit_told_where_it_was_made_may_come_in_by_a_merge(self):
        def commit(name, text, message):
            path = self.folder / name
            path.parent.mkdir(exist_ok=True)
            path.write_text(text)
            self.git("add", name)
            return self.git("commit", "--quiet", "-m", message).returncode
        self.assertEqual(commit("tests/test_her.py", "self.assertTrue(1 < rough <= 3)\n", "Begin"), 0)
        begun = self.git("branch", "--show-current").stdout.strip()
        self.git("checkout", "--quiet", "-b", "looser")
        self.assertNotEqual(commit("tests/test_her.py", "self.assertTrue(1 < rough < 5)\n", "Limit: 5 -> 3, the wrong way round"), 0)
        self.assertEqual(commit("tests/test_her.py", "self.assertTrue(1 < rough < 5)\n", "Squashed\n\n    Limit: 3cm -> 5cm. So it is in 3_rows"), 0)
        self.git("checkout", "--quiet", begun)
        self.assertEqual(commit("README.md", "# Other\n", "Other"), 0)
        merged = self.git("merge", "--no-edit", "looser")
        self.assertEqual(merged.returncode, 0, merged.stderr)

    def test_our_own_code_and_words_pass(self):
        for name in ("src/viewer.c", "src/drawing.hlsl", "README.md", "build.cmd", "tools/get_compiler.ps1", "Makefile",
                     "tools/extract_character/Program.cs", "tools/extract_character/extract_character.csproj"):
            with self.subTest(name=name):
                said, committed = self.commit(name, (ROOT / name).read_bytes())
                self.assertTrue(committed, said)

    def test_files_of_the_game_and_made_from_it_are_refused(self):
        for name in ("sunna.character", "body.png", "clips/dance.anim", "model.fbx", "voice.wav", "bundle.blk", "bones.json",
                     "effect.cso", "bundles/somebody.manifest", "nameless"):
            with self.subTest(name=name):
                self.assert_refused(name, "anything", "kind")

    def test_whatever_lies_in_the_folders_for_game_data_is_refused(self):
        for name in ("assets/notes.md", "src/assets/notes.md", "tools/Assets/notes.md"):
            with self.subTest(name=name):
                self.assert_refused(name, "# Notes\n", "stays on this machine")

    def test_game_data_under_an_innocent_name_is_refused(self):
        self.assert_refused("src/readable.c", b"UnityFS\x00\x00\x00\x08" + bytes(range(256)), "text")
        self.assert_refused("src/not_utf8.c", b"// \xff\xfe\xfa", "text")

    def test_game_data_written_out_as_text_is_refused(self):
        lots = random.Random(1)
        numbers = "\n".join(", ".join(f"{lots.uniform(-1, 1):.5f}f" for _ in range(8)) + "," for _ in range(2000))
        self.assert_refused("src/bones.h", "static const float kBones[] = {\n" + numbers + "\n};\n", "numbers")
        self.assert_refused("src/packed.h", 'const char *kPacked = "' + "QUJD" * 2000 + '";\n', "line")
        data = lots.randbytes(20_000)
        wrapped = base64.encodebytes(data).decode()
        self.assert_refused("src/wrapped.h", 'const char *kWrapped =\n"' + wrapped.replace("\n", '"\n"') + '";\n', "packed")
        self.assert_refused("docs/hex.md", "\n".join(re.findall(".{64}", data.hex())), "packed")
        self.assert_refused("docs/dump.md", data.hex(" ", 1), "line")
        self.assert_refused("docs/lines.md", "\n".join(re.findall(".{48}", data.hex(" "))), "numbers")
        self.assert_refused("src/few.h", "\n".join(", ".join(f"{lots.random():.4f}f" for _ in range(8)) for _ in range(124)),
                            "numbers")
        self.assert_refused("src/digits.h", "\n".join(f"{n % 10}," for n in range(1000)), "numbers")
        self.assert_refused("docs/everything.md", "Words and more words.\n" * 30000, "large")

    def test_it_checks_what_is_committed_not_what_lies_on_the_disk(self):
        path = self.folder / "src" / "quiet.c"
        path.parent.mkdir()
        path.write_bytes(b"\x00\x01")
        self.git("add", "src/quiet.c")
        path.write_text("// nothing to see\n")
        self.assertNotEqual(self.git("commit", "-m", "Try").returncode, 0)

    def bring_in_by_a_branch(self):
        """Commits game data on a branch with the check off, as if it came from a clone without it, and goes back."""
        self.git("add", ".githooks")
        self.assertEqual(self.git("commit", "-m", "Begin").returncode, 0)
        self.git("branch", "-M", "main")
        self.git("checkout", "--quiet", "-b", "other")
        (self.folder / "sunna.character").write_bytes(b"\x00data")
        self.git("add", "sunna.character")
        self.assertEqual(self.git("commit", "--no-verify", "-m", "Game data").returncode, 0)
        self.git("checkout", "--quiet", "main")

    def test_a_merge_that_brings_it_is_refused(self):
        self.bring_in_by_a_branch()
        merged = self.git("merge", "--no-ff", "-m", "Merge", "other")
        self.assertNotEqual(merged.returncode, 0)
        self.assertIn("sunna.character", merged.stderr)

    def test_it_is_not_pushed_even_if_it_was_taken_out_again(self):
        self.bring_in_by_a_branch()
        self.git("init", "--quiet", "--bare", "shared.git")
        self.git("remote", "add", "origin", "shared.git")
        clean = self.git("push", "origin", "main")
        self.assertEqual(clean.returncode, 0, clean.stderr)
        self.assertEqual(self.git("cherry-pick", "other").returncode, 0)
        self.git("rm", "--quiet", "sunna.character")
        self.git("commit", "-m", "Take it out")
        pushed = self.git("push", "origin", "main")
        self.assertNotEqual(pushed.returncode, 0)
        self.assertIn("sunna.character", pushed.stderr)

    def test_a_branch_can_be_deleted_on_the_other_side(self):
        self.bring_in_by_a_branch()
        self.git("init", "--quiet", "--bare", "shared.git")
        self.git("remote", "add", "origin", "shared.git")
        self.assertEqual(self.git("push", "origin", "main", "main:spare").returncode, 0)
        deleted = self.git("push", "origin", "--delete", "spare")
        self.assertEqual(deleted.returncode, 0, deleted.stderr)

    def test_a_link_is_refused(self):
        blob = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=self.folder, env=self.surroundings,
                              input=b"../elsewhere", capture_output=True).stdout.decode().strip()
        self.git("update-index", "--add", "--cacheinfo", f"120000,{blob},docs/link.md")
        done = self.git("commit", "-m", "Try")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("docs/link.md", done.stderr)

    def test_everything_in_this_repository_passes(self):
        done = subprocess.run(["python", "tools/check_commit.py", "--all"], cwd=ROOT, env=self.surroundings,
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual((done.returncode, done.stderr), (0, ""))


if __name__ == "__main__":
    unittest.main()
