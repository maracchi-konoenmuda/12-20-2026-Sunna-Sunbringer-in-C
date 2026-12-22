"""The effects of Sunna's normal attacks and evades, held against the game's tables, as they were read from it: at which frame of which
clip each begins, and until when it is seen. Only who has her can run these."""

import re
import unittest

import test_her_fighting as fighting
from test_effects import Seen
from test_her_fighting import FRAME, HERS

FILE = HERS.with_suffix(".effects")
# Of each clip, at which frames an effect begins in it, and after how many seconds it is gone. Two go before their time, as the game has them stay in that
# clip alone: the second of the first attack, which is over at frame 62, and the first of the second attack, over at 88.
BEGIN = {"Attack_Normal_01": {14: 0.8, 15: (62 - 15) / 60 + 1.5}, "Attack_Normal_02": {13: (88 - 13) / 60 + 0.15, 14: 3.415}, "Attack_Normal_03": {22: 3.2, 23: 3.7, 36: 2.915},
         "Attack_Normal_04": {44: 0.8, 47: 4.02}, "Attack_Rush": {4: 1.3, 18: 0.8, 19: 6}, "Evade_Back": {0: 1.9}, "Evade_Front": {3: 1.9}}
SCRIPTS = {"Attack_Normal_01": "press F\n", "Attack_Normal_02": "press F\nwait 0.6\npress F\n", "Attack_Normal_03": "press F\nwait 0.6\npress F\nwait 0.6\npress F\n",
           "Attack_Normal_04": "press F\nwait 0.6\npress F\nwait 0.6\npress F\nwait 0.8\npress F\n", "Attack_Rush": "press X\nwait 0.3\npress F\n",
           "Evade_Back": "press X\n", "Evade_Front": "hold W\npress X\nlet go W\n"}


@unittest.skipUnless(HERS.exists() and FILE.exists(), "there is no game data here")
class HerEffects(Seen):
    film, state = fighting.HerFighting.film, staticmethod(fighting.HerFighting.state)

    def test_each_begins_at_its_frame_and_is_there_for_its_time(self):
        """Pressed between two steps of hers, as a key nearly always is."""
        for clip, begin in BEGIN.items():
            with self.subTest(clip=clip):
                film = self.film(f"wait 1.003\n{SCRIPTS[clip]}", 6.5, 0.05)
                since = min(float(re.search(r"since (\S+) s", report["state"])[1]) for report in film if self.state(report) == clip)
                seen = {}
                for report in film:
                    now = float(report["their time"].split()[0])
                    for number, one in self.effects_of(report).items():
                        if since <= one["began"] < since + 1.5:
                            seen[number] = (one["began"], now)
                self.assertEqual(len(seen), len(begin), seen)
                for (began, last), (frame, lasts) in zip(sorted(seen.values()), begin.items()):
                    self.assertAlmostEqual(began, since + frame * FRAME, delta=0.0015)
                    if began + lasts < 7.4:
                        self.assertAlmostEqual(last, began + lasts, delta=0.051, msg=frame)

    def test_all_that_the_file_has_can_be_drawn_and_what_is_left_out_is_named(self):
        (report,) = self.film("press F\nwait 0.3\npicture seen.png\n", 0.05, 0.05)
        self.assertEqual(report["effects"], "on")
        self.assertNotIn("card", report)
        self.assertTrue([name for name in report if name.startswith("left out")])


if __name__ == "__main__":
    unittest.main()
