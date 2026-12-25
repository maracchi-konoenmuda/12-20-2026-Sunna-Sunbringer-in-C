"""The flag on Sunbringer's lance, held against the game's tables as they were read from it: in which frames of which state it is seen, and how it comes. Only who has her can run these."""

import re
import unittest

from test_her_fighting import FRAME
from test_sunbringer_fighting import FORMS, OUTFITS, SunbringerFilms, are_here

# From which frame of a state on the flag is seen, and until which if not to its end. A state that is not here never shows it.
SEEN = {
    "P2_Idle": (0, None), "P2_Attack_Normal_01_End": (93, None), "P2_Attack_Normal_02_End": (77, None), "P2_Attack_Normal_03_End": (42, None), "P2_Attack_Normal_04_End": (119, None), "P2_Attack_Normal_Enhance_End": (119, None),
    "P2_Attack_Rush_01_End": (42, None), "P2_Attack_Counter_01_End": (59, None), "Attack_P1_SwitchTo_P2_01_End": (83, None), "Attack_P1_SwitchTo_P2_02_End": (50, None), "P1_SwitchTo_P2": (132, None),
    "SwitchIn_Attack": (58, 146), "SwitchIn_Attack_End": (57, None), "SwitchIn_Attack_Ex_End": (120, None), "P2_Walk_Start_End": (65, None), "P2_Walk_End": (84, None), "P2_Run_End": (184, None),
    "P2_Evade_Front_01": (112, None), "P2_Evade_Back_01": (175, None), "Dash_Loop_Start": (36, None), "Dash_Loop": (0, None), "Dash_Attack_01": (173, None)}
# Where the game lays no curve over it, it is there as its material has it. Elsewhere it comes within 0.3 s, the first 0.044 of them unseen, up to this much of itself.
AS_BUILT, WHOLE = {"SwitchIn_Attack", "Dash_Loop_Start", "Dash_Loop"}, 0.793
COMES_BEFORE = {"P2_Attack_Normal_02_End": 67}  # there the curve begins before the table has it seen


def much(state, frame):
    """How much of the flag is there in that frame of that state."""
    first, until = SEEN.get(state, (None, None))
    if first is None or frame < first or (until is not None and frame >= until):
        return 0
    if state in AS_BUILT:
        return 0.74
    if first == 0:
        return WHOLE
    since = (frame - COMES_BEFORE.get(state, first)) * FRAME
    return min(max((since - 0.044) / (0.3 - 0.044), 0), 1) * WHOLE


@are_here
class SunbringerFlag(SunbringerFilms):
    def flag(self, report):
        """How much of it is there; 0 if it is not named. And nothing else is worn that is an effect."""
        worn = {name: says for name, says in report.items() if "worn by " in name}
        self.assertLessEqual(len(worn), 1)
        for says in worn.values():
            return float(re.fullmatch(r"Sunbringer_Weapon_FX, shows (\S+)", says)[1])
        return 0

    def assert_flag(self, film):
        seen = set()
        for before, report in zip([None, *film], film):
            if "state" not in report:  # she only stands there by now
                self.assertTrue(report["clip"].endswith("Sunbringer_Ani_Idle_Loop") or report["clip"].endswith("Moonlit_Ani_Idle_Loop"), report["clip"])
            state, frame = (self.state(report), self.frame(report)) if "state" in report else ("P2_Idle", 0)
            if before is not None and "state" in before and self.state(before) != state:
                continue  # it is mixed there
            near = [much(state, frame + off) for off in (-1.1, 0, 1.1)]  # a script's times are not exact
            self.assertTrue(min(near) - 0.02 <= self.flag(report) <= max(near) + 0.02, (state, frame, self.flag(report), near))
            seen |= {state} if self.flag(report) else set()
        return seen

    def test_it_is_there_in_the_frames_of_the_games_table_and_comes_as_its_curve_has_it(self):
        """In both outfits. As she attacks it is gone, and it comes back while the attack settles."""
        for outfit, wear in OUTFITS.items():
            for keys, seconds, states in (
                    ("", 0.2, {"P2_Idle"}), ("press Attack\n", 5.5, {"P2_Idle", "P2_Attack_Normal_01_End"}), ("press Counter\n", 5.5, {"P2_Attack_Counter_01_End"}), ("hold Attack\n", 5.5, {"P2_Attack_Normal_Enhance_End"}),
                    ("press ChainAttack\n", 5, {"SwitchIn_Attack", "SwitchIn_Attack_End"}), ("press Ultimate\n", 11, {"SwitchIn_Attack_Ex_End"}),
                    ("hold W\nhold Evade\n", 3, {"Dash_Loop_Start", "Dash_Loop"}), ("press Attack\nwait 6\nhold W\nwait 1\nlet go W\n", 4, {"P2_Run_End"}), ("press Evade\n", 4, {"P2_Evade_Back_01"}),
                    (f"{FORMS['Lindverne']}press Special\n", 4.2, {"P1_SwitchTo_P2"}), (f"{FORMS['Lindverne']}press ExSpecial\n", 5, {"Attack_P1_SwitchTo_P2_01_End"}),
                    (f"{FORMS['Lindverne']}press SecondExSpecial\n", 6, {"Attack_P1_SwitchTo_P2_02_End"})):
                with self.subTest(outfit=outfit, keys=keys):
                    begin = "" if keys else "press Attack\nwait 6\n"  # out of a fight it is not there
                    seen = self.assert_flag(self.film(f"{wear}{begin}{keys}", seconds))
                    self.assertLessEqual(states, seen)

    def test_after_each_of_her_attacks_it_comes_back_at_the_frame_of_that_one(self):
        for attacks, state in ((2, "P2_Attack_Normal_02_End"), (3, "P2_Attack_Normal_03_End"), (4, "P2_Attack_Normal_04_End"), (5, "P2_Attack_Rush_01_End")):
            with self.subTest(state=state):
                film = self.film("press Attack\nwait 0.6\n" * attacks, 5.5)
                self.assertIn(state, {self.state(report) for report in film})
                self.assertIn(state, self.assert_flag(film))

    def test_neither_out_of_a_fight_nor_with_the_effects_off_nor_on_another_form(self):
        for script in ("", "press Attack\nwait 6\npress N\n", f"{FORMS['Lindverne']}press Attack\nwait 6\n", f"{FORMS['Campus Lead']}press Attack\nwait 7\n"):
            with self.subTest(script=script):
                self.assertEqual([self.flag(report) for report in self.film(script, 0.3, 0.1)], [0, 0, 0])

    def test_looked_back_at_it_is_as_it_was(self):
        now = "press Attack\nwait 6\nhold W\nhold Evade\nwait 1.5\n"
        self.of_her(f"{now}report live.txt\n" + f"wait {FRAME}\n" * 30 + "press Pause\n" + "press Comma\n" * 30 + "report back.txt\n")
        live, back = self.report("live.txt"), self.report("back.txt")
        self.assertGreater(self.flag(live), 0.7)
        self.assertAlmostEqual(self.flag(back), self.flag(live), delta=0.01)


if __name__ == "__main__":
    unittest.main()
