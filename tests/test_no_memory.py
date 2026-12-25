"""What happens if there is no memory for something while time passes: the same viewer, but with a few of its functions replaced (no_memory.c)."""

import shutil
import subprocess
import unittest
from unittest import mock

import hidden_run
from hidden_run import ROOT
from made_up import bone, cat
from test_cat import CALLS, LEAVES, the_cat
from test_effects import Seen, sheet
from made_up_effects import Effects
from test_fighting import fighter

COMPILER = shutil.which("x86_64-w64-mingw32-clang")
REPLACED = ("pose_create", "effects_wait", "effects_unload")
LIBRARIES = "d3d11 dxgi dxguid uuid ole32 windowscodecs gdi32 user32 shell32 winmm".split()


@unittest.skipUnless(COMPILER, "the compiler is on the path only if build.cmd runs the tests")
class NoMemory(Seen):
    def setUp(self):
        super().setUp()
        viewer, own = self.folder / "without_memory.exe", [ROOT / "build/objects" / f"{name}.o" for name in ("viewer_manifest", *(file.stem for file in (ROOT / "src").glob("*.c")))]
        subprocess.run([COMPILER, "-std=c23", "-O2", ROOT / "tests/no_memory.c", *own, *(f"-Wl,--wrap={name}" for name in REPLACED), *(f"-l{name}" for name in LIBRARIES), "-o", viewer], check=True)
        patch = mock.patch.object(hidden_run, "VIEWER", viewer)
        patch.start()
        self.addCleanup(patch.stop)

    def test_her_effects_end_and_nothing_of_what_the_cat_shares_with_them_is_given_back(self):
        """There is none for where her hand is as an effect is to begin there. The cat, which she called before, has effects of the same file."""
        effects = Effects()
        flash = effects.effect("flash", sheet(effects), seconds=9)
        effects.begin(flash, "strike one", 0.1, on_bone="hand")
        effects.begin(flash, "idle", 0.1, figure="Cat")
        report, _ = self.after("press Special\nwait 1.3\npicture before.png\nreport before.txt\npress Attack\n" + "wait 0.05\n" * 40, effects, character=fighter(bones=[bone("hand", 0, (0.5, 1, 0))]), cat=cat(the_cat(), CALLS, LEAVES))
        self.assertEqual(self.report("before.txt")["effects"], "on")
        self.assertTrue(self.effects_of(self.report("before.txt"), "cat's effect"))
        self.assertEqual(report["effects"], "cannot be used: there is no memory for it.")
        self.assertEqual((report["cat"], report["cat's clip"]), ("there", "idle"))


if __name__ == "__main__":
    unittest.main()
