"""Sunna's attacks and evades, held against what her controller of a fight says, as it was read from the game: which state follows
which, from which frame on, at which frames her clips have her weapons at a size, and in which the game's table has them drawn. Only who has her can run these."""

import itertools
import math
import struct
import subprocess
import sys
import unittest

from hidden_run import ROOT, VIEWER, HiddenRun
from those_here import FILES

sys.path.insert(0, str(ROOT / "tools"))
import measure_driving as measured  # noqa: E402

HERS = ROOT / "assets" / "characters" / "Sunna.character"
FRAME = 1 / 60
HAMMER, GUN = {"Summer_Weapon_2A", "Summer_Weapon_2B", "Summer_Weapon_2C"}, {"Summer_Weapon_1"}
# In which frames of which clip her clips have the hammer, or the gun, at a size: in no others.
SEEN = {"Attack_Normal_01": (HAMMER, 1, 20), "Attack_Normal_02": (HAMMER, 0, 45), "Attack_Normal_03": (GUN, 10, 26),
        "Attack_Normal_04": (HAMMER, 6, 53), "Attack_Rush": (HAMMER, 1, 22), "Attack_Special_01": (GUN, 0, 50), "Attack_ExSpecial_01": (GUN, 0, 92),
        "Attack_ExSpecial_01_End": (GUN, 0, 9), "Attack_ExSpecial_02": (HAMMER, 0, 30), "Attack_Counter": (HAMMER, 0, 54)}
# While she holds the hammer, the small one that hangs on her bag is not there: in these frames, and in every other it is.
SMALL_HAMMER = "Summer_Weapon_3"
TAKEN_OFF = {"Attack_Normal_01": 21, "Attack_Normal_02": 46, "Attack_Normal_04": 53, "Attack_Rush": 24, "Attack_ExSpecial_02": 30, "Attack_Counter": 55}  # until then
SPECIAL = {"Special": "Attack_Special_01", "ExSpecial": "Attack_ExSpecial_01", "SecondExSpecial": "Attack_ExSpecial_02", "Counter": "Attack_Counter"}  # by its key


class Films(HiddenRun):
    """What she does, sixtieth by sixtieth."""

    def film(self, script, seconds, step=FRAME):
        """A report every so many seconds from then on, a sixtieth if nothing is said: a frame of her clips."""
        return self.films([(script, seconds)], step)[0]

    def films(self, parts, step=FRAME):
        """The same for several scripts, each of so many seconds. She stands as in town before each."""
        counts = [round(seconds / step) for _, seconds in parts]
        (self.folder / "script.txt").write_text("resize 64 64\n" + "let go W\npress Town\npress 0\nwait 1\n".join(
            script + "".join(f"report {number} {i}.txt\nwait {step:.7f}\n" for i in range(counts[number])) for number, (script, _) in enumerate(parts)))
        done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--character", "Sunna"], cwd=self.folder, capture_output=True, text=True, timeout=120)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return [[self.report(f"{number} {i}.txt") for i in range(count)] for number, count in enumerate(counts)]

    @staticmethod
    def state(report):
        return report.get("state", "none").split(",")[0]

    @staticmethod
    def frame(report):
        return float(report["state"].split("now frame ")[1])

    def left_at(self, film):
        """The states she went through, and at which frame she left each; that of the last is None."""
        runs = [list(run) for _, run in itertools.groupby(film, self.state)]
        return [(self.state(run[0]), round(self.frame(run[-1])) + 1 if i + 1 < len(runs) else None) for i, run in enumerate(runs) if "state" in run[0]]

    def assert_leaves(self, script, seconds, expected):
        self.assert_left_at(self.film(script, seconds), expected)

    def assert_left_at(self, film, expected):
        found = self.left_at(film)
        self.assertEqual([state for state, _ in found], [state for state, _ in expected])
        for (state, at), (_, frame) in zip(found, expected):
            if frame is not None:
                self.assertAlmostEqual(at, frame, delta=1, msg=state)


@unittest.skipUnless(HERS.exists(), "there is no game data here")
class HerFighting(Films):
    def test_her_four_attacks_follow_one_another_from_the_frame_on_that_the_controller_says(self):
        """Pressed again as soon as each has begun."""
        script = f"press Attack\nwait {FRAME}\npress Attack\nwait 0.35\npress Attack\nwait 0.85\npress Attack\nwait 0.8\npress Attack\n"
        begins = self.film(f"press Attack\nwait {FRAME}\npress Attack\nwait {FRAME}\n", 1)
        self.assertEqual(self.left_at(begins)[0], ("Attack_Normal_01", 18))
        self.assert_leaves(f"press Attack\nwait 0.4\npress Attack\nwait {FRAME}\npress Attack\n", 1, [("Attack_Normal_02", 50), ("Attack_Normal_03", None)])
        self.assert_leaves(script, 3.5, [("Attack_Normal_04", 106), ("Attack_Normal_01", 62), ("Attack_Normal_01_End", None)])

    def test_let_go_each_ends_by_its_own_clip_and_then_she_stands_as_in_a_fight(self):
        again = "press Attack\nwait 0.6\npress Attack\nwait 0.6\npress Attack\nwait 0.8\npress Attack\nwait 0.3\n"
        for presses, state, over, ends in ((1, "Attack_Normal_01", 62, 126), (2, "Attack_Normal_02", 88, 196), (3, "Attack_Normal_03", 100, 196), (4, "Attack_Normal_04", 140, 170)):
            with self.subTest(attack=state):
                script = "".join(again.split("press Attack")[i] and "press Attack" + again.split("press Attack")[i] for i in range(1, presses + 1))
                self.assert_leaves(script.rsplit("wait", 1)[0] + "wait 0.35\n", 6, [(state, over), (f"{state}_End", ends), ("Idle", None)])

    def test_her_special_attacks_and_her_counter_each_end_by_their_own_clip_too(self):
        for key, state, over, ends in (("Special", "Attack_Special_01", 80, 102), ("ExSpecial", "Attack_ExSpecial_01", 92, 156), ("SecondExSpecial", "Attack_ExSpecial_02", 136, 152),
                                       ("Counter", "Attack_Counter", 120, 204)):
            with self.subTest(attack=state):
                self.assert_leaves(f"press {key}\nwait {FRAME}\n", 6, [(state, over), (f"{state}_End", ends), ("Idle", None)])

    def test_they_begin_out_of_her_attacks_and_evades_from_the_frame_on_that_the_controller_says(self):
        """Pressed soon after each has begun: out of an evade at once, out of an attack once it is so far."""
        soon = "press Attack\nwait 0.6\n"
        attacks = (("Attack_Normal_01", "press Attack\nwait 0.1\n", 18), ("Attack_Normal_02", f"{soon}press Attack\nwait 0.1\n", 50),
                   ("Attack_Normal_03", soon * 2 + "press Attack\nwait 0.35\n", 48), ("Attack_Normal_04", soon * 2 + "press Attack\nwait 0.8\npress Attack\nwait 0.35\n", 106),
                   ("Attack_Rush", "press Evade\nwait 0.1\npress Attack\nwait 0.1\n", 36))
        # The counter begins there also once the moment for it in the game is over.
        evades = [(before, later) for before in ("press Evade\n", "hold W\npress Evade\n") for later in (0.1, 0.35, 0.75)]
        for key, begins in SPECIAL.items():
            films = self.films([(f"{before}press {key}\n", left_at / 60 + 0.1) for _, before, left_at in attacks] +
                               [(f"{before}wait {later}\npress {key}\nwait {FRAME}\n", 0.1) for before, later in evades])
            for (state, _, left_at), film in zip(attacks, films):
                with self.subTest(attack=begins, out_of=state):
                    self.assert_left_at(film, [(state, left_at), (begins, None)])
            for evade, film in zip(evades, films[len(attacks):]):
                with self.subTest(attack=begins, out_of=evade):
                    self.assert_left_at(film, [(begins, None)])

    def test_the_first_ex_special_leads_into_the_second_at_its_moment_or_later(self):
        """As the 36th frame is passed, and otherwise only from the 68th on."""
        for wait, left_at in ((0.1, 36), (0.55, 36), (0.65, 68), (1.2, 73)):
            with self.subTest(pressed_after=wait):
                self.assert_leaves(f"press ExSpecial\nwait {wait}\npress SecondExSpecial\n", 1.3, [("Attack_ExSpecial_01", left_at), ("Attack_ExSpecial_02", None)])

    def test_out_of_them_she_attacks_evades_and_goes_from_the_frame_on_that_the_controller_says(self):
        """Each key pressed when the attack is a quarter of a second old. The first EX special lets her evade before its ninth frame too, and then not for long."""
        for key, attacks, evades, goes in (("Special", (46, "Attack_Normal_02"), 15, 56), ("ExSpecial", (68, "Attack_Normal_02"), 65, 76), ("SecondExSpecial", (109, "Attack_Normal_02"), 92, 120),
                                           ("Counter", (52, "Attack_Normal_03"), 45, 62)):
            asked = {"press Attack": attacks, "press Evade": (evades, "Evade_Back"), "hold W": (goes, "Walk_Start")}
            for (what, (left_at, begins)), film in zip(asked.items(), self.films([(f"press {key}\nwait 0.25\n{what}\n", left_at / 60) for what, (left_at, _) in asked.items()])):
                with self.subTest(out_of=SPECIAL[key], asked=what):
                    self.assert_left_at(film, [(SPECIAL[key], left_at), (begins, None)])
        self.assertEqual(self.left_at(self.film(f"press ExSpecial\nwait 0.0833\npress Evade\nwait {FRAME}\n", 0.1)), [("Evade_Back", None)])

    def test_she_evades_and_goes_on_from_there_as_the_controller_says(self):
        for script, seconds, expected in (
                (f"press Evade\nwait {FRAME}\n", 4, [("Evade_Back", 190), ("Idle", None)]),
                (f"press Attack\nwait 0.1\npress Evade\nwait {FRAME}\n", 0.5, [("Evade_Back", None)]),
                (f"hold W\npress Evade\nwait {FRAME}\n", 1.5, [("Evade_Front", 24), ("Run_Loop", None)]),
                (f"press Evade\nwait {FRAME}\nhold W\n", 1.5, [("Evade_Back", 42), ("Run_Loop", None)]),
                (f"press Evade\nwait {FRAME}\npress Attack\n", 3.5, [("Evade_Back", 4), ("Attack_Rush", 80), ("Attack_Rush_End", 100), ("Idle", None)])):
            with self.subTest(script=script):
                self.assert_leaves(script, seconds, expected)
        film = self.film(f"press Evade\nwait {FRAME}\npress Evade\n", 0.8)  # the same once more
        self.assertEqual({self.state(report) for report in film}, {"Evade_Back"})
        self.assertAlmostEqual(max(self.frame(a) for a, b in zip(film, film[1:]) if self.frame(b) < self.frame(a)) + 1, 28, delta=1)

    def test_asked_to_go_she_leaves_each_attack_from_the_frame_on_that_the_controller_says(self):
        """The third has a way of its own into the run."""
        first, second = "press Attack\nwait 0.6\n", "press Attack\nwait 0.6\npress Attack\nwait 0.6\n"
        for script, expected in ((f"press Attack\nwait {FRAME}\nhold W\n", [("Attack_Normal_01", 32), ("Walk_Start", 50), ("Walk_Loop", 36), ("Run_Loop", None)]),
                                 (f"{first}press Attack\nwait {FRAME}\nhold W\n", [("Attack_Normal_02", 78), ("Walk_Start", None)]),
                                 (f"{second}press Attack\nwait 0.3\nhold W\n", [("Attack_Normal_03", 54), ("Walk_Start_Normal03", 50), ("Walk_Loop", 36), ("Run_Loop", None)])):
            with self.subTest(script=script):
                self.assert_leaves(script, 2 if len(expected) == 2 else 3, expected)

    def test_her_weapons_are_seen_in_the_frames_in_which_her_clips_have_them_and_in_no_others(self):
        """In all of her outfits. While two clips are mixed, a tenth of a second, what the one has is still there as the other begins. Her phone is never seen:
        the clips of her EX specials have it at its size, but under the ground, where it stays as she goes on. The small hammer on her bag is there whenever the big one is not."""
        for outfit in range(3):
            film = self.film("press V\n" * outfit + "wait 0.5\n" + "report a.txt\n" + "press Attack\n", 0.9) + \
                self.film("press V\n" * outfit + "press Attack\nwait 0.6\npress Attack\nwait 0.6\npress Attack\nwait 0.8\npress Attack\n", 6) + \
                self.film("press V\n" * outfit + "wait 0.5\npress Evade\nwait 0.1\npress Attack\n", 3)
            for key in SPECIAL:
                film += self.film("press V\n" * outfit + f"press {key}\n", 2.6)
            self.assertEqual({report["outfit"] for report in film}, {("Default", "Cuteness", "Tea Break")[outfit]})
            compared = set()
            for report in film:
                state = self.state(report)
                parts = report["shown parts"].split(", ")
                seen = set(parts) & (HAMMER | GUN)
                self.assertNotIn("Summer_Phone", parts)
                back = TAKEN_OFF.get(state, 0)
                if state == "none" or abs(self.frame(report) - back) > 1 or not back:
                    with self.subTest(outfit=report["outfit"], state=state, small_hammer=report.get("state")):
                        self.assertEqual(SMALL_HAMMER in parts, not back or self.frame(report) > back)
                if state == "none" or self.frame(report) < 7 and state not in ("Idle",):
                    continue
                weapon, first, last = SEEN.get(state, (set(), 0, 0))
                frame = self.frame(report)
                if min(abs(frame - first), abs(frame - last)) > 1:
                    with self.subTest(outfit=report["outfit"], state=state, frame=frame):
                        self.assertEqual(seen, weapon if first < frame < last else set())
                compared.add(state)
            self.assertLessEqual({"Attack_Normal_03", "Attack_Normal_04", "Attack_Normal_04_End", "Attack_Rush", "Attack_Rush_End", "Idle", *SPECIAL.values(),
                                  *(f"{state}_End" for state in SPECIAL.values())}, compared)

    def test_a_weapon_is_in_her_hand_from_the_first_whatever_she_did_before(self):
        """In all of her outfits: as far from her hand and her forearm as in the same frame of the clip when it is picked from the list and nothing is mixed into it, to 6 cm. Her
        everyday clips have her weapons lying somewhere: were they mixed in as the rest is, her gun came flying from 5 m away and her hammer from 2 m."""
        def apart(report, weapon):
            hand, forearm, held = ([float(x) for x in report[f"bone {bone}"].split()] for bone in weapon)
            return math.dist(hand, held), math.dist(forearm, held)
        hammer, gun = ("Bip001 R Hand", "Bip001 R Forearm", "Ctr_Hammer_01"), ("Bip001 L Hand", "Bip001 L Forearm", "Ctr_Weapon_01")
        attacks = {"Attack": ("Attack_Normal_01", hammer), "Counter": ("Attack_Counter", hammer), "SecondExSpecial": ("Attack_ExSpecial_02", hammer), "Special": ("Attack_Special_01", gun), "ExSpecial": ("Attack_ExSpecial_01", gun)}
        picked = self.films([(f"resize 1280 720\npress L\ntype {state}\npress Enter\npress Escape\npress Escape\nresize 64 64\n", 1) for state, _ in attacks.values()])
        in_clip = {state: {round(float(report["moment"].split()[0]) / FRAME): apart(report, weapon) for report in film if report["clip"].endswith(f"_{state}")}
                   for film, (state, weapon) in zip(picked, attacks.values())}  # the last of a frame counts: as she goes over into the clip it is at its first
        ways = [(outfit, "wait 1\n", key) for outfit in range(3) for key in attacks] + \
            [(0, "hold W\nwait 1.5\n", "Special"), *((0, "press 1\nwait 1\n", key) for key in ("Attack", "Special"))]
        films = self.films([("press V\n" * ((outfit - last) % 3) + f"{before}press {key}\nwait {FRAME}\n", 0.3) for (last, _, _), (outfit, before, key) in zip([ways[0], *ways], ways)])
        for film, (outfit, before, key) in zip(films, ways):
            state, weapon = attacks[key]
            with self.subTest(outfit=outfit, before=before, attack=state):
                seen = [report for report in film if set(report["shown parts"].split(", ")) & (HAMMER | GUN)]
                self.assertGreater(len(seen), 15)
                self.assertEqual({report["outfit"] for report in film}, {("Default", "Cuteness", "Tea Break")[outfit]})
                for report in seen:
                    self.assertEqual(self.state(report), state)
                    for now, then in zip(apart(report, weapon), in_clip[state][round(self.frame(report))]):
                        self.assertAlmostEqual(now, then, delta=0.06, msg=report["state"])

    def test_all_her_buttons_have_their_keys_on_them_and_take_little_room_at_the_usual_sizes(self):
        """As wide as in a window with room to spare, where each has its key beside its name; and three quarters of the window stay free."""
        def buttons(size, scale):
            self.films([(f"resize {size} {scale}\npress Combat\nwait 0.1\nreport buttons.txt\n", 0)])
            areas = {name: [int(x) for x in about.split(": ")[-1].split(",")[0].split()] for name, about in self.report("buttons.txt").items() if name.startswith("button ")}
            return {name: (right - left) / scale for name, (left, _, right, _) in areas.items()}, max(right for _, _, right, _ in areas.values())
        roomy, _ = buttons("2560 1440", 1)
        self.assertLessEqual({f"button Fight - {name}" for name in ("Attack", "Evade", "Special", "Ultimate", "Counter")}, set(roomy))
        for width, height, scale in ((1280, 720, 1), (1920, 1080, 1), (1920, 1080, 1.25), (1920, 1080, 1.5), (2560, 1440, 1.5), (3840, 2160, 2), (3840, 2160, 3)):
            with self.subTest(size=(width, height), scale=scale):
                wide, right = buttons(f"{width} {height}", scale)
                self.assertLess(max(abs(wide[name] - roomy[name]) for name in roomy), 3)
                self.assertLess(right, width / 4)

    def test_nothing_of_her_jumps_as_she_goes_into_a_fight_or_out_of_it(self):
        """Nor as she goes into combat on her feet. In each of the first ten steps of 5 ms after the key none of her bones goes further than 12 cm: at most it was 9.9, of a hand as she evades out of an attack.
        Were the clips not mixed, that hand would go over by 57 cm at once. Her weapons are left out, which are put away, and her spirit, which is hidden.
        Her second EX special and her counter throw her forwards faster and faster, by up to 14 cm in a step: they are held to 15.
        """""
        for before, asked in (("wait 1\n", "press Attack\n"), ("hold W\nwait 1.5\n", "press Combat\n"), ("wait 1\n", "press Combat\n"), ("press Combat\nhold W\nwait 1.5\n", "press Attack\n"), ("hold W\nhold Shift\nwait 1.5\n", "press Evade\n"), ("press 1\nwait 1\n", "press Attack\n"),
                              ("press Attack\nwait 0.3\n", "press Evade\n"), ("press Attack\nwait 6\n", "press Attack\n"), ("press Attack\nwait 0.3\n", "press Town\npress 0\n"), ("press Attack\nwait 6\n", "press Town\npress 1\n"),
                              ("press Attack\nwait 6\n", "press Town\npress 0\n"), ("press Attack\nwait 6\n", "hold W\n"), ("hold W\nwait 1.5\npress Evade\nwait 1.5\nlet go W\nwait 1.5\n", "press Town\npress 4\n"),
                              ("wait 1\n", "press Special\n"), ("wait 1\n", "press ExSpecial\n"), ("press Combat\nwait 1\n", "press SecondExSpecial\n"), ("wait 1\n", "press Counter\n"), ("press Evade\nwait 0.2\n", "press Counter\n"),
                              ("press Combat\nhold W\nwait 1.5\n", "press Special\n"), ("press ExSpecial\nwait 0.2\npress SecondExSpecial\nwait 0.38\n", ""), ("press SecondExSpecial\nwait 0.3\n", "press Town\npress 0\n")):
            film = self.film(before + "report before.txt\n" + asked + "wait 0.005\n", 0.05, 0.005)
            film = [self.report("before.txt"), *film]
            bones = [name for name in film[0] if name.startswith("bone ") and not any(word in name for word in ("Weapon", "Hammer", "Prop", "Elf", "Phone"))]
            with self.subTest(before=before, asked=asked):
                self.assertGreater(len(bones), 200)
                places = [{bone: [float(x) for x in report[bone].split()] for bone in bones} for report in film]
                furthest = max((math.dist(a[bone], b[bone]), bone) for a, b in zip(places, places[1:]) for bone in bones)
                # Limit: 0.12 -> 0.15 for her attack out of the run of a fight, which was not tried before there were combat keys: a foot kicks ahead by up to 12.2 cm in a step,
                # and faster and faster until then, so that nothing jumps.
                self.assertLess(furthest[0], 0.15 if asked in ("press SecondExSpecial\n", "press Counter\n") or (before, asked) == ("press Combat\nhold W\nwait 1.5\n", "press Attack\n") else 0.12, furthest)

    def test_each_attack_takes_her_as_far_as_its_clip_goes(self):
        """From its first frame to its last, but for the tenth of a second in which it is mixed into how she stood."""
        data = measured.Data(HERS)
        for key, state in {"Attack": "Attack_Normal_01", **SPECIAL}.items():
            with self.subTest(attack=state):
                clip = next(clip for clip in data.clips if clip["name"].endswith(f"Summer_Ani_{state}"))
                film = [report for report in self.film(f"press {key}\n", 2.3) if self.state(report) == state and self.frame(report) > 7]
                first, last = film[0], film[-1]
                goes = [data.key(clip, 4, 0, round(self.frame(report)), 3)[2] for report in (first, last)]
                self.assertAlmostEqual(float(last["place"].split()[1]) - float(first["place"].split()[1]), goes[1] - goes[0], delta=0.01)

    def test_paused_slowed_down_and_looked_back_at_it_is_the_same_attack(self):
        """28 frames into each, with her weapon: live, at a quarter of the speed, picture by picture, and when it has long been over. At the 30th the second EX special
        puts it away, and a script's times are not exact enough to say on which side of that they are."""
        for key, state in SPECIAL.items():
            now = f"press {key}\n" + f"wait {FRAME}\n" * 28
            slowly = f"press Minus\npress Minus\npress {key}\nwait {28 * 4 * FRAME}\n"
            step_by_step = f"press {key}\npress Pause\n" + "press Period\n" * 28
            back = now + f"wait {FRAME}\n" * 200 + "press Pause\n" + "press Comma\n" * 200
            live, *others = (self.film(script, FRAME)[0] for script in (now, slowly, step_by_step, back))
            self.assertEqual((self.state(live), round(self.frame(live))), (state, 28))
            self.assertIn("looking back", others[2]["seen"])
            for name, other, off in zip(("slowly", "step by step", "looked back at"), others, (0.001, 0.001, 0)):  # a script gives times to a millionth of a second
                with self.subTest(attack=state, seen=name):
                    self.assertEqual([other[what] for what in ("clip", "state", "shown parts")], [live[what] for what in ("clip", "state", "shown parts")])
                    for what in ("place", "bone Bip001 R Hand"):
                        self.assertLessEqual(math.dist(*([float(x) for x in report[what].split()] for report in (live, other))), off, what)


@unittest.skipUnless(FILES, "there is no game data here")
class WhoFights(unittest.TestCase):
    def test_only_who_attacks_by_key_has_clips_of_a_fight(self):
        """The others' weapons in a fight, their camera and their effects come with their keys (#38)."""
        for file in FILES:
            with self.subTest(character=file.stem):
                data = measured.Data(file)
                pressed = [struct.unpack_from("<I", data.crossings, at + 20)[0] for at in range(0, len(data.crossings), measured.CROSSING)]
                self.assertEqual(any(clip["fights"] for clip in data.clips), any(pressed))


if __name__ == "__main__":
    unittest.main()
