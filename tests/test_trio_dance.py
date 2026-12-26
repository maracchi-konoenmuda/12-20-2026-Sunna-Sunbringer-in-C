"""The dance of three as the files say that tools/trio_dance.py writes: made of a made-up figure and a made-up motion."""

import json
import os
import pathlib
import re
import struct
import subprocess
import sys
import tempfile
import unittest

import numpy as np

import made_up_dance
from hidden_run import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import hand_in_hand  # noqa: E402
import mmd_motion as mmd  # noqa: E402
import motion_faults  # noqa: E402
import movement  # noqa: E402
import steps  # noqa: E402
import stretches  # noqa: E402
import trio_dance  # noqa: E402

BEGINS = 48.111        # seconds: where in the song the motion begins
RATE = 60
AGAIN = 56 * 4 * 60 / 156  # seconds: 56 bars of four beats, 156 a minute
LATER = 5169           # frames: that many
CHORUS_2 = 143.96, 158.57  # from the third beat of bar 94 to the first of bar 104
DROP_2 = 172.417, 184.36    # from the first beat of bar 113 until its last pose
LARGER = {"C": 1.0, "L": 1.146, "R": 1.246}  # than the figure: metres on the stage are so many times those in the file
SIDES = "LR"
STAGE = {"C": (0, 0), "L": (-1.0, -0.85), "R": (1.0, -0.85)}
# Before the motion they stand hand in hand, from the third beat of bar 23 until bar 25; the files begin with bar 22, when they set off for it.
SETS_OFF, HOLDS, LETS_GO = 32.4172, 34.7250, 37.0326
EARLIER = 942          # frames: from there until the motion begins
APART = 0.70           # metres from one to the next, of those made up
KEY_POSES = {"Hand in hand": {
    "C": {"stands": [0, 0], "arms": {"L": {"holds": "L R", "points": [0.7, -0.7, 0], "palm": [0, 0, 1]}, "R": {"holds": "R L", "points": [0.7, -0.7, 0], "palm": [0, 0, 1]}}},
    "L": {"stands": [-APART, 0], "arms": {"R": {"holds": "C L", "points": [0.5, -0.8, 0], "palm": [0, 0, -1]}, "L": {"points": [0.6, -0.8, 0], "bends": 12}}},
    "R": {"stands": [APART, 0], "arms": {"L": {"holds": "C R", "points": [0.5, -0.8, 0], "palm": [0, 0, -1]}, "R": {"points": [0.6, -0.8, 0], "bends": 12}}}}}


def frame(seconds):
    return round((seconds - BEGINS) * RATE)


class Movement:
    """What one of the files says from some frame on, and where each bone is in the world by that."""

    def __init__(self, path, first=0):
        data = path.read_bytes()
        assert data[:8] == b"MOTION01"
        self.frames, self.rate, bones, shapes = struct.unpack_from("<IfII", data, 8)
        at, self.place, self.turn, self.shapes = 24, {}, {}, {}
        for _ in range(bones):
            called = data[at:at + 64].rstrip(b"\0").decode()
            keys = np.frombuffer(data, "<f4", 7 * self.frames, at + 64).reshape(self.frames, 7)
            self.place[called], self.turn[called] = keys[:, :3], keys[:, 3:]
            at += 64 + 28 * self.frames
        for _ in range(shapes):
            self.shapes[data[at:at + 64].rstrip(b"\0").decode()] = np.frombuffer(data, "<f4", self.frames, at + 64)
            at += 64 + 4 * self.frames
        assert at == len(data)
        self.frames -= first
        self.place, self.turn, self.shapes = ({called: keys[first:] for called, keys in those.items()} for those in (self.place, self.turn, self.shapes))
        self.at, self.round = {}, {}
        for called, parent, place, turn in made_up_dance.bones():
            place, turn = self.place.get(called, np.array([place])).astype(float), self.turn.get(called, np.array([turn])).astype(float)
            if parent:
                w, v = self.round[parent][:, 3:], self.round[parent][:, :3]
                place = self.at[parent] + place + 2 * np.cross(v, np.cross(v, place) + w * place)
                turn = np.stack(made_up_dance.both(self.round[parent].T, turn.T), 1)
            self.at[called], self.round[called] = place, turn


def apart(a, b):
    """The most degrees between two rows of turns."""
    return np.degrees(2 * np.arccos(np.clip(np.abs(np.sum(a * b, -1)), 0, 1))).max()


class TheDance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(prefix="sunna dance ")
        cls.addClassCleanup(folder.cleanup)
        cls.folder = folder = pathlib.Path(folder.name)
        (folder / "Sunna.character").write_bytes(made_up_dance.figure())
        for who, file, bip in (("C", "Sunbringer.Campus-Lead.form", "Bip003"), ("L", "Sunbringer.Lindverne.form", "Bip002"), ("R", "Sunbringer.character", "Bip001")):
            (folder / file).write_bytes(made_up_dance.figure(LARGER[who], bip, {"C": 80, "L": 60, "R": 45}[who], ("Her_MC_Idle_Loop", "Her_MC_Walk_Loop"), {"C": "Cpl_", "L": "Wis_", "R": ""}[who]))
            (folder / f"{who}.vmd").write_bytes(made_up_dance.motion({"C": 0, "L": 0.05, "R": -0.05}[who], who == "L", who == "C"))
        (folder / "made").mkdir()
        (folder / "made/key poses.json").write_text(json.dumps(KEY_POSES), encoding="utf-8")
        done = subprocess.run([sys.executable, ROOT / "tools/trio_dance.py", *(folder / f"{who}.vmd" for who in "CLR"), folder / "Sunna.character", folder / "made"],
                              capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        if done.returncode:
            raise AssertionError(done.stderr)
        cls.said = done.stdout
        cls.whole = {who: Movement(folder / f"made/{who}.motion") for who in "CLR"}
        cls.dance = {who: Movement(folder / f"made/{who}.motion", EARLIER) for who in "CLR"}  # from the motion on

    def on_the_stage(self, who, bone, rows):
        """Where it is in the world there, by the whole file."""
        return self.whole[who].at[bone][rows] * LARGER[who] + np.insert(np.array(STAGE[who], float), 1, 0)

    def held(self):
        return slice(round((HOLDS - SETS_OFF) * RATE), round((LETS_GO - SETS_OFF) * RATE))

    def test_hands_that_are_to_touch_do_and_stay_together(self):
        """Palm on palm: the middle of one is where that of the other is, and they come from both sides."""
        for (one, x), (other, y) in ((("C", "R"), ("R", "L")), (("C", "L"), ("L", "R"))):
            palms, ways = [], []
            for who, side in ((one, x), (other, y)):
                hand, finger = (self.on_the_stage(who, f"Bip001 {side} {bone}", self.held()) for bone in ("Hand", "Finger2"))
                palms.append(hand + 0.75 * (finger - hand))
                ways.append(finger - hand)
            between = palms[1] - palms[0]
            far = np.linalg.norm(between, axis=1)
            self.assertLess(far.max(), 0.045)
            self.assertLess(np.ptp(between, axis=0).max(), 0.002, "and they do not slip")
            self.assertGreater(between[:, 2].min(), 0.025, "hers, whose palm looks back, is in front of the other, and not in it")
            self.assertLess(np.abs(between[:, :2]).max(), 0.02)
            sideways = [way[:, 0] / np.linalg.norm(way, axis=1) for way in ways]
            self.assertLess((sideways[0] * sideways[1]).max(), 0)

    def test_hands_come_to_one_another_and_leave_from_the_side_that_they_hold(self):
        """So near that fingers meet, hers whose palm looks back is in front of the other, also on the way."""
        first, last = self.held().start, self.held().stop
        for (one, x), (other, y) in ((("C", "R"), ("R", "L")), (("C", "L"), ("L", "R"))):
            for rows in slice(first - 30, first), slice(last, last + 30):
                palms = []
                for who, side in ((one, x), (other, y)):
                    hand, finger = (self.on_the_stage(who, f"Bip001 {side} {bone}", rows) for bone in ("Hand", "Finger2"))
                    palms.append(hand + 0.75 * (finger - hand))
                between = palms[1] - palms[0]
                near = np.linalg.norm(between[:, :2], axis=1) < 0.12
                self.assertGreater(near.sum(), 5)
                self.assertGreater(between[near, 2].min(), 0.02, f"{one} and {other}")

    def test_to_hold_hands_their_limbs_keep_their_lengths_and_their_elbows_bend_one_way(self):
        built = {called: np.linalg.norm(place) for called, _, place, _ in made_up_dance.bones()}
        for who, one in self.whole.items():
            for x, side in (("L", -1), ("R", 1)):
                for bone in ("UpperArm", "Forearm", "Hand", "Calf", "Foot"):
                    called = f"Bip001 {x} {bone}"
                    self.assertLess(np.abs(np.linalg.norm(one.place.get(called, np.array([[built[called], 0, 0]])), axis=1) - built[called]).max(), 1e-6, called)
                shoulder, elbow, wrist = (one.at[f"Bip001 {x} {bone}"][self.held()] for bone in ("UpperArm", "Forearm", "Hand"))
                bent = np.degrees(np.arccos(np.clip(np.sum((elbow - shoulder) * (wrist - elbow), 1) / 0.2 / 0.17, -1, 1)))
                self.assertGreater(bent.min(), 4, "not as straight as a rod")
                self.assertLess(bent.max(), 60)
                self.assertLess((elbow - (shoulder * 0.17 + wrist * 0.2) / 0.37)[:, 2].max(), -0.002, "her elbow is behind her arm")
                turn = one.turn[f"Bip001 {x} Forearm"][self.held()]
                self.assertLess(np.abs(turn[:, [0, 2]]).max(), 1e-6)
                self.assertGreater((turn[:, 1] * turn[:, 3] * -side).min(), 0, "so that the hand comes forwards")

    def test_a_key_pose_that_cannot_be_is_refused_in_words(self):
        """Too far from one another; a hand that is held by one side only; one of the three without a pose; and a file that is not there."""
        stands = {who: movement.Figure(self.folder / file).clip(clip).part(0, 5) for who, (file, clip) in trio_dance.STANDS_BY.items()}

        def changed(change):
            pose = json.loads(json.dumps(KEY_POSES["Hand in hand"]))
            change(pose)
            return pose
        for change, said in ((lambda pose: pose["R"].update(stands=[1.6, 0]), "too short by .* cm to hold the hand of .: they are to stand nearer"),
                             (lambda pose: pose["R"]["arms"]["L"].pop("holds"), "C R holds R L, but not the other way round"),
                             (lambda pose: pose.pop("R"), "The key pose is of C, L, and those who dance are C, L, R")):
            with self.assertRaisesRegex(movement.Wrong, said):
                hand_in_hand.standing_so(changed(change), stands)
        for change, said in ((lambda pose: pose["C"].pop("stands"), 'C needs "stands"'),
                             (lambda pose: pose["C"]["arms"].pop("L"), 'and "arms" with L and R'),
                             (lambda pose: pose["C"]["arms"]["L"].update(points=[1, 0]), 'The arm C L needs "points"'),
                             (lambda pose: pose["C"]["arms"]["L"].pop("palm"), 'The arm C L holds a hand, so it needs "palm"'),
                             (lambda pose: pose["C"]["arms"]["L"].update(holds="C L"), "C is to hold a hand of her own"),
                             (lambda pose: pose["L"]["arms"]["L"].pop("bends"), 'The arm L L holds nobody, so it needs "bends"')):
            (self.folder / "wrong.json").write_text(json.dumps({"Hand in hand": changed(change)}), encoding="utf-8")
            with self.assertRaisesRegex(movement.Wrong, said):
                hand_in_hand.read(self.folder / "wrong.json", "Hand in hand")
        (self.folder / "wrong.json").write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(movement.Wrong, "is not written as JSON is"):
            hand_in_hand.read(self.folder / "wrong.json", "Hand in hand")
        with self.assertRaisesRegex(movement.Wrong, "There is no .*none.json"):
            hand_in_hand.read(self.folder / "none.json", "Hand in hand")
        with self.assertRaisesRegex(movement.Wrong, 'has no key pose "A bow"'):
            hand_in_hand.read(self.folder / "made/key poses.json", "A bow")

    def test_their_shoulders_help_little_and_their_backs_not_at_all(self):
        for one in self.whole.values():
            for x in SIDES:
                self.assertLess(apart(one.turn[f"Bip001 {x} Clavicle"][self.held()], np.array([[0, 0, 0, 1.0]])), 12)
            for bone in ("Spine", "Spine1", "Spine2"):
                self.assertLess(apart(one.turn[f"Bip001 {bone}"][self.held()], np.array([[0, 0, 0, 1.0]])), 0.1)

    def test_they_stand_there_side_by_side_on_feet_that_stay(self):
        for who, where in (("C", 0), ("L", -APART), ("R", APART)):
            hips = self.on_the_stage(who, "Bip001", self.held())
            self.assertLess(np.abs(hips[:, [0, 2]] - [where, 0]).max(), 0.01)
            self.assertGreater(np.ptp(hips[:, 1]), 0.001, "she breathes")
            for x in SIDES:
                for bone in ("Foot", "Toe0"):
                    self.assertLess(np.ptp(self.on_the_stage(who, f"Bip001 {x} {bone}", self.held()), axis=0).max(), 0.002)
                self.assertAlmostEqual(float(self.on_the_stage(who, f"Bip001 {x} Toe0", self.held())[0, 1]), 0.01 * LARGER[who], delta=0.02)

    def test_the_arm_that_holds_nobody_points_where_the_key_pose_says(self):
        for who, x, side in (("L", "L", -1), ("R", "R", 1)):
            shoulder, hand = (self.on_the_stage(who, f"Bip001 {x} {bone}", self.held()) for bone in ("UpperArm", "Hand"))
            way = (hand - shoulder) / np.linalg.norm(hand - shoulder, axis=1, keepdims=True)
            self.assertGreater((way @ [0.6 * side, -0.8, 0]).min(), np.cos(np.radians(3)))

    def test_they_come_from_where_the_viewer_has_them_and_go_back_in_steps(self):
        for who, one in self.whole.items():
            self.assertEqual(one.frames, self.dance[who].frames + EARLIER)
            self.assertLess(np.abs(one.at["Bip001"][0, [0, 2]]).max(), 0.001)
            self.assertLess(apart(one.turn["Bip001 L UpperArm"][:1], np.array([made_up_dance.about("z", {"C": 80, "L": 60, "R": 45}[who])])), 1)
            ways = []
            for x in SIDES:
                ball, ankle = one.at[f"Bip001 {x} Toe0"][:EARLIER], one.at[f"Bip001 {x} Foot"][:EARLIER]
                self.assertGreater(ball[:, 1].min(), -0.005)
                ways.append(np.maximum(*(np.linalg.norm(np.diff(it, axis=0), axis=1) for it in (ball, ankle))) * RATE)
            self.assertLess(np.minimum(*ways)[:EARLIER - 30].max(), 0.02, "both feet go at once")
            self.assertLess(np.max(ways), 2.5)

    def test_nothing_leaps_on_the_way_there_and_back(self):
        for one in self.whole.values():
            for called, turn in one.turn.items():
                by_a_frame = np.linalg.norm(np.diff(turn * np.where(np.sum(turn * turn[0], 1) < 0, -1, 1)[:, None], 2, axis=0), axis=1)
                most = max(1.25 * by_a_frame[EARLIER:EARLIER + 3000].max(), 0.006)
                for join in self.held().start, self.held().stop, EARLIER:
                    self.assertLess(by_a_frame[join - 5:join + 4].max(), most, f"{called} at frame {join}")
                self.assertLess(by_a_frame[:EARLIER].max(), max(most, 0.035), called)  # that is 4 degrees, as a knee does that bends for a step

    def test_what_comes_again_is_the_same_56_bars_later_but_for_where_they_stand(self):
        self.assertAlmostEqual(LATER / RATE, AGAIN, delta=0.5 / RATE)
        for one in self.dance.values():
            for begins, ends in (CHORUS_2, DROP_2):
                again = np.arange(frame(begins) + 1, frame(ends))
                first = again - LATER
                for called, turn in one.turn.items():
                    self.assertLess(np.abs(turn[again] - turn[first]).max(), 1e-6, called)
                for called, much in one.shapes.items():
                    self.assertLess(np.abs(much[again] - much[first]).max(), 1e-6, called)
                for called, place in one.place.items():
                    way = place[again] - place[first]
                    self.assertLess(np.abs(way - (way[0] if called == "Bip001" else 0)).max(), 1e-6, called)
                    self.assertAlmostEqual(float(way[0, 1]), 0, places=6)

    def test_the_first_time_it_is_the_motion_and_then_the_games_own_clip(self):
        """By what the made-up ones are: a head that nods by 8 degrees each half second, and an arm that swings by 50 in the clip, which begins at 38.13 s."""
        for one in self.dance.values():
            for second, degrees in ((10, 8), (10.5, -8), (20, 8)):
                self.assertLess(apart(one.turn["Bip001 Head"][[round(second * RATE)]], np.array([made_up_dance.about("x", -degrees)])), 0.01)
            for f in (2400, 2600, 2800):
                in_clip = (f / RATE - 38.13) * RATE / 739 * np.pi * 2
                self.assertLess(apart(one.turn["Bip001 R UpperArm"][[f]], np.array([made_up_dance.about("z", 50 * np.sin(6 * in_clip))])), 0.1)

    def test_their_eyes_move_as_in_the_motion_in_the_clip_and_as_each_stands(self):
        """By the made-up ones: 10 degrees to and fro in the motion, of which two thirds are as much as the game's eyes move, 6 in the clip of the dance, and 3 in those in which they stand."""
        for one in self.dance.values():
            for x in SIDES:
                eye = one.turn[f"Skn_{x}_Eye"]
                straight = np.array([made_up_dance.about("y", 90)])
                for (begins, ends), degrees in (((10, 30), 6.6), ((39, 47), 6), ((frame(105) / RATE, frame(140) / RATE), 3)):
                    self.assertAlmostEqual(float(apart(eye[round(begins * RATE):round(ends * RATE)], straight)), degrees, delta=0.2)

    def crossings(self):
        """Of who changes places, for each time: the movement, its frames, and at each of them which way the pelvis looks, ahead and to its left."""
        one = self.dance["L"]
        for begins, ends in ((26.70, 28.90), (32.80, 35.08)):
            rows = np.arange(round(begins * RATE), round(ends * RATE) + 1)
            x, y, z, w = one.round["Bip001 Pelvis"][rows].T
            ahead = np.stack([2 * (x * z + w * y), 1 - 2 * (x * x + y * y)], 1)
            ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
            self.assertGreater(np.linalg.norm((one.at["Bip001"][rows[-1]] - one.at["Bip001"][rows[0]])[[0, 2]]), 0.7)
            yield one, rows, ahead, np.stack([-ahead[:, 1], ahead[:, 0]], 1)  # x is to the right of whoever looks along z

    def test_who_changes_places_never_crosses_her_legs(self):
        for one, rows, _, left in self.crossings():
            apart = np.sum((one.at["Bip001 L Toe0"][rows] - one.at["Bip001 R Toe0"][rows])[:, [0, 2]] * left, 1)
            self.assertGreater(apart.min(), 0.03)

    def test_she_does_so_in_six_steps_on_feet_that_stay_where_they_are_down(self):
        for one, rows, _, _ in self.crossings():
            for x in SIDES:
                ball = one.at[f"Bip001 {x} Toe0"][rows]
                high, fast = ball[:, 1] - np.median(ball[:, 1][ball[:, 1] < ball[:, 1].min() + 0.02]), np.linalg.norm(np.diff(ball[:, [0, 2]], axis=0), axis=1) * RATE
                up = high > 0.012
                self.assertIn(int((up[1:] & ~up[:-1]).sum()), (2, 3), "three each, of which the first may go on from the dance")
                self.assertLess(high.max(), 0.13)
                stands = (np.abs(high[1:]) < 0.002) & (np.abs(high[:-1]) < 0.002)
                self.assertGreater(stands.mean(), 0.3)
                self.assertLess(fast[stands].max(), 0.05)
                self.assertLess(fast[(high[1:] < 0.01) & (high[:-1] < 0.01)].max(), 0.8, "it brushes over the floor")
            stride = np.linalg.norm((one.at["Bip001 L Toe0"][rows] - one.at["Bip001 R Toe0"][rows])[:, [0, 2]], axis=1).max() * LARGER["L"]
            self.assertLess(stride, 0.65, "she lunges")

    def test_she_goes_slowly_and_then_fast(self):
        """Not at one speed: that looks as if she were drawn along."""
        for one, rows, _, _ in self.crossings():
            hips = one.at["Bip001"][rows]
            way = (hips[-1] - hips[0])[[0, 2]]
            far = (hips - hips[0])[:, [0, 2]] @ way / (way @ way)  # from 0 to 1
            fast = np.gradient(far) * len(far)  # 1 is as fast as on the mean
            self.assertGreater(fast.max(), 1.7)
            self.assertLess(fast.max(), 2.4)
            self.assertAlmostEqual(fast.argmax() / len(far), 0.53, delta=0.06)
            self.assertLess(far[len(far) // 5], 0.06, "she gathers first")
            self.assertLess(far.max(), 1.03, "she does not go to and fro as she arrives")

    def test_her_hips_come_down_once_and_go_up_once(self):
        """Between the first landing and that of the foot which stays she is as high all the time."""
        for (one, _, _, _), first, stays in zip(self.crossings(), (27.17, 33.32), (28.32, 34.48)):
            high = one.at["Bip001"][round(first * RATE):round(stays * RATE), 1]
            self.assertLess(np.ptp(high), 0.004)

    def test_she_recovers_as_that_foot_lands_and_all_of_her_comes_to_rest_softly(self):
        one, lands, stands = self.dance["L"], round(28.32 * RATE), round(29.20 * RATE)

        def speed(bone):
            """How fast it turns as its parent sees it, in degrees a second, from that moment on."""
            turn = one.turn[f"Bip001 {bone}".strip()][lands:stands]
            return np.degrees(2 * np.arccos(np.clip(np.abs(np.sum(turn[1:] * turn[:-1], 1)), 0, 1))) * RATE
        # Until 28.73 s: soon after it her shoulder moves.
        rests = round(28.73 * RATE) - lands
        hips = np.linalg.norm(np.diff(one.at["Bip001"][lands:stands], axis=0), axis=1)[:rests] * RATE
        self.assertLess(np.diff(hips[12:]).max(), 0.01, "slower and slower")
        self.assertLess(hips[-1], 0.25 * hips.max())
        left = []
        for bone in ("", "Spine2", "L UpperArm"):
            fast = speed(bone)[:rests]
            self.assertGreater(fast.max(), 10, bone)
            self.assertLess(fast[-1], 0.6 * fast.max(), f"{bone} is to be slower already")
            self.assertLess(np.abs(np.diff(fast)).max(), 0.35 * fast.max(), f"{bone} is not to stop at once")
            left.append(fast[-1] / fast.max())
        self.assertLess(left[0], left[2], "her pelvis is there before her arms")

    def test_then_her_left_shoulder_goes_forward_and_the_right_one_back_after_it(self):
        """From the beat at 29.306 s to the next, as Lindverne has it in the game; most of the way back at 30.3 s."""
        one, begins = self.dance["L"], round(29.2 * RATE)
        rows = slice(begins, round(30.35 * RATE))
        ways = {x: mmd.turned(one.turn[f"Bip001 {x} Clavicle"][rows], np.tile([-1.0 if x == "L" else 1.0, 0, 0], (rows.stop - begins, 1))) for x in SIDES}
        forward, up = ({x: np.degrees(np.arcsin(way[:, k])) for x, way in ways.items()} for k in (2, 1))
        top, after = forward["L"].argmax(), forward["R"].argmin()
        self.assertAlmostEqual(29.2 + top / RATE, 29.7, delta=0.05)
        self.assertAlmostEqual(forward["L"][top], 12, delta=2)
        self.assertLess(np.abs(up["L"]).max(), 5, "not up")
        self.assertAlmostEqual(forward["R"][after], -8, delta=2)
        self.assertAlmostEqual((after - top) / RATE, 0.1, delta=0.05)
        self.assertLess(forward["L"][-1], 0.4 * forward["L"][top])
        self.assertGreater(forward["L"][-1], 0.15 * forward["L"][top], "a rest of it stays for a while")

    def test_her_shoulders_come_after_her_chest_as_she_steps(self):
        """The motion holds them still there."""
        one, rows = self.dance["L"], slice(round(26.9 * RATE), round(27.15 * RATE))
        for x, side in (("L", -1.0), ("R", 1.0)):
            way = mmd.turned(one.turn[f"Bip001 {x} Clavicle"][rows], np.tile([side, 0, 0], (rows.stop - rows.start, 1)))
            self.assertGreater(np.degrees(np.arcsin(way[:, 2] * side)).max(), 2, "her chest turns to her right")

    def test_what_hangs_swings_against_a_push_and_goes_on_after_it(self):
        push = np.zeros((240, 2))
        push[:120, 0] = 2.0
        swing = steps.answers(push, 60)
        self.assertAlmostEqual(swing[119, 0], -2.0 / 9.81, delta=0.01)
        self.assertGreater(swing[120:, 0].max(), 0.01, "past where it hangs still")
        self.assertLess(np.abs(swing[-1]).max(), 0.002, "and it comes to rest")
        self.assertEqual(np.abs(swing[:, 1]).max(), 0)

    def test_an_arm_that_hangs_still_swings_back_and_out_of_that_into_its_arc(self):
        """An arm made up that hangs still until 34.6 s, and is up within 0.3 s, as in the motion; and a hand that is bent all the time but at first."""
        count, rate = 36 * RATE, RATE
        seconds = np.arange(count) / rate
        names = ["Spine2", "L UpperArm", "R Clavicle", "R UpperArm", "R Forearm", "R Hand"]
        parents, none = [-1, 0, 0, 2, 3, 4], np.tile([0, 0, 0, 1.0], (count, 1))
        up = 140 * np.clip((seconds - 34.6) / 0.3, 0, 1)  # from hanging down, over the front
        bent = 70 * np.clip((seconds - 33.55) / 0.2, 0, 1)

        def world(turns):
            """How far in front of her shoulder the hand is, and how high; and how far the hand is bent."""
            arm = mmd.both(turns[2], mmd.both(turns[3], turns[4]))
            way = mmd.turned(mmd.both(turns[2], turns[3]), np.tile([0, -0.2, 0], (count, 1))) + mmd.turned(arm, np.tile([0, -0.2, 0], (count, 1)))
            return way[:, 2], way[:, 1], np.degrees(2 * np.arccos(np.clip(np.abs(turns[5][:, 3]), 0, 1)))
        turns = {i: none.copy() for i in range(6)}
        turns[3] = stretches.turn_of(np.radians(np.outer(-up, [1, 0, 0])))
        turns[5] = stretches.turn_of(np.radians(np.outer(bent, [1, 0, 0])))
        was = world(turns)
        at = [np.zeros((count, 3)), np.tile([-0.1, 0, 0], (count, 1)), np.zeros((count, 3)), np.tile([0.1, 0, 0], (count, 1)), None, None]
        steps.arcs("L", seconds, at, turns, [none] * 6, names, parents)
        ahead, high, hand = world(turns)
        frame = lambda second: round(second * rate)
        self.assertLess(ahead[frame(34.08)], -0.05, "back first")
        self.assertEqual(np.abs(ahead[frame(33.0)]) + np.abs(ahead[frame(33.5)]), 0)
        fast = np.hypot(np.gradient(ahead), np.gradient(high)) * rate
        self.assertGreater(fast[frame(34.2):frame(34.85)].min(), 0.25, "and no pause on the way")
        leaps = [np.abs(np.diff(one))[:frame(34.8)].max() for one in (fast, np.hypot(np.gradient(was[0]), np.gradient(was[1])) * rate)]
        self.assertLess(leaps[0], 0.35 * leaps[1], "it does not fly up at once")
        for now, then in zip((ahead, high, hand), was):
            self.assertLess(np.abs(now - then)[frame(34.95):].max(), 1e-6, "it is there when it was")
        self.assertLess(hand[frame(33.75):frame(34.3)].max(), 20, "her hand hangs")

    def test_a_knee_does_not_snap_straight_and_back(self):
        """A leg of 0.68 m that is stretched to all but 1 mm within one frame and drawn in again, and one that is as straight and stays so."""
        frames = np.abs(np.arange(121) - 60)
        hip = np.zeros((121, 3))
        lands = np.stack([0 * frames, -np.maximum(0.679 - 0.015 * frames, 0.5), 0 * frames], 1)
        knee = lambda ankle: trio_dance.knee(np.linalg.norm(ankle, axis=1), 0.33, 0.35)
        self.assertGreater(np.diff(knee(lands), 2).max(), 30)
        softly, nearer = trio_dance.unsnapped(hip, lands, 0.33, 0.35)
        self.assertLessEqual(np.diff(knee(softly), 2).max(), 12.01)
        self.assertLess(nearer.max(), 0.015)
        self.assertEqual(np.abs(softly - lands)[frames > 9].max(), 0, "and only then")
        stands = np.tile([0, -0.679, 0], (121, 1))
        self.assertEqual(np.abs(trio_dance.unsnapped(hip, stands, 0.33, 0.35)[0] - stands).max(), 0)

    def test_no_knee_of_the_three_snaps_where_they_dance_by_the_motion(self):
        """One of them kicks at 10.25 s."""
        for one in self.dance.values():
            for x in SIDES:
                turn = one.turn[f"Bip001 {x} Calf"][:round(37 * RATE)]
                bend = np.degrees(2 * np.arctan2(np.linalg.norm(turn[:, :3], axis=1), np.abs(turn[:, 3])))
                self.assertLess(np.diff(bend, 2).max(), 12.5)

    def test_both_her_feet_are_down_until_her_hips_are_nearly_there(self):
        """Or she is far off balance as she closes them."""
        one, late = self.dance["L"], round(28.42 * RATE)
        ball = one.at["Bip001 L Toe0"][:, 1]
        self.assertLess(ball[late] - ball[round(28.2 * RATE)], 0.005)

    def test_as_the_shoulder_goes_back_she_is_already_on_her_way_to_the_front(self):
        one = self.dance["L"]
        hips = one.at["Bip001"]
        sets_off, step = (round(s * RATE) for s in (29.4, 30.0))
        ahead = hips[sets_off:step + 1, 2]
        self.assertGreater(ahead[-1] - ahead[0], 0.15, "her hips lead: the motion alone has them 0.12 m further here")
        self.assertGreater(np.diff(ahead).min(), -0.0005, "and never back")
        feet = {x: one.at[f"Bip001 {x} Toe0"][step, 0] for x in SIDES}
        self.assertLess(abs(hips[step, 0] - feet["L"]), abs(hips[step, 0] - feet["R"]), "her weight is on the left leg, as the right one steps")

    def test_her_weight_is_on_the_foot_that_stays_before_the_first_is_lifted(self):
        for (one, rows, _, _), goes, lands in zip(self.crossings(), "RL", (27.17, 33.32)):
            ball = {x: one.at[f"Bip001 {x} Toe0"][rows] for x in SIDES}
            lifts = round((lands - 0.3) * RATE) - rows[0]
            stays = ball["L" if goes == "R" else "R"]
            towards = (stays[0] - ball[goes][0])[[0, 2]]
            hips = one.at["Bip001"][rows][:, [0, 2]] @ towards / np.linalg.norm(towards)
            comes = hips[lifts] - (hips[0] + hips[2 * lifts]) / 2  # further towards it than before and after
            self.assertGreater(comes, 0.005)

    def test_her_pelvis_turns_there_first_and_then_her_shoulders_and_a_foot_and_her_head_stays(self):
        for one, rows, ahead, _ in self.crossings():
            wide = np.arange(rows[0] - 20, rows[0] + 40)

            def turned(bone):
                """How far it has turned about the upright line, in degrees, more than on her who does the same and stays there."""
                ways = []
                for who in "LC":
                    x, y, z, w = self.dance[who].round[f"Bip001 {bone}"][wide].T
                    ways.append(np.degrees(np.unwrap(np.arctan2(2 * (x * z + w * y), 1 - 2 * (x * x + y * y)))))
                return np.abs(ways[0] - ways[1])
            pelvis, shoulders, head = turned("Pelvis"), turned("Spine2"), turned("Head")
            sets_out = [int((way > 0.2 * way[-1]).argmax()) for way in (pelvis, shoulders)]
            self.assertGreaterEqual(sets_out[1] - sets_out[0], 3)
            self.assertGreater(pelvis[-1], shoulders[-1] + 15)
            self.assertLess(head.max(), 2)
            self.assertGreater(pelvis[30], 3, "at that frame the first foot is lifted")

    def test_between_them_each_stands_as_she_does_in_the_game(self):
        """By the made-up clips: each has the arms down by degrees of her own."""
        for who, degrees in (("C", 80), ("L", 60), ("R", 45)):
            one = self.dance[who]
            for begins, ends in ((101, 142), (161.2, 171)):
                stands = slice(frame(begins), frame(ends))
                for x, side in (("L", 1), ("R", -1)):
                    self.assertLess(apart(one.turn[f"Bip001 {x} UpperArm"][stands], np.array([made_up_dance.about("z", side * degrees)])), 0.1)
                    for what in one.at[f"Bip001 {x} Foot"], one.round[f"Bip001 {x} Foot"]:
                        self.assertLess(np.ptp(what[stands], axis=0).max(), 0.001)
                    self.assertAlmostEqual(float(one.at[f"Bip001 {x} Toe0"][stands][0, 1]), 0.01, delta=0.02)
                self.assertGreater(apart(one.turn["Bip001 Head"][stands], one.turn["Bip001 Head"][[stands.start]]), 4, "she is not to be frozen")

    def test_nothing_leaps_where_they_come_to_stand_and_dance_again(self):
        """At no bone does the speed change much more from frame to frame than where they dance."""
        for one in self.dance.values():
            for called, at in one.at.items():
                if len(at) == 1:
                    continue  # the root, which nothing moves
                sudden = np.linalg.norm(np.diff(at, 2, axis=0), axis=1)  # of the frames i to i + 2
                most = max(1.25 * sudden[:frame(98.1)].max(), 0.003)
                for join in (98.21, *CHORUS_2, *DROP_2):
                    self.assertLess(sudden[frame(join) - 5:frame(join) + 4].max(), most, f"{called} at {join} s")
                self.assertLess(sudden[frame(98.3):frame(143.8)].max(), most, called)

    def test_no_bone_turns_with_a_jerk_there(self):
        """Also those on which no other hangs, as the tips of the fingers and the toes."""
        for one in self.dance.values():
            for called, turn in one.turn.items():
                by_a_frame = np.linalg.norm(np.diff(turn * np.where(np.sum(turn * turn[0], 1) < 0, -1, 1)[:, None], 2, axis=0), axis=1)
                most = max(1.25 * by_a_frame[:frame(98.1)].max(), 0.004)
                for join in (98.21, *CHORUS_2, *DROP_2):
                    self.assertLess(by_a_frame[frame(join) - 5:frame(join) + 4].max(), most, f"{called} at {join} s")

    def test_at_the_end_each_is_where_the_viewer_has_her_stand(self):
        """The clip for that goes on from its first pose, on the spot from which the dance is counted."""
        for who, degrees in (("C", 80), ("L", 60), ("R", 45)):
            one = self.dance[who]
            self.assertLess(np.abs(one.at["Bip001"][-60:, [0, 2]]).max(), 0.001)
            self.assertLess(apart(one.turn["Bip001 L UpperArm"][-60:], np.array([made_up_dance.about("z", degrees)])), 0.1)
            self.assertLess(apart(one.turn["Bip001 Head"][-1:], np.array([[0, 0, 0, 1.0]])), 0.2)
            self.assertLess(BEGINS + one.frames / RATE, 190.88)

    def test_for_the_second_drop_they_stand_further_back_as_in_the_video(self):
        for who, back in (("C", 0.73), ("L", 0.41), ("R", 0.70)):
            hips = self.dance[who].at["Bip001"]
            for begins, metres, near in ((CHORUS_2[0], 0, 0.1), (DROP_2[0], back, 0.02)):
                f = frame(begins) + 1
                way = (hips[f] - hips[f - LATER]) * LARGER[who]
                self.assertAlmostEqual(float(-way[2]), metres, delta=near)
                self.assertAlmostEqual(float(way[0]), 0, delta=0.1)

    def test_they_get_there_in_steps(self):
        """While one foot goes the other is on the floor and stays where it is; and no knee bends the wrong way."""
        for one in self.dance.values():
            for begins, ends in ((98.3, 143.4), (158.9, 171.9), (184.6, 187.4)):
                rows = slice(frame(begins), frame(ends))
                ways = []
                for x in SIDES:
                    ball, ankle = one.at[f"Bip001 {x} Toe0"][rows], one.at[f"Bip001 {x} Foot"][rows]
                    ways.append(np.maximum(*(np.linalg.norm(np.diff(it, axis=0), axis=1) for it in (ball, ankle))) * RATE)
                    self.assertGreater(ball[:, 1].min(), -0.005)
                    self.assertLess(np.abs(np.degrees(2 * np.arcsin(one.turn[f"Bip001 {x} Calf"][rows][:, :2]))).max(), 0.1)
                    self.assertGreater((one.turn[f"Bip001 {x} Calf"][rows][:, 2] * one.turn[f"Bip001 {x} Calf"][rows][:, 3]).min(), -1e-6)
                self.assertLess(np.minimum(*ways).max(), 0.02, "both feet go at once")
                self.assertLess(np.max(ways), 2.5)

    def test_they_do_not_run_into_one_another(self):
        there = {who: one.at["Bip001"][:, [0, 2]] * LARGER[who] + STAGE[who] for who, one in self.dance.items()}
        for a, b in ("CL", "CR", "LR"):
            far = np.linalg.norm(there[a] - there[b], axis=1)
            self.assertGreater(far[frame(98.3):].min(), 0.8)

    def test_at_the_end_it_says_how_many_faults_each_has_in_each_stretch(self):
        """All together as many as tools/motion_faults.py names of the file; but for the eyes, which are to move in each stretch."""
        names = "Hand in hand", "Before chorus 1", "Chorus 1 to drop 1", "Before chorus 2", "Chorus 2", "Before drop 2", "Drop 2", "After the last"
        lines = self.said.splitlines()[-24:]
        self.assertEqual([line.split(" (")[0] for line in lines], [f"{who}, {name}" for who in "CLR" for name in names])
        for who in "CLR":
            theirs = [line.split(" s): ")[1] for line in lines if line.startswith(who)]
            named = dict(re.findall(r"^([a-z ]+): (\d+)", motion_faults.said_of(self.folder / f"made/{who}.motion", self.folder / "Sunna.character"), re.MULTILINE))
            self.assertGreater(len(named), 2, "the made-up ones are not without fault")
            for kind in set(motion_faults.KINDS) - {"dead eyes"}:
                self.assertEqual(sum(int(much) for line in theirs for much in re.findall(rf"{kind} (\d+)", line)), int(named.get(kind, 0)), f"{who}: {kind}")

    def test_it_says_of_what_stretches_it_is_joined(self):
        """tools/extract_character works out each by itself."""
        lines = [line.split(" ", 3) for line in (self.folder / "made/stretches.txt").read_text(encoding="utf-8").splitlines()]
        there = [(what, int(first), int(count), name) for what, first, count, name in lines if what != "game"]
        self.assertEqual([(what, name) for what, _, _, name in there],
                         [("dances", "Hand in hand"), ("stands", "Before chorus 1"), ("dances", "Chorus 1 to drop 1"), ("stands", "Before chorus 2"), ("dances", "Chorus 2"), ("stands", "Before drop 2"), ("dances", "Drop 2"), ("stands", "After the last")])
        self.assertEqual([first for _, first, _, _ in there], [0, 277] + [EARLIER + first for first in (0, 3007, frame(CHORUS_2[0]), frame(CHORUS_2[1]) + 1, frame(DROP_2[0]), frame(DROP_2[1]) + 1)])
        self.assertEqual(sum(there[-1][1:3]), self.whole["C"].frames)


if __name__ == "__main__":
    unittest.main()
