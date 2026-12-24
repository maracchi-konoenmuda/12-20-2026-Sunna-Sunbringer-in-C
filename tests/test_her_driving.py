"""Those who were taken out of the game, driven by keys: how still their feet are, held against their own clips, and which of these they go by.
Only who has them can run these."""

import math
import struct
import sys
import tempfile
import unittest

from hidden_run import ROOT
from those_here import ASSETS, FILES, of_the_body

sys.path.insert(0, str(ROOT / "tools"))
import measure_driving as measured  # noqa: E402

ROWS = range(3000, 3012)  # the search has not seen these

# Degrees that a knee may be off from the clip alone: as they come to stand, as they do so from turning round to the side, and by how much more it
# may change its pace from one 60th of a second to the next; and the same two on their way. Sunbringer's clip of running draws her right foot forward by 2 to
# 3 cm while it stands. The viewer holds it still, so her knee is off by 7.2 for a moment as it leaves the ground, and changes its pace by 5.3.
# As she stops from a run it is off by 2.1, and changes its pace by 0.32 more than in the clip. Lindverne's clip of stopping from a run draws her right foot along the ground by 4.7 cm.
# In the viewer it goes there a little later, so her knee is off by 7.6 for a moment, as that leg is stretched, and
# bends out of that by 1.1 more to the next 60th of a second. On her way it is off by no more than 1.4.
# Campus Lead's clip of setting off at a walk draws her right foot along the ground by 2.5 cm before it leaves it. The viewer holds it still, so that leg, which is nearly stretched by then, is off by 13 for a
# moment, and bends out of it smoothly. From turning round to the side she is off by 3.4.
# As she stops from a run her left knee changes its pace by 1.17 more than in the clip, 1.34 s into it. It straightens as there, but gets to all but straight, further than which the viewer lets no leg reach, a 60th of
# a second earlier, and stops there at once, where the clip slows it down. It never goes back, is off by 1.7 at most, and stays so for 0.15 s. The clip itself changes the pace of that knee by 2.35 a little
# earlier. In pictures from close by, a 60th apart, the two cannot be told apart, so it is left. The knee that the owner saw twitch bent by 15 degrees and straightened again.
KNEES = {"Summer": (2, 3, 0.3, 7, 4), "Sunbringer": (2.5, 3, 0.35, 8, 6), "Lindverne": (8, 3, 1.2, 2, 2), "CampusLead": (2, 3.5, 1.3, 14, 2)}

# Seconds within which they walk after turning round to the side, and run after turning back. Sunbringer is there after 3.05 and 2.12: her clips for that are longer.
SOON = {"Summer": (3, 2), "Sunbringer": (3.2, 2.3), "Lindverne": (3, 2), "CampusLead": (3, 2)}


def whose(data, of_each):
    """What is theirs in a table of what is known of each, by the name in their clips."""
    return next((theirs for name, theirs in of_each.items() if name in data.clips[data.driven[0][0]]["name"]), None)


def between(a, b):
    """How far round it is from one way to another, in degrees."""
    return abs((b - a + 180) % 360 - 180)


def bend(report, side):
    """How far a knee is bent, in degrees."""
    hip, knee, ankle = (of_the_body(report, f"{side} {joint}") for joint in ("Thigh", "Calf", "Foot"))
    thigh, calf = [b - a for a, b in zip(hip, knee)], [b - a for a, b in zip(knee, ankle)]
    return math.degrees(math.acos(min(sum(a * b for a, b in zip(thigh, calf)) / math.hypot(*thigh) / math.hypot(*calf), 1)))


def bend_of_the_clip(data, clip, leg, seconds):
    """All clips bend a knee about its own z alone."""
    pose = min(int(seconds * clip["rate"]), clip["frames"] - 2)
    a, b = (abs(math.degrees(2 * math.atan2(*data.key(clip, 1, leg[1], at, 4)[2:]))) for at in (pose, pose + 1))
    return a + (b - a) * (seconds * clip["rate"] - pose)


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

    def test_they_leave_one_clip_for_another_as_their_controller_in_town_has_it(self):
        """Some of what their controllers in town say, as it was read from the game: by which frame of the run they stop on which foot, and that
        they go into the stopping clip at its beginning, mixing the two for a fifth or a tenth of a second; how far into the end of a walk they go,
        by how far into their stride they are; that a run begins where the clip that sets off leaves it; and that they stand once a stop is over.
        Sunbringer stops from a run only as certain frames are passed, and walks on from turning round to the side once frame 39 has come; Lindverne and Campus Lead do so too, by frames of their own."""
        def found(data, leaves, wish, at):
            names = [data.clips[clip]["name"].split("_MainCity_")[-1].split("_MC_")[-1] for clip, *_ in data.driven]
            for number in range(len(data.crossings) // measured.CROSSING):
                c = struct.unpack_from("<9I3f", data.crossings, measured.CROSSING * number)
                if names[c[0]] == leaves and c[4] & wish and c[1] <= at <= c[2] and not c[5]:
                    return names[c[6]], c[7], round(c[9], 3), round(c[10], 3), round(c[11], 3)
        STAND, WALK, RUN = 1, 2, 4
        theirs = {
            "Summer": {
                ("Run_Loop", STAND, 21): ("Run_End_L", 0, 0, 0, 0.2), ("Run_Loop", STAND, 22): ("Run_End_R", 0, 0, 0, 0.2),
                ("Walk_Loop", STAND, 50): ("Walk_End_L", 0, -0.244, 0.667, 0.2), ("Run_Start", WALK, 104): ("Run_Loop", 1, 0.6, 0, 0.1),
                ("Run_End_L", STAND, 188): ("Idle_Loop", 1, 0, 0, 0.1), ("Run_Loop", WALK, 37): ("RunToWalk", 1, 0, 0, 0.1),
                ("TurnAround_L", WALK, 0): ("Walk_Start", 0, 0, 0, 0.2),
            },
            "Sunbringer": {
                ("Run_Loop", STAND, 1): ("Run_End_L", 0, 0, 0, 0.1), ("Run_Loop", STAND, 18): ("Run_End_R", 1, 0, 0, 0.1),
                ("Run_Loop", STAND, 19): None, ("Run_Loop", STAND, 40): ("Run_End_L", 1, 0, 0, 0.1),
                ("Run_Start", STAND, 34): ("Run_End_R", 0, 0, 0, 0.1), ("Run_Start", STAND, 35): ("Run_End_L", 0, 0, 0, 0.1),
                ("Walk_Loop", STAND, 26): ("Walk_End_02_R", 0, 0, 1, 0.1), ("Run_Start", RUN, 92): ("Run_Loop", 1, 0.633, 0, 0.1),
                ("Run_End_L", STAND, 190): ("Idle_Loop", 1, 0, 0, 0.1), ("Run_Loop", WALK, 24): ("RunToWalk", 1, 0, 0, 0.1),
                ("TurnAround_L", WALK, 38): None, ("TurnAround_L", WALK, 39): ("Walk_Start", 0, 0, 0, 0.2),
                ("TurnAround_R", WALK, 38): None, ("TurnAround_R", RUN, 39): ("Run_Start", 0, 0, 0, 0.2),
            },
            "Lindverne": {
                ("Run_Loop", STAND, 2): ("Run_End_R", 0, 0, 0, 0.1), ("Run_Loop", STAND, 17): ("Run_End_L", 1, 0, 0, 0.1),
                ("Run_Loop", STAND, 18): None, ("Run_Loop", STAND, 37): ("Run_End_R", 1, 0, 0, 0.1),
                ("Run_Start", STAND, 33): ("Run_End_R", 0, 0, 0, 0.1), ("Run_Start", STAND, 34): ("Run_End_L", 0, 0, 0, 0.1),
                ("Walk_Loop", STAND, 20): ("Walk_End_R", 0, 0.05, 0.812, 0.1), ("Run_Start", RUN, 84): ("Run_Loop", 1, 0.233, 0, 0.1),
                ("Run_End_L", STAND, 254): ("Idle_Loop", 1, 0, 0, 0.1), ("Run_Loop", WALK, 3): ("RunToWalk", 1, 0, 0, 0.1),
                ("TurnAround_L", WALK, 34): None, ("TurnAround_L", WALK, 35): ("Walk_Start", 0, 0, 0, 0.2),
                ("TurnAround_R", WALK, 34): None, ("TurnAround_R", RUN, 35): ("Run_Start", 0, 0, 0, 0.2),
            },
            "CampusLead": {
                ("Run_Loop", STAND, 14): None, ("Run_Loop", STAND, 15): ("Run_End_L", 1, 0, 0, 0.1), ("Run_Loop", STAND, 36): ("Run_End_R", 1, 0, 0, 0.1),
                ("Run_Start", STAND, 8): ("Run_Start_End", 0, 0, 0, 0.1), ("Run_Start", STAND, 9): ("Run_End_R", 0, 0, 0, 0.1),
                ("Run_Start", STAND, 28): ("Run_End_R", 0, 0, 0, 0.1), ("Run_Start", STAND, 29): ("Run_End_L", 0, 0, 0, 0.1), ("Run_Start", STAND, 49): None,
                ("Walk_Loop", STAND, 26): ("Walk_End_R", 0, 0.069, 0.625, 0.1), ("Walk_Loop", STAND, 27): ("Walk_End_02_L", 0, -0.375, 0.833, 0.1),
                ("Run_Start", RUN, 104): ("Run_Loop", 1, 0.6, 0, 0.1), ("Run_End_L", STAND, 188): ("Idle_Loop", 1, 0, 0, 0.1),
                ("Run_Loop", WALK, 38): ("RunToWalk", 1, 0, 0, 0.1), ("TurnAround_L", WALK, 42): None, ("TurnAround_L", WALK, 43): ("Walk_Start", 0, 0, 0, 0.2),
                ("TurnAround_R", WALK, 42): None, ("TurnAround_R", RUN, 43): ("Run_Start", 0, 0, 0, 0.2),
            },
        }
        for data in self.those:
            for (leaves, wish, at), there in (whose(data, theirs) or {}).items():
                with self.subTest(leaves=leaves, at=at):
                    self.assertEqual(found(data, leaves, wish, at), there)

    def test_feet_slide_no_more_than_in_the_clips_also_by_rows_of_random_keys(self):
        for data, assets in zip(self.those, self.assets):
            in_clips = [shift for shifts in measured.shifts_in_clips(data).values() for shift in shifts]
            driven = [(shift, row) for row, watched in zip(ROWS, measured.run_all(assets, [measured.row_of_keys(row) for row in ROWS]))
                      for shift in watched.shifts()]
            self.assertGreater(len(driven), 100 * len(ROWS))
            self.assertLessEqual(max(driven)[0], max(in_clips), f"row {max(driven)[1]}")
            self.assertLessEqual(measured.mean([shift for shift, _ in driven]), measured.mean(in_clips))

    def test_there_is_no_jump_by_rows_of_random_keys(self):
        """The hips are at most so far off the middle between where they were a 60th of a second before and after. Most of all where the game
        cuts one mixing of two clips short by another, as keys pressed one after the other quickly have it: it mixes how they were then, which
        goes nowhere, into the next."""
        for assets in self.assets:
            for row, watched in zip(ROWS, measured.run_all(assets, [measured.row_of_keys(row) for row in ROWS])):
                apart, cut_short = watched.roughness_apart()
                self.assertGreater(cut_short, 0, "no mixing was cut short, so nothing was told apart")
                self.assertLess(apart, 0.03, f"row {row}")
                self.assertLess(cut_short, 0.07, f"row {row}")  # 6.4 cm, the most of 300 rows of tools/measure_driving.py; the owner accepted it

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
        for data, assets in zip(self.those, self.assets):
            walks, runs = whose(data, SOON)
            expected = [
                ("hold S\nwatch 2.5 watched.txt\n", ["Run_Start", "Run_Loop"]),
                ("hold Ctrl\nhold S\nwatch 2.5 watched.txt\n", ["Walk_Start", "Walk_Loop"]),
                (f"hold Ctrl\nhold D\nwatch {walks} watched.txt\n", ["TurnAround_L", "Walk_Start", "Walk_Loop"]),
                (f"hold Ctrl\nhold A\nwatch {walks} watched.txt\n", ["TurnAround_R", "Walk_Start", "Walk_Loop"]),
                (f"hold S\nwait 2.5\nlet go S\nhold W\nwatch {runs} watched.txt\n", ["Run_TurnBack", "Run_Loop"]),  # at once, from any pose
                ("hold S\nwait 2.5\nwatch 0.02 watched.txt\nhold Ctrl\nwatch 3 watched.txt\n", ["Run_Loop", "RunToWalk", "Walk_Loop"]),
            ]
            for script, names in expected:
                watched, _ = measured.run(assets, "press H\n" + script)
                self.assertEqual([name for name in self.clips(watched) if name != "Idle_Loop"], names, script)
        for pace, end in (("", "Run_End_"), ("hold Ctrl\n", "Walk_End_")):
            for watched in self.each(f"{pace}hold S\nwait 2.5\nlet go S\nwatch 6 watched.txt\n"):
                self.assertRegex(" ".join(self.clips(watched)), rf"^\S+ {end}\S+ Idle_Loop$")
    def test_turned_round_they_walk_on_as_soon_as_their_controller_lets_them(self):
        """Sunbringer's names frame 39 of the clip for a turn to the side, Lindverne's 35, Campus Lead's 43. Sunna's names none, and she goes on once the clip has turned her, which it has at
        48. It is the same for right round, and for a key that is pressed only when that frame is long over."""
        for data, assets in zip(self.those, self.assets):
            leaves = whose(data, {"Summer": 48, "Sunbringer": 39, "Lindverne": 35, "CampusLead": 43})
            for key in "DAW":
                watched, _ = measured.run(assets, f"press H\nhold Ctrl\nhold {key}\nwatch 1.5 watched.txt\n")
                frames = [seconds * 60 for name, seconds in zip(watched.names, watched.seconds) if "TurnAround" in name]
                self.assertIn("Walk_Start", watched.names[-1], key)
                self.assertAlmostEqual(max(frames), leaves, delta=2, msg=key)
            for wait in (0.6, 1.5):
                watched, _ = measured.run(assets, f"press H\nhold Ctrl\nhold D\nwait 0.2\nlet go D\nwait {wait}\nwatch 0.05 watched.txt\nhold D\nwatch 0.1 watched.txt\n")
                self.assertIn("TurnAround", watched.names[0], wait)
                self.assertIn("Walk_Start", watched.names[-1], wait)

    def test_a_mixing_cut_short_is_forgotten_as_another_clip_is_picked(self):
        """With all of their clips, as those that only drive them have none to pick: a mood, which each of them has. They stop as they have only just begun to
        set off, or to sprint. Campus Lead's controller has no stop at that moment: she runs on until one, so she sprints a little longer first and is watched until then."""
        for file, data in zip(FILES, map(measured.Data, FILES)):
            by = {data.clips[which]["name"] for which, *_ in data.driven}
            if not by:
                continue
            sprints, until = whose(data, {"CampusLead": (0.2, 0.22)}) or (0.05, 0.12)
            for keys, before, until in (("hold W\nwait 0.02\nlet go W\n", "Run_Start_End", 0.12),
                                        (f"hold W\nwait 1\nhold Shift\nwait {sprints}\nlet go Shift\nlet go W\n", "Sprint_Loop", until)):
                watched, _ = measured.run(ASSETS, f"press H\n{keys}watch {until} watched.txt\npress 3\nwatch 0.5 watched.txt\n", file.stem)
                picked = next(i for i, name in enumerate(watched.names) if name not in by)
                self.assertIn(before, "".join(watched.names[:picked]), file.stem)
                self.assertTrue(watched.cut_short[picked - 1], f"{file.stem}: no mixing was cut short after {before}")
                self.assertFalse(any(watched.cut_short[picked:]), f"{file.stem}: {before}")

    def test_asked_another_way_as_they_turn_round_they_are_not_flung_about(self):
        """However late in the clip that turns them it is asked, they turn no faster than that clip and the most that is theirs together."""
        for data, assets in zip(self.those, self.assets):
            scripts = [f"press H\nhold Ctrl\nhold D\nwait {wait / 60:.4f}\nlet go D\nhold {key}\nwatch 1 watched.txt\n" for wait in range(30, 56, 3) for key in "AWS"]
            at_most = data.numbers[4]  # radians to the second, as they stand or set off
            by_the_clip = 0
            for which, kind, *_ in data.driven:
                if kind == 5:  # turns round where they stand
                    (at, keys), = [track for (moves, _), track in data.clips[which]["tracks"].items() if moves == 5]
                    turns = [2 * math.degrees(math.atan2(y, w)) for _, y, _, w in struct.iter_unpack("<4f", data.data[at:at + 16 * keys])]
                    by_the_clip = max(by_the_clip, *(between(a, b) * data.clips[which]["rate"] for a, b in zip(turns, turns[1:])))
            for script, watched in zip(scripts, measured.run_all(assets, scripts)):
                self.assertTrue(any("TurnAround" in name for name in watched.names) or "Walk_Start" in watched.names[0], script)
                fastest = max(between(a, b) / (now - then) for a, b, then, now in zip(watched.turned, watched.turned[1:], watched.times, watched.times[1:])
                              if now - then > 0.01)
                self.assertLess(fastest, 1.05 * (by_the_clip + math.degrees(at_most)), script)
                off = [(turned - watched.turned[-1] + 180) % 360 - 180 for turned in watched.turned]
                late = [-far if off[0] > 0 else far for far in off[len(off) // 4:]]
                self.assertLess(max(late), 1, f"turned past the way asked: {script}")

    def test_coming_to_stand_they_lift_a_foot_at_most_once_and_set_it_down_softly(self):
        """Let go at any moment of a stride: a foot that is put right as they stop is lifted once where the clip has it down, and not again as soon as it is
        down; and it comes down no faster than a foot does in their clips that stop. The owner saw a thigh twitch when it was lifted twice. A
        foot that is still coming down from the stride while the two clips are mixed is not lifted.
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
                        lifts, up, landing, was = 0, False, [], None
                        for ball, down, name, seconds in zip(watched.balls[side], watched.down[side], watched.names, watched.seconds):
                            rises, was = was is not None and ball[1] > was + 0.0005, ball[1]
                            if name not in own:
                                continue
                            ys, pose = own[name][side], seconds * clips[name]["rate"]
                            at = min(int(pose), len(ys) - 2)
                            clip_has = ys[at][1] + (ys[at + 1][1] - ys[at][1]) * min(pose - at, 1)
                            above = ball[1] - clip_has
                            if not up and above > 0.01 and rises and not down and clip_has < measured.ON_THE_GROUND:  # lifted, where the clip has it down
                                lifts, up = lifts + 1, True
                            elif up and above < 0.005:
                                up = False
                            landing.append(above)
                        self.assertLessEqual(lifts, 1, f"{pace!r} let go after {1.5 + i * 1.1 / 16:.3f} s, foot {side}")
                        coming_down = [(a - b) * 60 for a, b in zip(landing, landing[1:]) if b < 0.005 < a]
                        self.assertLessEqual(max(coming_down, default=0), softest, f"{pace!r} let go after {1.5 + i * 1.1 / 16:.3f} s, foot {side}")

    def test_coming_to_stand_they_bend_their_knees_as_in_the_clip_alone(self):
        """Let go at any moment of a stride, as they have only just set off, or as they turn round to the side: from where both feet stay down to the end of the clip, and as they
        stand. The owner saw a knee twitch, which bent by up to 15 degrees more than in the clip for a quarter of a second: a foot was lifted that was only a few millimetres off."""
        moments = [1.5 + i * 1.1 / 16 for i in range(16)] + [0.05, 0.1, 0.15, 0.25, 0.5]
        ways = [(f"{pace}hold S\nwait {held:.4f}\nlet go S\n", 0) for pace in ("hold Ctrl\n", "", "hold Shift\n") for held in moments]
        ways += [(f"hold Ctrl\nhold {key}\nwait 0.25\nlet go {key}\n", 1) for key in "AD"]
        for data, assets in zip(self.those, self.assets):
            clips, rests = {clip["name"]: clip for clip in data.clips}, {}
            for which, kind, _, _, marks in data.driven:
                if kind in (0, 3, 5):  # stands, stops, turns round
                    rests[data.clips[which]["name"]] = len(marks) - next((i for i, down in enumerate(reversed(marks)) if down != 3), len(marks))
            whole = max(240, round(60 * max(clips[name]["length"] for name in rests)) + 40)  # until they stand, whichever clip brings them there
            for (script, which), film in zip(ways, measured.look_all(assets, ["press H\n" + script for script, _ in ways], whole)):
                looks = [(report["clip"], float(report["moment"].split()[0]), report) for report in film if report["driven"] == "yes"]
                self.assertEqual(looks[-1][0], data.clips[data.driven[0][0]]["name"], "they have not come to stand")
                looks = [look for look in looks if look[0] in rests and look[1] * clips[look[0]]["rate"] > rests[look[0]] + 2]
                self.assertGreater(len(looks), 60)
                for side, leg in zip("LR", data.legs):
                    seen = [(name, seconds, bend(report, side), bend_of_the_clip(data, clips[name], leg, seconds)) for name, seconds, report in looks]
                    for name, seconds, driven, alone in seen:
                        self.assertLess(abs(driven - alone), whose(data, KNEES)[which], f"{script!r}, {name} at {seconds:.2f} s, {side}")
                    for (first, _, a, x), (_, _, b, y), (name, seconds, c, z) in zip(seen, seen[1:], seen[2:]):
                        if name == first:
                            self.assertLess(abs(a - 2 * b + c), abs(x - 2 * y + z) + whose(data, KNEES)[2], f"{script!r}, {name} at {seconds:.2f} s, {side}")

    def test_setting_off_and_on_their_way_they_bend_their_knees_as_in_the_clip_alone(self):
        """Straight ahead, from standing and from a walk into a run, once the clip before is mixed out. A foot of Sunna's that was about to land was lifted
        once more, which put a knee off by 12 degrees with a jerk of 11 to 14. Now one is off by 6.6 as its foot leaves the ground, and smoothly."""
        MIXED = 16  # 60ths of a second: no mixing of two clips takes longer
        ways = [f"{pace}hold S\n" for pace in ("", "hold Ctrl\n", "hold Shift\n")]
        ways += [f"hold Ctrl\nhold S\nwait {1.5 + i / 10:.2f}\nlet go Ctrl\n" for i in range(11)]
        for data, assets in zip(self.those, self.assets):
            clips = {clip["name"]: clip for clip in data.clips}
            on_their_way = {data.clips[which]["name"]: kind for which, kind, *_ in data.driven if kind in (1, 2)}  # set off, go
            seen = set()
            for script, film in zip(ways, measured.look_all(assets, ["press H\n" + script for script in ways], 150)):
                looks, began = [(report["clip"], float(report["moment"].split()[0]), report) for report in film], 0
                for i in range(1, len(looks) - 1):
                    name, seconds, _ = looks[i]
                    if name != looks[i - 1][0]:
                        began = i
                    if name not in on_their_way or i - began < MIXED or not looks[i - 1][1] < seconds < looks[i + 1][1] or looks[i + 1][0] != name:
                        continue
                    seen.add(on_their_way[name])
                    for side, leg in zip("LR", data.legs):
                        a, b, c = (bend(report, side) - bend_of_the_clip(data, clips[name], leg, at) for _, at, report in looks[i - 1:i + 2])
                        self.assertLess(abs(b), whose(data, KNEES)[3], f"{script!r}, {name} at {seconds:.2f} s, {side}")
                        self.assertLess(abs(a - 2 * b + c), whose(data, KNEES)[4], f"a jerk: {script!r}, {name} at {seconds:.2f} s, {side}")
            self.assertEqual(seen, {1, 2}, "they did not set off, or never came to go on")

    def test_what_hangs_on_them_is_flung_no_further_than_in_their_clips(self):
        """Cape, hair, ribbons, wings: however they are driven, none of its bones gets further from the hips than in some clip they are driven by, nor
        further down. The animators keyed all of Sunbringer's in each of these clips, so nothing of it swings by itself on top of that."""
        script, step = "press H\n", "report\nwait 0.05\n"
        for keys, seconds in (("hold D", 1.5), ("let go D/hold A", 1), ("hold Shift", 1.5), ("hold W", .5), ("let go A", .3), ("let go W/hold S", .4), ("let go S/let go Shift", 1),
                              ("hold Ctrl/hold W", 1.5), ("let go W/hold A", 1), ("let go Ctrl", .4), ("let go A/hold D", 1.2), ("let go D", 1.5)):
            script += keys.replace("/", "\n") + "\n" + step * round(seconds * 20)
        for file, data in zip(FILES, map(measured.Data, FILES)):
            if not data.driven:
                continue
            seen = measured.reports(ASSETS, script, file.stem)
            hangs = {name for report in seen for which in ("keyed", "swings") for name in report.get(which, "").split(", ") if name}
            number = {name: i for i, (name, *_) in enumerate(data.bones)}
            hips = data.bones[data.legs[0][0]][1]
            furthest, lowest = dict.fromkeys(hangs, 0), dict.fromkeys(hangs, math.inf)
            for clip in {which for which, *_ in data.driven}:
                for pose in range(0, data.clips[clip]["frames"], 2):
                    places = measured.places(data, data.clips[clip], pose, [hips, *(number[name] for name in hangs)])
                    for name in hangs:
                        furthest[name] = max(furthest[name], math.dist(places[hips], places[number[name]]))
                        lowest[name] = min(lowest[name], places[number[name]][1])
            if whose(data, {"Sunbringer": True}):
                self.assertEqual({report.get("swings", "") for report in seen}, {""})
            hangs = {name for name in hangs if furthest[name] < 2}  # what is put away far under the ground is not seen
            self.assertGreater(len(hangs), 50, file.stem)
            for i, report in enumerate(seen):
                middle = [float(x) for x in report[f"bone {data.bones[hips][0]}"].split()]
                for name in hangs:
                    place = [float(x) for x in report[f"bone {name}"].split()]
                    self.assertLess(math.dist(middle, place), furthest[name] + 0.03, f"{file.stem}, {name}, {report['clip']} after {i / 20:.2f} s")
                    self.assertGreater(place[1], lowest[name] - 0.03, f"{file.stem}, {name}, {report['clip']} after {i / 20:.2f} s")

    def test_let_go_they_come_to_stand_and_stay(self):
        for watched in self.each("hold D\nhold Shift\nwait 2\nlet go D\nwait 6\nwatch 0.1 watched.txt\nwait 30\nwatch 8 watched.txt\n"):
            self.assertEqual(self.clips(watched), ["Idle_Loop"])
            for places in watched.balls:
                self.assertLess(max(math.dist(places[0], place) for place in places), 0.002)


if __name__ == "__main__":
    unittest.main()
