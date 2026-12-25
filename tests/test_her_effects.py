"""The effects of Sunna's attacks and evades, held against the game's tables, as they were read from it: at which frame of which
clip each begins, and until when it is seen. Only who has her can run these."""

import math
import re
import unittest

import test_her_fighting as fighting
from test_effects import Seen
from test_her_fighting import FRAME, HERS

FILE = HERS.with_suffix(".effects")
# Of each clip, at which frames an effect begins in it, and after how many seconds it is gone. Two go before their time, as the game has them stay in that
# clip alone: the second of the first attack, which is over at frame 62, and the first of the second attack, over at 88.
BEGIN = {"Attack_Normal_01": [(14, 0.8), (15, (62 - 15) / 60 + 1.5)], "Attack_Normal_02": [(13, (88 - 13) / 60 + 0.15), (14, 3.415)],
         "Attack_Normal_03": [(22, 3.2), (23, 3.7), (36, 2.915)], "Attack_Normal_04": [(44, 0.8), (47, 4.02)], "Attack_Rush": [(4, 1.3), (18, 0.8), (19, 6)],
         "Evade_Back": [(0, 1.9)], "Evade_Front": [(3, 1.9)], "Attack_Special_01": [(23, 3.2)], "Attack_ExSpecial_01": [(12, 2.915), (12, 3.2)],
         "Attack_ExSpecial_02": [(1, 2.915), (24, 0.85), (27, 6.02), (74, 2.23), (77, 3.12)], "Attack_Counter": [(7, 0.7), (12, 6), (21, 0.7), (38, 0.7), (41, 6)]}
SCRIPTS = {"Attack_Normal_01": "press Attack\n", "Attack_Normal_02": "press Attack\nwait 0.6\npress Attack\n", "Attack_Normal_03": "press Attack\nwait 0.6\npress Attack\nwait 0.6\npress Attack\n",
           "Attack_Normal_04": "press Attack\nwait 0.6\npress Attack\nwait 0.6\npress Attack\nwait 0.8\npress Attack\n", "Attack_Rush": "press Evade\nwait 0.3\npress Attack\n",
           "Evade_Back": "press Evade\n", "Evade_Front": "hold W\npress Evade\nlet go W\n", **{clip: f"press {key}\n" for key, clip in fighting.SPECIAL.items()}}
# Those of her cat: by which script it does what, and in that clip of the cat's at which frame each begins and which bone of the cat's it hangs on, or
# none if it is where the cat stands.
TAIL, CHEST, EYES = "Skn_Elf_Tail_02", "Ctr_Elf_Body_03", "Skn_Elf_Eye_B_01"
CATS = {"Special_01": ("press Special\n", [(23, TAIL), (31, None), (75, None)]), "ExSpecial_01": ("press ExSpecial\n", [(12, TAIL), (59, None), (107, CHEST)]),
        "ExSpecial_02": ("press SecondExSpecial\n", [(26, TAIL), (84, None), (86, None), (86, EYES), (142, None)]),
        "SwitchIn": ("resize 480 360\npress L\ntype SwitchIn_Attack\npress Down\npress Down\npress Enter\npress Escape\npress Escape\nwait 0.4\npress Attack\nwait 0.9\n", [(0, CHEST), (18, CHEST)])}


@unittest.skipUnless(HERS.exists() and FILE.exists(), "there is no game data here")
class HerEffects(Seen):
    film, films, state = fighting.HerFighting.film, fighting.HerFighting.films, staticmethod(fighting.HerFighting.state)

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
                for (began, last), (frame, lasts) in zip(sorted(seen.values()), begin):
                    self.assertAlmostEqual(began, since + frame * FRAME, delta=0.0015)
                    if began + lasts < 7.4:
                        self.assertAlmostEqual(last, began + lasts, delta=0.051, msg=frame)

    def test_each_of_the_cat_begins_at_its_frame_and_goes_with_its_bone(self):
        for clip, (script, begin) in CATS.items():
            with self.subTest(clip=clip):
                film = [report for report in self.film(f"wait 1.003\n{script}", 3, 0.0301) if report["cat"] == "there" and report["cat's clip"].endswith("_" + clip)]
                its_clip_began = float(film[0]["their time"].split()[0]) - float(film[0]["cat's frame"]) * FRAME
                seen = {}
                for report in film:
                    for number, one in self.effects_of(report, "cat's effect").items():
                        seen.setdefault(number, (one["began"], []))[1].append((one["place"], report))
                self.assertEqual(len(seen), len(begin), seen.keys())
                for (_, (began, places)), (frame, on_bone) in zip(sorted(seen.items()), begin):
                    self.assertAlmostEqual((began - its_clip_began) * 60, frame, delta=0.4, msg=on_bone)
                    for place, report in places:
                        x, z = map(float, report["cat's place"].split())
                        there = [float(at) for at in report[f"cat's bone {on_bone}"].split()] if on_bone else (x, 0, z)
                        self.assertLess(math.dist(place, there), 0.002, (frame, on_bone, report["cat's frame"]))

    def test_those_of_her_special_attacks_begin_in_her_other_outfits_too(self):
        """Tea Break has clips of its own for these."""
        for outfit in (1, 2):
            for key, clip in fighting.SPECIAL.items():
                with self.subTest(outfit=outfit, clip=clip):
                    last = BEGIN[clip][-1][0] * FRAME
                    film = self.film("press V\n" * outfit + f"wait 1.003\npress {key}\nwait {last - 0.1}\n", 0.2, 0.1)
                    self.assertEqual({round((one["began"] - 1.003) * 60) for report in film for one in self.effects_of(report).values()} |
                                     {frame for frame, lasts in BEGIN[clip] if frame * FRAME + lasts < last}, {frame for frame, _ in BEGIN[clip]})

    def test_those_of_her_special_attacks_are_looked_back_at_as_they_were_and_can_be_switched_off(self):
        """Half a second into each, and again once all is long over."""
        for key, clip in fighting.SPECIAL.items():
            now = f"wait 1.003\npress {key}\n" + f"wait {FRAME}\n" * 30
            back = now + f"wait {FRAME}\n" * 240 + "press Pause\n" + "press Comma\n" * 240
            seen = []
            for name, script in (("live", now), ("back", back), ("off", f"{now}press N\n")):
                (report,) = self.film(f"{script}resize 320 240\npicture {name}.png\n", FRAME)
                seen.append(({line: says for line, says in report.items() if re.match("(cat's )?effect ", line)}, (self.folder / f"{name}.png").read_bytes()))
            with self.subTest(clip=clip):
                self.assertTrue(seen[0][0])
                self.assertEqual(any(line.startswith("cat's") for line in seen[0][0]), clip in ("Attack_Special_01", "Attack_ExSpecial_01", "Attack_ExSpecial_02"))
                self.assertEqual(seen[1][0], seen[0][0])
                self.assertEqual(seen[2][0], {})
                self.assertNotEqual(seen[2][1], seen[0][1])

    def test_the_hearts_on_the_eyes_of_the_cat_lie_over_nothing_once_that_is_behind_the_camera_or_gone(self):
        """Their program has them half a metre nearer to the camera, for the cat's face. It flies past there; then the picture is as without a cat."""
        for then in ("wait 2.1\n", "wait 1.6\npress 1\nwait 1\n"):
            with self.subTest(then=then):
                pictures = []
                for hidden in ("", "press Cat\n"):
                    self.film(f"resize 640 360\npress B\n{hidden}wait 1\npress SecondExSpecial\n{then}press H\npicture seen.png\n", FRAME)
                    pictures.append(self.picture("seen.png"))
                with_it, without = pictures
                differ = sum(max(abs(a - b) for a, b in zip(one[x:x + 3], other[x:x + 3])) > 40 for one, other in zip(with_it.rows, without.rows) for x in range(0, len(one), 3))
                self.assertLess(differ, 640 * 360 / 100)

    def test_the_two_clips_of_the_list_that_no_key_plays_have_none_in_the_game(self):
        for clip in ("Attack_ExSpecial_01_02", "Attack_ExSpecial_03"):
            for report in self.film(f"resize 480 360\npress L\ntype {clip}\npress Enter\npress L\nwait 0.3\n", 0.9, 0.3):
                self.assertTrue(report["clip"].split(",")[0].endswith(clip), report["clip"])
                self.assertEqual(self.effects_of(report), {})

    def test_all_that_the_file_has_can_be_drawn_and_what_is_left_out_is_named(self):
        (report,) = self.film("press Attack\nwait 0.3\npicture seen.png\n", 0.05, 0.05)
        self.assertEqual(report["effects"], "on")
        self.assertNotIn("card", report)
        left_out = [says for name, says in report.items() if name.startswith("left out")]
        self.assertTrue(left_out)
        self.assertEqual([says for says in left_out if "not known here" in says], [])


if __name__ == "__main__":
    unittest.main()
