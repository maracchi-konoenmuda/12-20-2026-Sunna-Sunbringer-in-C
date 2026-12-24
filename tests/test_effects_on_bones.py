"""Effects of her own clips that hang on her bones, with made-up ones: a fighter whose hand goes about in her first attack. Those of the cat's are in
test_cat_effects.py."""

import math
import unittest
from unittest import mock

import made_up_effects
from made_up import POSITION, ROTATION, SCALE, bone, character, track, worn
from made_up_effects import Effects
from test_cat_effects import trail
from test_effects import FROM_THE_LIST, RED, Seen, is_red, sheet
from test_fighting import ONE, fighter

HALF = math.sqrt(0.5)
RISES = [(0.5, 1 + frame / 10, 0) for frame in range(10)]  # her hand: by a metre to the second, half a metre to the right of where she stands as she turns


def with_hand():
    """Her hand hangs on the root. In the first attack it goes up, and is turned a quarter to the right all the time. Nothing of her is
    drawn there, so the camera does not go by it."""
    return fighter(bones=[bone("hand", 0, (0.5, 1, 0))], own={ONE: [track(POSITION, 12, *RISES), track(ROTATION, 12, (0, HALF, 0, HALF))]})


class OnHerBones(Seen):
    @staticmethod
    def with_one(when=0.2, on_bone="hand", begins=None, **of_effect):
        effects = Effects()
        source = effects.source(effects.material(nearer=0), tints={"colour": RED}, size=0.2, lasts=5)
        effects.begin(effects.effect("puff", source, **{"seconds": 3, **of_effect}), "strike one", when, on_bone=on_bone, **(begins or {}))
        return effects

    def one_after(self, script, effects, **more):
        report, _ = self.after(script, effects, **{"character": with_hand(), "size": "640 480", **more})
        self.assertIsNone(report.get("card"))
        (one,) = self.effects_of(report).values()
        return one, [float(x) for x in report["place"].split()]

    def test_it_begins_where_her_bone_is_at_that_moment_and_stays_there(self):
        """Whenever there is a picture: also 0.25 s in, which is between two steps, with none before 0.6 s."""
        for when, ahead in ((0.2, 0.15), (0.25, None)):
            for wait in (when + 0.01, 0.6):
                one, _ = self.one_after(f"press Attack\nwait {wait}\n", self.with_one(when))
                self.assertEqual(one["began"], when)
                self.assertPlace(one["place"][:2], (0.5, 1 + when), 0.01)
                if ahead:
                    self.assertAlmostEqual(one["place"][2], ahead, delta=0.005)

    def test_it_goes_with_her_bone_if_it_is_to(self):
        for wait in (0.21, 0.4, 0.8):
            one, (x, z) = self.one_after(f"press Attack\nwait {wait}\n", self.with_one(with_place=1))
            self.assertPlace(one["place"], (x + 0.5, 1 + wait, z), 0.01)
        self.assertGreater(z, 0.3)

    def test_it_is_turned_as_she_is_or_as_her_bone(self):
        for as_bone, off in ((0, (0.5, 0)), (1, (0, -0.5))):
            one, (x, z) = self.one_after("press Attack\nwait 0.4\n", self.with_one(with_place=1, with_turn=1, as_bone=as_bone, begins={"from_there": (0.5, 0, 0)}))
            self.assertPlace(one["place"], (x + 0.5 + off[0], 1.4, z + off[1]), 0.01)

    def test_it_can_be_turned_as_her_bone_without_being_as_large(self):
        """Her hand is three times as large in that clip: so that is how far off it is seen from there, or not."""
        large = fighter(bones=[bone("hand", 0, (0.5, 1, 0))], own={ONE: [track(POSITION, 12, *RISES), track(ROTATION, 12, (0, HALF, 0, HALF)), track(SCALE, 12, (3, 3, 3))]})
        for as_bone, off in ((0, (0.5, 0)), (1, (0, -1.5)), (2, (0, -0.5))):
            with self.subTest(as_bone=as_bone):
                one, (x, z) = self.one_after("press Attack\nwait 0.4\n", self.with_one(with_place=1, with_turn=1, as_bone=as_bone, begins={"from_there": (0.5, 0, 0)}), character=large)
                self.assertPlace(one["place"], (x + 0.5 + off[0], 1.4, z + off[1]), 0.01)

    @staticmethod
    def in_blue():
        """Her in both outfits: in the other the same bones have other numbers."""
        with mock.patch.dict(fighter.__globals__, character=lambda **lists: lists):
            lists = with_hand()
        default, more = character(**lists), [bone("ribbon", 1, (0, 0, 0.1)), bone("bell", 12, (0, 0, 0.1))]
        blue = character(**{**lists, "bones": [*lists["bones"][:12], *more, lists["bones"][12]], "clips": [worn(one) for one in lists["clips"]]}, outfit="Blue",
                         over=(default, [[*range(12), -1, -1, 12], [-1], [], range(len(lists["clips"]))]))
        return default, blue

    def test_it_can_begin_in_one_outfit_alone(self):
        default, blue = self.in_blue()
        for of, change, there in (("Blue", "", 0), ("Blue", "press V\n", 1), ("Default", "", 1), ("Default", "press V\n", 0), ("", "press V\n", 1)):
            with self.subTest(of=of, change=change):
                report, _ = self.after(f"{change}press Attack\nwait 0.4\n", self.with_one(begins={"outfit": of}), character=default, outfits={"Blue": blue})
                self.assertEqual(len(self.effects_of(report)), there)

    def test_in_another_outfit_it_is_the_same_bone_by_another_number(self):
        """Changed into it before the attack or in it, and looked back at as she wore the other."""
        default, blue = self.in_blue()
        for script in ("press V\npress Attack\nwait 0.6\n", "press Attack\nwait 0.3\npress V\nwait 0.3\n", "press Attack\nwait 0.6\npicture now.png\npress V\nwait 0.1\npress Pause\npress Comma\n"):
            for place, height in ((1, 1.6), (0, 1.2)):
                with self.subTest(script=script, place=place):
                    one, _ = self.one_after(script, self.with_one(with_place=place), character=default, outfits={"Blue": blue})
                    self.assertPlace(one["place"][:2], (0.5, height), 0.01)

    def test_one_that_hangs_on_no_bone_of_hers_is_told(self):
        report, _ = self.after("press Attack\nwait 0.4\n", self.with_one(on_bone="nowhere"), size="900 600", character=with_hand())
        self.assertIn("nowhere", report["card"])

    def test_it_is_the_same_at_any_rate_of_pictures_and_looked_back_at(self):
        """A band behind her hand, and specks that go along with it, some of them drawn by lot, before black. The clip is
        picked from the list, where she stays in the middle: how close the camera follows somebody depends a little on the rate."""
        effects = self.with_one(0.33)
        stuff = effects.material(nearer=0)
        specks = effects.source(stuff, (0, 20), on_stage=1, shape=made_up_effects.BALL, radius=0.2, speed=(0.2, 1), size=(0.02, 0.05), lasts=(0.3, 2),
                                tints={"colour": RED}, a_second=30)
        effects.begin(effects.effect("both", specks, trail(effects, 0, ribbon=0.4, wide=0.1), seconds=2, with_place=1, with_turn=1), "strike one", 0.27, on_bone="hand")
        cover = sheet(effects, tint=(0, 0, 0, 1), material=effects.material(own=made_up_effects.ONE, there=made_up_effects.ZERO, nearer=0, queue=2000), size=50, lasts=9)
        effects.begin(effects.effect("cover", cover, seconds=9), "strike one", 0.1)

        def after(script):
            report, picture = self.after(f"wait 1.003\n{FROM_THE_LIST}wait 0.35\n{script}", effects, character=with_hand())
            box = picture.box_of(is_red)
            return self.effects_of(report), (self.folder / "seen.png").read_bytes(), box and (box[2] - box[0]) * (box[3] - box[1])

        whole = after("wait 0.57\n")
        self.assertEqual(len(whole[0]), 3)
        self.assertGreater(whole[2], 100)
        for waits in ([0.019] * 30, [0.0057] * 100, [0.0333, 0.0167, 0.1, 0.0071, 0.0329, 0.09, 0.29]):
            self.assertEqual(after("".join(f"wait {wait}\npicture on the way.png\n" for wait in waits)), whole, len(waits))
        self.assertEqual(after("wait 0.57\npicture then.png\n" + "wait 0.05\n" * 20 + "press Pause\n" + "press Comma\n" * 20), whole)


if __name__ == "__main__":
    unittest.main()
