"""Effects that go with the camera that looks, with made-up ones: a flat box before it, wherever it stands and however it leans."""

import math
import unittest

from made_up_effects import AS_MESH, TO_STAGE, WITH_NODE, Effects
from test_effects import RED, Seen, is_red
from test_shot import in_a_shot

BESIDE = (0.2, 0.3, 2)  # to the right of the middle of the picture, above it, and ahead
WAYS = ["", "drag 300 0\n", "drag 100 60\nscroll 3\n", "hold D\nwait 0.7\nlet go\nwait 1\n"]


def before_camera(clip="strike one", begins=None, faces=WITH_NODE, **more):
    """One effect with one red box, twice as wide as it is high."""
    effects = Effects()
    source = effects.source(effects.material(nearer=0), meshes=(effects.box((-0.2, -0.1, -0.01), (0.2, 0.1, 0.01)),), drawn=AS_MESH, faces=faces, size=1,
                            tints={"colour": RED}, lasts=9, **more)
    effects.begin(effects.effect("before", source, seconds=9, with_place=1, with_turn=1), clip, 0.1, **{"on_camera": 1, "from_there": BESIDE, **(begins or {})})
    return effects


def numbers(words):
    return [float(word) for word in words.split() if word != "degrees"]


class BeforeCamera(Seen):
    def box_after(self, script, effects=None, **more):
        report, picture = self.after(script, effects or before_camera(), "480 360", **more)
        self.assertIsNone(report.get("card"))
        return report, picture.box_of(is_red)

    def test_it_is_at_the_same_place_in_the_picture_wherever_the_camera_is(self):
        """And that place is to the right, above and ahead, as far as it says."""
        found = [self.box_after(f"{way}press F\nwait 0.2\n") for way in WAYS]
        high = 180 / math.tan(math.radians(35 / 2)) / 2  # pixels to the metre, 2 m ahead
        (left, top, right, bottom) = found[0][1]
        self.assertAlmostEqual((left + right) / 2, 240 + 0.2 * high, delta=3)
        self.assertAlmostEqual((top + bottom) / 2, 180 - 0.3 * high, delta=3)
        self.assertAlmostEqual(right - left, 0.4 * high, delta=6)
        self.assertEqual({box for _, box in found}, {found[0][1]})
        self.assertGreater(len({report["camera"] for report, _ in found}), 3)
        for report, _ in found:
            (one,) = self.effects_of(report).values()
            self.assertAlmostEqual(math.dist(one["place"], numbers(report["camera"])), math.hypot(*BESIDE), delta=0.002)

    def test_it_leans_over_as_the_camera_does(self):
        """That of a shot leans over more and more. What stands on the stage does not lean with it."""
        for faces, wide in ((WITH_NODE, 2), (TO_STAGE, None)):
            with self.subTest(faces=faces):
                report, (left, top, right, bottom) = self.box_after("press Q\nwait 0.7\n", before_camera("begin", faces=faces), character=in_a_shot())
                self.assertEqual(report["seen through"], "the game's camera")
                self.assertGreater(numbers(report["camera leans over"])[0], 15)
                if wide:
                    self.assertAlmostEqual((right - left) / (bottom - top), wide, delta=0.15)
                else:
                    self.assertNotAlmostEqual((right - left) / (bottom - top), 2, delta=0.3)

    def test_looked_back_at_it_is_before_the_camera_that_looks_then(self):
        live = self.box_after("press F\nwait 0.3\n")[1]
        back = "press F\n" + "wait 0.05\n" * 6 + "wait 0.05\n" * 12 + "press Space\n" + "press Comma\n" * 12
        self.assertEqual(self.box_after(back)[1], live)
        self.assertEqual(self.box_after(f"{back}drag 200 30\n")[1], live)

    def test_its_particles_fly_as_they_would_elsewhere(self):
        """Away from the camera, at any rate of pictures: also if there was none before."""
        flying = before_camera(shape=8, angle=0, radius=0, length=0, speed=1)
        for waits in ([1.1], [0.0173] * 63 + [1.1 - 0.0173 * 63]):
            _, (left, _, right, _) = self.box_after("press F\n" + "".join(f"wait {wait}\n" for wait in waits), flying)
            self.assertAlmostEqual(right - left, 0.4 * 180 / math.tan(math.radians(35 / 2)) / 3, delta=4)

    def test_one_that_cannot_go_with_the_camera_is_told(self):
        for effects in (before_camera(begins={"on_bone": "hand"}), before_camera(on_stage=1), before_camera(begins={"on_camera": 2})):
            report, _ = self.after("wait 0.1\n", effects, "900 600")
            self.assertIn("beginning 0", report["card"])


if __name__ == "__main__":
    unittest.main()
