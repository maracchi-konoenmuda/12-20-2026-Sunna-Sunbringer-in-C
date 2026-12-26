"""tools/over_the_skirt.py: somebody made up who wears a skirt and lets an arm down into it; and that tools/trio_dance.py takes in what is found."""

import math
import pathlib
import struct
import sys
import tempfile
import unittest

import numpy as np

import made_up
import made_up_dance
from hidden_run import ROOT
from made_up_dance import about, both
from test_dance_tools import tool

sys.path.insert(0, str(ROOT / "tools"))
import mmd_motion as mmd  # noqa: E402
import movement  # noqa: E402
import stretches  # noqa: E402
import trio_dance  # noqa: E402

FRAMES, RATE, HIPS, WIDE = 121, 60, 0.8, 0.3
CLIP = "Together_ReDreamingAngel"


def skirted(left=0.0, right=0.0, ahead=False):
    """Arms out at the sides, or ahead with the hands together. Each goes down by so many degrees and up again. The skirt goes round her, 0.3 m from the middle and from 0.2 m under her hips to 0.12 over them."""
    those = made_up_dance.bones() + [("Ctr_Skirt_01", "Bip001 Pelvis", (0, 0, 0), (0, 0, 0, 1))]
    at = {one[0]: i for i, one in enumerate(those)}

    def lowered(x, degrees):
        side = 1 if x == "L" else -1
        way = [degrees * math.sin(math.pi * f / (FRAMES - 1)) ** 2 for f in range(FRAMES)]
        return made_up.track(made_up.ROTATION, at[f"Bip001 {x} UpperArm"], *(both(about("x", one), about("y", 104 * side)) if ahead else about("z", one * side) for one in way))

    def where(name):
        place = (0, 0, 0)
        while name:
            _, name, own, _ = those[at[name]]
            place = tuple(a + b for a, b in zip(place, own))
        return place
    rows, round_her = 17, 60
    cloth = [made_up.vertex((WIDE * math.sin(k / round_her * math.tau), HIPS - 0.2 + 0.02 * row, WIDE * math.cos(k / round_her * math.tau))) for row in range(rows) for k in range(round_her)]
    faces = [i for row in range(rows - 1) for k in range(round_her) for i in (row * round_her + k, row * round_her + (k + 1) % round_her, (row + 1) * round_her + k)]
    parts = [made_up.part("skirt", cloth, faces, joints=[made_up.joint(at["Ctr_Skirt_01"], (1, 0, 0, 0, 0, 1, 0, -HIPS, 0, 0, 1, 0))])]
    for x in "LR":
        px, py, pz = where(f"Bip001 {x} Hand")
        parts.append(made_up.part(f"hand {x}", *made_up.box((px - 0.02, py - 0.01, pz - 0.02), (px + 0.02, py + 0.01, pz + 0.02)), joints=[made_up.joint(at[f"Bip001 {x} Hand"], (1, 0, 0, -px, 0, 1, 0, -py, 0, 0, 1, -pz))]))
    return made_up.character(bones=[made_up.bone(name, at.get(parent, -1), place, turn) for name, parent, place, turn in those], parts=parts,
                             clips=[made_up.clip(CLIP, made_up.DANCE, [lowered("L", left), lowered("R", right)], FRAMES, rate=RATE)])


class OverTheSkirt(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="sunna skirt ")
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)

    def found(self, *more, **how):
        """What the tool says, and of each arm by how many degrees and how it is to be turned."""
        file = self.folder / "Sunbringer.Lindverne.form"
        file.write_bytes(skirted(**how))
        done = tool("over_the_skirt.py", self.folder / "arms.npz", CLIP, *more, file)
        self.assertEqual(done.returncode, 0, done.stderr)
        with np.load(self.folder / "arms.npz") as arms:
            return done.stdout, {x: np.degrees(arms[f"L {x}"]) for x in "LR"}

    def test_an_arm_in_the_skirt_goes_outwards_and_the_other_stays(self):
        said, turned = self.found(left=70, right=10)
        far = np.linalg.norm(turned["L"], axis=1)
        self.assertGreater(far.max(), 6)
        self.assertLess(far.max(), 20)
        self.assertLess(turned["L"][60, 2], -6, "up and away from her at her left side")
        self.assertEqual(np.abs(turned["R"]).max(), 0)
        self.assertEqual(far[:15].max(), 0, "not while it is still over the skirt")
        self.assertLess(np.abs(np.diff(far, 2)).max(), 0.3, "it comes and goes softly")
        after = float(said.splitlines()[0].split("% and ")[1].split(" cm")[0])
        self.assertLess(after, 3.2)

    def test_an_arm_that_is_a_little_in_it_as_in_the_game_is_left(self):
        _, turned = self.found(left=57)
        self.assertEqual(np.abs(turned["L"]).max(), 0)

    def test_an_arm_is_taken_from_a_newer_movement(self):
        """In the file it goes into the skirt, and in the movement it stays out at the side; and the other way round."""
        for in_file, in_movement in ((70, 0), (0, 70)):
            with self.subTest(in_file=in_file):
                frames = np.arange(FRAMES)
                down = in_movement * np.sin(np.pi * frames / (FRAMES - 1)) ** 2
                keys = np.concatenate([np.zeros((FRAMES, 3)), [about("z", one) for one in down]], 1).astype("<f4")
                (self.folder / "L.motion").write_bytes(b"MOTION01" + struct.pack("<IfII", FRAMES, RATE, 1, 0) + b"Bip001 L UpperArm".ljust(64, b"\0") + keys.tobytes())
                _, turned = self.found("--by", self.folder, left=in_file)
                self.assertEqual(np.linalg.norm(turned["L"], axis=1).max() > 5, in_movement == 70)

    def test_hands_that_are_together_stay_together(self):
        """One of them is hardly too deep, and goes along all the same."""
        _, turned = self.found(left=58, right=48, ahead=True)
        self.assertGreater(np.linalg.norm(turned["L"], axis=1).max(), 6)
        hands = {}
        for x, side, low in (("L", 1, 58), ("R", -1, 48)):  # as they are at the lowest, and as they are turned then
            hangs = mmd.turned(np.array([both(about("x", low), about("y", 104 * side))]), np.array([[-0.37 * side, 0, 0]]))
            shoulder = np.array([[-0.09 * side, 0, 0]])
            hands[x] = [shoulder + hangs, shoulder + mmd.turned(stretches.turn_of(np.radians(turned[x][60:61])), hangs)]
        was, now = (np.linalg.norm(hands["L"][k] - hands["R"][k]) for k in (0, 1))
        self.assertLess(was, 0.08)
        self.assertLess(abs(now - was), 0.03, "each arm turns about its own shoulder, so not to the millimetre")

    def test_the_movement_takes_that_in(self):
        file = self.folder / "Sunbringer.Lindverne.form"
        file.write_bytes(skirted())
        her = movement.Figure(file)
        arm, chest = her.at["L UpperArm"], her.at["Spine2"]
        line = np.zeros((5, 3))
        line[2] = np.radians([0, 0, -10])
        np.savez(self.folder / "arms.npz", **{"L L": line, "C L": line * 9})

        def film():
            return movement.Movement(her, {1: np.zeros((5, 3))}, {arm: np.tile(np.array(about("z", 60)), (5, 1)), chest: np.tile(np.array(about("y", 40)), (5, 1))}, {})
        moved, as_it_was = film(), film()
        trio_dance.arms_out("L", her, moved, self.folder / "arms.npz")
        world = [mmd.both(one.turns[chest], one.turns[arm]) for one in (as_it_was, moved)]
        more = mmd.both(world[1], mmd.back(world[0]))
        self.assertAlmostEqual(np.degrees(2 * np.arctan2(more[2, 2], more[2, 3])), -10, delta=0.01)
        self.assertLess(np.abs(more[[0, 1, 3, 4], :3]).max(), 1e-6)
        trio_dance.arms_out("L", her, as_it_was, self.folder / "there is none.npz")
        self.assertTrue((as_it_was.turns[arm] == film().turns[arm]).all())

    def test_arms_of_another_dance_are_not_taken(self):
        file = self.folder / "Sunbringer.Lindverne.form"
        file.write_bytes(skirted())
        her = movement.Figure(file)
        np.savez(self.folder / "arms.npz", **{"L L": np.zeros((7, 3))})
        with self.assertRaises(SystemExit) as said:
            trio_dance.arms_out("L", her, movement.Movement(her, {1: np.zeros((5, 3))}, {her.at["L UpperArm"]: np.tile([0, 0, 0, 1.0], (5, 1))}, {}), self.folder / "arms.npz")
        self.assertIn("7", str(said.exception))


if __name__ == "__main__":
    unittest.main()
