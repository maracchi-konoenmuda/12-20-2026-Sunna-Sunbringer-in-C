"""What her special attacks cost, with the made-up fighter: one key brings the special attack, the first EX special attack as soon as there is enough, and the second while it is open."""

import subprocess
import unittest

import made_up
from hidden_run import VIEWER, HiddenRun
from test_fighting import ONE, SPIN, THROW, Fighting, fighter
from those_here import OWN

# The first attack earns 5 at two moments; the first EX special attack costs 40 as its second pose is reached, and opens the second for two seconds; and that shuts itself.
CHANGES = [(ONE, 0.2, 5, 0, 0, 0), (ONE, 0.5, 5, 0, 0, 0), (THROW, 0.1, -40, 1, 0, 2), (SPIN, 0, 0, 0, 1, 0)]


class Energy(Fighting):
    def hers(self, **more):
        return fighter(energy=made_up.energy(CHANGES, **more))

    def energy(self, script, size="480 360", **more):
        self.last = self.after(script, size, character=self.hers(**more))
        return float(self.last["energy"].split()[0])

    def test_as_combat_begins_she_has_some_and_it_comes_back_with_time_up_to_the_most_there_can_be(self):
        self.assertEqual(self.energy(""), 0)
        self.assertEqual(self.energy("press Tab\n"), 20)
        self.assertEqual(self.last["energy"], "20.000 of 100, Zeal")
        self.assertAlmostEqual(self.energy("press Tab\nwait 1.5\n"), 35, delta=0.2)
        self.assertAlmostEqual(self.energy("press Tab\nwait 1.5\nwait 60\n"), 100)

    def test_in_town_none_comes_back_and_what_she_had_at_first_comes_only_after_its_time_again(self):
        self.assertAlmostEqual(self.energy("press Tab\nwait 1\npress Tab\nwait 5\n"), 30, delta=0.2)
        self.assertAlmostEqual(self.energy("press Tab\nwait 1\npress Tab\nwait 5\npress Tab\n"), 30, delta=0.2)
        self.assertAlmostEqual(self.energy("press Tab\nwait 1\npress Tab\nwait 29.5\npress Tab\n"), 50, delta=0.2)

    def test_each_hit_of_an_attack_earns_some_as_it_lands(self):
        for wait, earned in ((0.15, 0), (0.25, 5), (0.45, 5), (0.55, 10)):
            with self.subTest(wait=wait):
                self.assertAlmostEqual(self.energy(f"press Tab\npress LeftMouse\nwait {wait}\n") - 20 - 10 * wait, earned, delta=0.2)
        self.assertAlmostEqual(self.energy("press Tab\npress LeftMouse\nwait 0.3\npress RightMouse\nwait 0.4\n") - 27, 5, delta=0.2)  # she left it before the second

    def test_one_key_brings_what_she_has_enough_for(self):
        self.assertEqual((self.energy("press Tab\nwait 1\npress E\nwait 0.05\n") > 0, self.last["clip"]), (True, "shoot"))
        before = self.energy("press Tab\nwait 3\npress E\nwait 0.05\n")
        self.assertEqual(self.last["clip"], "throw")
        self.assertAlmostEqual(before - self.energy("press Tab\nwait 3\npress E\nwait 0.15\n"), 39, delta=0.2)

    def test_the_second_is_open_for_its_time_and_once(self):
        first = "press Tab\nwait 3\npress E\nwait 0.5\n"
        self.energy(first + "press E\nwait 0.4\n")  # she goes over into it from the first one's eighth pose on
        self.assertEqual(self.last["clip"], "spin")
        self.energy(first + "wait 1\npress E\nwait 0.1\n")
        self.assertEqual(self.last["clip"], "spin")
        self.energy(first + "wait 1.8\npress E\nwait 0.1\n")
        self.assertEqual(self.last["clip"], "shoot")
        self.energy(first + "press E\nwait 1.4\npress E\nwait 0.1\n")
        self.assertEqual(self.last["clip"], "shoot")

    def test_what_waits_is_what_she_has_enough_for_as_it_comes(self):
        """Asked for in an attack that cannot be left for it: by its end there is enough."""
        self.energy("press Tab\nwait 0.95\npress LeftMouse\nwait 0.02\npress E\nwait 1.12\n")
        self.assertEqual(self.last["clip"], "throw")

    def test_the_buttons_say_how_much_there_is_and_what_the_key_brings(self):
        for wait, name in ((1, "Special"), (3, "EX special"), (3, "Second EX special")):
            script = f"press H\npress Tab\nwait {wait}\n" + ("press E\nwait 0.3\n" if name.startswith("Second") else "")
            self.energy(script, "1280 900")
            self.assertRegex(self.last[f"button Fight - {name}"], "key E, o")
            self.assertEqual(self.last["beside the name of Fight"], f"Zeal {int(float(self.last['energy'].split()[0]))} of 100")

    def test_it_is_the_same_at_any_rate_and_looked_back_at(self):
        keys = "press Tab\nwait 1.9\npress LeftMouse\nwait 0.4\npress E\n"
        after = [(self.energy(keys + f"wait {1.2 / many:.9f}\n" * many), self.last["clip"], round(float(self.last["moment"].split()[0]) + 0.0005, 2)) for many in (1, 7, 72, 173)]
        self.assertEqual(len(set(after)), 1, after)
        self.do("press Tab\nwait 2\n" + f"wait {1 / 60}\n" * 20 + "report live.txt\n" + f"wait {1 / 60}\n" * 60 + "press P\n" + "press Comma\n" * 60 + "report back.txt\n", character=self.hers())
        self.assertEqual(self.report("back.txt")["energy"], self.report("live.txt")["energy"])

    def test_a_script_has_each_of_them_by_its_name_whatever_it_costs(self):
        for name, clip in (("Special", "shoot"), ("ExSpecial", "throw"), ("SecondExSpecial", "spin")):
            self.energy(f"press Tab\nwait 3\npress {name}\nwait 0.05\n")
            self.assertEqual(self.last["clip"], clip)

    def test_who_has_none_has_only_the_special_attack(self):
        report = self.after("press H\npress Tab\nwait 9\npress E\nwait 0.05\n", "1280 900")
        self.assertEqual((report["clip"], "energy" in report, "beside the name of Fight" in report), ("shoot", False, False))

    def test_numbers_that_make_no_sense_are_refused(self):
        for changes, more in (([(99, 0, 1, 0, 0, 0)], {}), ([(ONE, -1, 1, 0, 0, 0)], {}), ([], {"a_second": -1}), ([], {"most": float("nan")}), ([(ONE, 0, 1, 0, 0, 0)], {"most": 0})):
            report = self.after("", character=fighter(energy=made_up.energy(changes, **more)))
            self.assertRegex(str(report), "special attacks cost")



@unittest.skipUnless((OWN / "Sunna.character").exists(), "Sunna's data file is not there")
class HersIsTheGames(HiddenRun):
    """The numbers of the game, as they stand in its tables: what there is at first and comes back in a second, what each attack earns, and what the EX special attack costs."""
    def after(self, who, script):
        (self.folder / "script.txt").write_text(f"resize 64 64\n{script}report now.txt\n", encoding="utf-8")
        done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--character", who], cwd=self.folder, capture_output=True, text=True, encoding="utf-8", timeout=170)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        report = self.report("now.txt")
        return float(report["energy"].split()[0]), report

    def test_sunna_s(self):
        has, report = self.after("Sunna", "press Tab\nwait 5\n")
        self.assertAlmostEqual(has, 65, delta=0.02)
        self.assertEqual((report["energy"].split(" of ")[1], report["special attack by its key"]), ("120, Energy", "plain"))
        self.assertAlmostEqual(self.after("Sunna", "press Tab\npress LeftMouse\nwait 1.5\n")[0], 61.5 + 0.451, delta=0.02)
        self.assertAlmostEqual(self.after("Sunna", "press Tab\npress 8\nwait 1.8\n")[0], 61.8 + 4.022, delta=0.02)
        has, report = self.after("Sunna", "press Tab\nwait 11\npress E\nwait 1\n")
        self.assertAlmostEqual(has, 2, delta=0.02)
        self.assertEqual((report["state"].split(",")[0], report["special attack by its key"]), ("Attack_ExSpecial_01", "the second EX"))
        has, report = self.after("Sunna", "press Tab\nwait 11\npress E\nwait 4\npress E\nwait 1\n")
        self.assertEqual((report["state"].split(",")[0], report["special attack by its key"]), ("Attack_ExSpecial_02", "plain"))
        self.assertAlmostEqual(has, 6, delta=0.02)

    @unittest.skipUnless((OWN / "Sunbringer.character").exists(), "Sunbringer's data file is not there")
    def test_sunbringer_s_and_she_shares_it_with_her_forms(self):
        has, report = self.after("Sunbringer", "press Tab\nwait 2\n")
        self.assertAlmostEqual(has, 63, delta=0.02)
        self.assertEqual((report["energy"].split(" of ")[1], report["special attack by its key"]), ("120, Sharpness", "EX"))
        has, report = self.after("Sunbringer", "press Tab\nwait 1\npress E\nwait 6\n")
        self.assertEqual((report["character"], round(has, 1)), ("Lindverne", 60 - 30 + 10.5))
        has, report = self.after("Sunbringer", "press Tab\nwait 1\npress E\nwait 6\npress E\nwait 5\n")
        self.assertEqual((report["character"], round(has, 1), report["special attack by its key"]), ("Sunbringer", 60 - 60 + 18, "plain"))

    @unittest.skipUnless((OWN / "Sunbringer.character").exists(), "Sunbringer's data file is not there")
    def test_her_held_attack_opens_the_second_for_each_of_the_two_once(self):
        held = "press Tab\nhold LeftMouse\nwait 2\nlet go LeftMouse\nwait 4\n"
        self.assertEqual(self.after("Sunbringer", held)[1]["special attack by its key"], "the second EX")
        one = self.after("Sunbringer", held + "press E\nwait 1.5\n")[1]
        self.assertEqual((one["state"].split(",")[0], one["character"]), ("Attack_P2_SwitchTo_P1_02", "Lindverne"))
        other = self.after("Sunbringer", held + "press E\nwait 8\npress E\nwait 2.5\n")[1]
        self.assertEqual((other["state"].split(",")[0], other["character"]), ("Attack_P1_SwitchTo_P2_02", "Sunbringer"))
        self.assertEqual(other["special attack by its key"], "EX")


if __name__ == "__main__":
    unittest.main()
