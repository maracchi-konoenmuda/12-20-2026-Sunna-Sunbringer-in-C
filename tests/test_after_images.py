"""After-images, with made-up ones: for a while somebody leaves behind, where they were, how they were just then, and that fades."""

import re
import unittest
from unittest import mock

from made_up import character, worn
from made_up_effects import Effects
from test_effects import Seen
from test_fighting import fighter
from test_forms import changing, night

FADES = [(0, 1), (1, 0)]
ASIDE = "drag 200 0\n"  # she goes across the picture then


def leaves(start=0.1, until=0.6, every=0.1, lasts=0.25, shows=FADES, clip="strike one", **more):
    effects = Effects()
    effects.leave_images(clip, start, until, every, lasts, shows, **more)
    return effects


class AfterImages(Seen):
    def images_of(self, report):
        """Of each: when it was left, how much of it shows, and where it is."""
        found = [re.fullmatch(r"left at (\S+) s, shows (\S+), at (\S+) (\S+) (\S+)", says).groups() for line, says in report.items() if line.startswith("after-image")]
        return [tuple(map(float, one)) for one in found]

    def left_after(self, script, effects=None, **more):
        return self.images_of(self.after(script, effects or leaves(), **more)[0])

    def test_they_stay_where_she_was_and_fade(self):
        """She goes a metre to the second. Of those left at 0.1, 0.2, 0.3 and 0.4 s the first two are gone."""
        images = self.left_after("press Attack\n" + "wait 0.05\n" * 9)
        self.assertEqual([(at, shows) for at, shows, *_ in images], [(0.4, 0.8), (0.3, 0.4)])
        for at, _, *place in images:
            self.assertPlace(place, (0, 0, at), 0.06)  # she is still passing into it as it begins
        self.assertAlmostEqual(images[0][-1] - images[1][-1], 0.1, delta=0.01)

    def test_they_are_where_she_was_at_any_rate_of_pictures(self):
        """Also with none between, between two steps of hers, and in a clip that follows another; and so they are when they are looked back at."""
        rates = (60, 20, 10, 7, 1.3)
        for script, seconds, effects in (("press Attack\n", 0.77, leaves(0.103, 0.7, 0.057, 9)), ("press Ultimate\n", 1.5, leaves(0, 0.5, 0.057, 9, clip="smash"))):
            seen = []
            for rate in rates:
                pictures = max(1, int(seconds * rate))
                go = script + f"wait {1 / rate:.6f}\n" * (pictures - 1) + f"wait {seconds - (pictures - 1) / rate:.6f}\n"
                live = self.left_after(go, effects)
                self.assertEqual(len(live), 9 if script == "press Ultimate\n" else 10, (script, rate))
                self.assertEqual(self.left_after(f"{go}wait 0.05\n" + "wait 0.04\n" * 20 + "press Pause\n" + "press Comma\n" * 21, effects), live, (script, rate))
                seen.append(live)
            for rate, live in zip(rates[1:], seen[1:]):
                for (at, shows, *place), (then, showed, *there) in zip(live, seen[0], strict=True):
                    self.assertEqual(at, then)
                    self.assertAlmostEqual(shows, showed, delta=0.011)
                    self.assertPlace(place, there, 0.0011, (script, rate))
            self.assertGreater(seen[0][0][-1] - seen[0][-1][-1], 0.4)

    def test_there_are_none_before_after_and_in_any_other_clip(self):
        for script, count in (("press Attack\nwait 0.09\n", 0), ("press Attack\nwait 0.11\n", 1), ("press Attack\n" + "wait 0.05\n" * 12 + "wait 0.01\n", 2), ("press Attack\n" + "wait 0.05\n" * 15, 0),
                              ("press Special\nwait 0.3\n", 0), ("press Attack\nwait 0.3\npress N\nwait 0.01\n", 0)):
            with self.subTest(script=script):
                self.assertEqual(len(self.left_after(script)), count)

    def test_there_are_no_more_than_are_allowed(self):
        self.assertEqual([at for at, *_ in self.left_after("press Attack\n" + "wait 0.05\n" * 9, leaves(lasts=1, most=2))], [0.4, 0.3])

    def test_so_much_of_one_is_seen_as_it_shows(self):
        """Of the picture where she was and is no more."""
        def green(shows):
            picture = self.after(ASIDE + "press Attack\n" + "wait 0.05\n" * 11, leaves(until=0.15, lasts=9, shows=[(0, shows), (1, shows)]), "640 480")[1]
            return [picture.pixel(x, y)[1] for y in range(picture.height) for x in range(picture.width)]
        without, whole = green(0), green(1)
        there = [i for i, (a, b) in enumerate(zip(without, whole)) if a - b > 80]
        self.assertGreater(len(there), 4000)
        for shows in (0.25, 0.5):
            some = green(shows)
            self.assertAlmostEqual(sum(without[i] - some[i] for i in there) / sum(without[i] - whole[i] for i in there), shows, delta=0.06)

    def test_looked_back_at_they_are_as_they_were(self):
        script = "press Attack\n" + "wait 0.05\n" * 9
        live = self.left_after(script)
        self.assertEqual(self.left_after(script + "wait 0.05\n" * 30 + "press Pause\n" + "press Comma\n" * 30), live)
        self.assertEqual(len(live), 2)

    def test_there_are_none_of_her_in_another_outfit(self):
        """She is no longer in the one she left them in, 0.1 and 0.2 s into it."""
        with mock.patch.dict(fighter.__globals__, character=lambda **lists: lists):
            lists = fighter()
        default = character(**lists)
        same = [range(len(lists["bones"])), [-1], [], range(len(lists["clips"]))]
        blue = character(**{**lists, "clips": [worn(one) for one in lists["clips"]]}, outfit="Blue", over=(default, same))
        script = "press Attack\n" + "wait 0.05\n" * 5 + "press V\n" + "wait 0.05\n" * 2
        for change, left in (("", [0.3, 0.2]), ("press V\n", [0.3])):
            images = self.left_after(script.replace("press V\n", change), character=default, outfits={"Blue": blue})
            self.assertEqual([at for at, *_ in images], left)

    def test_there_are_none_of_her_once_another_form_comes_and_looked_back_at_they_are_there(self):
        """Neither while she leaves nor when she is gone."""
        two = {"character": fighter(clips=changing("Night", True)), "forms": {"Night": night(by_clip=True)[0]}}
        effects = leaves(lasts=1)
        before = "press Attack\n" + "wait 0.05\n" * 9
        live = self.left_after(before, effects, **two)
        self.assertEqual([at for at, *_ in live], [0.4, 0.3, 0.2, 0.1])
        for wait, leaving in ((3, True), (15, False)):
            report, _ = self.after(before + "press Form\n" + "wait 0.05\n" * wait, effects, **two)
            self.assertEqual((report["character"], "leaving" in report, self.images_of(report)), ("Night", leaving, []))
        report, _ = self.after(before + "press Form\n" + "wait 0.05\n" * 15 + "press Pause\n" + "press Comma\n" * 15, effects, **two)
        self.assertEqual((report["character"], self.images_of(report)), ("Somebody", live))

    def test_such_as_cannot_be_are_told(self):
        for wrong in (leaves(every=0), leaves(lasts=0), leaves(most=11), leaves(start=-1)):
            report, _ = self.after("wait 0.1\n", wrong, "900 600")
            self.assertIn("after-images", report["card"])


if __name__ == "__main__":
    unittest.main()
