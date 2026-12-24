"""What Sunbringer and her forms do by a key that is held or pressed again and again, by the blow that a key stands for, and after it, held against what the game's controllers of a fight and
their tables say, as they were read from them. Only who has them can run these."""

import itertools
import re
import unittest

from test_her_fighting import FRAME
from test_sunbringer_fighting import FORMS, SunbringerFilms, are_here

S, L, C = "Sunbringer", "Lindverne", "Campus Lead"
HELD, HELD_END, RUSH = "P2_Attack_Normal_Enhance", "P2_Attack_Normal_Enhance_End", "P2_Attack_Rush_01"
KEPT_DOWN = 15  # frames: a key that is down for so long is held (kHolds in src/driving.c)
# At which frames of each state the game's table has effects begin.
BEGIN = {
    HELD: {7, 8, 13, 16, 22, 25, 26, 39, 46, 47, 101}, "P2_Attack_Normal_04": {8, 17, 38, 39, 47}, "Attack_AssaultAid": {5, 7, 19, 27, 28, 35, 42, 45, 48, 50}, "Attack_AssaultAid_Explode": {0},
    "P2_Attack_AssaultAid": {9, 15, 16, 25, 29, 36, 41, 47, 49, 52, 56, 60, 85}}
PARRIED = {"press 8\n": [("P3_Parry_L", 26), ("P3_Parry_L_End", 14)], "hold X\nwait 0.02\npress 8\nwait 0.05\nlet go X\n": [("P3_Parry_H", 40)]}


@are_here
class SunbringerFurtherMoves(SunbringerFilms):
    def begun(self, run):
        """At which frames of that state effects began in it, on whoever they are."""
        since = float(re.search(r"since (\S+) s", run[0]["state"])[1])
        return {round((one["began"] - since) * 60) for report in run for one in self.effects_of(report).values() if one["began"] >= since - 0.0005}

    def assert_begun(self, film):
        for run in self.runs(film):
            state, last = self.state(run[0]), self.frame(run[-1])
            if state in BEGIN:
                named = [says for name, says in run[0].items() if name.startswith("left out")]
                missing = {frame for frame in BEGIN[state] if frame < last - 1} - self.begun(run)
                self.assertLessEqual(len(missing), sum(state in says and "Nothing" in says for says in named), (state, missing))
                self.assertLessEqual(self.begun(run), BEGIN[state] | {round(last), round(last) + 1}, state)

    def who(self, film):
        return [who for who, _ in itertools.groupby(report["character"] for report in film)]

    # ---- The key to attack is kept down ----

    def test_kept_down_from_standing_it_brings_sunbringer_s_held_attack_whoever_she_is(self):
        """Out of the first attack, from the frame that the controller has for it, and played whole. The lance is never put away, though the clip is that of her fourth attack: the game's
        table does so in that state alone. In both she throws it, and here it is seen to fly."""
        for form, first in ((S, ("P2_Attack_Normal_01", 22)), (L, ("Attack_Normal_01", 36)), (C, ("P3_Attack_Light", KEPT_DOWN))):
            for outfit, wear in (("Default", ""), ("Moonlit", "press V\n")):
                with self.subTest(form=form, outfit=outfit):
                    film = self.film(f"{wear}{FORMS[form]}hold F\n", (first[1] + 120 + 242 + 20) * FRAME)
                    self.assert_through(film, [first, (HELD, 120), (HELD_END, 242), ("P2_Idle", None)])
                    self.assertEqual(self.who(film), list(dict.fromkeys((form, S))))
                    self.assertEqual({report["outfit"] for report in film}, {outfit})
                    self.assertEqual([self.frame(report) for report in film if "state" in report and self.state(report) == HELD and not self.has_lance(report)], [])
                    if outfit == "Default":
                        self.assert_begun(film)

    def test_pressed_again_and_again_no_held_attack_comes_and_her_fourth_has_its_own_effects(self):
        """That and the held one play the same clip. She throws her lance in it, and has it again at frame 100: also as she is looked back at."""
        film = self.film("", (22 + 40 + 48 + 110) * FRAME, again="F")
        self.assertNotIn(HELD, [state for state, _ in self.through(film)])
        self.assert_begun(film)
        for keys, seconds, has in (("press F\nwait 0.6\n" * 3 + "press F\n", 1, False), ("hold F\n", 22 * FRAME + 1, True)):
            self.of_her(f"{keys}wait {seconds}\nreport live.txt\n" + f"wait {FRAME}\n" * 30 + "press Space\n" + "press Comma\n" * 30 + "report back.txt\n")
            for when in ("live", "back"):
                report = self.report(f"{when}.txt")
                self.assertEqual((self.state(report), self.has_lance(report)), (HELD if has else "P2_Attack_Normal_04", has), (when, self.frame(report)))

    def test_kept_down_lindverne_s_third_attack_goes_over_into_her_fourth(self):
        """And that ends in its blast, out of which it is the held attack."""
        film = self.film(f"{FORMS[L]}press F\nwait 0.5\npress F\nwait 0.6\nhold F\n", 4.5)
        self.assert_through(film, [("Attack_Normal_02", 42), ("Attack_Normal_03", 58), ("Attack_Normal_04", 72), ("Attack_Normal_04_Explode", 20), (HELD, None)])
        self.assertEqual(self.who(film), [L, S])

    def test_kept_down_it_leaves_another_key_waiting_that_was_pressed_meanwhile(self):
        """Out of her assist follow-up the held attack comes from frame 30 on, and a special attack out of that from frame 60."""
        film = self.film(f"{FORMS[C]}press 8\nwait 0.1\npress E\nwait 0.4\nhold F\npress E\n", 2.4)
        self.assert_through(film, [("P2_Attack_AssaultAid", None), (HELD, 60), ("P2_SwitchTo_P1", None)])

    # ---- Pressed again and again ----

    def test_pressed_again_and_again_her_fourth_attack_lasts_for_up_to_twelve_frames_longer(self):
        """The game counts the key as pressed again and again for a quarter of a second after each time."""
        begin = f"{FORMS[L]}press F\nwait 0.5\npress F\nwait 0.6\npress F\nwait 0.9\npress F\nwait 0.3\n"
        for again, lasts in ((None, 72), ("F", 84)):
            with self.subTest(again=again):
                film = self.film(begin, 2, again=again)
                self.assert_through(film, [("Attack_Normal_04", lasts), ("Attack_Normal_04_Explode", None)])

    # ---- Campus Lead meets a blow ----

    def test_campus_lead_meets_the_blow_that_the_key_stands_for_and_sunbringer_strikes_back(self):
        """A light one, and a heavy one while the key to evade is kept down; from standing, running, evading and attacking."""
        for keys, parry in PARRIED.items():
            for before in ("", "hold W\nwait 0.5\n", "press F\nwait 0.5\n"):
                if before.startswith("hold") and "hold X" in keys:
                    continue  # then she goes over into Sunbringer's dash
                with self.subTest(keys=keys, before=before):
                    film = self.film(f"{FORMS[C]}{before}{keys}", 1.2)
                    self.assert_through([report for report in film if not self.state(report).startswith("P3_Evade")] if "state" in film[0] else film, [*parry, (RUSH, None)])
                    self.assertEqual(self.who(film), [C, S])

    def test_the_others_answer_that_key_as_before(self):
        self.assertEqual(self.through(self.film("press 8\n", 0.3))[0][0], "P2_Attack_Counter_01")
        self.assertEqual(self.through(self.film(f"{FORMS[L]}press 8\n", 0.3))[0][0], "Attack_Counter_01")

    # ---- And who comes in after it ----

    def test_after_it_the_key_to_attack_brings_lindverne_and_the_special_attack_sunbringer(self):
        """From the frame on that Campus Lead's own controller has for it: the tenth of the light one, the thirtieth of the heavy one."""
        lindverne = [("Attack_AssaultAid", 60), ("Attack_AssaultAid_Explode", 80), ("Attack_AssaultAid_End", 184), ("Idle", None)]
        sunbringer = [("P2_Attack_AssaultAid", 135), ("P2_Attack_AssaultAid_End", 87), ("P2_Idle", None)]
        for key, form, states in (("F", L, lindverne), ("E", S, sunbringer)):
            for keys, (parry, at) in zip(PARRIED, (("P3_Parry_L", 10), ("P3_Parry_H", 30))):
                with self.subTest(key=key, parry=parry):
                    film = self.film(f"{FORMS[C]}{keys}wait 0.05\npress {key}\n", (at + sum(frames or 10 for _, frames in states)) * FRAME)
                    self.assert_through(film, [(parry, at), *states])
                    self.assertEqual(self.who(film), [C, form])
                    self.assert_begun(film)
        late = self.film(f"{FORMS[C]}press 8\nwait 0.55\npress F\n", 0.3)
        self.assertEqual(self.through(late)[-1][0], "Attack_AssaultAid")

    # ---- All of it ----

    def test_looked_back_at_slowed_down_and_step_by_step_it_is_the_same_and_obeys_the_button(self):
        for name, form, keys, frames in (("held", L, "hold F\n", 60), ("mashed", L, "press F\nwait 0.5\npress F\nwait 0.6\npress F\nwait 0.9\npress F\nwait 0.3\npress F\n", 30),
                                         ("parried", C, "press 8\n", 50), ("followed up", C, "press 8\nwait 0.05\npress F\n", 45)):
            now = f"{FORMS[form]}{keys}" + f"wait {FRAME}\n" * frames
            scripts = {"live": now, "slowed down": f"{FORMS[form]}{keys}press Minus\npress Minus\nwait {frames * 4 * FRAME}\n", "step by step": f"{FORMS[form]}{keys}press Space\n" + "press Period\n" * frames,
                       "looked back at": now + f"wait {FRAME}\n" * 40 + "press Space\n" + "press Comma\n" * 40}
            found = {}
            for how, script in scripts.items():
                self.of_her(f"{script}report now.txt\n")
                found[how] = self.report("now.txt")
            live = found.pop("live")
            for how, report in found.items():
                with self.subTest(what=name, seen=how):
                    self.assertEqual([report[what] for what in ("character", "shown parts")], [live[what] for what in ("character", "shown parts")])
                    self.assertEqual(self.state(report), self.state(live))
                    self.assertAlmostEqual(self.frame(report), self.frame(live), delta=0.6)
            off = self.film(f"{FORMS[form]}press N\n{keys}", frames * FRAME, 0.1)
            self.assertFalse([line for report in off for line in report if re.fullmatch(r"(beside \d )?effect \d+", line)])


if __name__ == "__main__":
    unittest.main()
