"""The buttons over the stage, the list of all clips with its search, and what the owner chose last, with a made-up character."""

import ctypes
import os
import pathlib
import re
import subprocess
import time
import unittest
from ctypes import wintypes

import made_up
from hidden_run import VIEWER, HiddenRun
from made_up import (DANCE, EXPRESSION, MOOD, OTHER, POSITION, SHAPE, STAND, box, character, clip, clip_not_to_be_played, part, shape, track)

WHY = "It is made for another outfit, which is not here yet."


def somebody(called="Somebody", dances=2, more_moods=()):
    """Two dances, five moods, seven faces and thirty walks, as many as the real one has buttons for."""
    moods = ["Happy", "Sad", "Shy", "Surprised", "Thinking", *more_moods]
    faces = ["Angry", "Happy", "Idle", "Sad", "Shy", "Surprised", "Thinking"]
    still = [track(POSITION, 0, (0, 1, 0))]
    face = [track(SHAPE, 0, (1,))]
    clips = [
        clip("Ani_Idle", STAND, still, 2, plain="Idle", group="In town", button="Stand"),
        *(clip(f"Ani_Dance0{i}", DANCE, still, 2, plain=f"Dance {i}", group="Dances", button=f"Dance {i}") for i in range(1, dances + 1)),
        *(clip(f"Ani_{x}_Start", MOOD, still, 2, plain=f"{x}, start", group="Moods", button=x) for x in moods),
        *(clip(f"Face_{x}", EXPRESSION, face, 2, plain=f"{x} face", group="Faces", button=x) for x in faces),
        *(clip(f"Ani_Walk_{i:02}", OTHER, still, 2, plain=f"Walk {i}", group="Walks", button="") for i in range(1, 31)),
        clip_not_to_be_played("Other_Ani_Walk", WHY, plain="Walk", group="Another outfit"),
    ]
    return character(called, shapes=[shape("smile", [(0, (0, 0, 0))])], parts=[part("body", *box((-0.1, 0, -0.1), (0.1, 0.5, 0.1)))], clips=clips)


class Shown(HiddenRun):
    background = made_up.stage(made_up.texture(bytes((230, 60, 120, 255)) * 4, 2, 2))

    def after(self, script, *options, stage=background, who=None):
        done = self.run_viewer(f"{script}report now.txt\n", *options, character=who or somebody(), stage=stage, buttons=True)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.now = self.report("now.txt")
        return self.now

    def buttons(self):
        """Of the last report: the name of each, where it is, its key and whether it is on."""
        found = {}
        for name, about in self.now.items():
            if name.startswith("button "):
                where, key, on = about.split(", ")
                found[name.removeprefix("button ")] = ([int(x) for x in where.split()], key.removeprefix("key "), on == "on")
        return found

    def button(self, ending):
        return next(about for name, about in self.buttons().items() if name.endswith(ending))

    def rows(self):
        """Of the last report: where each row is, its plain name, the game's, and why it cannot be played. A heading has only the first two."""
        found = []
        for name, about in self.now.items():
            if name.startswith("row "):
                where, *words = [x.strip() for x in about.split("|")]
                found.append(([int(x) for x in re.findall(r"\d+", where)], *words))
        return found

    def clips(self):
        return [row for row in self.rows() if len(row) == 4]

    def row(self, called):
        return next(row[0] for row in self.rows() if row[1] == called)

    @staticmethod
    def middle(area):
        left, top, right, bottom = area
        return f"{(left + right) // 2} {(top + bottom) // 2}"


class TheList(Shown):
    def test_all_clips_are_in_it_in_their_groups_with_both_names(self):
        self.after("press L\n")
        self.assertEqual([row[1] for row in self.rows()], ["heading"] * 6)
        # The last is opened first, so that those above stay where they are.
        self.after("press L\n" + "".join(f"click {self.middle(row[0])}\n" for row in reversed(self.rows())))
        names = [(row[1], row[2]) for row in self.clips()]
        self.assertEqual(len(names), 46)
        self.assertEqual(self.now["found"], "46 of 46")
        for wanted in (("Idle", "Ani_Idle"), ("Walk 30", "Ani_Walk_30"), ("Happy, start", "Ani_Happy_Start"), ("Walk", "Other_Ani_Walk")):
            self.assertIn(wanted, names)

    def test_one_that_cannot_be_played_says_why_and_does_nothing(self):
        self.after("press L\ntype other\n")
        (where, plain, name, why), = self.clips()
        self.assertEqual((plain, name, why), ("Walk", "Other_Ani_Walk", WHY))
        for pick in ("press Enter\n", f"click {self.middle(where)}\n"):
            self.assertEqual(self.after("press L\ntype other\n" + pick)["clip"], "Ani_Idle")

    def test_typing_narrows_it_at_once_by_any_part_of_any_name(self):
        for typed, found in (("walk", 31), ("WALK 30", 1), ("ani_dance", 2), ("town", 1), ("face shy", 1), ("shy face", 1), ("nothing like it", 0)):
            with self.subTest(typed=typed):
                self.after(f"press L\ntype {typed}\n")
                self.assertEqual((len(self.clips()), self.now["found"]), (found, f"{found} of 46"))
        self.assertEqual(self.clips(), [])
        self.after("press L\ntype town\n")
        self.assertEqual(self.clips()[0][1], "Idle")

    def test_what_is_typed_sets_off_no_key(self):
        """1, R, H and 3 would have her dance, wear a face, hide the buttons and be happy."""
        for options in ((), ("--window",)):
            with self.subTest(options=options):
                now = self.after("press L\ntype r1h3\n" + "press 1\npress R\npress H\n", *options)
                self.assertEqual((now["clip"], now["expression"], now["buttons"]), ("Ani_Idle", "that of the clip", "shown"))
                self.assertTrue(now["search"].startswith("r1h3"))
                self.assertEqual(self.after("press L\ntype r\npress Escape\npress Escape\npress 1\n", *options)["clip"], "Ani_Dance01")

    def test_in_the_window_the_key_that_opens_it_is_not_typed_into_it(self):
        """0x4C is the number Windows has for L, 0x57 for W, 0x08 for the key that takes a letter back."""
        self.assertEqual(self.after("send 0x4C\n", "--window")["search"], "")
        self.assertEqual(self.after("send 0x4C\nsend 0x57\nsend 0x57\nsend 0x08\n", "--window")["search"].lower(), "w")

    def test_a_click_on_a_clip_plays_it_and_frees_the_keys(self):
        self.after("press L\ntype walk 17\n")
        click = f"press L\ntype walk 17\nclick {self.middle(self.row('Walk 17'))}\n"
        for options in ((), ("--window",)):
            with self.subTest(options=options):
                now = self.after(click, *options)
                self.assertEqual((now["clip"], now["list"]), ("Ani_Walk_17", "open"))
                self.assertEqual(self.after(click + "press 1\n", *options)["clip"], "Ani_Dance01")

    def test_the_wheel_and_the_keys_move_through_it_and_leave_the_camera(self):
        self.after("press L\ntype walk\n")
        left, top, right, bottom = [int(x) for x in self.now["list fills"].split()]
        camera = self.now["camera"]
        self.assertEqual(self.row("Walk 30"), [0, 0, 0, 0])
        for options in ((), ("--window",)):
            self.after(f"press L\ntype walk\npoint {left + 50} {top + 200}\nscroll -100\n", *options)
            self.assertNotEqual(self.row("Walk 30"), [0, 0, 0, 0])
            self.assertEqual(self.now["camera"], camera)
        self.after("press L\ntype walk\n" + "press PageDown\n" * 4)
        where = self.row("Walk")
        self.assertTrue(top < where[1] < where[3] <= bottom, where)
        self.assertEqual(self.after("press L\ntype walk\npress Down\npress Down\npress Enter\n")["clip"], "Ani_Walk_03")


class TheButtons(Shown):
    def test_each_has_a_key_and_both_do_the_same(self):
        self.after("")
        keys = [key for _, key, _ in self.buttons().values()]
        self.assertEqual(len(keys), len(set(keys)), keys)
        self.assertFalse(set(keys) & set("WASD-"), "these are for driving her, and every button has one")
        for name, ((left, top, right, bottom), key, _) in self.buttons().items():
            with self.subTest(name):
                by_key = self.after(f"press {key}\npoint 600 700\n")
                by_mouse = self.after(f"click {(left + right) // 2} {(top + bottom) // 2}\npoint 600 700\n")
                self.assertEqual(by_key, by_mouse)
                if not name.endswith(("Stand", "Hide")):
                    self.assertTrue(self.buttons()[name][2], "it is not seen to be on")

    def test_they_are_whole_and_leave_her_the_middle_at_any_size_and_scale(self):
        for width, height, scale in ((1280, 720, 1), (480, 360, 1), (1920, 1080, 1), (1920, 1080, 1.25), (2560, 1440, 1.5), (3840, 2160, 2),
                                     (3840, 2160, 3), (720, 540, 1.5), (960, 720, 2)):
            with self.subTest(size=(width, height), scale=scale):
                self.after(f"resize {width} {height} {scale}\n")
                areas = [about[0] for about in self.buttons().values()]
                for i, (left, top, right, bottom) in enumerate(areas):
                    self.assertTrue(0 <= left < right and 0 <= top < bottom <= height, areas[i])
                    self.assertGreaterEqual(bottom - top, 24 * scale)
                    self.assertLess(right, width * 0.45)
                    for other in areas[:i]:
                        self.assertTrue(right <= other[0] or left >= other[2] or bottom <= other[1] or top >= other[3], (areas[i], other))

    def test_their_letters_can_be_read(self):
        """A button is light with dark letters, or dark with light ones when it is on."""
        for scale in (1, 2):
            self.after(f"resize {1280 * scale} {720 * scale} {scale}\npress 1\npicture seen.png\n")
            seen = self.picture("seen.png")
            for name in ("Dance 1", "Dance 2"):
                left, top, right, bottom = self.button(name)[0]
                bright = [sum(seen.pixel(x, y)) / 3 for x in range(left + 3, right - 3) for y in range(top + 3, bottom - 3)]
                self.assertGreater(max(bright) - min(bright), 110, (scale, name))

    def test_a_mood_takes_the_key_of_a_dance_that_is_not_there_but_none_that_is_for_something_else(self):
        """Keys 3 to 7 are for moods. What is beyond them, 8 and 9 too, is kept for other things."""
        sixth = ["Angry", "Bored", "Calm"]
        for dances, wanted in ((0, ["1", "2", "-"]), (1, ["2", "-", "-"]), (2, ["-"] * 3)):
            with self.subTest(dances=dances):
                self.after("", who=somebody(dances=dances, more_moods=sixth))
                self.assertEqual([self.button(f"- {name}")[1] for name in ("Happy", "Thinking", *sixth)], ["3", "7", *wanted])
        self.assertEqual(self.after("press 1\nwait 0.05\n", who=somebody(dances=0, more_moods=sixth))["clip"], "Ani_Angry_Start")

    def test_there_is_a_heading_over_dances_only_if_there_are_any(self):
        """Who has none still can be made to stand, by a button of its own at the top."""
        self.after("")
        self.assertIn("Dance - Stand", self.buttons())
        still = [track(POSITION, 0, (0, 1, 0))]
        clips = [clip("Ani_Idle", STAND, still, 2, button="Stand"), clip("Ani_Happy_Start", MOOD, still, 2, button="Happy")]
        body = character(parts=[part("body", *box((-0.1, 0, -0.1), (0.1, 0.5, 0.1)))], clips=clips)
        done = self.run_viewer("report now.txt\n", character=body, buttons=True)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.now = self.report("now.txt")
        self.assertFalse([name for name in self.buttons() if "Dance" in name])
        (left, top, _, bottom), key, on = self.buttons()["Stand"]
        self.assertEqual((key, on), ("0", True))
        self.assertLess(top, 30, "there is room kept for a heading")
        self.assertGreater(self.button("Happy")[0][1], bottom + 10, "its own heading has no room")

    def test_the_one_for_the_stage_says_whether_there_is_another(self):
        for stage, there in ((self.background, True), (None, False)):
            self.after("", stage=stage)
            self.assertEqual(("Ultimate stage" in self.buttons(), "One stage only" in self.buttons()), (there, not there))
            self.assertNotIn("card", self.now)
        by_key = self.after("press B\n", stage=None)
        middle = self.middle(self.button("One stage only")[0])
        self.assertTrue(self.button("One stage only")[2], "it is not seen to have been pressed")
        for now in (by_key, self.after(f"click {middle}\n", stage=None), self.after(f"click {middle}\n", "--window", stage=None)):
            self.assertEqual(now["stage"], "dream world")
            for words in ("There is no second stage", "Somebody", "README.md"):
                self.assertIn(words, now["card"])
        self.assertNotIn("card", self.after("press B\nwait 30\n", stage=None))
        self.assertFalse(self.button("One stage only")[2])
        self.after("")
        middle = self.middle(self.button("Ultimate stage")[0])
        for options in ((), ("--window",)):
            now = self.after(f"click {middle}\n", *options)
            self.assertEqual((now["stage"], self.button("Ultimate stage")[2]), ("ultimate background", True))
            now = self.after(f"click {middle}\nclick {middle}\n", *options)
            self.assertEqual((now["stage"], self.button("Ultimate stage")[2]), ("dream world", False))

    def test_hidden_they_are_gone_until_the_mouse_comes_where_they_were(self):
        script = "press H\npicture hidden.png\npoint 30 30\npicture near.png\npoint 700 300\npicture away.png\n"
        self.after(script)
        hidden, near, away = (self.picture(f"{name}.png").rows for name in ("hidden", "near", "away"))
        self.assertEqual(hidden, away)
        self.assertNotEqual(hidden, near)
        self.assertEqual(self.after("press H\npress H\n")["buttons"], "shown")
        left, top, right, bottom = (self.after("press H\n"), self.button("Hide"))[1][0]
        self.assertEqual(self.after(f"press H\nclick {left + 3} {top + 3}\n")["buttons"], "shown")

    def test_the_one_for_the_stage_is_lit_only_while_it_is_answered(self):
        """If the file of the stage is damaged, a card says so as the viewer opens too: nobody has pressed anything then."""
        bad = self.background[:-9]
        self.assertIn("The second stage cannot be shown", self.after("wait 1\n", stage=bad)["card"])
        self.assertFalse(self.button("One stage only")[2])
        self.assertIn("The second stage cannot be shown", self.after("press B\nwait 1\n", stage=bad)["card"])
        self.assertTrue(self.button("One stage only")[2])
        self.assertNotIn("card", self.after("press B\nwait 30\n", stage=bad))
        self.assertFalse(self.button("One stage only")[2])
        self.assertIn("The picture is saved", self.after("press B\npress F12\nwait 1\n", "--pictures", "saved", stage=bad)["card"])
        self.assertFalse(self.button("One stage only")[2], "the card is of something else")

    def test_a_drag_that_begins_on_them_leaves_the_camera(self):
        before = self.after("")["camera"]
        left, top, *_ = self.button("Dance 1")[0]
        self.after(f"touch {left + 3} {top + 3}\npoint 600 300\nlet go\n", "--window")
        self.assertEqual(self.now["camera"], before)
        self.assertNotEqual(self.after("drag 200 0\n", "--window")["camera"], before)


class LastChoices(Shown):
    own = pathlib.Path(os.environ["LOCALAPPDATA"]) / "Sunna in C" / "choices.txt"

    def test_they_are_taken_up_again(self):
        self.after("press R\npress L\ntype walk 17\npress Enter\npress 1\n", "--choices", "kept.txt")
        again = self.after("wait 0.5\n", "--choices", "kept.txt")
        self.assertEqual((again["expression"], again["list"]), ("Face_Angry", "open"))
        self.assertEqual(again["clip"], "Ani_Idle", "she stands until she is asked for something")
        self.assertIn("Dance 1", [row[1] for row in self.clips()], "the group of the last clip is open")
        self.after("press R\npress Escape\npress H\n", "--choices", "kept.txt")
        now = self.after("", "--choices", "kept.txt")
        self.assertEqual((now["expression"], now["list"], now["buttons"]), ("that of the clip", "shut", "hidden"))

    def test_so_is_the_stage_and_without_it_she_is_on_the_plain_one(self):
        self.after("press B\n", "--choices", "kept.txt")
        self.assertEqual(self.after("", "--choices", "kept.txt")["stage"], "ultimate background")
        self.assertEqual(self.after("press 1\npress B\n", "--choices", "kept.txt", stage=None)["stage"], "dream world")
        self.assertEqual(self.after("", "--choices", "kept.txt")["stage"], "ultimate background", "it is back, and so is the choice")
        self.after("press B\n", "--choices", "kept.txt")
        self.assertEqual(self.after("", "--choices", "kept.txt")["stage"], "dream world")

    def test_what_is_chosen_with_one_character_changes_nothing_with_another(self):
        """Each has a room of their own, and one file keeps what was chosen in all of them."""
        def with_them(name, script):
            done = self.run_viewer(f"{script}report now.txt\n", "--choices", "kept.txt", character=somebody(name), stage=self.background, buttons=True)
            self.assertEqual((done.returncode, done.stderr), (0, ""))
            now = self.report("now.txt")
            self.assertEqual(now["character"], name)
            return {what: now[what].split(",")[0] for what in ("stage", "buttons", "list", "expression")}
        zoe = with_them("Zoe", "press R\npress B\npress L\n")
        self.assertEqual(zoe, {"stage": "ultimate background", "buttons": "shown", "list": "open", "expression": "Face_Angry"})
        abby = with_them("Abby", "")
        self.assertEqual(abby, {"stage": "dream world", "buttons": "shown", "list": "shut", "expression": "that of the clip"})
        abby = with_them("Abby", "press Y\npress H\n")
        self.assertEqual(with_them("Zoe", ""), zoe)
        self.assertEqual(with_them("Abby", ""), abby)

    def test_what_is_chosen_in_two_rooms_that_are_open_at_once_is_kept_in_both(self):
        """One viewer is held still as soon as it has read what was chosen. Meanwhile another one opens, is asked for something, and is gone. Then the first is asked."""
        (self.folder / "both" / "characters").mkdir(parents=True)
        for name in ("Zoe", "Abby"):
            (self.folder / "both" / "characters" / f"{name}.character").write_bytes(somebody(name))
        (self.folder / "kept.txt").write_text("of nobody here: stays\nexpression of Abby: Face_Sad\n", encoding="utf-8")

        def opened(name, script):
            (self.folder / f"{name}.txt").write_text(script, encoding="utf-8")
            running = subprocess.Popen([VIEWER, "--script", f"{name}.txt", "--processor", "--assets", "both", "--character", name, "--choices", "kept.txt"], cwd=self.folder)
            self.addCleanup(running.wait)
            self.addCleanup(running.kill)
            return running
        zoe = opened("Zoe", "report open.txt\n" + "wait 0.1\npicture on its way.png\n" * 60 + "press R\npress H\n")
        ends = time.monotonic() + 60
        while not (self.folder / "open.txt").exists():
            self.assertLess(time.monotonic(), ends, "it does not open")
            time.sleep(0.005)
        still = ctypes.WinDLL("ntdll")
        self.assertEqual(still.NtSuspendProcess(wintypes.HANDLE(int(zoe._handle))), 0)
        self.assertNotIn("Zoe", (self.folder / "kept.txt").read_text(encoding="utf-8"), "it was not held still in time")
        self.assertEqual(opened("Abby", "press Y\npress L\n").wait(60), 0)
        by_abby = (self.folder / "kept.txt").read_text(encoding="utf-8").splitlines()
        self.assertIn("expression of Abby: Face_Idle", by_abby)
        self.assertEqual(still.NtResumeProcess(wintypes.HANDLE(int(zoe._handle))), 0)
        self.assertEqual(zoe.wait(60), 0)
        self.assertEqual((self.folder / "kept.txt").read_text(encoding="utf-8").splitlines(),
                         [*by_abby, "last clip of Zoe: Face_Angry", "expression of Zoe: Face_Angry", "buttons of Zoe: hidden", "list of Zoe: shut"])

    def test_what_was_chosen_while_there_was_one_room_counts_until_something_else_is(self):
        """Then nobody's name stood beside it."""
        (self.folder / "kept.txt").write_text("stage: ultimate background\nbuttons: hidden\nlist: shut\n", encoding="utf-8")
        now = self.after("", "--choices", "kept.txt")
        self.assertEqual((now["stage"], now["buttons"]), ("ultimate background", "hidden"))
        self.after("press B\npress H\n", "--choices", "kept.txt")
        now = self.after("", "--choices", "kept.txt")
        self.assertEqual((now["stage"], now["buttons"]), ("dream world", "shown"))

    def test_what_is_not_known_is_kept_and_what_makes_no_sense_does_no_harm(self):
        kept = self.folder / "kept.txt"
        kept.write_bytes(b"outfit: tea break\nstage: the moon\nexpression of Somebody: gone\n\xff\xfe: \x00\x01\nno colon\n" + b"x" * 5000 + b": y\n")
        self.assertEqual(self.after("press R\n", "--choices", "kept.txt")["expression"], "Face_Angry")
        self.assertIn(b"outfit: tea break\n", kept.read_bytes())

    def test_a_script_neither_reads_nor_changes_the_owners_own(self):
        def state():
            return (self.own.stat().st_mtime_ns, self.own.read_bytes()) if self.own.exists() else None
        before = state()
        for options in ((), ("--window",)):
            self.after("press R\npress L\npress Escape\npress H\n", *options)
            self.assertEqual(self.after("", *options)["expression"], "that of the clip")
        self.assertEqual(state(), before)


if __name__ == "__main__":
    unittest.main()
