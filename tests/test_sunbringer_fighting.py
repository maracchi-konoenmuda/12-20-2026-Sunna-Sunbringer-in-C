"""The attacks and evades of Sunbringer and her forms, with their effects, held against what the game's controller of a fight and its tables say, as they were read from it:
which state follows which and from which frame on, when her weapon is drawn, and at which frame of which clip each effect begins. Only who has them can run these."""

import itertools
import math
import re
import subprocess
import sys
import unittest

from hidden_run import ROOT, VIEWER
from made_up import WAY
from test_effects import Seen
from test_her_fighting import FRAME, Films
from test_her_outfits import OutfitFile
from those_here import FOLDER, OWN

sys.path.insert(0, str(ROOT / "tools"))
import measure_driving as measured  # noqa: E402

FORMS = {"Sunbringer": "", "Lindverne": "press Form\nwait 5\n", "Campus Lead": "hold Shift\npress Form\nlet go Shift\nwait 1\n"}
OUTFITS = {"Default": "", "Moonlit": "press V\n"}
WEAPONS = {"Sunbringer": "Sunbringer_Weapon", "Lindverne": "Lindverne_Weapon", "Campus Lead": "CampusLead_Weapon"}
# What she goes through as the key is pressed again and again, and at which frame she leaves each.
COMBINATIONS = {
    "Sunbringer": [("P2_Attack_Normal_01", 22), ("P2_Attack_Normal_02", 40), ("P2_Attack_Normal_03", 48), ("P2_Attack_Normal_04", 60), ("P2_Attack_Rush_01", 28), ("P2_Attack_Normal_02", 40)],
    "Lindverne": [("Attack_Normal_01", 36), ("Attack_Normal_02", 42), ("Attack_Normal_03", 58), ("Attack_Normal_04", 84), ("Attack_Normal_04_Explode", None)],
    "Campus Lead": [("P3_Attack_Light", 75), ("P3_Attack_Light", 75)]}
# At which frames of each state effects begin, but for those of which nothing can be shown here.
BEGIN = {
    "P2_Attack_Normal_01": [4, 6, 15, 15], "P2_Attack_Normal_02": [8, 8, 17, 17, 27, 31, 31], "P2_Attack_Normal_03": [8, 8, 8, 34, 35], "P2_Attack_Normal_04": [8, 17, 38, 39, 39, 47],
    "P2_Attack_Rush_01": [4, 21, 21], "Attack_Normal_01": [6, 24, 26], "Attack_Normal_02": [8, 12, 16, 30, 32], "Attack_Normal_03": [9, 9, 14, 26, 42, 47],
    "Attack_Normal_04": [14, 14, 15, 21, 33, 51, 57, 67], "P3_Attack_Light": [18, 24, 25, 60]}


are_here = unittest.skipUnless((OWN / "Sunbringer.Lindverne.form").exists() and (OWN / "Sunbringer.effects").exists(), "there is no game data of Sunbringer here")


class SunbringerFilms(Films, Seen):
    """What she and her forms do, sixtieth by sixtieth."""

    def of_her(self, script, *options):
        (self.folder / "script.txt").write_text(f"resize 64 64\n{script}", encoding="utf-8")
        (self.folder / "choices.txt").write_text("buttons: hidden\n", encoding="utf-8")
        done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--choices", "choices.txt", "--character", "Sunbringer", *options], cwd=self.folder,
                              capture_output=True, text=True, encoding="utf-8", timeout=170)
        self.assertEqual((done.returncode, done.stderr), (0, ""))

    def film(self, script, seconds, step=FRAME, again=None):
        """A report every so many seconds from then on; and that key pressed every tenth of a second, if one is named."""
        count = round(seconds / step)
        self.of_her(script + "".join((f"press {again}\n" if again and i % 6 == 0 else "") + f"wait {step:.7f}\nreport {i}.txt\n" for i in range(count)))
        return [self.report(f"{i}.txt") for i in range(count)]

    def runs(self, film):
        """The film cut where a state ends, or begins anew."""
        cut = [0] + [i for i in range(1, len(film)) if self.state(film[i]) != self.state(film[i - 1]) or "state" in film[i] and self.frame(film[i]) < self.frame(film[i - 1])] + [len(film)]
        return [film[a:b] for a, b in itertools.pairwise(cut)]

    def through(self, film):
        runs = self.runs(film)
        return [(self.state(run[0]), round(self.frame(run[-1])) + 1 if i + 1 < len(runs) else None) for i, run in enumerate(runs) if "state" in run[0]]

    def assert_through(self, film, expected):
        found = self.through(film)[:len(expected)]
        self.assertEqual([state for state, _ in found], [state for state, _ in expected])
        for (state, at), (_, frame) in zip(found, expected):
            if frame is not None and at is not None:
                self.assertAlmostEqual(at, frame, delta=1, msg=state)


@are_here
class SunbringerFighting(SunbringerFilms):
    def test_pressed_again_and_again_each_plays_her_combination_with_her_weapon_and_her_effects(self):
        """In both outfits, and Moonlit by its own clips where it has them. The lance is drawn, but for frames 38 to 100 of the last attack, in which she has thrown it. Each effect
        begins at its frame."""
        for (outfit, wear), (form, become) in itertools.product(OUTFITS.items(), FORMS.items()):
            with self.subTest(outfit=outfit, form=form):
                combination = COMBINATIONS[form]
                film = self.film(wear + become, sum(frame or 40 for _, frame in combination) * FRAME, again="Attack")
                self.assertEqual({(report["character"], report["outfit"]) for report in film}, {(form, outfit)})
                self.assert_through(film, combination)
                for run in self.runs(film):
                    state = self.state(run[0])
                    for report in run:
                        hidden = state == "P2_Attack_Normal_04" and 38 <= self.frame(report) < 100
                        self.assertEqual(any(part.strip().startswith(WEAPONS[form]) for part in report["shown parts"].split(",")), not hidden, (state, self.frame(report)))
                    since, last = float(re.search(r"since (\S+) s", run[0]["state"])[1]), self.frame(run[-1])
                    began = {number: one["began"] for report in run for number, one in self.effects_of(report).items() if one["began"] >= since - 0.0005}
                    wanted = [frame for frame in BEGIN.get(state, []) if frame <= last - 1]
                    self.assertGreaterEqual(len(began), len(wanted), state)
                    for frame, at in zip(wanted, sorted(began.values())):
                        self.assertAlmostEqual((at - since) * 60, frame, delta=0.6, msg=state)

    def test_moonlit_has_clips_of_its_own_for_sunbringer_s_attacks_and_none_for_the_others(self):
        """In the game too: for all that she does by these keys but the evade out of the dash. Lindverne's and Campus Lead's Moonlit play the default outfit's."""
        for form in FORMS:
            own = OutfitFile(FOLDER / f"{form.replace(' ', '-')}.Moonlit.outfit").own_clips()
            ours = {name.split("_Ani_")[1]: not leaves for name, (_, leaves) in own.items() if re.search("_Ani_(Attack_(Normal|Rush|Struggle_Attack)|Evade|Dash)", name)}
            self.assertGreaterEqual(len(ours), 3, form)
            self.assertEqual({name for name, its in ours.items() if its != (form == "Sunbringer")}, {"Evade_Front01"} if form == "Sunbringer" else set())

    def test_let_go_an_attack_ends_by_its_own_clip_and_she_stands(self):
        for form, state, over, ends, stands in (("Sunbringer", "P2_Attack_Normal_01", 82, 222, "P2_Idle"), ("Lindverne", "Attack_Normal_01", 96, 220, "Idle")):
            with self.subTest(form=form):
                self.assert_through(self.film(f"{FORMS[form]}press Attack\nwait {FRAME}\n", 5.5), [(state, over), (f"{state}_End", ends), (stands, None)])
        self.assert_through(self.film(f"{FORMS['Campus Lead']}press Attack\nwait {FRAME}\n", 6.2), [("P3_Attack_Light", 350), ("P3_Idle", None)])

    def test_she_evades_and_goes_on_from_there(self):
        for form, before, expected in (
                ("Sunbringer", "press Evade\n", [("P2_Evade_Back_01", None)]), ("Sunbringer", "hold W\npress Evade\n", [("P2_Evade_Front_01", 21), ("P2_Run_Loop", None)]),
                ("Sunbringer", "press Evade\nwait 0.1\npress Attack\n", [("P2_Evade_Back_01", None), ("P2_Attack_Rush_01", 82), ("P2_Attack_Rush_01_End", None)]),
                ("Lindverne", "press Evade\n", [("Evade_Back_01", None)]), ("Lindverne", "hold W\npress Evade\n", [("Evade_Front_01", 18), ("Run_Loop", None)]),
                ("Lindverne", "press Evade\nwait 0.1\npress Attack\n", [("Evade_Back_01", None), ("Attack_Rush_01", 90), ("Attack_Rush_01_End", None)]),
                ("Campus Lead", "press Evade\n", [("P3_Evade_Back", None)]), ("Campus Lead", "hold W\npress Evade\n", [("P3_Evade_Front", 20), ("P3_Run_Loop", None)])):
            with self.subTest(form=form, keys=before):
                film = self.film(FORMS[form] + before, 2)
                found = self.through(film)
                if expected[0][1] is None and len(expected) > 1 and found[0][0] == expected[1][0]:
                    expected = expected[1:]  # she had left the evade before the first report
                self.assert_through(film, expected)

    def test_an_evade_ahead_that_is_held_becomes_the_dash_which_is_sunbringer_s(self):
        """Out of each form as frame 17 is passed; out of the dash she attacks, and that leads on into her second attack; and let go she runs out."""
        for form, evade, begins in (("Sunbringer", "P2_Evade_Front_01", "Dash_Loop_Start"), ("Lindverne", "Evade_Front_01", "Dash_Loop_Start"), ("Campus Lead", "P3_Evade_Front", "Dash_Loop_Start")):
            for outfit, wear in OUTFITS.items():
                with self.subTest(form=form, outfit=outfit):
                    film = self.film(f"{wear}{FORMS[form]}hold W\nhold Evade\n", 3)
                    self.assert_through(film, [(evade, 17), (begins, 71), ("Dash_Loop", None)])
                    self.assertEqual([who for who, _ in itertools.groupby(report["character"] for report in film)], list(dict.fromkeys((form, "Sunbringer"))))
                    self.assertEqual({report["outfit"] for report in film}, {outfit})
                    ahead = [float(report["place"].split()[1]) for report in film]
                    self.assertLess(max(b - a for a, b in itertools.pairwise(ahead)), 0.6)
        dashing = "hold W\nhold Evade\nwait 2\n"
        self.assert_through(self.film(f"{dashing}press Attack\nwait 0.3\npress Attack\n", 1), [("Dash_Attack_01", 50), ("P2_Attack_Normal_02", None)])
        self.assert_through(self.film(f"{dashing}let go Evade\nlet go W\nwait 0.05\n", 0.5), [("P2_Run_End", None)])

    def test_from_driving_into_an_attack_and_back_nothing_jumps(self):
        """Out of a run it is the rush attack, and as she is asked to go on all the while, she walks out of it from the frame on that the controller says. In no 60th
        of a second does she go further than the attack's clip itself takes her in one: Sunbringer lunges 1.2 m, Lindverne 0.9."""
        for form, attack, goes in (("Sunbringer", "P2_Attack_Rush_01", 58), ("Lindverne", "Attack_Rush_01", 56), ("Campus Lead", "P3_Attack_Light", 80)):
            with self.subTest(form=form):
                film = self.film(f"{FORMS[form]}hold W\nwait 2\nreport before.txt\npress Attack\n", 2.5)
                self.assertEqual(self.through(film)[0][0], attack)
                self.assertAlmostEqual(self.through(film)[0][1], goes, delta=1)
                self.assertEqual(film[-1]["driven"], "yes")
                places = [[float(x) for x in report["place"].split()] for report in [self.report("before.txt"), *film]]
                data = measured.Data(FOLDER / f"{form.replace(' ', '-')}.character")
                clip = next(clip for clip in data.clips if clip["name"] == film[0]["clip"])
                ahead = [data.key(clip, WAY, 0, pose, 3)[2] for pose in range(clip["frames"])]
                most = max(0.12, *(abs(b - a) for a, b in itertools.pairwise(ahead)))
                self.assertLess(max(math.dist(one, other) for one, other in itertools.pairwise(places)), most + 0.03)

    def test_it_is_looked_back_at_as_it_was_and_its_effects_can_be_switched_off(self):
        for form, become in FORMS.items():
            with self.subTest(form=form):
                now = f"{become}press Attack\n" + f"wait {FRAME}\n" * 35
                self.of_her(f"{now}report live.txt\npress N\nreport off.txt\npress N\n" + f"wait {FRAME}\n" * 60 + "press Pause\n" + "press Comma\n" * 60 + "report back.txt\n")
                live, off, back = (self.report(f"{name}.txt") for name in ("live", "off", "back"))
                self.assertTrue(self.effects_of(live))
                self.assertEqual(self.effects_of(off), {})
                self.assertEqual(self.effects_of(back), self.effects_of(live))
                self.assertEqual((back["state"], back["character"]), (live["state"], live["character"]))
                self.assertEqual({name: at for name, at in back.items() if name.startswith("bone")}, {name: at for name, at in live.items() if name.startswith("bone")})

    def test_what_is_left_out_is_named(self):
        self.of_her("press Attack\nwait 0.3\nreport now.txt\n")
        report = self.report("now.txt")
        left_out = [says for name, says in report.items() if name.startswith("left out")]
        self.assertTrue(left_out)
        for what in ("X-Weapon", "glowing rim", "changes its colours"):
            self.assertTrue(any(what in says for says in left_out), what)


if __name__ == "__main__":
    unittest.main()
