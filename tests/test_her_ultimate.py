"""Sunna's ultimate and her chain attack, held against the game's data: what follows what and from which frame on, what of her is seen when, and the game's own camera at the
beginning of the ultimate, as it was read from the game by another program than the extractor. Only who has her can run these."""

import math
import unittest

from test_her_fighting import FRAME, GUN, HAMMER, HERS, SMALL_HAMMER, Films

START, ULTIMATE, ULTIMATE_END, CHAIN, CHAIN_END = "SwitchIn_Attack_Ex_Start", "SwitchIn_Attack_Ex", "SwitchIn_Attack_Ex_End", "SwitchIn_Attack", "SwitchIn_Attack_End"
PHONE = {"Summer_Phone", "Summer_Phone_Screen"}
# From which frame until which the game's table has them drawn, and her clips have them at a size. The small hammer is taken off while the big one is there.
DRAWN = {START: [(PHONE, 0, 134), (HAMMER, 71, 175), (GUN, 155, 175)], ULTIMATE: [(HAMMER, 0, 139)]}
TAKEN_OFF = {START: (71, 175), ULTIMATE: (0, 140)}
# The camera at some frames: where, seen from where she stands (right, up, ahead); how far it leans over to its right, and how much it sees, in degrees.
CAMERA = {0: (0.022, 1.036, 0.744, 11.8, 19.2), 60: (0.012, 0.821, 0.910, -2.8, 19.2), 120: (0.070, 0.913, 1.051, -1.6, 19.2), 150: (0.145, 0.782, 2.061, -4.7, 23.9)}


def numbers(words):
    return [float(word) for word in words.split() if word != "degrees"]


@unittest.skipUnless(HERS.exists(), "there is no game data here")
class HerUltimate(Films):
    def test_her_ultimate_and_her_chain_attack_are_played_whole(self):
        """And in all of her outfits."""
        for outfit in range(3):
            for key, expected in (("Ultimate", [("SwitchIn_Attack_Ex_Start", 174), ("SwitchIn_Attack_Ex", 220), ("SwitchIn_Attack_Ex_End", 188), ("Idle", None)]),
                                  ("ChainAttack", [("SwitchIn_Attack", 155), ("SwitchIn_Attack_End", 170), ("Idle", None)])):
                with self.subTest(outfit=outfit, key=key):
                    self.assert_leaves("press V\n" * outfit + f"press {key}\nwait {FRAME}\n", 10 if key == "Ultimate" else 6, expected)

    def test_what_is_asked_during_them_she_does_from_the_frame_on_that_the_controller_says(self):
        """The beginning of the ultimate is left for nothing: what is asked in it waits."""
        start, whole = ("SwitchIn_Attack_Ex_Start", 174), "SwitchIn_Attack_Ex"
        for script, seconds, expected in (
                ("press Ultimate\nwait 1\npress Attack\n", 5, [start, (whole, 142), ("Attack_Normal_01", None)]), ("press Ultimate\nwait 1\npress Evade\n", 4.6, [start, (whole, 132), ("Evade_Back", None)]),
                ("press Ultimate\nwait 1\npress Special\n", 5, [start, (whole, 142), ("Attack_Special_01", None)]), ("press Ultimate\nwait 1\nhold W\n", 4.6, [start, (whole, 148), ("Walk_Start", None)]),
                ("press Ultimate\nwait 1\npress Ultimate\n", 4.6, [start, (whole, 132), start[:1] + (None,)]),
                ("press ChainAttack\nwait 0.5\npress Attack\n", 1.6, [("SwitchIn_Attack", 103), ("Attack_Normal_01", None)]), ("press ChainAttack\nwait 0.5\npress Evade\n", 1.6, [("SwitchIn_Attack", 103), ("Evade_Back", None)]),
                ("press ChainAttack\nwait 0.5\npress Ultimate\n", 1.6, [("SwitchIn_Attack", 103), ("SwitchIn_Attack_Ex_Start", None)]), ("press ChainAttack\nwait 0.5\nhold W\n", 1.6, [("SwitchIn_Attack", 113), ("Walk_Start", None)])):
            with self.subTest(script=script):
                self.assert_leaves(script, seconds, expected)

    def test_both_begin_at_once_out_of_whatever_else_she_does(self):
        """Where the ultimate can begin the chain attack can too: in the game that one begins only as she comes in for a comrade."""
        for before in ("", "hold W\nwait 1.5\n", "press Attack\nwait 0.2\n", "press Attack\nwait 0.6\npress Attack\nwait 0.3\n", "press Evade\nwait 0.1\n", "press Special\nwait 0.3\n", "press ExSpecial\nwait 0.3\n",
                       "press SecondExSpecial\nwait 0.3\n", "press Counter\nwait 0.3\n", "press 1\nwait 1\n"):
            films = self.films([(f"{before}press {key}\nwait {FRAME}\n", 0.1) for key in ("Ultimate", "ChainAttack")])
            for film, state in zip(films, ("SwitchIn_Attack_Ex_Start", "SwitchIn_Attack")):
                with self.subTest(before=before, begins=state):
                    self.assert_left_at(film, [(state, None)])
                    self.assertNotIn("passing into it", film[0])  # but as a cut

    def test_her_phone_and_her_weapons_are_seen_in_the_frames_that_the_game_has_them_in(self):
        """In all of her outfits, and none of them in the chain attack. The clip of each beginning is entered as a cut: so from its first frame on."""
        for outfit in range(3):
            for key, seconds in (("Ultimate", 9.5), ("ChainAttack", 5)):
                compared = set()
                for report in self.film("press V\n" * outfit + f"press {key}\nwait {FRAME}\n", seconds, FRAME * 2):
                    state, parts = self.state(report), set(report["shown parts"].split(", "))
                    frame, wanted = self.frame(report), set()
                    edges = [edge for _, *both in DRAWN.get(state, []) for edge in both] + list(TAKEN_OFF.get(state, ()))
                    if any(abs(frame - edge) <= 1 for edge in edges):
                        continue
                    for what, first, until in DRAWN.get(state, []):
                        wanted |= what if first < frame < until else set()
                    first, until = TAKEN_OFF.get(state, (0, 0))
                    wanted |= set() if first < frame < until else {SMALL_HAMMER}
                    with self.subTest(outfit=report["outfit"], state=state, frame=frame):
                        self.assertEqual(parts & (PHONE | HAMMER | GUN | {SMALL_HAMMER}), wanted)
                    compared.add(state)
                self.assertLessEqual({START, ULTIMATE, ULTIMATE_END} if key == "Ultimate" else {CHAIN, CHAIN_END}, compared)

    def test_the_beginning_is_seen_through_the_games_camera(self):
        """Wherever she stands and faces, and in all of her outfits. Where it is was read from the game by another program."""
        for outfit, before in enumerate(("", "hold D\nwait 1.5\nlet go\nwait 1.5\n", "hold S\nwait 1\nlet go\nwait 1.5\n")):
            film = self.film("press V\n" * outfit + before + f"press Ultimate\nwait {FRAME / 2}\n", 3, FRAME * 2)
            (x, z), faces = numbers(film[0]["place"]), math.radians(numbers(film[0]["facing"])[0])
            for frame, (right, up, ahead, leans, sees) in CAMERA.items():
                report = min((r for r in film if self.state(r) == START), key=lambda r: abs(self.frame(r) - frame))
                there = (x + right * math.cos(faces) + ahead * math.sin(faces), up, z - right * math.sin(faces) + ahead * math.cos(faces))
                with self.subTest(outfit=report["outfit"], frame=frame):
                    self.assertEqual(report["seen through"], "the game's camera")
                    self.assertLess(math.dist(numbers(report["camera"]), there), 0.05)  # it moves by up to 5 cm from one frame to the next
                    self.assertAlmostEqual(numbers(report["camera leans over"])[0], leans, delta=1)
                    self.assertAlmostEqual(numbers(report["height of view"])[0], sees, delta=0.2)
            self.assertEqual({report["seen through"] for report in film if self.state(report) == ULTIMATE}, {"the owner's camera"})

    def test_her_face_is_in_the_middle_of_that_picture_until_she_leaps(self):
        """From the twelfth frame to the 126th it is never further from there than half way to an edge."""
        for outfit in range(3):
            film = self.film("press V\n" * outfit + "hold A\nwait 1\nlet go\nwait 1\npress Ultimate\n", 2.1, FRAME * 3)
            for report in film:
                if not 12 <= self.frame(report) <= 126:
                    continue
                eye, target, head = (numbers(report[what]) for what in ("camera", "camera looks at", "bone Bip001 Head"))
                ahead, to = [b - a for a, b in zip(eye, target)], [b - a for a, b in zip(eye, head)]
                far = sum(a * b for a, b in zip(ahead, to)) / math.hypot(*ahead)
                beside = math.sqrt(max(math.hypot(*to) ** 2 - far ** 2, 0)) / far / math.tan(math.radians(numbers(report["height of view"])[0] / 2))
                with self.subTest(outfit=report["outfit"], frame=self.frame(report)):
                    self.assertLess(beside, 0.55)

    def test_afterwards_the_owner_looks_at_her_from_behind_and_not_from_inside(self):
        """Also of the cat, which is as large as she is by then."""
        film = self.film(f"drag 300 0\nscroll 9\npress Ultimate\nwait {174 * FRAME}\n", 4, FRAME * 2)
        for report in film:
            eye = numbers(report["camera"])
            near = min(math.dist(eye, numbers(place)) for name, place in report.items() if name.startswith("bone Bip001"))
            self.assertGreater(near, 1, report.get("state"))
        first = next(report for report in film if self.state(report) == ULTIMATE)
        (x, _, z), (at_x, _, at_z) = numbers(first["camera looks at"]), numbers(first["camera"])
        self.assertAlmostEqual((math.degrees(math.atan2(x - at_x, z - at_z)) - numbers(first["facing"])[0] + 180) % 360 - 180, -15, delta=2)

    def test_there_are_never_two_cats(self):
        """The one that came with the attack before is gone as these begin, where the one in her own model is seen. A second after them one comes to her."""
        for key, over in (("Ultimate", 5.8), ("ChainAttack", 5.3)):
            film = self.film(f"press Special\nwait 1.5\nreport before.txt\npress {key}\nwait {FRAME}\n", over + 2, FRAME * 2)
            self.assertIn("cat's clip", self.report("before.txt"))
            in_her_model, one_beside = (["Summer_FX" in report["shown parts"] for report in film], ["cat's clip" in report for report in film])
            with self.subTest(key=key):
                self.assertTrue(in_her_model[0])
                self.assertFalse(any(hers and own for hers, own in zip(in_her_model, one_beside)))
                self.assertTrue(one_beside[-1])
                self.assertEqual(one_beside, sorted(one_beside))  # it comes once, and stays


if __name__ == "__main__":
    unittest.main()
