"""The effects of Sunna's ultimate and her chain attack, held against the game's tables, as they were read from it: at which frame of which clip each begins, and where on her.
Only who has her can run these."""

import math
import re
import unittest

import test_her_fighting as fighting
from test_effects import Seen
from test_her_fighting import FRAME, HERS

FILE = HERS.with_suffix(".effects")

PHONE, HEAD, HAMMER, HAMMER_HEAD = "Ctr_Phone_01", "Bip001 Head", "Ctr_Hammer_01", "Skn_Hammer_Head_03"
CAMERA = "the camera"
HIPS, CATS_TAIL, CAT = "Bip001", "Skn_Elf_Tail_02", "Skn_Elf_Root"  # the cat in her own model, on which she rides
# By the script that has her do it, and by its clips: at which frame an effect begins, and on which bone or on the camera, or none if it is where she stands.
BEGIN = {"press Ultimate\n": {"SwitchIn_Attack_Ex_Start": [(0, CAMERA), (0, None), (10, PHONE), (21, PHONE), (25, CAMERA), (48, HEAD), (65, HEAD), (70, HAMMER), (91, CAMERA), (110, CAMERA)],
                       "SwitchIn_Attack_Ex": [(4, None), (6, None), (23, None), (25, None), (37, None), (38, None), (55, None), (59, None), (87, HAMMER_HEAD), (118, None), (123, None)]},
         "press ChainAttack\n": {"SwitchIn_Attack": [(1, HIPS), (25, CATS_TAIL), (29, CAT), (74, None), (80, None)]}}


@unittest.skipUnless(HERS.exists() and FILE.exists(), "there is no game data here")
class EffectsOfHerUltimate(Seen):
    film, films, state = fighting.HerFighting.film, fighting.HerFighting.films, staticmethod(fighting.HerFighting.state)

    def test_each_begins_at_its_frame_where_the_game_has_it(self):
        """In all of her outfits. All of them go along, with her or with the bone."""
        for outfit in range(3):
            for script, clips in BEGIN.items():
                film = self.film("press V\n" * outfit + f"wait 1.003\n{script}", 6 if "Ultimate" in script else 2.7, FRAME)
                for clip, begin in clips.items():
                    of_clip = [report for report in film if self.state(report) == clip]
                    since, seen = float(re.search(r"since (\S+) s", of_clip[0]["state"])[1]), {}
                    for report in of_clip:
                        for number, one in self.effects_of(report).items():
                            if one["began"] >= since - 0.001:
                                seen.setdefault(number, (one["began"], []))[1].append((one["place"], report))
                    with self.subTest(outfit=outfit, clip=clip):
                        self.assertEqual([round((began - since) * 60, 1) for _, (began, _) in sorted(seen.items())], [frame for frame, _ in begin])
                        for (_, (_, places)), (frame, bone) in zip(sorted(seen.items()), begin):
                            for place, report in places:
                                x, z = map(float, report["place"].split())
                                there = [float(at) for at in report["camera" if bone == CAMERA else f"bone {bone}"].split()] if bone else (x, 0, z)
                                self.assertLess(math.dist(place, there), 0.001, (frame, bone, report["state"]))

    def test_they_are_looked_back_at_as_they_were_and_can_be_switched_off(self):
        """In the beginning of the ultimate as she throws her phone, in the midst of it, and on the cat; and again once all is long over."""
        for name, frames in (("press Ultimate\n", 75), ("press Ultimate\n", 235), ("press ChainAttack\n", 45)):
            now = f"wait 1.003\n{name}" + f"wait {FRAME}\n" * frames
            back = now + f"wait {FRAME}\n" * 500 + "press Pause\n" + "press Comma\n" * 500
            seen = []
            for picture, script in (("live", now), ("back", back), ("off", f"{now}press N\n")):
                (report,) = self.film(f"{script}resize 320 240\npicture {picture}.png\n", FRAME)
                # What went with the game's camera has no particles any more after the shot, and its place is that of the owner's, wherever that is by then.
                seen.append(({number: one for number, one in self.effects_of(report).items() if one["particles"]}, (self.folder / f"{picture}.png").read_bytes()))
            with self.subTest(name, frames=frames):
                self.assertGreater(len(seen[0][0]), 1)
                self.assertEqual(seen[1][0], seen[0][0])
                self.assertEqual(seen[2][0], {})
                self.assertNotEqual(seen[2][1], seen[0][1])

    def test_she_leaves_after_images_behind(self):
        """In all of her outfits: from one frame of a clip to another, so many seconds apart, each for so long."""
        for outfit in range(3):
            for script, clip, start, until, every, lasts in (("press Ultimate\n", "SwitchIn_Attack_Ex", 15, 85, 0.02, 0.2), ("press ChainAttack\n", "SwitchIn_Attack", 25, 80, 0.05, 0.15)):
                film = self.film("press V\n" * outfit + f"wait 1.003\n{script}", 5 if "Ultimate" in script else 2, FRAME)
                since = next(float(re.search(r"since (\S+) s", report["state"])[1]) for report in film if self.state(report) == clip)
                seen = {}
                for report in film:
                    left = [float(says.split()[2]) for line, says in report.items() if line.startswith("after-image")]
                    self.assertTrue(not left or self.state(report) == clip)
                    for at in left:
                        seen.setdefault(at, []).append(float(report["time"].split()[0]))
                wanted = [since + start / 60 + every * number for number in range(math.ceil((until - start) / 60 / every))]
                with self.subTest(outfit=outfit, clip=clip):
                    self.assertEqual(len(seen), len(wanted))
                    for (at, times), when in zip(sorted(seen.items()), wanted):
                        self.assertAlmostEqual(at, when, delta=0.002)
                        self.assertTrue(at <= times[0] + 0.001 and times[-1] < at + lasts + 0.001 and times[-1] - times[0] > lasts - 0.036, (at, times))

    def test_what_is_behind_her_moves_and_fills_the_picture(self):
        """At the left edge in its upper half, where nothing of her is: in windows of four shapes, all of them wide. With the effects off it stands still."""
        for size in ("640 360", "860 360", "1280 360", "1920 360"):
            for switch, moves in (("", True), ("press N\n", False)):
                with self.subTest(size=size, moves=moves):
                    script = f"press Ultimate\n{switch}wait 0.25\nresize {size}\npicture one.png\nwait 0.1\npicture other.png\n"
                    self.film(script, FRAME)
                    columns = [[picture.pixel(1, y) for y in range(picture.height // 2)] for picture in map(self.picture, ("one.png", "other.png"))]
                    off = max(abs(a - b) for pixels in zip(*columns) for a, b in zip(*pixels))
                    (self.assertGreater if moves else self.assertLess)(off, 12)
                    self.assertTrue(all(red > 60 and red >= green and red >= blue for red, green, blue in columns[0]), min(columns[0]))

    def test_it_reaches_to_the_edge_of_any_window_until_the_shot_is_over(self):
        """Beyond it there is what is dark and nearly grey. The camera sees more and more towards the end. A few pixels of the edge are writing."""
        times = (0.25, 0.8, 2.5, 2.87)
        for size in ("640 360", "840 360", "1280 360", "1920 360"):
            script, now = f"resize {size}\npress Ultimate\n", 0
            for i, time in enumerate(times):
                script, now = script + f"wait {time - now:.3f}\npicture {i}.png\n", time
            self.film(script, FRAME)
            for i, time in enumerate(times):
                picture = self.picture(f"{i}.png")
                redder = sorted(red - green for red, green, _ in (picture.pixel(1, y) for y in range(picture.height // 2)))
                self.assertGreater(redder[len(redder) // 2], 40, (size, time))

    def test_the_shot_takes_with_it_what_goes_with_its_camera(self):
        """Left early, or never there: out of the list there is only what is on her phone. The game has it so that it cannot be left."""
        shown = lambda name: {one["called"].split("_Start_")[-1] for one in self.effects_of(self.report(name)).values()}
        for way in ("press Town\n", "press Town\npress 1\n"):
            self.film(f"press Ultimate\nwait 1.2\nreport shot.txt\n{way}wait 0.02\nreport left.txt\n", FRAME)
            self.assertLess({"01_BG", "02_BG", "08_Trail", "07_Trail", "06_Trail"}, shown("shot.txt"))
            self.assertEqual(shown("left.txt"), set())
        self.film("resize 640 480\npress L\ntype Ani_SwitchIn_Attack_Ex_Start\npress Enter\npress L\nwait 1\nreport list.txt\n", FRAME)
        self.assertTrue(shown("list.txt") and shown("list.txt") <= {"03_Mod", "04_Mod"}, shown("list.txt"))


if __name__ == "__main__":
    unittest.main()
