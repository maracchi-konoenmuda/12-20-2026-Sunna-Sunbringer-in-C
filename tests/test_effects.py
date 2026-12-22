"""The effects of somebody's clips, with made-up ones: sheets of plain red light beside or before a fighter made of boxes. What is seen of them is
looked for in the pictures of a hidden run."""

import unittest

import made_up_effects
from hidden_run import HiddenRun
from made_up_effects import Effects
from test_fighting import fighter

RED = (4, 0, 0, 1)


def is_red(red, green, blue):
    return red > 200 and green < 120 and blue < 120


class Seen(HiddenRun):
    def after(self, script, effects, size="320 240", **more):
        """The report and the picture after that."""
        self.do(f"resize {size}\n{script}picture seen.png\nreport seen.txt\n", character=fighter(), effects=effects.file(), **more)
        return self.report("seen.txt"), self.picture("seen.png")


def with_sheet(clip="strike one", seconds=0.2, called="flash", source=None, **of_effect):
    """A red sheet, a metre large, a metre above her head from that time of the clip on."""
    effects = Effects()
    sheet = effects.source(effects.material(), tints={"colour": RED}, shape=made_up_effects.BOX, shape_place=(0, 1.2, 0), shape_scale=(0, 0, 0),
                           **{"size": 0.5, "lasts": 5, **(source or {})})
    effects.begin(effects.effect(called, sheet, **of_effect), clip, seconds)
    return effects


class Beginnings(Seen):
    def test_an_effect_begins_at_its_time_of_the_clip_and_not_before(self):
        for wait, there in ((0.19, False), (0.21, True), (0.4, True)):
            with self.subTest(wait=wait):
                _, picture = self.after(f"press F\nwait {wait}\n", with_sheet())
                self.assertEqual(picture.box_of(is_red) is not None, there)


if __name__ == "__main__":
    unittest.main()
