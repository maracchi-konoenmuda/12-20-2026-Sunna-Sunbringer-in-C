"""tools/marks.py and tools/mark_joints.py: joints are set, moved, hidden and taken back, are there again afterwards, and the reader of poses takes them as they are."""

import http.client
import json
import pathlib
import sys
import tempfile
import threading
import unittest
import unittest.mock

import numpy as np

import made_up_dance
from hidden_run import ROOT
from test_poses import STUDIO

sys.path.insert(0, str(ROOT / "tools"))
import mark_joints  # noqa: E402
import marks  # noqa: E402
import movement  # noqa: E402
import poses  # noqa: E402
import studio_camera  # noqa: E402

try:
    import cv2
except ImportError:
    cv2 = None

HER, BEAT = "Lindverne", "083.1"


class InAFolder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="sunna marks ")
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)
        self.path = self.folder / "marks.json"

    def again(self):
        """As somebody finds them who opens the file anew."""
        return marks.Marks(self.path)


class Files(InAFolder):
    def at(self, joint, mirrored=False):
        return self.again().pixels(HER, [BEAT], mirrored)[0, poses.AT[joint]].tolist()

    def test_what_was_set_is_there_again(self):
        those = marks.Marks(self.path)
        those.set(HER, BEAT, "L Hand", [100.26, 200])
        those.set(HER, BEAT, "L Hand", [40, 50], mirrored=True)
        self.assertEqual((self.at("L Hand"), self.at("L Hand", True)), ([100.3, 200], [40, 50]))
        self.assertTrue(np.isnan(self.at("R Hand")).all())
        those.set(HER, BEAT, "L Hand", [110, 210])
        self.assertEqual(self.at("L Hand"), [110, 210], "moved")
        self.assertEqual(self.again().beats(HER), [BEAT])
        self.assertEqual(self.again().beats("Sunbringer"), [])

    def test_what_is_hidden_is_not_read_but_kept(self):
        those = marks.Marks(self.path)
        those.set(HER, BEAT, "L Hand", [100, 200])
        those.hide(HER, BEAT, "L Hand")
        those.hide(HER, BEAT, "R Hand")
        self.assertTrue(np.isnan([self.at("L Hand"), self.at("R Hand")]).all())
        self.assertEqual(self.again().of(HER, BEAT)["joints"], {"L Hand": {"at": [100, 200], "hidden": True}, "R Hand": {"hidden": True}})
        those.hide(HER, BEAT, "L Hand", False)
        self.assertEqual(self.at("L Hand"), [100, 200])

    def test_what_is_taken_back_leaves_nothing_behind(self):
        those = marks.Marks(self.path)
        those.set(HER, BEAT, "L Hand", [100, 200])
        those.stands(HER, BEAT, "L", True)
        those.tell(HER, BEAT, "L forearm", -1)
        those.take_back(HER, BEAT, "L Hand")
        those.stands(HER, BEAT, "L", None)
        those.tell(HER, BEAT, "L forearm", None)
        self.assertEqual(self.again().all, {})

    def test_what_was_followed_counts_once_somebody_has_looked(self):
        those = marks.Marks(self.path)
        those.set(HER, BEAT, "L Foot", [100, 200], followed=True)
        self.assertTrue(np.isnan(self.at("L Foot")).all())
        those.seen(HER, BEAT)
        self.assertEqual(self.at("L Foot"), [100, 200])

    def test_a_file_that_is_something_else_is_left_as_it_is(self):
        for other in ("no", "[]", '{"Somebody": {}}'):
            self.path.write_text(other, encoding="utf-8")
            with self.subTest(other), self.assertRaisesRegex(marks.Wrong, "left as it is"):
                marks.Marks(self.path)
            self.assertEqual(self.path.read_text(encoding="utf-8"), other)

    def test_what_does_not_exist_is_refused(self):
        those = marks.Marks(self.path)
        for does, says in ((lambda: those.set("Kei", BEAT, "L Hand", [1, 2]), "Kei"), (lambda: those.set(HER, BEAT, "Tail", [1, 2]), "Tail"), (lambda: those.tell(HER, BEAT, "L forearm", 3), "3"),
                           (lambda: those.set(HER, BEAT, "L Hand", [1, float("nan")]), "two numbers")):
            with self.subTest(says), self.assertRaisesRegex(marks.Wrong, says):
                does()
        self.assertFalse(self.path.exists())


class Read(InAFolder):
    def test_the_reader_takes_it_as_it_is(self):
        """Somebody stands before a studio, and each of her joints is marked in the picture and in the mirror; her left hand is hidden. She comes out as she stands, and with her forearm to that side where it was told to be."""
        (self.folder / "Sunna.character").write_bytes(made_up_dance.figure(clips=("MainCity_Idle_Loop", "MainCity_Walk_Loop")))
        her = movement.Figure(self.folder / "Sunna.character")
        body, studio = poses.Body(her), poses.Studio(STUDIO)
        there = poses.joints(her.stands(), slice(0, 3)) * [-1, 1, -1] + [-1, 0, 4]
        those, beats = marks.Marks(self.path), ["083.1", "083.2", "083.3"]
        for beat, places in zip(beats, there):
            for mirrored in (False, True):
                for joint, at in zip(poses.JOINTS, studio.see(places, mirrored)):
                    those.set(HER, beat, joint, at, mirrored)
            for x in "LR":
                those.stands(HER, beat, x, True)
        known = self.again().known(HER, beats, studio, body.ball)
        self.assertTrue(known["stays"].all() and known["stands"].all())
        self.assertIsNone(known["told"])
        self.assertLess(np.linalg.norm(self.again().read(studio, body, HER, beats).places - there, axis=-1).max(), 0.05)
        those.hide(HER, "083.2", "L Hand")
        those.tell(HER, "083.2", "L forearm", 1)
        those.set(HER, "083.3", "L Toe0", studio.see(there[2, poses.AT["L Toe0"]] + [0.1, 0, 0]))
        known = self.again().known(HER, beats, [studio] * 3, body.ball)
        self.assertEqual(np.argwhere(np.isnan(known["marks"][..., 0])).tolist(), [[1, poses.AT["L Hand"]]])
        self.assertEqual(np.argwhere(known["told"]).tolist(), [[1, poses.limb("L forearm")]])
        self.assertEqual(known["stays"].tolist(), [[True, True], [False, True]])


class Pages(InAFolder):
    """The page asks and says all over HTTP, on this computer alone."""

    def setUp(self):
        super().setUp()
        beats = self.folder / "beats"
        beats.mkdir()
        (beats / "083.1.jpg").write_bytes(b"a picture")
        turned = {"turned": [0, 0, 0], "pushed": [0, 0, 0]}
        (beats / "cameras.json").write_text(json.dumps({"083.1": {"second": 126.263, **turned}, "083.2": {"second": 126.648, **turned}}))
        self.server = mark_joints.serve(mark_joints.Desk(beats, self.path), 0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def ask(self, path, says=None, **headers):
        line = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=20)
        self.addCleanup(line.close)
        line.request("GET" if says is None else "POST", path, None if says is None else json.dumps(says), {"Content-Type": "application/json", **headers})
        answer = line.getresponse()
        return answer.status, answer.read()

    def test_it_shows_the_beats_with_bar_beat_and_part_of_the_song(self):
        status, page = self.ask("/")
        self.assertEqual(status, 200)
        self.assertIn(b"<canvas", page)
        about = json.loads(self.ask("/about")[1])
        self.assertEqual(about["beats"], [{"name": "083.1", "second": 126.263, "part": "Pre-chorus 2"}, {"name": "083.2", "second": 126.648, "part": "Pre-chorus 2"}])
        self.assertEqual(about["joints"], poses.JOINTS)
        self.assertEqual(self.ask("/beats/083.1.jpg"), (200, b"a picture"))

    def test_what_is_done_on_it_is_in_the_file(self):
        about = {"who": HER, "beat": BEAT}
        for does in ({"do": "set", "joint": "L Hand", "at": [10, 20]}, {"do": "set", "joint": "R Hand", "at": [30, 40], "mirrored": True}, {"do": "hide", "joint": "L Foot", "hidden": True},
                     {"do": "stands", "foot": "R", "does": True}, {"do": "tell", "limb": "L thigh", "side": -1}):
            status, answer = self.ask("/do", about | does)
            self.assertEqual(status, 200, answer)
        there = {"joints": {"L Hand": {"at": [10, 20]}, "L Foot": {"hidden": True}}, "mirror": {"R Hand": {"at": [30, 40]}}, "stands": {"R": True}, "told": {"L thigh": -1}}
        self.assertEqual(json.loads(answer), there)
        self.assertEqual(self.again().of(HER, BEAT), there)
        self.assertEqual(json.loads(self.ask("/marks")[1]), {HER: {BEAT: there}})
        self.ask("/do", about | {"do": "take back", "joint": "L Hand"})
        self.assertNotIn("L Hand", self.again().of(HER, BEAT)["joints"])

    def test_a_second_page_on_the_same_marks_is_refused(self):
        with self.assertRaises(OSError):
            mark_joints.serve(self.server, self.server.server_port).server_close()

    def test_it_says_so_if_the_file_cannot_be_written(self):
        def full(_):
            raise OSError("the disk is full")
        with unittest.mock.patch.object(marks.Marks, "save", full):
            status, answer = self.ask("/do", {"who": HER, "beat": BEAT, "do": "set", "joint": "L Hand", "at": [1, 2]})
        self.assertEqual(status, 500)
        self.assertIn(b"NOT kept", answer)
        self.ask("/do", {"who": HER, "beat": BEAT, "do": "set", "joint": "R Hand", "at": [3, 4]})
        self.assertEqual(self.again().of(HER, BEAT), {"joints": {"R Hand": {"at": [3, 4]}}})  # and the refused one does not come along

    def test_it_refuses_what_it_cannot_do(self):
        about = {"who": HER, "beat": BEAT, "do": "set", "at": [1, 2]}
        for path, says, more, status in (("/do", about | {"joint": "Tail"}, {}, 400), ("/do", about | {"joint": "L Hand", "beat": "../x"}, {}, 400), ("/do", {"do": "sing"}, {}, 400), ("/beats/cameras.json", None, {}, 404),
                                         ("/beats/..%2Fmarks.json", None, {}, 404), ("/do", about | {"joint": "L Hand"}, {"Origin": "http://elsewhere.example"}, 403), ("/marks", None, {"Host": "elsewhere.example"}, 403)):
            with self.subTest(path=path, says=says, more=more):
                self.assertEqual(self.ask(path, says, **more)[0], status)
        self.assertFalse(self.path.exists())


@unittest.skipIf(cv2 is None, "OpenCV is not there")
class Following(unittest.TestCase):
    """A shoe with a pattern goes across a floor."""

    def frames(self, far, gone_after=None):
        luck = np.random.default_rng(5)
        shoe, floor = cv2.GaussianBlur(luck.integers(0, 255, (40, 40), np.uint8), (5, 5), 0), np.full((200, 400), 90, np.uint8)
        out = []
        for f in range(24):
            picture, x = floor.copy(), 60 + round(far * f / 23)
            if gone_after is None or f < gone_after:
                picture[100:140, x:x + 40] = shoe
            out.append(picture)
        return out

    def test_a_shoe_is_followed(self):
        self.assertLess(np.abs(mark_joints.followed(self.frames(60), [80, 120]) - [140, 120]).max(), 1)

    def test_a_shoe_that_goes_out_of_sight_is_not(self):
        self.assertIsNone(mark_joints.followed(self.frames(60, 12), [80, 120]))

    def test_it_goes_from_one_lined_up_picture_to_the_next(self):
        """The film shows the shoe go 60 pixels to the right from the first beat to the second, for which the camera was turned: in the picture that is lined up it went elsewhere, by the turning too."""
        with tempfile.TemporaryDirectory(prefix="sunna follow ") as folder:
            folder = pathlib.Path(folder)
            film = cv2.VideoWriter(str(folder / "film.avi"), cv2.VideoWriter_fourcc(*"MJPG"), 60, (400, 200))
            for picture in [self.frames(0)[0]] * 6 + self.frames(60):
                film.write(cv2.cvtColor(picture, cv2.COLOR_GRAY2BGR))
            film.release()
            turned = [0.5, -1.0, 0.3]
            (folder / "cameras.json").write_text(json.dumps({"001.1": {"second": 0.1, "turned": [0, 0, 0]}, "001.2": {"second": 29 / 60, "turned": turned}, "001.3": {"second": 9, "turned": turned}}))
            (folder / "studio.json").write_text(json.dumps(STUDIO))
            with self.assertRaisesRegex(movement.Wrong, "no video"):
                mark_joints.Desk(folder, folder / "marks.json", folder / "another.avi")
            desk = mark_joints.Desk(folder, folder / "marks.json", folder / "film.avi")
            follow = {"do": "follow", "who": HER, "beat": "001.1", "joint": "L Toe0"}
            desk.do(follow | {"do": "set", "at": [80, 120]})
            found = desk.do(follow)["joints"]["L Toe0"]
            x, y, z = studio_camera.back_to_the_first(poses.Studio(STUDIO), np.radians(turned)) @ [140, 120, 1]
            self.assertLess(np.abs(np.array(found["at"]) - [x / z, y / z]).max(), 1.5)
            self.assertTrue(found["followed"])
            with self.assertRaisesRegex(movement.Wrong, "cannot be read"):  # the film has ended by then
                desk.do(follow | {"beat": "001.2"})
            desk.do(follow | {"do": "take back", "beat": "001.2"})
            desk.do(follow | {"do": "hide", "beat": "001.2", "hidden": True})
            with self.assertRaisesRegex(movement.Wrong, "hidden there"):
                desk.do(follow)


if __name__ == "__main__":
    unittest.main()
