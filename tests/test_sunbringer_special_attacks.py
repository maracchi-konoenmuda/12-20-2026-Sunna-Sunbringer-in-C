"""The special attacks, counters, ultimates and chain attacks of Sunbringer and her forms, held against what the game's controller of a fight and its tables say, as they were read from
it: which state follows which and from which frame on, who of them is seen in which frames, when the game's camera is looked through, and at which frames effects begin. Only who has
them can run these."""

import itertools
import math
import re
import unittest

from test_her_fighting import FRAME
from test_her_outfits import OutfitFile
from test_sunbringer_fighting import FORMS, OUTFITS, SunbringerFilms, are_here
from those_here import FOLDER

S, L, C = "Sunbringer", "Lindverne", "Campus Lead"
# By which key each does what: who she is then, and through which states she goes until she stands, each with its length in frames.
BY_KEY = {
    S: {"Special": (L, [("P2_SwitchTo_P1", 326), ("Idle", None)]),
        "ExSpecial": (L, [("Attack_P2_SwitchTo_P1_01", 150), ("Attack_P2_SwitchTo_P1_01_End", 172), ("Idle", None)]),
        "SecondExSpecial": (L, [("Attack_P2_SwitchTo_P1_02", 225), ("Attack_P2_SwitchTo_P1_02_End", 195), ("Idle", None)]),
        "Counter": (S, [("P2_Attack_Counter_01", 135), ("P2_Attack_Counter_01_End", 225), ("P2_Idle", None)]),
        "Ultimate": (S, [("SwitchIn_Attack_Ex_Start", 204), ("SwitchIn_Attack_Ex", 245), ("SwitchIn_Attack_Ex_End", 243), ("P2_Idle", None)]),
        "ChainAttack": (S, [("SwitchIn_Attack", 168), ("SwitchIn_Attack_End", 158), ("P2_Idle", None)])},
    L: {"Special": (S, [("P1_SwitchTo_P2", 278), ("P2_Idle", None)]),
        "ExSpecial": (S, [("Attack_P1_SwitchTo_P2_01", 140), ("Attack_P1_SwitchTo_P2_01_End", 202), ("P2_Idle", None)]),
        "SecondExSpecial": (S, [("Attack_P1_SwitchTo_P2_02", 235), ("Attack_P1_SwitchTo_P2_02_End", 172), ("P2_Idle", None)]),
        "Counter": (L, [("Attack_Counter_01", 145), ("Attack_Counter_01_End", 151), ("Idle", None)]),
        "Ultimate": (L, [("SwitchIn_Attack_Ex_P2_Start", 180), ("SwitchIn_Attack_Ex_P2", 180), ("SwitchIn_Attack_Ex_P2_End", 218), ("Idle", None)]),
        "ChainAttack": (L, [("SwitchIn_Attack_P1", 166), ("SwitchIn_Attack_P1_End", 284), ("Idle", None)])}}
# The third form has no chain attack, and by the key of the counter she meets a blow (test_sunbringer_further_moves.py); by the other keys Sunbringer takes over from her as from Lindverne, and the ultimate is Lindverne's.
BY_KEY[C] = {key: BY_KEY[L][key] for key in ("Special", "ExSpecial", "SecondExSpecial", "Ultimate")}
STRONGER = {S: (L, "Attack_P2_SwitchTo_P1_01_Enhance", 158), L: (S, "Attack_P1_SwitchTo_P2_01_Enhance", 140)}  # the EX special attack out of the counter
# Who is seen in some frames of each state: by the table of what is hidden, and by the curves with which the game has each of them dissolve or come.
SEEN = {
    "P2_SwitchTo_P1": {4: {S}, 10: {S, L}, 20: {L}, 200: {L}}, "P1_SwitchTo_P2": {4: {L}, 10: {S, L}, 20: {S}, 200: {S}},
    "Attack_P2_SwitchTo_P1_01": {20: {S}, 47: {S, L}, 60: {L}, 140: {L}}, "Attack_P2_SwitchTo_P1_01_End": {60: {L}},
    "Attack_P2_SwitchTo_P1_01_Enhance": {20: {S, C}, 46: {C}, 60: {L}, 140: {L}},
    "Attack_P2_SwitchTo_P1_02": {3: {S}, 30: {S, L}, 60: {L}, 145: {L}, 150: {S, L, C}, 160: {S, L, C}, 176: {L}, 200: {L}}, "Attack_P2_SwitchTo_P1_02_End": {60: {L}},
    "Attack_P1_SwitchTo_P2_01": {10: {L}, 18: {S, L}, 26: {L}, 45: {S}, 130: {S}}, "Attack_P1_SwitchTo_P2_01_End": {60: {S}},
    "Attack_P1_SwitchTo_P2_01_Enhance": {10: {L, C}, 26: {L}, 45: {S}, 130: {S}},
    "Attack_P1_SwitchTo_P2_02": {2: {L}, 20: {S, L}, 60: {S}, 103: {S, L}, 117: {L}, 130: {S}, 135: {S, L, C}, 160: {S, L, C}, 190: {S, L, C}, 201: {S}, 220: {S}}, "Attack_P1_SwitchTo_P2_02_End": {60: {S}},
    "SwitchIn_Attack": {5: {S, L}, 35: {L}, 60: {S, L}, 110: {S}}, "SwitchIn_Attack_End": {60: {S}},
    "SwitchIn_Attack_P1": {5: {S, L}, 35: {L}, 60: {S, L}, 110: {L}}, "SwitchIn_Attack_P1_End": {60: {L}},
    "SwitchIn_Attack_Ex_Start": {3: {S}, 9: {S, C}, 20: {S, C}, 30: {S}, 60: {S, L, C}, 100: {S}}, "SwitchIn_Attack_Ex": {5: {S}, 230: {S}}, "SwitchIn_Attack_Ex_End": {60: {S}},
    "SwitchIn_Attack_Ex_P2_Start": {3: {L}, 20: {S}, 40: {C}, 60: {L}, 130: {S, L, C}}, "SwitchIn_Attack_Ex_P2": {10: {S, C}, 50: {C}, 90: {S, C}, 125: {S, L, C}, 155: {L}},
    "SwitchIn_Attack_Ex_P2_End": {60: {L}}, "P2_Attack_Counter_01": {60: {S}}, "P2_Attack_Counter_01_End": {60: {S}}, "Attack_Counter_01": {60: {L}}, "Attack_Counter_01_End": {60: {L}}}
# Until which frame of these the game's camera is looked through, from the first on. In all others it is the owner's.
CAMERA = {"Attack_P1_SwitchTo_P2_02": 105, "SwitchIn_Attack_Ex_Start": 204, "SwitchIn_Attack_Ex": 200, "SwitchIn_Attack_Ex_P2_Start": 180, "SwitchIn_Attack_Ex_P2": 160}
# At which frames of each state the game's table has effects begin, on whoever is seen in it: those that are left out here as well (NOT_HERE). The last ones of Sunbringer's are what a setting has her lance bear from there on.
BEGIN = {
    "P2_SwitchTo_P1": {7, 12, 15, 33, 35}, "P1_SwitchTo_P2": {7, 11, 28, 142}, "Attack_P2_SwitchTo_P1_01": {1, 6, 15, 38, 43, 48, 50, 69, 85},
    "Attack_P2_SwitchTo_P1_02": {0, 10, 12, 58, 59, 75, 77, 79, 95, 96, 107, 109, 112, 119, 134, 136, 149, 150, 152, 157, 203},
    "Attack_P1_SwitchTo_P2_01": {8, 15, 22, 23, 32, 38, 39, 45, 47, 54, 62, 63},
    "Attack_P1_SwitchTo_P2_02": {0, 1, 4, 6, 8, 9, 26, 27, 28, 43, 47, 52, 56, 99, 100, 102, 106, 111, 118, 122, 123, 125, 136, 156, 158, 178},
    "P2_Attack_Counter_01": {2, 3, 4, 26, 47, 116, 129}, "P2_Attack_Counter_01_End": {43, 45, 69}, "SwitchIn_Attack_Ex_End": {130}, "SwitchIn_Attack_End": {67}, "Attack_P1_SwitchTo_P2_01_End": {93}, "Attack_P1_SwitchTo_P2_02_End": {60}, "Attack_Counter_01": {8, 10, 30, 32, 33, 75},
    "SwitchIn_Attack": {0, 2, 22, 25, 28, 37, 44, 45, 47, 56, 58, 61, 63, 65, 66, 68, 78, 88, 94, 138},
    "SwitchIn_Attack_P1": {0, 2, 22, 25, 28, 43, 45, 47, 56, 61, 65, 66, 68, 78, 84, 90, 103},
    "SwitchIn_Attack_Ex_Start": {0, 3, 35, 41, 51, 64, 68, 75, 77, 79, 131, 150, 157, 164, 170, 187}, "SwitchIn_Attack_Ex": {0, 14, 20, 48, 55, 74, 149, 151, 172, 180},
    "SwitchIn_Attack_Ex_P2_Start": {0, 1, 44, 52, 68, 81, 110, 113, 121},
    "SwitchIn_Attack_Ex_P2": {0, 12, 13, 19, 20, 23, 25, 27, 29, 31, 33, 34, 35, 36, 38, 40, 44, 46, 47, 48, 54, 56, 61, 63, 66, 69, 71, 73, 77, 78, 79, 90, 91, 92, 94, 109, 114, 123, 133, 139}}
# Of these frames, those at which nothing begins here in the default outfit: all that the game has begin then is left out, and that is why. (At 34 and 35 of the last, Moonlit has some.)
NO_PART, EMPTY, NOT_KNOWN = "Nothing of it can be shown here", "Nothing in it that could be seen is switched on in the game's files either", "It begins at a place, size or condition that is not known yet"
NOT_HERE = {
    "Attack_P2_SwitchTo_P1_01": {1: {"Attack_P2_SwitchTo_P1_01_07_X-Weapon": NO_PART}},
    "Attack_P1_SwitchTo_P2_01": {38: {"Attack_P1_SwitchTo_P2_01_09_X-Weapon": NO_PART}, 39: {"Attack_P1_SwitchTo_P2_01_20_Trail": NOT_KNOWN}, 54: {"Attack_P1_SwitchTo_P2_01_21_X-Weapon": EMPTY}},
    "Attack_P1_SwitchTo_P2_02": {27: {"Attack_P1_SwitchTo_P2_02_15_Smoke": EMPTY}, 123: {"Attack_P1_SwitchTo_P2_02_48_Flash": NOT_KNOWN}},
    "SwitchIn_Attack": {22: {"Attack_QTE_29_Smoke": NO_PART}, 65: {"Attack_QTE_34_X-Weapon": NO_PART}},
    "SwitchIn_Attack_P1": {22: {"Attack_QTE_29_Smoke": NO_PART}, 65: {"Attack_QTE_34_X-Weapon": NO_PART}},
    "SwitchIn_Attack_Ex_Start": {75: {"Attack_ExQTE_Start_34_Flag": EMPTY}, 150: {"Attack_ExQTE_Start_44_ImpactFrames": EMPTY}},
    "SwitchIn_Attack_Ex_P2_Start": {110: {"Attack_ExQTE_P2_Start_07_Chunk": EMPTY, "Attack_ExQTE_P2_Start_20_X-Weapon": NO_PART}, 113: {"Attack_ExQTE_P2_Start_08_AuraBG": NO_PART}},
    "SwitchIn_Attack_Ex_P2": {12: {"SwitchIn_Attack_Ex_P2_129_Burst": EMPTY}, 19: {"SwitchIn_Attack_Ex_P2_129_Burst": EMPTY},
                              34: {"SwitchIn_Attack_Ex_P2_89_Aura": EMPTY, "SwitchIn_Attack_Ex_P2_95_Aura": EMPTY}, 35: {"SwitchIn_Attack_Ex_P2_96_Aura": EMPTY}}}
# What goes with the camera in their ultimates, by the ends of their names.
WITH_CAMERA = {"ImpactFrames", "BoxBG", "Chunk", "Logo1", "FxChunk", "Logo2", "ChunkBurst", "BurstWind", "FXOpen", "Ring"}
# What follows if she is asked to attack all the while: from which frame on, and which attack.
ASKED = {(S, "Special"): (51, "Attack_Normal_02"), (S, "ExSpecial"): (100, "Attack_Normal_03"), (S, "SecondExSpecial"): (165, "Attack_Normal_04"), (S, "Counter"): (75, "P2_Attack_Normal_04"), (S, "ChainAttack"): (125, "P2_Attack_Normal_04"),
         (L, "Special"): (50, "P2_Attack_Normal_02"), (L, "ExSpecial"): (90, "P2_Attack_Normal_03"), (L, "SecondExSpecial"): (175, "P2_Attack_Normal_04"), (L, "Counter"): (85, "Attack_Normal_03"), (L, "ChainAttack"): (125, "Attack_Normal_03")}


def beside(report, what=""):
    """Of each who is beside her: her form, and what the report says of her under that name."""
    return {says.split(" in ")[0]: {line[len(name) + 1:]: said for line, said in report.items() if line.startswith(f"{name} {what}")}
            for name, says in report.items() if re.fullmatch(r"beside \d", name)}


def seen(report):
    """Whose body is seen, if only in part."""
    others = {form for form, parts in beside(report, "part ").items() if any("Body" in part and says.startswith("seen") for part, says in parts.items())}
    return others | ({report["character"]} if "Body" in report["shown parts"] else set())


@are_here
class SunbringerSpecialAttacks(SunbringerFilms):
    def test_by_its_key_each_is_played_whole_with_who_is_seen_in_it_and_the_games_camera(self):
        """In both outfits. Whoever takes over is the one that the keys belong to from the first frame on."""
        for outfit, wear in OUTFITS.items():
            for form, by_key in BY_KEY.items():
                for key, (becomes, states) in by_key.items():
                    with self.subTest(outfit=outfit, form=form, key=key):
                        film = self.film(f"{wear}{FORMS[form]}press {key}\n", (sum(frames or 0 for _, frames in states) + 20) * FRAME)
                        self.assert_through(film, states)
                        self.assertEqual({(report["character"], report["outfit"]) for report in film}, {(becomes, outfit)})
                        self.assert_seen(film)
                        for report in film:
                            state, frame = self.state(report), self.frame(report)
                            if abs(frame - CAMERA.get(state, 0)) > 1:
                                self.assertEqual(report["seen through"], "the game's camera" if frame < CAMERA.get(state, 0) else "the owner's camera", (state, frame))

    def assert_seen(self, film):
        found = {(self.state(report), round(self.frame(report))): seen(report) for report in film}
        for state in {self.state(report) for report in film}:
            for frame, who in SEEN.get(state, {}).items():
                self.assertEqual(found[state, frame], who, (state, frame))

    def test_the_third_form_has_no_chain_attack(self):
        film = self.film(f"{FORMS[C]}press ChainAttack\n", 0.5, 0.1)
        self.assertEqual({report["character"] for report in film}, {C})
        self.assertEqual(self.through(film), [])

    def test_in_the_second_ex_special_attack_all_three_land_side_by_side(self):
        """Each on the ground, and none nearer to another than half a metre nor further than twelve. The two who are not driven by the keys come as the curve on their materials in the game has it, and go so."""
        for outfit, wear in OUTFITS.items():
            for form, key_frame, first, gone in ((L, 170, 131, 200), (S, 165, 147.5, 174.5)):
                with self.subTest(outfit=outfit, form=form):
                    film = self.film(f"{wear}{FORMS[form]}press SecondExSpecial\n", 210 * FRAME)
                    three = [self.frame(report) for report in film if len(seen(report)) == 3]
                    self.assertAlmostEqual(three[0], first, delta=2)
                    self.assertAlmostEqual(three[-1], gone, delta=2)
                    there = min(film, key=lambda report: abs(self.frame(report) - key_frame))
                    hips = [[float(x) for x in there[line].split()] for line in there if re.fullmatch(r"(beside \d )?bone Bip00\d", line)]
                    self.assertEqual(len(hips), 3)
                    for x, y, z in hips:
                        self.assertTrue(0.3 < y < 1.3, hips)
                    for one, other in itertools.combinations(hips, 2):
                        self.assertTrue(0.5 < math.dist(one, other) < 12, hips)

    def test_out_of_her_counter_the_second_is_the_stronger_one_and_campus_lead_helps(self):
        for form, (becomes, state, length) in STRONGER.items():
            with self.subTest(form=form):
                film = self.film(f"{FORMS[form]}press Counter\nwait 1.5\npress ExSpecial\n", (length + 5) * FRAME)
                self.assert_through(film, [(state, length), (f"{state}_End", None)])
                self.assertEqual({report["character"] for report in film}, {becomes})
                self.assert_seen(film)

    def test_held_an_evade_back_of_sunbringer_s_brings_lindverne_with_both_in_view(self):
        for outfit, wear in OUTFITS.items():
            with self.subTest(outfit=outfit):
                film = self.film(f"{wear}hold Evade\n", 1.5)
                self.assert_through(film, [("P2_Evade_Back_01", 24), ("P2_SwitchTo_P1", None)])
                self.assertEqual((film[-1]["character"], film[-1]["outfit"]), (L, outfit))
                self.assertTrue([report for report in film if seen(report) == {S, L}])
                self.assertEqual({report["character"] for report in self.film(f"{wear}press Evade\n", 1)}, {S})

    def test_asked_to_attack_she_goes_on_from_the_frame_on_that_the_controller_says(self):
        for (form, key), (frame, attack) in ASKED.items():
            with self.subTest(form=form, key=key):
                (state, _), *_ = BY_KEY[form][key][1]
                film = self.film(f"{FORMS[form]}press {key}\nwait 0.5\n", (frame + 12) * FRAME - 0.5, again="Attack")
                found = self.through(film)
                self.assertEqual([name for name, _ in found], [state, attack])
                self.assertTrue(frame - 1 <= found[0][1] <= frame + 7, found)  # the key is pressed every sixth frame

    def test_her_lance_is_put_away_at_the_end_of_her_counter(self):
        film = self.film("press Counter\n", 230 * FRAME)
        for report in film:
            frame = self.frame(report) + (135 if self.state(report).endswith("_End") else 0)
            if min(abs(frame - 133), abs(frame - 180)) > 1:
                self.assertEqual("Sunbringer_Weapon" in report["shown parts"].split(", "), not 133 < frame < 180, frame)

    def test_effects_begin_at_the_frames_of_the_games_table_and_obey_their_button(self):
        """All who are there have theirs, each with her clip. At a frame at which none begins here, each that the game has then is named among what is left out, with its reason."""
        for form, by_key in BY_KEY.items():
            for key, (_, states) in by_key.items():
                if form == C:
                    continue
                with self.subTest(form=form, key=key):
                    seconds = sum(frames for _, frames in states[:-1]) * FRAME
                    for run in self.runs(self.film(f"{FORMS[form]}press {key}\n", seconds)):
                        state = self.state(run[0])
                        since = float(re.search(r"since (\S+) s", run[0]["state"])[1])
                        began = {one["began"] for report in run for whose in ("effect", "beside 1 effect", "beside 2 effect") for one in self.effects_of(report, whose).values()
                                 if one["began"] >= since - 0.0005}
                        self.assertEqual({round((at - since) * 60) for at in began}, BEGIN.get(state, set()) - set(NOT_HERE.get(state, ())), state)
                        left_out = [says for name, says in run[0].items() if name.startswith("left out")]
                        for name, why in (one for of_frame in NOT_HERE.get(state, {}).values() for one in of_frame.items()):
                            self.assertTrue(any(says.startswith(f"Eff_Sunbringer_{name}: {why}") for says in left_out), (state, name))
                    off = self.film(f"{FORMS[form]}press N\npress {key}\n", seconds, 0.2)
                    self.assertFalse([line for report in off for line in report if re.fullmatch(r"(beside \d )?effect \d+", line)])

    def test_what_goes_with_the_games_camera_is_there_while_that_looks_and_never_before_the_owners(self):
        """The one that opens the space begins 17 frames before the first part is over and lasts 84; the ring would last to the end of the second part and beyond, but the camera leaves off
        at frame 200."""
        film = self.film("press Ultimate\n", (204 + 245 + 30) * FRAME)
        frames = {}
        for i, report in enumerate(film):
            for one in self.effects_of(report).values():
                if one["called"].split("_")[-1] in WITH_CAMERA:
                    self.assertEqual(report["seen through"], "the game's camera", (one["called"], report["state"]))
                    frames.setdefault(one["called"].split("_")[-1], []).append(i + 1)
        for name, (first, last) in {"FXOpen": (187, 187 + 84), "Ring": (204 + 48, 204 + 200)}.items():
            self.assertTrue(abs(frames[name][0] - first) <= 2 and abs(frames[name][-1] - last) <= 2, (name, frames[name][0], frames[name][-1]))
            self.assertEqual(len(frames[name]), frames[name][-1] - frames[name][0] + 1, name)

    def test_looked_back_at_slowed_down_and_step_by_step_it_is_the_same(self):
        """With whoever is beside her, at a frame at which two are seen, and through the game's camera."""
        for form, key, frames in ((S, "ExSpecial", 47), (L, "SecondExSpecial", 20), (S, "Ultimate", 62)):
            now = f"{FORMS[form]}press {key}\n" + f"wait {FRAME}\n" * frames
            scripts = {"live": now, "slowed down": f"{FORMS[form]}press Minus\npress Minus\npress {key}\nwait {frames * 4 * FRAME}\n",
                       "step by step": f"{FORMS[form]}press {key}\npress Pause\n" + "press Period\n" * frames,
                       "looked back at": now + f"wait {FRAME}\n" * 150 + "press Pause\n" + "press Comma\n" * 150}
            found = {}
            for name, script in scripts.items():
                self.of_her(f"{script}report {name}.txt\n")
                found[name] = self.report(f"{name}.txt")
            live = found.pop("live")
            self.assertGreaterEqual(len(seen(live)), 2)
            for name, report in found.items():
                with self.subTest(form=form, key=key, seen=name):
                    self.assertEqual([report[what] for what in ("character", "state", "shown parts", "seen through")], [live[what] for what in ("character", "state", "shown parts", "seen through")])
                    self.assertEqual({who: list(says) for who, says in beside(report).items()}, {who: list(says) for who, says in beside(live).items()})
                    places = [line for line in live if re.match(r"(beside \d )?bone ", line)] + ["camera"] * (live["seen through"] == "the game's camera")
                    for line in places:  # a script's times are not exact, and what swings makes more of that
                        self.assertLess(math.dist(*([float(x) for x in one[line].split()] for one in (report, live))), 0.005 if "Bip001" in line else 0.03, line)

    def test_moonlit_has_clips_of_its_own_for_them(self):
        """In the game too: for all that Sunbringer does by these keys. Lindverne has her part in most of those, and clips for two attacks of her own; for the others there are none, and none for
        the third form."""
        def own(form, wanted):
            clips = OutfitFile(FOLDER / f"{form.replace(' ', '-')}.Moonlit.outfit").own_clips()
            found = [not leaves for name, (_, leaves) in clips.items() if re.search(f"_({wanted})(_End)?$", name)]
            return len(found), set(found)

        self.assertEqual(own(S, "Sunbringer_Ani_(Attack_(ExSp_0[12]_Sw_0[12](_E)?|Counter_01)|SwitchIn_Attack(_Ex(_Start)?)?|P[12]SwitchToP[12])"), (21, {True}))
        self.assertEqual(own(S, "Lindverne_Ani_SwitchIn_Attack(_Ex_Start)?"), (3, {False}))  # beside Lindverne
        self.assertEqual(own(L, "Sunbringer_Ani_(Attack_ExSp_(01_Sw_0[12]|0[12]_Sw_01_E|02_Sw_01)|SwitchIn_Attack(_Ex_Start)?|P1SwitchToP2)|Lindverne_Ani_SwitchIn_Attack"), (16, {True}))
        self.assertEqual(own(L, "Sunbringer_Ani_(Attack_ExSp_02_Sw_02|P2SwitchToP1)|Lindverne_Ani_(Attack_Counter_01|SwitchIn_Attack_Ex(_Start)?)"), (8, {False}))
        self.assertEqual(own(C, ".*_Ani_(Attack_ExSp_.*|SwitchIn_.*)")[1], {False})

    def test_what_is_left_out_is_named(self):
        self.of_her("press Ultimate\nwait 0.3\nreport now.txt\n")
        left_out = [says for name, says in self.report("now.txt").items() if name.startswith("left out")]
        for what in ("mirrored", "lamp", "in the game's files either"):
            self.assertTrue(any(what in says for says in left_out), what)


if __name__ == "__main__":
    unittest.main()
