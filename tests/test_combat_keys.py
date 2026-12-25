"""The two sets of keys, with the made-up fighter: town has only those that drive her, and combat the game's own. Here the keys themselves are pressed; other tests name what they
are for."""

import unittest

import made_up
from made_up import DANCE, POSITION, clip, track
from made_up_effects import Effects
from test_driving import ALL, walker
from test_fighting import HEAVY_BLOW, IDLE, ONE, READY, SMASH, Fighting, fighter
from test_forms import Dancers, Forms, small


class Town(Fighting):
    def test_no_key_attacks_or_evades(self):
        for key in "FXEZKQM89C":
            with self.subTest(key=key):
                report = self.after(f"press {key}\nwait 0.1\n")
                self.assertIn(report["clip"], ("stand", "stand, driven"))
                self.assertEqual(report["keys"], "town")
        for key in ("LeftMouse", "RightMouse"):
            self.assertEqual(self.clip_after(f"hold {key}\nwait 0.3\n"), "stand")

    def test_shift_only_has_her_sprint(self):
        self.assertEqual(self.clip_after("hold W\nwait 0.5\npress Shift\nwait 0.1\n"), "run")

    def test_its_buttons_are_for_driving_her_and_for_going_into_combat(self):
        report = self.after("press H\n", "1280 900")
        self.assertRegex(report["button Drive  \u00b7  Shift sprint, Ctrl walk - Combat"], "key Tab, off$")
        self.assertEqual([name for name in report if name.startswith("button Fight") and "Effects" not in name], [])
        self.assertIn("button Dance - Stand", report)


class Combat(Fighting):
    def test_tab_begins_it_and_tab_or_escape_ends_it(self):
        report = self.after("press Tab\nwait 1\n")
        self.assertEqual((report["keys"], report["looking round with the mouse"], report["clip"]), ("combat", "asked for", "ready"))
        for key in ("Tab", "Escape"):
            for before in ("", "press LeftMouse\nwait 0.3\n", "hold LeftMouse\nwait 0.3\n"):
                with self.subTest(key=key, before=before):
                    report = self.after(f"press Tab\nwait 1\n{before}press {key}\nwait 1\n")
                    self.assertEqual((report["keys"], report["looking round with the mouse"], report["clip"]), ("town", "not asked for", "stand"))

    def test_the_games_keys_do_what_they_do_there(self):
        for key, clip in (("LeftMouse", "strike one"), ("Shift", "evade back"), ("RightMouse", "evade back"), ("Q", "begin"), ("8", "strike back"), ("M", "chain")):
            with self.subTest(key=key):
                self.assertEqual(self.clip_after(f"press Tab\nwait 1\npress {key}\nwait 0.1\n"), clip)
        for key in ("Shift", "RightMouse"):
            self.assertEqual(self.clip_after(f"press Tab\nhold W\nwait 0.5\npress {key}\nwait 0.1\n"), "evade ahead")

    def test_the_left_button_counts_as_held_and_as_pressed_again(self):
        ways = [dict(of_driven=ONE, at=6, last=9, when=ALL, to=SMASH, only=1, blend=0.1)]
        self.assertEqual(self.after("press Tab\nhold LeftMouse\nwait 0.8\n", character=fighter(ways=ways))["clip"], "smash")
        self.assertEqual(self.after("press Tab\nhold LeftMouse\nwait 0.3\nlet go LeftMouse\nwait 0.5\n", character=fighter(ways=ways))["clip"], "strike one")
        self.assertEqual(self.clip_after("press Tab\npress LeftMouse\nwait 0.3\npress LeftMouse\nwait 0.4\n"), "strike two")

    def test_a_key_that_evades_is_held_and_has_her_sprint(self):
        for key in ("Shift", "RightMouse"):
            held = self.after(f"press Tab\nhold W\nhold {key}\nwait 0.2\n")
            self.assertEqual(held["clip"], "evade ahead")
            self.assertRegex(self.after(f"press Tab\npress H\nhold {key}\nwait 0.2\n", "1280 900")["button Fight - Evade"], "on$")

    def test_a_heavy_blow_is_the_nine(self):
        ways = [dict(of_driven=here, at=0, last=9, when=ALL, to=SMASH, pressed=HEAVY_BLOW) for here in (IDLE, READY)]
        self.assertEqual(self.after("press Tab\nwait 1\npress 9\nwait 0.1\n", character=fighter(ways=ways))["clip"], "smash")

    def test_she_who_runs_goes_on_running(self):
        """In the stride of a fight, and without a stop."""
        film = self.film("hold W\nwait 1\npress Tab\n", 0.4)
        self.assertEqual(self.in_turn(film), ["jog"])
        self.assertEqual(self.clip_after("press Tab\nhold W\nwait 1\npress Tab\nwait 1\n"), "run")
        self.assertEqual(self.in_turn(self.film("press Tab\nhold W\nwait 1\nlet go W\n", 1))[-1], "ready")

    def test_pause_is_the_p_and_the_space_bar_is_not(self):
        self.assertEqual(self.after("press Tab\nwait 1\npress P\n")["seen"], "paused, live")
        self.assertEqual(self.after("press Tab\nwait 1\npress P\npress P\n")["seen"], "live")
        self.assertEqual(self.after("press Tab\nwait 1\npress Space\n")["seen"], "live")
        self.assertEqual(self.after("press Space\n")["seen"], "paused, live")

    def test_moods_faces_and_dances_have_no_key(self):
        for key in "0123RTY":
            self.assertEqual(self.clip_after(f"press Tab\nwait 1\npress {key}\nwait 0.3\n"), "ready")
        report = self.after("press H\npress Tab\n", "1280 900")
        self.assertEqual([name for name in report if name.startswith(("button Dance", "button Mood", "button Face"))], [])
        self.assertIn("button Drive  \u00b7  Ctrl walk - Leave combat", report)

    def test_to_another_window_and_back_it_goes_on(self):
        """The mouse is given back meanwhile, and a click on the stage catches it again; that one does not attack."""
        away = "press Tab\nhold LeftMouse\nwait 0.1\nlook away\nwait 3\n"
        report = self.after(away)
        self.assertEqual((report["keys"], report["looking round with the mouse"], report["clip"]), ("combat", "not asked for", "ready"))
        report = self.after(away + "touch 240 100\nwait 0.1\n")
        self.assertEqual((report["looking round with the mouse"], report["clip"]), ("asked for", "ready"))
        self.assertEqual(self.clip_after(away + "press LeftMouse\nwait 0.1\n"), "ready")

    def test_who_cannot_fight_has_only_the_mouse_to_look_round(self):
        report = self.after("press Tab\npress LeftMouse\nwait 0.1\n", character=walker())
        self.assertEqual((report["keys"], report["looking round with the mouse"], report["clip"]), ("town", "asked for", "stand"))

    def test_in_the_list_escape_empties_the_search_then_shuts_it_and_only_then_leaves_combat(self):
        """The mouse is free as long as the list is open, to be used in it, and caught again after that."""
        script = "press Tab\nwait 1\npress L\ntype dance\n"
        for keys, state, search, mouse in (("", ("combat", "open, typing"), "dance", "not asked for"), ("press Escape\n", ("combat", "open, typing"), "", "not asked for"),
                                           ("press Escape\npress Escape\n", ("combat", "shut"), None, "asked for"), ("press Escape\npress Escape\npress Escape\n", ("town", "shut"), None, "not asked for")):
            with self.subTest(keys=keys):
                report = self.after(script + keys, "1280 900")
                self.assertEqual((report["keys"], report["list"]), state)
                self.assertEqual((report.get("search"), report["looking round with the mouse"]), (search, mouse))
        self.assertEqual(self.after("press Tab\nwait 1\npress L\npress Escape\npress LeftMouse\nwait 0.1\n", "1280 900")["clip"], "strike one")

    def test_a_click_beside_the_list_catches_the_mouse_and_gives_the_keys_back(self):
        beside = "press Tab\nwait 1\npress L\ntouch 640 300\nlet go\n"
        report = self.after(beside + "press Q\nwait 0.1\n", "1280 900")
        self.assertEqual((report["list"], report["looking round with the mouse"], report["clip"]), ("open", "asked for", "begin"))
        report = self.after(beside + "press Escape\n", "1280 900")
        self.assertEqual((report["keys"], report["list"], report["looking round with the mouse"]), ("combat", "shut", "asked for"))

    def test_what_was_held_as_the_list_opens_is_let_go(self):
        ways = [dict(of_driven=ONE, at=6, last=9, when=ALL, to=SMASH, only=1, blend=0.1)]
        film = self.film("resize 1280 900\npress Tab\nhold LeftMouse\nwait 0.3\npress L\n", 1, character=fighter(ways=ways))
        self.assertNotIn("smash", self.in_turn(film))

    def test_hidden_with_its_list_open_the_mouse_is_caught_again(self):
        """By a click on its button, which catches no mouse by itself."""
        script = "press H\npress Tab\nwait 1\npress L\n"
        report = self.after(script, "1280 900")
        self.assertEqual((report["list"], report["looking round with the mouse"]), ("open, typing", "not asked for"))
        left, top, right, bottom = map(int, report["button Hide"].split(",")[0].split())
        report = self.after(f"{script}click {(left + right) // 2} {(top + bottom) // 2}\n", "1280 900")
        self.assertEqual((report["buttons"], report["keys"], report["looking round with the mouse"]), ("hidden", "combat", "asked for"))

    def test_into_combat_with_the_list_open_the_mouse_stays_free_until_it_is_shut(self):
        """Also with a list that is open since the viewer started, as it was the last time."""
        for start, opens in (("", "press L\n"), ("list: open\n", "")):
            for keys, there, mouse in (("", "open", "not asked for"), ("press Escape\n", "shut", "asked for"), ("touch 640 300\nlet go\n", "open", "asked for")):
                with self.subTest(start=start, keys=keys):
                    (self.folder / "last time.txt").write_text(start, encoding="utf-8")
                    done = self.run_viewer(f"resize 1280 900\n{opens}press Tab\nwait 1\n{keys}report now.txt\n", "--choices", "last time.txt", character=fighter(), effects=Effects().file(), buttons=True)
                    self.assertEqual((done.returncode, done.stderr), (0, ""))
                    report = self.report("now.txt")
                    self.assertEqual((report["keys"], report["list"], report["looking round with the mouse"]), ("combat", there, mouse))

    def test_after_a_dance_from_the_list_she_is_driven_as_in_a_fight(self):
        dance = "press Tab\nwait 1\npress L\ntype dance\npress Enter\npress Escape\nwait 0.5\n"
        self.assertEqual(self.clip_after(dance), "dance")
        film = self.film(f"resize 1280 900\n{dance}hold W\n", 1)
        self.assertEqual(self.in_turn(film)[-1], "jog")
        self.assertFalse({"run", "stand"} & set(self.in_turn(film)), self.in_turn(film))
        self.assertEqual(self.in_turn(self.film(f"resize 1280 900\n{dance}hold W\nwait 1\nlet go W\n", 1))[-1], "ready")

    def test_the_buttons_name_those_of_the_mouse_in_words(self):
        report = self.after("press H\npress Tab\n", "1280 900")
        self.assertRegex(report["button Fight - Attack"], "key Left button, ")
        self.assertRegex(report["button Fight - Evade"], "key Right button, ")


class ByForm(Forms):
    def test_space_brings_the_next_form_and_c_the_one_before_in_combat_alone(self):
        def after(key):
            forms = {"Night": self.night, "Dawn": small("Dawn", 0.9)}
            return self.after(f"press {key}\n", character=fighter(), forms=forms, effects=Effects().file())["character"]

        first = after("G")
        self.assertEqual((after("Tab\npress Space"), after("Tab\npress C")), ("Night", "Dawn"))
        self.assertEqual((after("Space"), after("C"), after("Tab\npress F5")), (first,) * 3)

    def test_all_three_dance_in_combat_too_and_whoever_attacks_does_it_alone(self):
        """The mouse stays caught meanwhile, and before and after the dance all three stand as every day. Out of combat amid the dance, it goes on; into combat, it is over."""
        dance = [clip("Her_Together_ReDreamingAngel", DANCE, [track(POSITION, 0, (0, 0, 0))], 11, goes_round=0)]
        forms = {name: fighter(called=name, clips=dance) for name in ("The Middle", "Left", "Right")}
        where = dict(character=fighter(called="Somebody"), forms=forms, outfits={}, effects=Effects().file(), together=Dancers.TOGETHER)

        def after(script):
            report = self.after(f"press Tab\nwait 1\npress F6\nwait 0.5\n{script}", **where)
            return report["keys"], report["looking round with the mouse"], report["clip"], report.get("beside 1 plays"), report.get("beside 2 plays")

        self.assertEqual(after(""), ("combat", "asked for", *["Her_Together_ReDreamingAngel"] * 3))
        self.assertEqual(after("press LeftMouse\nwait 0.1\n"), ("combat", "asked for", "strike one", None, None))
        self.assertEqual(after("wait 2\n"), ("combat", "asked for", *["stand"] * 3))
        self.assertEqual(after("wait 2\npress Shift\nwait 0.1\n"), ("combat", "asked for", "evade back", None, None))
        self.assertEqual(after("wait 2\nhold W\nwait 0.5\n"), ("combat", "asked for", "jog", None, None))
        self.assertEqual(after("press Tab\npress Tab\nwait 1\n"), ("combat", "asked for", "ready", None, None))
        self.assertEqual(after("press Tab\n"), ("town", "not asked for", *["Her_Together_ReDreamingAngel"] * 3))
        self.assertEqual(after("press Tab\nwait 2\n"), ("town", "not asked for", *["stand"] * 3))

        where["together"] += "song 2 9\npart 0.1 Intro\npart 1 Build\npart 4 Chorus\n"
        for script, clip_, song in (("", "stand", "0.500 of 9.000 s, Intro"), ("wait 2\n", "Her_Together_ReDreamingAngel", "2.500 of 9.000 s, Build"), ("wait 4\n", "stand", "4.500 of 9.000 s, Chorus"),
                                    ("press F7\npress F7\n", "stand", "4.000 of 9.000 s, Chorus")):
            with self.subTest(script=script):
                self.assertEqual(after(script), ("combat", "asked for", *[clip_] * 3))
                self.assertEqual(self.report("now.txt")["song"], song)


class TheCamera(Fighting):
    def seen_from(self, script):
        report = self.after(script)
        return [report[what] for what in ("camera", "camera looks at", "camera leans over", "view")]

    def test_one_key_brings_it_back_in_combat_too(self):
        start = self.seen_from("press Tab\nwait 1\n")
        for away in ("look 900 300\nscroll 4\n", "press Tab\ndrag 60 250\ndrag right 200 50\nscroll left 4\npress Tab\n"):
            self.assertNotEqual(self.seen_from(f"press Tab\nwait 1\n{away}"), start)
            self.assertEqual(self.seen_from(f"press Tab\nwait 1\n{away}press Home\nwait 1\n"), start)

    def test_in_the_window_the_wheel_with_a_button_held_only_comes_closer_while_the_mouse_is_caught(self):
        """The left button attacks and the right one evades: neither leans the camera over or moves it aside."""
        for button, clip_ in (("left", "strike one"), ("right", "evade back")):
            with self.subTest(button=button):
                script = f"resize 640 480\npress Tab\nwait 1\nscroll {button} 3\nwait 0.05\nreport now.txt\n"
                done = self.run_viewer(script, "--window", character=fighter(), effects=Effects().file())
                self.assertEqual((done.returncode, done.stderr), (0, ""))
                report = self.report("now.txt")
                self.assertEqual((report["clip"], report["camera leans over"]), (clip_, "0.0"))



class TheBar(Fighting):
    def test_the_bar_along_the_lower_edge_names_the_key_for_pause_that_counts(self):
        for keys, says in (("", "Space: pause"), ("press Tab\n", "P: pause"), ("press Tab\npress Tab\n", "Space: pause")):
            self.assertTrue(self.after(f"press H\n{keys}", "1280 900")["along the lower edge"].startswith(says), keys)


if __name__ == "__main__":
    unittest.main()
