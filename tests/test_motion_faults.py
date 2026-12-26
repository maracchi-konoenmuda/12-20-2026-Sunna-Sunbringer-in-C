"""tools/motion_faults.py: somebody made up walks without a fault, and then with one at a time that is put in."""

import math
import pathlib
import re
import sys
import tempfile
import unittest

import made_up
import made_up_dance
from hidden_run import ROOT
from made_up_dance import DOWN, about, both
from test_dance_tools import tool

sys.path.insert(0, str(ROOT / "tools"))
import motion_faults  # noqa: E402
import movement  # noqa: E402

RATE, BEAT, STRIDE = 60, 30, 0.45  # frames a second; frames and metres from one landing to the next
FRAMES = 12 * BEAT + 1
KINDS = "legs cross", "toes elsewhere", "dead eyes", "snaps", "arm leaps", "slides", "turns on a foot", "weight is late"


def seen_by(turn, way):
    """A way in the world as something sees it that is turned like that."""
    x, y, z, w = turn
    return both(both((-x, -y, -z, w), (*way, 0)), turn)[:3]


def soft(share):
    share = min(max(share, 0), 1)
    return share ** 3 * (10 - 15 * share + 6 * share ** 2)


def walker(aside=0.01, toes=0.0, eyes=8.0, late=False, slides=0.0, snaps=False, turns=0.0, leaps=0.0):
    """Goes ahead, along z, for ten beats, with a foot down at each. Aside: how far each foot is on its own side. Toes: degrees that they point away from there."""
    at = {one[0]: i for i, one in enumerate(made_up_dance.bones())}
    tracks, legs = [], {"L": (-1, 0), "R": (1, 1)}
    hips = [STRIDE * (sum(soft((f - BEAT * n + BEAT / 2) / BEAT / 1.5) for n in range(1, 11)) - 0.5) + (STRIDE / 2) for f in range(FRAMES)]
    if late:  # they stay where they are until the foot is in the air, and sway back before that
        hips = [STRIDE * sum(soft((f - BEAT * (n - 1) - 8) / 8) * (0.5 if n == 1 else 1) for n in range(1, 11)) + 0.05 * math.cos((f - 16) / BEAT * math.tau) for f in range(FRAMES)]
    tracks.append(made_up.track(made_up.POSITION, at["Bip001"], *((0, 0.77, z) for z in hips)))
    for x, (side, odd) in legs.items():
        ankles, turned = [], []
        for f in range(FRAMES):
            place = high = 0.0
            for n in range(1, 11):  # it comes down at each second beat
                if n % 2 == odd:
                    share = soft((f - BEAT * (n - 1) - 6) / (BEAT - 6))
                    place, high = place + (STRIDE * (2 if n > 2 else 1 + (n == 2))) * share, high + 0.4 * share * (1 - share)
            if slides and x == "R" and 5 * BEAT < f < 6 * BEAT:
                place += slides * soft((f - 5 * BEAT) / 20)
            points = toes + (turns * soft((f - 5 * BEAT - 8) / 16) if x == "R" else 0)
            way = both(both(about("y", points), (0, -0.08, 0.1, 0)), about("y", -points))[:3]
            jump = 0.05 if snaps and x == "L" and f == 5 * BEAT else 0
            ankles.append((side * aside - way[0], 0.02 + high - way[1] + jump, place - way[2]))
            turned.append(about("y", points))
        # The knee stays below the hips, and the ankle is put where it is to be.
        ankles = [(a[0] - 0.08 * side, a[1] - (0.77 - 0.03 - 0.33), a[2] - z) for a, z in zip(ankles, hips)]
        back = (-DOWN[0], -DOWN[1], -DOWN[2], DOWN[3])
        tracks += [made_up.track(made_up.POSITION, at[f"Bip001 {x} Foot"], *(seen_by(DOWN, a) for a in ankles)), made_up.track(made_up.ROTATION, at[f"Bip001 {x} Foot"], *(both(back, q) for q in turned)),
                   made_up.track(made_up.ROTATION, at[f"Skn_{x}_Eye"], *(both(about("y", eyes * soft(f / 60)), about("y", 90)) for f in range(FRAMES)))]
    tracks.append(made_up.track(made_up.ROTATION, at["Bip001 L UpperArm"], *(both(about("z", 60 + f / 20), about("x", leaps * (f >= 5 * BEAT))) for f in range(FRAMES))))  # about itself
    ends = [made_up.track(made_up.POSITION, at["Bip001"], (0, 0.77, 0))]
    for x, (side, _) in legs.items():
        ends.append(made_up.track(made_up.POSITION, at[f"Bip001 {x} Foot"], seen_by(DOWN, (0, 0.1 - (0.77 - 0.03 - 0.33), -0.1))))
    clips = [made_up.clip("Her_MC_Idle_Loop", made_up.STAND, ends, 1, rate=RATE), made_up.clip("Her_Walk", made_up.OTHER, tracks, FRAMES, rate=RATE)]
    return made_up.character(bones=[made_up.bone(called, at.get(parent, -1), place, turn) for called, parent, place, turn in made_up_dance.bones()],
                             parts=[made_up.part("body", *made_up.box((-0.1, 0, -0.1), (0.1, 1, 0.1)))], clips=clips)


class MotionFaults(unittest.TestCase):
    def found(self, **fault):
        with tempfile.TemporaryDirectory(prefix="sunna faults ") as folder:
            file = pathlib.Path(folder) / "Her.character"
            file.write_bytes(walker(**fault))
            said = motion_faults.said_of(file, "Her_Walk")
        return {kind: re.findall(r"^ +(\S+) s  (\S+ \S+|\S+) +(\S+)", self.under(said, kind), re.MULTILINE) for kind in KINDS}

    def under(self, said, kind):
        lines, those = said.splitlines(), []
        for line in lines[next(i for i, line in enumerate(lines) if line.startswith(kind + ": ")) + 1:]:
            if not line.startswith("    "):
                break
            those.append(line)
        return "\n".join(those)

    def test_who_walks_well_has_none(self):
        self.assertEqual({kind for kind, those in self.found().items() if those}, set())

    def test_each_fault_is_found_and_by_its_own_name(self):
        for kind, fault in (("legs cross", dict(aside=-0.05)), ("toes elsewhere", dict(toes=100.0)), ("dead eyes", dict(eyes=0.0)), ("snaps", dict(snaps=True)), ("arm leaps", dict(leaps=25.0)), ("slides", dict(slides=0.06)),
                            ("turns on a foot", dict(turns=55.0)), ("weight is late", dict(late=True))):
            with self.subTest(kind):
                self.assertTrue(self.found(**fault)[kind])

    def test_a_foot_may_turn_a_little(self):
        self.assertFalse(self.found(turns=20.0)["turns on a foot"])

    def test_it_says_where(self):
        (second, part, much), *_ = self.found(snaps=True)["snaps"]
        self.assertAlmostEqual(float(second), 2.5, delta=0.05)
        self.assertEqual(part, "L Foot")
        self.assertGreater(float(much), 2.3)
        self.assertEqual({part for _, part, _ in self.found(slides=0.06)["slides"]}, {"R foot"})

    def written(self, folder, without=(), **fault):
        """Her file, and the same walk as a movement file, but for some of her bones."""
        file = pathlib.Path(folder) / "Her.character"
        file.write_bytes(walker(**fault))
        walk = movement.Figure(file).clip("Her_Walk")
        for bone in without:
            del walk.turns[walk.her.at[bone]]
        walk.write(file.with_suffix(".motion"))
        return file, file.with_suffix(".motion")

    def test_a_movement_file_is_judged_as_a_clip_is(self):
        for fault in ({}, dict(snaps=True), dict(slides=0.06), dict(aside=-0.05), dict(leaps=25.0), dict(eyes=0.0)):
            with self.subTest(fault), tempfile.TemporaryDirectory(prefix="sunna faults ") as folder:
                file, made = self.written(folder, **fault)
                self.assertEqual(motion_faults.said_of(made, file), motion_faults.said_of(file, "Her_Walk"))
                self.assertEqual(motion_faults.said_of(made, file, 2, 3), motion_faults.said_of(file, "Her_Walk", 2, 3))

    def test_eyes_that_a_movement_file_has_not_are_dead(self):
        with tempfile.TemporaryDirectory(prefix="sunna faults ") as folder:
            file, made = self.written(folder, without=["Skn_L_Eye"])
            self.assertEqual([line.split()[2:4] for line in self.under(motion_faults.said_of(made, file), "dead eyes").splitlines()], [["L", "eye"]])

    def test_of_each_stretch_it_is_counted_what_is_in_it(self):
        """Her knee snaps at 2.5 s. Her eyes turn within the first second, and then never again."""
        with tempfile.TemporaryDirectory(prefix="sunna faults ") as folder:
            file, _ = self.written(folder, snaps=True)
            her = movement.Figure(file)
            walk, stands = her.clip("Her_Walk"), her.stands()
        for border in (140, 150, 160):  # before it, at it, and behind it
            with self.subTest(border):
                begins, ends = motion_faults.counted("L", walk, stands, [("The beginning", 0, border), ("The end", border, FRAMES - border)])
                snaps = [int((re.search(r"snaps (\d+)", line) or [0, 0])[1]) for line in (begins, ends)]
                self.assertEqual(sum(snaps), len(self.found(snaps=True)["snaps"]))
                self.assertEqual(max(snaps), snaps[border < 155])
                self.assertTrue(begins.startswith(f"L, The beginning (0.0 to {border / RATE:.1f} s): "))
                self.assertNotIn("dead eyes", begins)
                self.assertIn("dead eyes 2", ends)
        self.assertEqual(motion_faults.counted("L", walk, stands, [("A moment", 0, 30)]), ["L, A moment (0.0 to 0.5 s): none"])

    def test_from_a_command_line_it_takes_a_movement_file(self):
        with tempfile.TemporaryDirectory(prefix="sunna faults ") as folder:
            file, made = self.written(folder, snaps=True)
            done, *wrong = (tool("motion_faults.py", *asked) for asked in ((made, file), (file, made), (made, "Her_Walk"), (made.with_name("Nobody.motion"), file)))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertRegex(done.stdout, r"snaps: \d")
        for one, said in zip(wrong, ("no clip whose name ends with", "no file Her_Walk of a character on whose figure", "Nobody.motion of a movement")):
            self.assertEqual(one.returncode, 1)
            self.assertIn(said, one.stderr)
            self.assertNotIn("Traceback", one.stderr)

    def test_from_a_command_line_it_is_for_a_part_of_the_clip(self):
        with tempfile.TemporaryDirectory(prefix="sunna faults ") as folder:
            file = pathlib.Path(folder) / "Her.character"
            file.write_bytes(walker(snaps=True))
            done, wrong = tool("motion_faults.py", file, "Her_Walk", "1", "2.4"), tool("motion_faults.py", file, "Her_Swim")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("snaps: none", done.stdout)
        self.assertEqual(wrong.returncode, 1)
        self.assertIn("Her_Swim", wrong.stderr)


if __name__ == "__main__":
    unittest.main()
