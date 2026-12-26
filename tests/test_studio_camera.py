"""tools/studio_camera.py: a made-up room is looked at by a camera that is turned and pushed, and where it stood is found again."""

import json
import pathlib
import sys
import tempfile
import unittest

import numpy as np

from hidden_run import ROOT
from test_poses import STUDIO

sys.path.insert(0, str(ROOT / "tools"))
import poses  # noqa: E402
import studio_camera  # noqa: E402

try:
    import cv2
except ImportError:
    cv2 = None

SAID = dict(STUDIO, height=0.8, pitch=-4, roll=1, mirror={"left": 2.4, "along": 0})
FLOOR = np.array([[-1, 0, 6], [2, 0, 5], [1.7, 0, 2.6], [2, 0.06, 5]])
WALL = np.array([[-0.8, 1.2, 0], [0.2, 2, 0], [1, 1.1, 0], [1.6, 1.8, 0], [0.5, 0.7, 0], [-0.3, 1.5, 0]]) + [0, 0, 1] * (6 - (np.array([[-0.8], [0.2], [1], [1.6], [0.5], [-0.3]]) + 1) / 3)


def room(studio):
    """What somebody would write down who looks at the first picture."""
    seen = lambda places, mirrored=False: studio.see(np.array(places), mirrored).tolist()
    points = {f"wall {k}": {"at": at, "wall": "back"} for k, at in enumerate(seen(WALL))}
    points |= {"far": {"at": seen(FLOOR)[1], "high": 0}, "near": {"at": seen(FLOOR)[2], "high": 0}, "board": {"at": seen(FLOOR)[3], "high": 0.06}}
    points["in the mirror"] = {"at": seen(WALL, True)[5], "wall": "back", "mirrored": True}
    return {"second": 0.1, "walls": {"back": seen(FLOOR[:2])}, "points": points}


class Rooms(unittest.TestCase):
    def setUp(self):
        self.studio = poses.Studio(SAID)
        self.room = studio_camera.Room(self.studio, room(self.studio))
        self.there = np.concatenate([WALL, FLOOR[1:4], self.studio.mirror[None, :3, :3] @ WALL[5] + self.studio.mirror[:3, 3]])

    def test_it_knows_where_the_points_are(self):
        self.assertLess(np.abs(self.room.places - self.there).max(), 1e-6)

    def test_a_point_of_which_nobody_says_how_far_away_it_is_is_named(self):
        with self.assertRaisesRegex(studio_camera.Wrong, "5, 6.*no wall"):
            studio_camera.Room(self.studio, {"second": 0, "points": {"somewhere": {"at": [5, 6]}}})

    def test_a_push_is_told_from_a_turn(self):
        """As in the video: 9 cm down and 3 to the left, and tipped a little. One point is taken for something else, and one is hidden."""
        was = np.array([-0.02, 0.01, 0.005, -0.03, -0.09, 0.02])
        marks = self.room.seen(was[:3], was[3:])
        marks[0] += 30
        marks[2] = np.nan
        found, believed = self.room.solved(marks)
        self.assertLess(np.abs(found[3:] - was[3:]).max(), 0.01)
        self.assertEqual(believed.tolist(), [1, 3, 4, 5, 6, 7, 8, 9])
        self.assertIsNone(self.room.solved(np.where(np.arange(len(marks))[:, None] < 7, np.nan, marks)), "three points are too few")

    def test_a_picture_turned_back_shows_far_things_where_they_were(self):
        turn, far = np.array([-0.02, 0.01, 0.005]), np.array([[300, 200, 9000], [-2000, 900, 8000.0]])
        now = (far - self.studio.eye) @ (studio_camera.turned(turn) @ self.studio.turn).T @ self.studio.lens.T
        back = now @ studio_camera.back_to_the_first(self.studio, turn).T
        self.assertLess(np.abs(back[:, :2] / back[:, 2:] - self.studio.see(far)).max(), 1e-6)

    def test_all_beats_together_correct_a_point_that_was_thought_too_far_away(self):
        luck = np.random.default_rng(3)
        rows = [np.concatenate([luck.normal(0, 0.01, 3), luck.normal(0, 0.05, 3)]) for _ in range(30)]
        marks = [self.room.seen(row[:3], row[3:]) for row in rows]
        eye = self.studio.eye
        self.room.places[7] = eye + (self.room.places[7] - eye) * 1.06
        before = np.linalg.norm(self.room.places[7] - self.there[7])
        found = studio_camera.settled(self.room, marks, [self.room.solved(those)[0] for those in marks])
        self.assertLess(np.linalg.norm(self.room.places[7] - self.there[7]), before * 0.7)
        self.assertEqual(found.shape, (30, 6))

    def test_it_is_held_steady_and_a_push_stays_a_push(self):
        pushed = np.zeros((40, 3))
        pushed[20:, 1] = -0.09
        shaken = pushed.copy()
        shaken[[5, 12, 30], 0] = 0.05
        self.assertEqual(studio_camera.steady(shaken).tolist(), pushed.tolist())

    def test_a_beat_at_which_nothing_is_seen_lies_between_the_others(self):
        self.assertEqual(studio_camera.between([None, np.zeros(6), None, np.full(6, 2.0)])[:, 0].tolist(), [0, 0, 1, 2])
        with self.assertRaisesRegex(studio_camera.Wrong, "no beat"):
            studio_camera.between([None])

    def test_the_beats_have_the_seconds_of_the_song(self):
        beats = studio_camera.beats()
        self.assertEqual((len(beats), list(beats)[:5]), (496, ["001.1", "001.2", "001.3", "001.4", "002.1"]))
        self.assertAlmostEqual(beats["033.1"], 49.340, places=2)

    def test_each_beat_gets_its_studio(self):
        those = studio_camera.studios(self.studio, {"001.1": {"pushed": [0, -0.1, 0]}}, ["001.1"])
        self.assertAlmostEqual(those[0].eye[1], 0.7)
        with self.assertRaisesRegex(studio_camera.Wrong, "002.1"):
            studio_camera.studios(self.studio, {}, ["002.1"])


@unittest.skipIf(cv2 is None, "OpenCV is not there")
class Films(unittest.TestCase):
    """A film of the room, painted here: a mark of its own at each point. After the third beat the camera is pushed."""

    def test_the_picture_of_each_beat_is_lined_up_and_its_camera_found(self):
        studio = poses.Studio(SAID)
        there, luck = studio_camera.Room(studio, room(studio)), np.random.default_rng(1)
        marks = [cv2.resize(luck.integers(0, 255, (8, 8), np.uint8), (44, 44), interpolation=cv2.INTER_NEAREST) for _ in there.at]
        beats = {name: second for name, second in list(studio_camera.beats().items())[:12]}
        pushed, turn = np.array([-0.03, -0.09, 0.0]), np.array([-0.01, 0.004, 0.002])
        with tempfile.TemporaryDirectory(prefix="sunna film ") as folder:
            folder = pathlib.Path(folder)
            film = cv2.VideoWriter(str(folder / "film.avi"), cv2.VideoWriter_fourcc(*"MJPG"), 15, (1920, 1080))
            for f in range(round(list(beats.values())[-1] * 15) + 3):
                late = f / 15 > list(beats.values())[7] + 0.1
                picture = np.full((1080, 1920, 3), 128, np.uint8)
                for mark, (x, y) in zip(marks, there.seen(turn * late, pushed * late)):
                    i, j = int(x) - 25, int(y) - 25
                    picture[j:j + 50, i:i + 50] = cv2.warpAffine(mark, np.float64([[1, 0, x - i - 21.5], [0, 1, y - j - 21.5]]), (50, 50), borderValue=128)[..., None]
                film.write(picture)
            film.release()
            cameras = studio_camera.line_up(folder / "film.avi", studio, room(studio), folder / "beats", beats)
            self.assertEqual(list(cameras), list(beats))
            self.assertEqual(sorted(path.name for path in (folder / "beats").iterdir()), sorted([*(f"{name}.jpg" for name in beats), "cameras.json", "studio.json"]))
            self.assertEqual(json.loads((folder / "beats/cameras.json").read_text()), cameras)
            for k, one in enumerate(cameras.values()):
                self.assertLess(np.abs(np.array(one["pushed"]) - pushed * (k > 7)).max(), 0.015, k)
            # In the lined-up picture the turning is taken back, and what is left is by how much the push has each point go aside.
            first, last = (studio_camera.picture_at(folder / "beats" / f"{list(beats)[k]}.jpg", cv2.IMREAD_GRAYSCALE) for k in (0, -1))
            for (x, y), goes in zip(there.seen(np.zeros(3), np.zeros(3)), there.seen(np.zeros(3), pushed)):
                i, j = int(x) - 12, int(y) - 12
                at = cv2.minMaxLoc(cv2.matchTemplate(last[j - 60:j + 85, i - 60:i + 85], first[j:j + 25, i:i + 25], cv2.TM_CCOEFF_NORMED))[3]
                self.assertLess(np.abs(np.array(at) - 60 - (goes - [x, y])).max(), 4)


if __name__ == "__main__":
    unittest.main()
