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
# What the game's table has begin in each state, by the names of the effects without "Eff_Sunbringer_", and at which frame.
BEGIN = {
    HELD: {"P2_Attack_Normal_Enhance_21_Dust": 7, "P2_Attack_Normal_Enhance_03_Glitch": 8, "P2_Attack_Normal_Enhance_05_Fire": 13, "P2_Attack_Normal_Enhance_15_Trail": 16,
        "P2_Attack_Normal_Enhance_01_Trail": 22, "P2_Attack_Normal_Enhance_19_Decal": 22, "P2_Attack_Normal_Enhance_20_Dust": 25, "P2_Attack_Normal_Enhance_12_Lightning": 26,
        "P2_Attack_Normal_Enhance_14_Dust": 39, "P2_Attack_Normal_Enhance_13_Trail": 39, "P2_Attack_Normal_Enhance_09_Fire": 39, "P2_Attack_Normal_Enhance_22_Light": 46,
        "P2_Attack_Normal_Enhance_06_Brust": 47, "P2_Attack_Normal_04_27_X-Weapon": 101},
    "P2_Attack_Normal_04": {"P2_Attack_Normal_04_11_X-Weapon": 3, "P2_Attack_Normal_04_29_Fire": 8, "P2_Attack_Normal_04_12_Trail": 17, "P2_Attack_Normal_04_27_Trail": 38,
        "P2_Attack_Normal_04_01_Hit": 39, "P2_Attack_Normal_04_21_Fire": 39, "P2_Attack_Normal_04_25_Brust": 47, "P2_Attack_Normal_04_31_Light": 47,
        "P2_Attack_Normal_04_27_X-Weapon": 105},
    "Attack_AssaultAid": {"Attack_AssaultAid_06_Trail": 5, "Attack_AssaultAid_24_Trail": 7, "Attack_AssaultAid_07_Trail": 19, "Attack_AssaultAid_25_Trail": 19,
        "Attack_AssaultAid_08_Trail": 27, "Attack_AssaultAid_26_Trail": 28, "Attack_AssaultAid_23_Aura": 35, "Attack_AssaultAid_22_Dust": 42, "Attack_AssaultAid_09_Trail": 45,
        "Attack_AssaultAid_11_Weapon": 48, "Attack_AssaultAid_12_Dust": 50},
    "Attack_AssaultAid_Explode": {"Attack_AssaultAid_10_Dust": 0},
    "P2_Attack_AssaultAid": {"P2_Attack_AssaultAid_18_Trail": 9, "P2_Attack_AssaultAid_13_Trail": 9, "P2_Attack_AssaultAid_19_Trail": 15, "P2_Attack_AssaultAid_14_Trail": 16,
        "P2_Attack_AssaultAid_07_Decal": 25, "P2_Attack_AssaultAid_15_Trail": 25, "P2_Attack_AssaultAid_08_Flash": 29, "P2_Attack_AssaultAid_20_Trail": 36,
        "P2_Attack_AssaultAid_21_Trail": 41, "P2_Attack_AssaultAid_22_Trail": 47, "P2_Attack_AssaultAid_09_Flash": 49, "P2_Attack_AssaultAid_23_Trail": 52,
        "P2_Attack_AssaultAid_24_Trail": 56, "P2_Attack_AssaultAid_25_Weapon": 60, "P2_Attack_AssaultAid_17_Trail": 85, "P2_Attack_AssaultAid_26_Dust": 85}}
# Of these what is left out, and why: with that reason it has to stand in the report.
NO_PART, EMPTY = "Nothing of it can be shown here", "Nothing in it that could be seen is switched on in the game's files either"
NOT_HERE = {"P2_Attack_Normal_04_11_X-Weapon": NO_PART, "P2_Attack_Normal_04_27_X-Weapon": NO_PART, "P2_Attack_Normal_04_31_Light": EMPTY, "P2_Attack_Normal_Enhance_22_Light": EMPTY}
PARRIED = {"press Counter\n": [("P3_Parry_L", 26), ("P3_Parry_L_End", 14)], "press HeavyBlow\nwait 0.05\n": [("P3_Parry_H", 40)]}


@are_here
class SunbringerFurtherMoves(SunbringerFilms):
    def begun(self, run):
        """Which effects began in that state, on whoever they are, and at which of its frames."""
        since = float(re.search(r"since (\S+) s", run[0]["state"])[1])
        return {(one["called"].removeprefix("Eff_Sunbringer_"), round((one["began"] - since) * 60)) for report in run for one in self.effects_of(report).values() if one["began"] >= since - 0.0005}

    def assert_begun(self, film):
        """Each effect of the game's table but those that are left out, by its name, and none besides. What begins just as the state ends is of the next one."""
        for run in self.runs(film):
            state, last = self.state(run[0]), self.frame(run[-1])
            if state in BEGIN:
                self.assertEqual({one for one in self.begun(run) if one[1] < last - 1}, {(name, frame) for name, frame in BEGIN[state].items() if name not in NOT_HERE and frame < last - 1}, state)
                left_out = [says for name, says in run[0].items() if name.startswith("left out")]
                for name in BEGIN[state].keys() & NOT_HERE.keys():
                    self.assertTrue(any(says.startswith(f"Eff_Sunbringer_{name}: {NOT_HERE[name]}") for says in left_out), (state, name))

    def has_lance(self, report):
        return "Sunbringer_Weapon" in report["shown parts"].split(", ")

    def who(self, film):
        return [who for who, _ in itertools.groupby(report["character"] for report in film)]

    # ---- The key to attack is kept down ----

    def test_kept_down_from_standing_it_brings_sunbringer_s_held_attack_whoever_she_is(self):
        """Out of the first attack, from the frame that the controller has for it, and played whole. The lance is never put away, though the clip is that of her fourth attack: the game's
        table does so in that state alone. In both she throws it, and here it is seen to fly."""
        for form, first in ((S, ("P2_Attack_Normal_01", 22)), (L, ("Attack_Normal_01", 36)), (C, ("P3_Attack_Light", KEPT_DOWN))):
            for outfit, wear in (("Default", ""), ("Moonlit", "press V\n")):
                with self.subTest(form=form, outfit=outfit):
                    film = self.film(f"{wear}{FORMS[form]}hold Attack\n", (first[1] + 120 + 242 + 20) * FRAME)
                    self.assert_through(film, [first, (HELD, 120), (HELD_END, 242), ("P2_Idle", None)])
                    self.assertEqual(self.who(film), list(dict.fromkeys((form, S))))
                    self.assertEqual({report["outfit"] for report in film}, {outfit})
                    self.assertEqual([self.frame(report) for report in film if "state" in report and self.state(report) == HELD and not self.has_lance(report)], [])
                    if outfit == "Default":
                        self.assert_begun(film)

    def test_pressed_again_and_again_no_held_attack_comes_and_her_fourth_has_its_own_effects(self):
        """That and the held one play the same clip. She throws her lance in it, and has it again at frame 100: also as she is looked back at."""
        film = self.film("", (22 + 40 + 48 + 110) * FRAME, again="Attack")
        self.assertNotIn(HELD, [state for state, _ in self.through(film)])
        self.assert_begun(film)
        for keys, seconds, has in (("press Attack\nwait 0.6\n" * 3 + "press Attack\n", 1, False), ("hold Attack\n", 22 * FRAME + 1, True)):
            self.of_her(f"{keys}wait {seconds}\nreport live.txt\n" + f"wait {FRAME}\n" * 30 + "press Pause\n" + "press Comma\n" * 30 + "report back.txt\n")
            for when in ("live", "back"):
                report = self.report(f"{when}.txt")
                self.assertEqual((self.state(report), self.has_lance(report)), (HELD if has else "P2_Attack_Normal_04", has), (when, self.frame(report)))

    def test_kept_down_lindverne_s_third_attack_goes_over_into_her_fourth(self):
        """And that ends in its blast, out of which it is the held attack."""
        film = self.film(f"{FORMS[L]}press Attack\nwait 0.5\npress Attack\nwait 0.6\nhold Attack\n", 4.5)
        self.assert_through(film, [("Attack_Normal_02", 42), ("Attack_Normal_03", 58), ("Attack_Normal_04", 72), ("Attack_Normal_04_Explode", 20), (HELD, None)])
        self.assertEqual(self.who(film), [L, S])

    def test_kept_down_it_leaves_another_key_waiting_that_was_pressed_meanwhile(self):
        """Out of her assist follow-up the held attack comes from frame 30 on, and a special attack out of that from frame 60."""
        film = self.film(f"{FORMS[C]}press Counter\nwait 0.1\npress Special\nwait 0.4\nhold Attack\npress Special\n", 2.4)
        self.assert_through(film, [("P2_Attack_AssaultAid", None), (HELD, 60), ("P2_SwitchTo_P1", None)])

    # ---- Pressed again and again ----

    def test_pressed_again_and_again_her_fourth_attack_lasts_for_up_to_twelve_frames_longer(self):
        """The game counts the key as pressed again and again for a quarter of a second after each time."""
        begin = f"{FORMS[L]}press Attack\nwait 0.5\npress Attack\nwait 0.6\npress Attack\nwait 0.9\npress Attack\nwait 0.3\n"
        for again, lasts in ((None, 72), ("Attack", 84)):
            with self.subTest(again=again):
                film = self.film(begin, 2, again=again)
                self.assert_through(film, [("Attack_Normal_04", lasts), ("Attack_Normal_04_Explode", None)])

    # ---- Campus Lead meets a blow ----

    def test_campus_lead_meets_the_blow_that_the_key_stands_for_and_sunbringer_strikes_back(self):
        """A light one, and a heavy one by a key of its own; from standing, running, sprinting, evading with the key kept down, and attacking."""
        for keys, parry in PARRIED.items():
            for before in ("", "hold W\nwait 0.5\n", "hold W\nhold Shift\nwait 1\n", "hold Evade\nwait 0.1\n", "hold W\nhold Evade\nwait 0.1\n", "press Attack\nwait 0.5\n"):
                with self.subTest(keys=keys, before=before):
                    film = self.film(f"{FORMS[C]}{before}{keys}", 1.2)
                    self.assert_through([report for report in film if not self.state(report).startswith("P3_Evade")] if "state" in film[0] else film, [*parry, (RUSH, None)])
                    self.assertEqual(self.who(film), [C, S])

    def test_the_blow_asked_for_twice_has_sunbringer_counter_whether_it_was_a_light_or_a_heavy_one(self):
        """The second waits until she can leave her rush attack for it, from frame 28 on. Looked back at it is the same."""
        for blow, parry in (("Counter", PARRIED["press Counter\n"]), ("HeavyBlow", [("P3_Parry_H", 40)])):
            with self.subTest(blow=blow):
                keys = f"{FORMS[C]}press {blow}\nwait 0.2\npress {blow}\n"
                film = self.film(keys, 1.4)
                self.assert_through(film, [*parry, (RUSH, 28), ("P2_Attack_Counter_01", None)])
                self.assertEqual(self.who(film), [C, S])
                steps = f"wait {FRAME}\n"
                self.of_her(f"{keys}{steps * 45}report live.txt\n{steps * 40}press Pause\n" + "press Comma\n" * 40 + "report back.txt\n")
                live, back = self.report("live.txt"), self.report("back.txt")
                self.assertEqual((self.state(live), self.state(back)), (RUSH, RUSH))
                self.assertAlmostEqual(self.frame(back), self.frame(live), delta=0.6)

    def test_the_others_answer_that_key_as_before(self):
        self.assertEqual(self.through(self.film("press Counter\n", 0.3))[0][0], "P2_Attack_Counter_01")
        self.assertEqual(self.through(self.film(f"{FORMS[L]}press Counter\n", 0.3))[0][0], "Attack_Counter_01")

    # ---- And who comes in after it ----

    def test_after_it_either_key_brings_whoever_was_there_before(self):
        """From the frame on that Campus Lead's own controller has for it: the tenth of the light one, the thirtieth of the heavy one. The key for the special attack does so whatever it would bring."""
        lindverne = [("Attack_AssaultAid", 60), ("Attack_AssaultAid_Explode", 80), ("Attack_AssaultAid_End", 184), ("Idle", None)]
        sunbringer = [("P2_Attack_AssaultAid", 135), ("P2_Attack_AssaultAid_End", 87), ("P2_Idle", None)]
        for before, form, states in ((f"{FORMS[L]}press Form\nwait 1\n", L, lindverne), (FORMS[C], S, sunbringer)):
            for keys, (parry, at) in zip(PARRIED, (("P3_Parry_L", 10), ("P3_Parry_H", 30))):
                with self.subTest(form=form, parry=parry):
                    film = self.film(f"{before}{keys}wait 0.05\npress Attack\n", (at + sum(frames or 10 for _, frames in states)) * FRAME)
                    self.assert_through(film, [(parry, at), *states])
                    self.assertEqual(self.who(film), [C, form])
                    self.assert_begun(film)
            for key in ("press E\n", "press Tab\npress 8\nwait 0.05\npress E\n", "press Special\n", "press ExSpecial\n", "press SecondExSpecial\n"):
                blow = "" if "press 8" in key else "press Counter\nwait 0.05\n"
                film = self.film(f"{before}{blow}{key}", 0.4)
                self.assertEqual([state for state, _ in itertools.groupby(self.state(report) for report in film)], ["P3_Parry_L", states[0][0]], (form, key))
        late = self.film(f"{FORMS[L]}press Form\nwait 1\npress Counter\nwait 0.55\npress Attack\n", 0.3)
        self.assertEqual(self.through(late)[-1][0], "Attack_AssaultAid")

    # ---- All of it ----

    def test_looked_back_at_slowed_down_and_step_by_step_it_is_the_same_and_obeys_the_button(self):
        for name, form, keys, frames in (("held", L, "hold Attack\n", 60), ("mashed", L, "press Attack\nwait 0.5\npress Attack\nwait 0.6\npress Attack\nwait 0.9\npress Attack\nwait 0.3\npress Attack\n", 30),
                                         ("parried", C, "press Counter\n", 50), ("followed up", C, "press Counter\nwait 0.05\npress Attack\n", 45)):
            now = f"{FORMS[form]}{keys}" + f"wait {FRAME}\n" * frames
            scripts = {"live": now, "slowed down": f"{FORMS[form]}{keys}press Minus\npress Minus\nwait {frames * 4 * FRAME}\n", "step by step": f"{FORMS[form]}{keys}press Pause\n" + "press Period\n" * frames,
                       "looked back at": now + f"wait {FRAME}\n" * 40 + "press Pause\n" + "press Comma\n" * 40}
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
