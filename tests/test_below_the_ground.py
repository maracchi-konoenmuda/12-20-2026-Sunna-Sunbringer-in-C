"""What lies below the ground. The cat dives through it in the game, and there the ground hides it, but nothing of hers. Made up: a green box beside her, which is the cat that she calls,
the one in her own model, or a part of hers."""

import unittest

from made_up import CAMERA, DRAWN, RGBA8, STAND, box, call, camera, cat, clip, joint, material, part, plain, track
from test_cat import WithACat, fighter, pick, the_cat
from test_character import GREEN
from test_fighting import BEGIN

CALLED, IN_HER_MODEL, HERS = "the cat that she calls", "the cat in her own model", "a part of hers"
BESIDE = 0.6, 0.5  # to her right and ahead, so many metres
FROM_ABOVE = "drag 0 60\n"
TEXTURES = [plain(*GREEN, 255), plain(128, 128, 128, 255, form=RGBA8), plain(255, 0, 255, 255, form=RGBA8), plain(255, 64, 0, 255, form=RGBA8)]


def drawn(first):
    """With an outline; its textures are these from that one on."""
    return material(first, look=DRAWN, normals=first + 1, made_of=first + 2, finish=first + 3)


class BelowTheGround(WithACat):
    def picture_of(self, whose, low, high, script="", **more):
        """The box reaches from here to there above the ground. The clip is one of a fight that shows the cat in her own model."""
        right, ahead = BESIDE
        middle = (0, 0) if whose == CALLED else BESIDE
        shape = box((middle[0] - 0.2, low, middle[1] - 0.2), (middle[0] + 0.2, high, middle[1] + 0.2))
        hers = {} if whose == CALLED else {"parts": [part("box", *shape, sections=[(0, 36, 1)], joints=[joint(0)], shown=3 if whose == IN_HER_MODEL else 1)]}
        there = the_cat(textures=TEXTURES, materials=[drawn(0)], parts=[part("cat", *shape)], clips=[clip("idle", STAND, [], 11)]) if whose == CALLED else the_cat()
        begin = "press Special\nwait 2\n" if whose == CALLED else pick("ride") + "wait 0.5\n"
        self.after(FROM_ABOVE + begin + script, size="480 360", cat=cat(there, [call("shoot", 0, at=3, right=right, ahead=ahead)]),
                   character=fighter(textures=[plain(90, 60, 200, 255), *TEXTURES], materials=[material(0), drawn(1)], clips=[clip("ride", STAND, [], 11, fights=1, shows_cat=1)], **hers, **more))
        return self.seen

    @staticmethod
    def green_of(picture):
        return sum(green > 90 and max(red, blue) < 70 for row in picture.rows for red, green, blue in zip(row[::3], row[1::3], row[2::3]))

    def test_nothing_is_seen_of_the_cat_there(self):
        """Neither it, nor its outline, nor its shadow: on its side of her the picture is the same to the last bit as without it. On the other falls her shadow, which is drawn a little finer without it."""
        for whose in (CALLED, IN_HER_MODEL):
            with self.subTest(whose):
                self.assertGreater(self.green_of(self.picture_of(whose, 0.1, 0.5)), 1000)
                its_side = [[row[:3 * 195] for row in self.picture_of(whose, -0.7, -0.06, script).rows] for script in ("", "press Cat\n")]
                self.assertEqual([y for y, (a, b) in enumerate(zip(*its_side)) if a != b], [])

    def test_but_so_far_as_it_may_sink_in(self):
        """5 cm, as soles do, since here no ground gives way."""
        for whose in (CALLED, IN_HER_MODEL):
            with self.subTest(whose):
                self.assertGreater(self.green_of(self.picture_of(whose, -0.7, -0.04)), 500)
                self.assertEqual(self.green_of(self.picture_of(whose, -0.7, -0.06)), 0)

    def test_what_is_hers_is_seen_there_as_ever(self):
        """Such as her skirt and her wings as she lies on the ground: nothing of them is cut off."""
        whole, cut = (self.green_of(self.picture_of(whose, -0.4, 0.2)) for whose in (HERS, IN_HER_MODEL))
        self.assertGreater(whole, 1.3 * cut)
        self.assertGreater(self.green_of(self.picture_of(HERS, -0.7, -0.1)), 1000)

    def test_in_a_shot_there_is_no_ground_that_hides_anything(self):
        seen = track(CAMERA, 0, camera((4, 1, 2), yaw=-117, pitch=-20, roll=0, view=40))
        self.assertGreater(self.green_of(self.picture_of(CALLED, -0.7, -0.1, "press Ultimate\nwait 0.5\n", own={BEGIN: [seen]})), 1000)


if __name__ == "__main__":
    unittest.main()
