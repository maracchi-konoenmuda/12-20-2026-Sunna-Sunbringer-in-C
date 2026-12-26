"""tools/dance_from_video/: three made-up dancers who stand and lift an arm, a made-up reading of them, and one fault put in at a time, which the check is to name; and that nothing beside a gap changes when it is laid in."""

import json
import pathlib
import struct
import sys
import tempfile
import unittest

import numpy as np

from hidden_run import ROOT

sys.path[:0] = [str(ROOT / "tools" / "dance_from_video"), str(ROOT / "tools")]
import check  # noqa: E402
import lay_in  # noqa: E402
import readings  # noqa: E402
import trio_dance  # noqa: E402
import whole_song  # noqa: E402

FRAMES, RATE, BEGINS = 150, 60, 10.0  # they dance from the tenth second of the song on
SECONDS = BEGINS + np.arange(FRAMES) / RATE
# A camera one metre over the floor that looks straight ahead; the dancers are four metres away and face it.
STUDIO = {"focal": 1000, "middle": [960, 540], "size": [1920, 1080], "height": 1.0, "pitch": 0, "roll": 0, "mirror": {"left": 3.0, "along": 0}}
AWAY = 4.0
SPOTS = {"C": (0.0, 0.0), "L": (-1.5, 0.0), "R": (1.5, 0.0)}  # where each stands on the stage


def body():
    """Where the joints of somebody are who stands, in each frame. Her left is at +x, for she faces +z."""
    those = {"Pelvis": (0, 0.80, 0), "Spine1": (0, 1.00, 0), "Spine2": (0, 1.10, 0), "Neck": (0, 1.25, 0), "Head": (0, 1.35, 0)}
    for x, side in (("L", 1), ("R", -1)):
        those |= {f"{x} {bone}": (across * side, high, ahead) for bone, across, high, ahead in (
            ("Thigh", 0.08, 0.77, 0), ("Calf", 0.08, 0.42, 0), ("Foot", 0.08, 0.07, 0), ("Toe0", 0.08, 0.02, 0.1), ("UpperArm", 0.12, 1.22, 0), ("Forearm", 0.2, 1.0, 0), ("Hand", 0.25, 0.8, 0), ("Finger2", 0.27, 0.7, 0))}
    return {name: np.tile(np.array(place, float), (FRAMES, 1)) for name, place in those.items()}


def dance():
    """All that check.py measures on the finished files, of three who stand where they are."""
    out = {}
    for who, (x, z) in SPOTS.items():
        stage = trio_dance.STAGE[who]
        at = {name: place + [x - stage[0], 0, z - stage[1]] for name, place in body().items()}
        for outfit in ("own", "Moonlit"):
            out[who, outfit] = {"seconds": SECONDS, "sole": {side: np.zeros(FRAMES) for side in "LR"}, "arms": {side: np.zeros(FRAMES) for side in "LR"}, "jumps": []}
        out[who, "own"] |= {"at": at, "built": {name: place[0] for name, place in body().items()}}
    return out


def eased(first, after):
    """From 0 to 1 between these frames."""
    x = np.clip((np.arange(FRAMES) - first) / (after - first), 0, 1)
    return x * x * (3 - 2 * x)


class Dances(unittest.TestCase):
    """The reading lies in a folder as the steps write it. Each test may change what the dancers did before it is written."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)
        (self.folder / "camera.json").write_text(json.dumps(STUDIO), encoding="utf-8")
        for module in (whole_song, readings, check):
            self.put(module, "CAMERA", self.folder / "camera.json")
        self.put(check, "carried_from", lambda: [(self.folder, BEGINS, BEGINS, BEGINS + FRAMES / RATE)])
        self.dancers = {who: body() for who in "CLR"}
        self.shown = {who: np.ones(FRAMES) for who in "CLR"}  # how much of each is to be seen
        self.ours = dance()

    def put(self, module, name, value):
        self.addCleanup(setattr, module, name, getattr(module, name))
        setattr(module, name, value)

    def write(self):
        names = ["Hips", "Head"] + [side + joint for side in ("Left", "Right") for joint in ("Foot", "ToeBase", "ToeEnd")]
        bones = ["Pelvis", "Head"] + [f"{x} {bone}" for x in "LR" for bone in ("Foot", "Toe0", "Toe0")]
        for who, at in self.dancers.items():
            places = np.stack([at[bone] for bone in bones], 1) * [-1, -1, -1] + [0, STUDIO["height"], AWAY]  # they face the camera, for which y goes down and z away
            points = places[..., :2] / places[..., 2:] * STUDIO["focal"] + STUDIO["middle"]
            np.savez(self.folder / f"{who}-joints.npz", names=names, camera=places, turned=np.tile([0.0, 0, 0, 1], (*places.shape[:2], 1)), points=points)
        seen = np.stack([np.arange(160)[None] < (160 * self.shown[who])[:, None] for who in "CLR"], 1)
        np.savez(self.folder / "outlines.npz", masks=np.packbits(seen[:, :, None], axis=-1))

    def over(self):
        """The names of the checks that find something, after what each has said was looked at as well."""
        self.write()
        self.lines, self.good = check.looked_over(self.ours)
        for line in self.lines:
            self.assertNotIn("FELL OVER", line)
        return [name.__name__ for name, line in zip(check.CHECKS, self.lines) if line.startswith("OVER")]

    def test_who_dances_as_the_dancers_do_passes(self):
        self.assertEqual(self.over(), [])
        self.assertTrue(self.good, "\n".join(self.lines))

    def test_an_arm_in_the_skirt_is_said_with_who_when_and_how_deep(self):
        self.ours["L", "Moonlit"]["arms"]["R"][60:72] = 0.08
        self.assertEqual(self.over(), ["arms_in_clothes"])
        self.assertIn("8.0 cm  Lindverne's right arm, Moonlit, 11.0 to 11.2 s", self.lines[0])
        self.assertFalse(self.good)

    def test_a_sole_in_the_floor(self):
        self.ours["C", "own"]["sole"]["L"][30:40] = -0.02
        self.assertEqual(self.over(), ["soles_in_floor"])

    def step(self, lifted):
        """Eldreda goes half a metre with one foot, as the dancer does, who lifts it."""
        goes, up = 0.5 * eased(50, 75), 0.12 * np.sin(np.pi * np.clip((np.arange(FRAMES) - 50) / 25, 0, 1))
        for name in ("L Toe0", "L Foot"):
            for at in (self.dancers["R"], self.ours["R", "own"]["at"]):
                at[name][:, 0] += goes
            self.dancers["R"][name][:, 1] += up
        if lifted:
            self.ours["R", "own"]["sole"]["L"] += up

    def test_a_step_goes_over_the_floor(self):
        self.step(lifted=True)
        self.assertEqual(self.over(), [])

    def test_a_step_that_is_only_pushed_along_the_floor(self):
        self.step(lifted=False)
        self.assertEqual(self.over(), ["feet_dragged"])

    def test_a_foot_may_be_drawn_in_along_the_floor_where_the_dancer_is_seen_to_do_so(self):
        for at in (self.dancers["R"], self.ours["R", "own"]["at"]):
            for name in ("L Toe0", "L Foot"):
                at[name][:, 0] += 0.5 * eased(50, 75)
        self.assertEqual(self.over(), [])
        self.shown["R"][45:80] = 0.2  # now another stands in front of them, and what was read there is a guess
        self.assertEqual(self.over(), ["feet_dragged"])

    def test_a_foot_that_creeps_while_the_dancers_stands(self):
        for name in ("R Toe0", "R Foot"):
            self.ours["C", "own"]["at"][name][:, 2] += 0.2 * eased(20, 130)
        self.assertEqual(self.over(), ["standing_feet_slide"])

    def test_a_head_that_sways_over_feet_that_stand(self):
        sway = 0.02 * np.sin(np.arange(FRAMES) / RATE * 2 * np.pi * 1.5)
        self.ours["L", "own"]["at"]["Head"][:, 0] += sway
        self.assertEqual(self.over(), ["heads_sway"])
        self.dancers["L"]["Head"][:, 0] += sway
        self.assertEqual(self.over(), [], "the dancer does the same")

    def test_a_shoulder_that_stays_down_under_a_raised_arm(self):
        at = self.ours["L", "own"]["at"]
        for name, high in (("L Forearm", 0.2), ("L Hand", 0.4), ("L Finger2", 0.5)):
            at[name][40:100] = at["L UpperArm"][40:100] + [0.05, high, 0]
        self.assertEqual(self.over(), ["shoulders_too_low"])

    def test_two_who_stand_too_near(self):
        for place in self.ours["L", "own"]["at"].values():
            place[:, 0] += 0.85
        self.assertEqual(self.over(), ["too_near"])
        self.assertIn("the least is 65.0 cm  Dracaene and Lindverne", self.lines[check.CHECKS.index(check.too_near)])

    def test_a_hand_that_goes_through_somebody_else(self):
        ours, stage = self.ours["R", "own"]["at"], trio_dance.STAGE["R"]
        for name in ("Forearm", "Hand", "Finger2"):
            ours[f"R {name}"][50:60] = [-stage[0], 1.1, 0.05 - stage[1]]
        self.assertIn("arms_in_another", self.over())

    def test_hair_that_jumps(self):
        self.ours["R", "Moonlit"]["jumps"] = [(30, 90.0, "Ctr_Hair_01")]
        self.assertEqual(self.over(), ["hair_and_cloth_jump"])
        still, turned = [0, 0, 0, 1.0], [0, 0, 0.5, 0.75**0.5]
        self.assertEqual(check.jumps(np.array([still, still, turned, turned, turned])).round().tolist(), [0, 60, 60, 0, 0])

    def test_it_says_where_it_could_not_look(self):
        self.shown["C"][60:90] = 0.2
        self.over()
        self.assertIn("not looked at, hidden behind another: Dracaene 11.0 to 11.5 s", self.lines[check.CHECKS.index(check.heads_sway)])

    def test_a_check_that_has_nothing_to_look_at_is_not_passed(self):
        self.put(check, "carried_from", lambda: [])
        self.over()
        self.assertFalse(self.good)
        self.assertTrue(self.lines[check.CHECKS.index(check.standing_feet_slide)].startswith("NOT LOOKED AT"))

    def test_a_check_that_falls_over_is_not_passed(self):
        self.write()
        del self.ours["L", "own"]["at"]["Head"]
        lines, good = check.looked_over(self.ours)
        self.assertFalse(good)
        self.assertIn("FELL OVER     heads sway: KeyError: 'Head'", lines)
        self.assertEqual(len(lines), len(check.CHECKS))

    def test_where_a_shoe_is_on_the_floor_is_known_to_the_centimetre(self):
        self.dancers["C"]["L Toe0"][:] = [0.4, readings.BALL, 1.0]
        self.write()
        self.assertEqual(readings.on_the_floor(self.folder, "C", "Left")[70].round(3).tolist(), [-0.4, AWAY - 1.0])


def movement_file(frames, number, bones=("Bip001", "Bip001 Pelvis"), shapes=("Fac_Eye_Close",)):
    """A movement file as tools/movement.py writes it, in which every number is the same."""
    file = b"MOTION01" + struct.pack("<IfII", frames, RATE, len(bones), len(shapes))
    for name, size in [(bone, 7) for bone in bones] + [(shape, 1) for shape in shapes]:
        file += name.encode().ljust(64, b"\0") + np.full(frames * size, number, "<f4").tobytes()
    return file


class LaidIn(unittest.TestCase):
    def test_only_the_frames_of_the_gap_change(self):
        film, piece = movement_file(10, 1.0), movement_file(3, 2.0)
        made = lay_in.with_frames(film, piece, 4, 7, 4)
        self.assertEqual(len(made), len(film))
        for at, size in lay_in.tracks(made):
            rows = np.frombuffer(made, "<f4", 10 * size // 4, at).reshape(10, -1)
            self.assertEqual(rows[:, 0].tolist(), [1, 1, 1, 1, 2, 2, 2, 1, 1, 1])

    def test_frames_that_are_not_there_and_other_bones_are_refused(self):
        film = movement_file(10, 1.0)
        for piece in (movement_file(2, 2.0), movement_file(3, 2.0, bones=("Bip001", "Bip001 Spine")), movement_file(3, 2.0, bones=("Bip001",))):
            with self.assertRaises(ValueError):
                lay_in.with_frames(film, piece, 4, 7, 4)

    def test_the_stretches_join_without_a_hole_from_the_first_frame_to_the_last(self):
        those = [line.split() for line in whole_song.stretches().splitlines()]
        dances = [(int(first), int(count)) for kind, first, count, *_ in those if kind == "dances"]
        self.assertEqual([first for first, _ in dances] + [whole_song.ALL], [0] + [first + count for first, count in dances])

    def test_every_part_of_the_video_is_taken_where_it_was_read(self):
        for folder, begins, since, until in whole_song.carried_from():
            many = next((count for part, (_, count) in whole_song.PARTS.items() if folder == whole_song.WORK / part), 900)
            self.assertLess(since, until)
            self.assertLessEqual(begins, since)
            self.assertLessEqual(until, begins + many / RATE + 0.2, folder)


if __name__ == "__main__":
    unittest.main()
