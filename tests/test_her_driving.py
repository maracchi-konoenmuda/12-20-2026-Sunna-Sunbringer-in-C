"""Those who were taken out of the game, driven by keys: how still their feet are, held against their own clips, and which of these they go by.
Only who has them can run these."""

import math
import sys
import tempfile
import unittest

from hidden_run import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import measure_driving as measured  # noqa: E402

FILES = sorted((ROOT / "assets" / "characters").glob("*.character"))
ROWS = range(3000, 3012)  # the search has not seen these


def between(a, b):
    """How far round it is from one way to another, in degrees."""
    return abs((b - a + 180) % 360 - 180)


@unittest.skipUnless(FILES, "there is no game data here")
class HerDriving(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.those = [data for data in map(measured.Data, FILES) if data.driven]
        folder = tempfile.TemporaryDirectory(prefix="driving ")
        cls.addClassCleanup(folder.cleanup)
        cls.assets = [measured.put(f"{folder.name}/{number}", measured.legs_alone(data)) for number, data in enumerate(cls.those)]

    def each(self, script):
        """What is watched of each of them by that script. The camera is before them: S is ahead, and D to their left."""
        for assets in self.assets:
            yield measured.run(assets, "press H\n" + script)[0]

    @staticmethod
    def clips(watched):
        """The clips they went through, without what stands before all of them."""
        names = [name.split("_MainCity_")[-1].split("_MC_")[-1] for name in watched.names]
        return [name for name, before in zip(names, [None, *names]) if name != before]

    def test_feet_slide_no_more_than_in_the_clips_also_by_rows_of_random_keys(self):
        for data, assets in zip(self.those, self.assets):
            in_clips = [shift for shifts in measured.shifts_in_clips(data).values() for shift in shifts]
            driven = [(shift, row) for row, watched in zip(ROWS, measured.run_all(assets, [measured.row_of_keys(row) for row in ROWS]))
                      for shift in watched.shifts()]
            self.assertGreater(len(driven), 100 * len(ROWS))
            self.assertLessEqual(max(driven)[0], max(in_clips), f"row {max(driven)[1]}")
            self.assertLessEqual(measured.mean([shift for shift, _ in driven]), measured.mean(in_clips))

    def test_there_is_no_jump_by_rows_of_random_keys(self):
        """Within the clips the hips are at most 7 mm off the middle between where they were a 60th of a second before and after."""
        for assets in self.assets:
            for row, watched in zip(ROWS, measured.run_all(assets, [measured.row_of_keys(row) for row in ROWS])):
                self.assertLess(watched.roughness(), 0.03, f"row {row}")

    def test_a_key_is_answered_at_once(self):
        """Within a tenth of a second they move or turn, at each pace and whichever way; in their stride too."""
        for held in ("", "hold Shift\n", "hold Ctrl\n"):
            for key in "WASD":
                for watched in self.each(f"{held}watch 0.05 watched.txt\nhold {key}\nwatch 0.1 watched.txt\n"):
                    moved = math.dist(watched.hips[2], watched.hips[-1]) + math.radians(between(watched.turned[2], watched.turned[-1]))
                    self.assertGreater(moved, 0.01, held + key)
            for watched in self.each(f"{held}hold S\nwait 3\nwatch 0.05 watched.txt\nhold D\nwatch 0.1 watched.txt\n"):
                self.assertGreater(between(watched.turned[2], watched.turned[-1]), 3, held)

    def test_they_gather_speed_without_slowing_down_on_the_way(self):
        """As a mean over a stride, they never go slower than before by more than an eighth of the pace they come to: their clip that sets off at a run
        has a tenth of that itself."""
        for begin, then in (("", "hold S\n"), ("hold Shift\n", "hold S\n"), ("hold Ctrl\n", "hold S\n"), ("hold S\nwait 2.3\n", "hold Shift\n"),
                            *((f"hold Ctrl\nhold S\nwait {2 + tenth / 10}\n", "let go Ctrl\n") for tenth in range(11))):
            for watched in self.each(f"{begin}watch 0.5 watched.txt\n{then}watch 2.5 watched.txt\n"):
                strides = [math.hypot(watched.x[i + 24] - watched.x[i], watched.z[i + 24] - watched.z[i]) / (watched.times[i + 24] - watched.times[i])
                           for i in range(len(watched.x) - 24)]
                fastest = 0
                for speed in strides:
                    self.assertGreater(speed, fastest - 0.125 * strides[-1], begin + then)
                    fastest = max(fastest, speed)

    def test_they_start_stop_turn_round_and_turn_back_by_their_own_clips(self):
        expected = [
            ("hold S\nwatch 2.5 watched.txt\n", ["Run_Start", "Run_Loop"]),
            ("hold Ctrl\nhold S\nwatch 2.5 watched.txt\n", ["Walk_Start", "Walk_Loop"]),
            ("hold Ctrl\nhold D\nwatch 3 watched.txt\n", ["TurnAround_L", "Walk_Start", "Walk_Loop"]),
            ("hold Ctrl\nhold A\nwatch 3 watched.txt\n", ["TurnAround_R", "Walk_Start", "Walk_Loop"]),
            ("hold S\nwait 2.5\nlet go S\nhold W\nwatch 2 watched.txt\n", ["Run_Loop", "Run_TurnBack", "Run_Loop"]),
            ("hold S\nwait 2.5\nwatch 0.02 watched.txt\nhold Ctrl\nwatch 3 watched.txt\n", ["Run_Loop", "RunToWalk", "Walk_Loop"]),
        ]
        for script, names in expected:
            for watched in self.each(script):
                self.assertEqual([name for name in self.clips(watched) if name != "Idle_Loop"], names, script)
        for pace, end in (("", "Run_End_"), ("hold Ctrl\n", "Walk_End_")):
            for watched in self.each(f"{pace}hold S\nwait 2.5\nlet go S\nwatch 6 watched.txt\n"):
                self.assertRegex(" ".join(self.clips(watched)), rf"^\S+ {end}\S+ Idle_Loop$")

    def test_coming_to_stand_they_lift_a_foot_at_most_once_and_set_it_down_softly(self):
        """Let go at any moment of a stride: a foot that is put right as they stop is lifted once where the clip has it down, and not again as soon as it is
        down; and it comes down no faster than a foot does in their clips that stop. The owner saw a thigh twitch when it was lifted twice.
        From a sprint it is not so yet: braking, the foot they stand on rises, and one that comes down astray from a stride is lifted again."""
        for data, assets in zip(self.those, self.assets):
            clips = {clip["name"]: clip for clip in data.clips}
            own = {name: measured.balls(data, clips[name]) for name in {*clips} if "_End" in name or "Idle_Loop" in name}
            softest = max((ys[i - 1][1] - ys[i][1]) * clips[name]["rate"] for name, found in own.items() if "_End" in name
                          for ys in found for i in range(1, len(ys)) if ys[i][1] < measured.ON_THE_GROUND)
            for pace in ("hold Ctrl\n", ""):
                scripts = [f"{pace}hold S\nwait {1.5 + i * 1.1 / 16:.4f}\nlet go S\nwatch 3 watched.txt\n" for i in range(16)]
                for i, watched in enumerate(measured.run_all(assets, scripts)):
                    for side in (0, 1):
                        lifts, up, landing = 0, False, []
                        for ball, down, name, seconds in zip(watched.balls[side], watched.down[side], watched.names, watched.seconds):
                            if name not in own:
                                continue
                            ys = own[name][side]
                            clip_has = ys[min(round(seconds * clips[name]["rate"]), len(ys) - 1)][1]
                            above = ball[1] - clip_has
                            if not up and above > 0.01 and not down and clip_has < measured.ON_THE_GROUND:  # lifted, where the clip has it down
                                lifts, up = lifts + 1, True
                            elif up and above < 0.005:
                                up = False
                            landing.append(above)
                        self.assertLessEqual(lifts, 1, f"{pace!r} let go after {1.5 + i * 1.1 / 16:.3f} s, foot {side}")
                        coming_down = [(a - b) * 60 for a, b in zip(landing, landing[1:]) if b < 0.005 < a]
                        self.assertLessEqual(max(coming_down, default=0), softest, f"{pace!r} let go after {1.5 + i * 1.1 / 16:.3f} s, foot {side}")

    def test_let_go_they_come_to_stand_and_stay(self):
        for watched in self.each("hold D\nhold Shift\nwait 2\nlet go D\nwait 6\nwatch 0.1 watched.txt\nwait 30\nwatch 8 watched.txt\n"):
            self.assertEqual(self.clips(watched), ["Idle_Loop"])
            for places in watched.balls:
                self.assertLess(max(math.dist(places[0], place) for place in places), 0.002)


if __name__ == "__main__":
    unittest.main()
