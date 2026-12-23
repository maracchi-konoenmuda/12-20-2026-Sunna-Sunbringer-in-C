"""Sunna's normal attacks and evades, held against what her controller of a fight says, as it was read from the game: which state follows
which, from which frame on, and at which frames her clips have her weapons at a size. Only who has her can run these."""

import itertools
import math
import struct
import subprocess
import sys
import unittest

from hidden_run import ROOT, VIEWER, HiddenRun
from those_here import FILES

sys.path.insert(0, str(ROOT / "tools"))
import measure_driving as measured  # noqa: E402

HERS = ROOT / "assets" / "characters" / "Sunna.character"
FRAME = 1 / 60
HAMMER, GUN = {"Summer_Weapon_2A", "Summer_Weapon_2B", "Summer_Weapon_2C"}, {"Summer_Weapon_1"}
# In which frames of which clip her clips have the hammer, or the gun, at a size: in no others.
SEEN = {"Attack_Normal_01": (HAMMER, 1, 20), "Attack_Normal_02": (HAMMER, 0, 45), "Attack_Normal_03": (GUN, 10, 26),
        "Attack_Normal_04": (HAMMER, 6, 53), "Attack_Rush": (HAMMER, 1, 22)}


@unittest.skipUnless(HERS.exists(), "there is no game data here")
class HerFighting(HiddenRun):
    def film(self, script, seconds, step=FRAME):
        """A report every so many seconds from then on, a sixtieth if nothing is said: a frame of her clips."""
        count = round(seconds / step)
        (self.folder / "script.txt").write_text(f"resize 64 64\n{script}" + "".join(f"report {i}.txt\nwait {step:.7f}\n" for i in range(count)))
        done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--character", "Sunna"], cwd=self.folder, capture_output=True, text=True, timeout=120)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return [self.report(f"{i}.txt") for i in range(count)]

    @staticmethod
    def state(report):
        return report.get("state", "none").split(",")[0]

    @staticmethod
    def frame(report):
        return float(report["state"].split("now frame ")[1])

    def left_at(self, film):
        """The states she went through, and at which frame she left each; that of the last is None."""
        runs = [list(run) for _, run in itertools.groupby(film, self.state)]
        return [(self.state(run[0]), round(self.frame(run[-1])) + 1 if i + 1 < len(runs) else None) for i, run in enumerate(runs) if "state" in run[0]]

    def assert_leaves(self, script, seconds, expected):
        found = self.left_at(self.film(script, seconds))
        self.assertEqual([state for state, _ in found], [state for state, _ in expected])
        for (state, at), (_, frame) in zip(found, expected):
            if frame is not None:
                self.assertAlmostEqual(at, frame, delta=1, msg=state)

    def test_her_four_attacks_follow_one_another_from_the_frame_on_that_the_controller_says(self):
        """Pressed again as soon as each has begun."""
        script = f"press F\nwait {FRAME}\npress F\nwait 0.35\npress F\nwait 0.85\npress F\nwait 0.8\npress F\n"
        begins = self.film(f"press F\nwait {FRAME}\npress F\nwait {FRAME}\n", 1)
        self.assertEqual(self.left_at(begins)[0], ("Attack_Normal_01", 18))
        self.assert_leaves(f"press F\nwait 0.4\npress F\nwait {FRAME}\npress F\n", 1, [("Attack_Normal_02", 50), ("Attack_Normal_03", None)])
        self.assert_leaves(script, 3.5, [("Attack_Normal_04", 106), ("Attack_Normal_01", 62), ("Attack_Normal_01_End", None)])

    def test_let_go_each_ends_by_its_own_clip_and_then_she_stands_as_in_a_fight(self):
        again = "press F\nwait 0.6\npress F\nwait 0.6\npress F\nwait 0.8\npress F\nwait 0.3\n"
        for presses, state, over, ends in ((1, "Attack_Normal_01", 62, 126), (2, "Attack_Normal_02", 88, 196), (3, "Attack_Normal_03", 100, 196), (4, "Attack_Normal_04", 140, 170)):
            with self.subTest(attack=state):
                script = "".join(again.split("press F")[i] and "press F" + again.split("press F")[i] for i in range(1, presses + 1))
                self.assert_leaves(script.rsplit("wait", 1)[0] + "wait 0.35\n", 6, [(state, over), (f"{state}_End", ends), ("Idle", None)])

    def test_she_evades_and_goes_on_from_there_as_the_controller_says(self):
        for script, seconds, expected in (
                (f"press X\nwait {FRAME}\n", 4, [("Evade_Back", 190), ("Idle", None)]),
                (f"press F\nwait 0.1\npress X\nwait {FRAME}\n", 0.5, [("Evade_Back", None)]),
                (f"hold W\npress X\nwait {FRAME}\n", 1.5, [("Evade_Front", 24), ("Run_Loop", None)]),
                (f"press X\nwait {FRAME}\nhold W\n", 1.5, [("Evade_Back", 42), ("Run_Loop", None)]),
                (f"press X\nwait {FRAME}\npress F\n", 3.5, [("Evade_Back", 4), ("Attack_Rush", 80), ("Attack_Rush_End", 100), ("Idle", None)])):
            with self.subTest(script=script):
                self.assert_leaves(script, seconds, expected)
        film = self.film(f"press X\nwait {FRAME}\npress X\n", 0.8)  # the same once more
        self.assertEqual({self.state(report) for report in film}, {"Evade_Back"})
        self.assertAlmostEqual(max(self.frame(a) for a, b in zip(film, film[1:]) if self.frame(b) < self.frame(a)) + 1, 28, delta=1)

    def test_asked_to_go_she_leaves_each_attack_from_the_frame_on_that_the_controller_says(self):
        """The third has a way of its own into the run."""
        first, second = "press F\nwait 0.6\n", "press F\nwait 0.6\npress F\nwait 0.6\n"
        for script, expected in ((f"press F\nwait {FRAME}\nhold W\n", [("Attack_Normal_01", 32), ("Walk_Start", 50), ("Walk_Loop", 36), ("Run_Loop", None)]),
                                 (f"{first}press F\nwait {FRAME}\nhold W\n", [("Attack_Normal_02", 78), ("Walk_Start", None)]),
                                 (f"{second}press F\nwait 0.3\nhold W\n", [("Attack_Normal_03", 54), ("Walk_Start_Normal03", 50), ("Walk_Loop", 36), ("Run_Loop", None)])):
            with self.subTest(script=script):
                self.assert_leaves(script, 2 if len(expected) == 2 else 3, expected)

    def test_her_weapons_are_seen_in_the_frames_in_which_her_clips_have_them_and_in_no_others(self):
        """In all of her outfits. While two clips are mixed, a tenth of a second, what the one has is still there as the other begins."""
        for outfit in range(3):
            film = self.film("press V\n" * outfit + "wait 0.5\n" + "report a.txt\n" + "press F\n", 0.9) + \
                self.film("press V\n" * outfit + "press F\nwait 0.6\npress F\nwait 0.6\npress F\nwait 0.8\npress F\n", 6) + \
                self.film("press V\n" * outfit + "wait 0.5\npress X\nwait 0.1\npress F\n", 3)
            self.assertEqual({report["outfit"] for report in film}, {("Default", "Cuteness", "Tea Break")[outfit]})
            compared = set()
            for report in film:
                state = self.state(report)
                seen = set(report["shown parts"].split(", ")) & (HAMMER | GUN)
                if state == "none" or self.frame(report) < 7 and state not in ("Idle",):
                    continue
                weapon, first, last = SEEN.get(state, (set(), 0, 0))
                frame = self.frame(report)
                if min(abs(frame - first), abs(frame - last)) > 1:
                    with self.subTest(outfit=report["outfit"], state=state, frame=frame):
                        self.assertEqual(seen, weapon if first < frame < last else set())
                compared.add(state)
            self.assertLessEqual({"Attack_Normal_03", "Attack_Normal_04", "Attack_Normal_04_End", "Attack_Rush", "Attack_Rush_End", "Idle"}, compared)

    def test_nothing_of_her_jumps_as_she_goes_into_a_fight_or_out_of_it(self):
        """In each of the first ten steps of 5 ms after the key none of her bones goes further than 12 cm: at most it was 9.9, of a hand as she evades out of an attack.
        Were the clips not mixed, that hand would go over by 57 cm at once. Her weapons are left out, which are put away, and her spirit, which is hidden."""
        for before, asked in (("wait 1\n", "press F\n"), ("hold W\nwait 1.5\n", "press F\n"), ("hold W\nhold Shift\nwait 1.5\n", "press X\n"), ("press 1\nwait 1\n", "press F\n"),
                              ("press F\nwait 0.3\n", "press X\n"), ("press F\nwait 6\n", "press F\n"), ("press F\nwait 0.3\n", "press 0\n"), ("press F\nwait 6\n", "press 1\n"),
                              ("press F\nwait 6\n", "press 0\n"), ("press F\nwait 6\n", "hold W\n"), ("hold W\nwait 1.5\npress X\nwait 1.5\nlet go W\nwait 1.5\n", "press 4\n")):
            film = self.film(before + "report before.txt\n" + asked + "wait 0.005\n", 0.05, 0.005)
            film = [self.report("before.txt"), *film]
            bones = [name for name in film[0] if name.startswith("bone ") and not any(word in name for word in ("Weapon", "Hammer", "Prop", "Elf", "Phone"))]
            with self.subTest(before=before, asked=asked):
                self.assertGreater(len(bones), 200)
                places = [{bone: [float(x) for x in report[bone].split()] for bone in bones} for report in film]
                furthest = max((math.dist(a[bone], b[bone]), bone) for a, b in zip(places, places[1:]) for bone in bones)
                self.assertLess(furthest[0], 0.12, furthest)

    def test_each_attack_takes_her_as_far_as_its_clip_goes(self):
        """From its first frame to its last, but for the tenth of a second in which it is mixed into how she stood."""
        data = measured.Data(HERS)
        clip = next(clip for clip in data.clips if clip["name"].endswith("Summer_Ani_Attack_Normal_01"))
        film = [report for report in self.film("press F\n", 1) if self.state(report) == "Attack_Normal_01" and self.frame(report) > 7]
        first, last = film[0], film[-1]
        goes = [data.key(clip, 4, 0, round(self.frame(report)), 3)[2] for report in (first, last)]
        self.assertAlmostEqual(float(last["place"].split()[1]) - float(first["place"].split()[1]), goes[1] - goes[0], delta=0.01)


@unittest.skipUnless(FILES, "there is no game data here")
class WhoFights(unittest.TestCase):
    def test_only_who_attacks_by_key_has_clips_of_a_fight(self):
        """The others' weapons in a fight, their camera and their effects come with their keys (#38)."""
        for file in FILES:
            with self.subTest(character=file.stem):
                data = measured.Data(file)
                pressed = [struct.unpack_from("<I", data.crossings, at + 20)[0] for at in range(0, len(data.crossings), measured.CROSSING)]
                self.assertEqual(any(clip["fights"] for clip in data.clips), any(pressed))


if __name__ == "__main__":
    unittest.main()
