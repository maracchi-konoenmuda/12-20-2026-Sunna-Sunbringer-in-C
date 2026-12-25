"""Attacks and evades by key, with a made-up fighter who glides like a statue: two attacks that follow one another, their end, an evade
forwards and one back, a clip to stand by in a fight, one to jog by, and an attack for each of the other keys, one of which has a beginning of its own. Each lasts so many tenths of a second
as it has poses."""

import itertools
import math
import struct
import unittest

import made_up
from made_up import DANCE, OTHER, POSITION, SCALE, SEEN, STAND, WAY, bone, character, clip, joint, part, track
from made_up_effects import Effects
from test_driving import ALL, DOWN, GOES, STANDS, STOPS, TO_RUN, TO_STAND, Driving, walker

ACTS = 6
ATTACK, EVADE, SPECIAL, EX_SPECIAL, SECOND_EX_SPECIAL, COUNTER, ULTIMATE, CHAIN_ATTACK, HEAVY_BLOW = (1 << i for i in range(9))  # the keys that are pressed
MOVING = ALL & ~TO_STAND
IDLE, RUN, READY, ONE, TWO, END, FORWARDS, BACK, JOG, SHOOT, THROW, SPIN, STRIKE_BACK, BEGIN, CHAIN, SMASH = range(16)  # what she is driven by
OTHERS = {SPECIAL: SHOOT, EX_SPECIAL: THROW, SECOND_EX_SPECIAL: SPIN, COUNTER: STRIKE_BACK, ULTIMATE: BEGIN, CHAIN_ATTACK: CHAIN}  # which of those each of the other keys asks for

# How far ahead she has got at each tenth of a second.
AHEAD = {ONE: [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.6, 0.6, 0.6], TWO: [0, 0.2, 0.4, 0.6, 0.8, 0.8, 0.8, 0.8, 0.8, 0.8], END: [0] * 5,
         FORWARDS: [0, 0.5, 1, 1.5, 2, 2.2, 2.2, 2.2, 2.2, 2.2], BACK: [0, -0.5, -1, -1.5, -1.6, -1.6, -1.6, -1.6, -1.6, -1.6],
         **{number: [0] * 10 for number in (*OTHERS.values(), SMASH)}, SMASH: [0, 0.3, 0.6, 0.9, 1.2, 1.2, 1.2, 1.2, 1.2, 1.2], BEGIN: [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]}
HIGH = {TWO: [0, 1, 2, 3, 3, 2, 1, 0, 0, 0]}  # she leaps, so many metres
# How large her hilt is then, and the blade on it with it: 1 in every clip that is not of a fight, as in the game.
BLADE = {ONE: [0, 0, 1, 1, 1, 0, 0, 0, 0, 0], TWO: [2, 2, 2, 0, 0, 0, 0, 0, 0, 0]}


def fighter(bones=(), parts=(), clips=(), moves=(), own={}, sizes={}, late=0, leap=None, shows=(), ways=(), seen={}, energy=made_up.NO_ENERGY, **more):
    """With more bones, parts and clips, if any; those that are not her own do not move but by these tracks, in every clip of hers,
    or by its own, for some of her attacks, each by its number; and so with how large her hilt is. And if that is said, she comes out of the evade back into her second attack so many seconds late; or that takes her so far up and ahead. Some of her
    attacks, by their numbers, show the cat in her own model. And there may be more ways from one clip into another, which are tried first;
    and tracks of what is seen in one of her states, by its number, otherwise than its clip has it."""
    def doing(name, number, use=OTHER, goes_round=0, fights=1):
        high, ways = leap if leap and number == TWO else (HIGH.get(number, [0] * 10), AHEAD[number])
        large = sizes.get(number, BLADE.get(number, [0]))
        return clip(name, use, [track(POSITION, 0, *[(0, up, way) for up, way in zip(high, ways)]), track(WAY, 0, *[(0, 0, way) for way in ways]),
                                track(SCALE, 10, *[(size,) * 3 for size in large]), *moves, *own.get(number, ())], len(ways), goes_round=goes_round, fights=fights, shows_cat=number in shows)

    def round_and_round(name, speed, frames, use=OTHER, fights=0):
        ways = [(0, 0, speed * frame / 10) for frame in range(frames)]
        return clip(name, use, [track(POSITION, 0, *ways), track(WAY, 0, *ways), track(SCALE, 10, (1 - fights,) * 3), *moves], frames, fights=fights)

    clips = [round_and_round("stand", 0, 21, STAND), round_and_round("run", 4, 6), round_and_round("ready", 0, 21, fights=1), doing("strike one", ONE),
             doing("strike two", TWO), doing("strike, end", END), doing("evade ahead", FORWARDS), doing("evade back", BACK),
             round_and_round("jog", 2, 6, fights=1), doing("shoot", SHOOT), doing("throw", THROW), doing("spin", SPIN), doing("strike back", STRIKE_BACK),
             doing("begin", BEGIN), doing("chain", CHAIN), doing("smash", SMASH), clip("dance", DANCE, [track(POSITION, 1, (0, 0.8, 0), (0, 1, 0), (0, 0.8, 0)), *moves], 3), *clips]
    kinds = {IDLE: (STANDS, 0, 20), RUN: (GOES, 1, 5), READY: (STANDS, 0, 20), ONE: (ACTS, 0, 10), TWO: (ACTS, 0, 10), END: (STOPS, 0, 5),
             FORWARDS: (ACTS, 0, 10), BACK: (ACTS, 0, 10), JOG: (GOES, 1, 5), **{number: (ACTS, 0, 10) for number in (*OTHERS.values(), SMASH)}}
    names = ["Idle", "Run", "Ready", "Attack_01", "Attack_02", "Attack_End", "Evade_Front", "Evade_Back", "Jog", "Special", "ExSpecial", "ExSpecial_02", "Counter", "Ultimate_Start", "ChainAttack", "Ultimate"]
    driven = [made_up.driven(number, kind, pace, [0 if kind == GOES else DOWN] * poses, names[number], seen.get(number, ())) for number, (kind, pace, poses) in kinds.items()]

    def leaves(here, to, when=ALL, first=0, last=None, exits=0, pressed=0, start=0, blend=0.1):
        last = first if exits else kinds[here][2] - 1 if last is None else last
        return made_up.crossing(here, first, when, to, last=last, exits=exits, blend=blend, pressed=pressed, start=start)

    def evades(here, first=0):
        return [leaves(here, FORWARDS, MOVING, first, pressed=EVADE), leaves(here, BACK, TO_STAND, first, pressed=EVADE)]

    def answers(here):  # wherever she may do whatever is asked
        return [*evades(here), leaves(here, ONE, pressed=ATTACK), *(leaves(here, to, pressed=key, blend=0 if to in (BEGIN, CHAIN) else 0.1) for key, to in OTHERS.items())]

    crossings = [*answers(IDLE), leaves(IDLE, RUN, TO_RUN), *answers(RUN), leaves(RUN, IDLE, TO_STAND), *answers(READY), leaves(READY, JOG, TO_RUN),
                 *evades(ONE), leaves(ONE, TWO, first=4, pressed=ATTACK), leaves(ONE, JOG, TO_RUN, 6), leaves(ONE, END, first=9, exits=1),
                 leaves(TWO, ONE, first=4, pressed=ATTACK), *evades(TWO, 7), leaves(TWO, JOG, TO_RUN, 6), leaves(TWO, END, first=9, exits=1),
                 *answers(END), leaves(END, JOG, TO_RUN), leaves(END, READY, first=4, exits=1),
                 leaves(FORWARDS, TWO, first=3, pressed=ATTACK), leaves(FORWARDS, JOG, TO_RUN, 5, exits=1), leaves(FORWARDS, READY, first=9, exits=1),
                 leaves(BACK, TWO, first=3, pressed=ATTACK, start=late), leaves(BACK, JOG, TO_RUN, 5), leaves(BACK, READY, first=9, exits=1),
                 *answers(JOG), leaves(JOG, READY, TO_STAND), leaves(SHOOT, READY, first=9, exits=1),
                 leaves(THROW, SPIN, first=3, exits=1, pressed=SECOND_EX_SPECIAL), leaves(THROW, SPIN, first=7, pressed=SECOND_EX_SPECIAL),
                 leaves(THROW, READY, first=9, exits=1), leaves(SPIN, READY, first=9, exits=1), leaves(STRIKE_BACK, READY, first=9, exits=1),
                 leaves(BEGIN, SMASH, first=9, exits=1, blend=0), leaves(CHAIN, READY, first=9, exits=1), leaves(SMASH, READY, first=9, exits=1)]
    crossings = sorted([*(made_up.crossing(**way) for way in ways), *crossings], key=lambda each: struct.unpack_from("<I", each))
    legs = [bone("root"), bone("hips", 0, (0, 0.8, 0))]
    for side in (-0.1, 0.1):
        at = len(legs)
        legs += [bone(f"thigh {side}", 1, (side, 0, 0)), bone(f"calf {side}", at, (0, -0.4, 0)), bone(f"foot {side}", at + 1, (0, -0.39, 0)),
                 bone(f"ball {side}", at + 2, (0, -0.1, 0.1))]
    body, blade = made_up.box((-0.15, -0.8, -0.1), (0.15, 0.8, 0.1)), made_up.box((0, -0.05, -0.05), (0.5, 0.05, 0.05))
    return character(**{"bones": [*legs, bone("hilt", 1, (0.3, 0, 0)), bone("blade", 10), *bones], "textures": [made_up.plain(90, 60, 200, 255)], "clips": clips,
                        "parts": [part("body", *body, joints=[joint(1)]), part("blade", *blade, joints=[joint(11)], shown=2), *parts],
                        "driving": made_up.driving([[2, 3, 4, 5], [6, 7, 8, 9]], driven, crossings, energy=energy), **more})


class Fighting(Driving):
    def after(self, script, size="480 360", **more):
        """Of the fighter, with a file that has no effects: without one the owner would be told so on a card over the picture."""
        return super().after(script, size, **more if "character" in more else {"character": fighter(), "effects": Effects().file(), **more})

    def clip_after(self, script):
        return self.after(script)["clip"]

    def film(self, script, seconds, step=0.02, **more):
        """A report every so many seconds from then on."""
        count = round(seconds / step)
        self.do(f"resize 64 64\n{script}" + "".join(f"report {i}.txt\nwait {step}\n" for i in range(count)), **{"character": fighter(), **more})
        return [self.report(f"{i}.txt") for i in range(count)]

    @staticmethod
    def in_turn(film, what="clip"):
        return [value for value, _ in itertools.groupby(report[what] for report in film)]


class HeldOrPressedAgainAndAgain(Fighting):
    """The first attack goes over into the smash from its seventh pose on while the key is kept down; and her special attack into the spin from its fourth on, but not while
    the key is pressed again and again."""
    HOLDING, NOT_MASHING = 1, 2
    held = [dict(of_driven=ONE, at=6, last=9, when=ALL, to=SMASH, only=HOLDING, blend=0.1)]
    mashed = [dict(of_driven=SHOOT, at=3, last=9, when=ALL, to=SPIN, only=NOT_MASHING, blend=0.1)]

    def test_kept_down_the_key_leads_on_from_the_frame_of_the_controller(self):
        film = self.film("hold Attack\nwait 0.01\n", 1, character=fighter(ways=self.held))
        self.assertEqual(self.in_turn(film), ["strike one", "smash"])
        self.assertAlmostEqual(sum(report["clip"] == "strike one" for report in film) * 0.02, 0.6, delta=0.041)

    def test_pressed_once_or_let_go_before_it_does_not(self):
        for script in ("press Attack\n", "hold Attack\nwait 0.5\nlet go Attack\n", "hold Attack\nwait 0.3\nlook away\n"):
            with self.subTest(script=script):
                self.assertNotIn("smash", self.in_turn(self.film(script, 1.2, character=fighter(ways=self.held))))

    def test_a_short_press_is_not_yet_holding(self):
        """Late in the attack it asks for the next, as ever, though the key is down for a tenth of a second."""
        film = self.film("press Attack\nwait 0.65\nhold Attack\nwait 0.1\nlet go Attack\n", 0.3, character=fighter(ways=self.held))
        self.assertEqual(film[0]["clip"], "strike two")

    def test_what_is_held_is_answered_as_the_attack_key_and_nothing_waits_after_it(self):
        film = self.film("hold Attack\nwait 0.8\nlet go Attack\n", 2.5, character=fighter(ways=self.held))
        self.assertEqual(self.in_turn(film), ["smash", "ready"])

    def test_another_key_that_waits_is_not_answered_by_what_is_held(self):
        """Her special attack, asked for before the key that is held leads on, comes as soon as she can leave what that led to: at its third pose. Each is a trigger of its own in the game."""
        shoots = dict(of_driven=SMASH, at=2, last=9, when=ALL, to=SHOOT, pressed=SPECIAL, blend=0.1)
        film = self.film("hold Attack\nwait 0.3\npress Special\n", 1.2, character=fighter(ways=[*self.held, shoots]))
        self.assertEqual(self.in_turn(film), ["strike one", "smash", "shoot"])
        self.assertAlmostEqual(sum(report["clip"] == "smash" for report in film) * 0.02, 0.2, delta=0.041)

    def test_the_key_held_is_looked_back_at_and_slowed_down_as_it_was(self):
        self.do("resize 64 64\nhold Attack\n" + f"wait {1 / 60}\n" * 42 + "report live.txt\n" + f"wait {1 / 60}\n" * 20 + "press Pause\n" + "press Comma\n" * 20 + "report back.txt\n", character=fighter(ways=self.held))
        live, back = self.report("live.txt"), self.report("back.txt")
        self.assertEqual((live["clip"], live["moment"]), (back["clip"], back["moment"]))
        self.assertEqual(live["clip"], "smash")

    def test_pressed_again_and_again_she_stays_in_the_attack_for_longer(self):
        def stays(script):
            film = self.film(f"press Special\n{script}", 1.2, character=fighter(ways=self.mashed), step=0.01)
            return round(sum(report["clip"] == "shoot" for report in film) * 0.01, 2)

        self.assertAlmostEqual(stays(""), 0.3, delta=0.021)
        self.assertAlmostEqual(stays("wait 0.04\npress Attack\n"), 0.26, delta=0.021)
        self.assertAlmostEqual(stays("wait 0.2\npress Attack\n"), 0.25, delta=0.021)  # of which a fifth of a second had passed
        self.assertAlmostEqual(stays("wait 0.2\npress Attack\nwait 0.2\npress Attack\n"), 0.25, delta=0.021)
        self.assertAlmostEqual(stays("wait 0.2\npress Ultimate\n"), 0.1, delta=0.021, msg="another key does not count")


class OneClipInTwoStates(Fighting):
    """The controller can play one clip in two states, each of which begins something of its own."""

    def test_each_state_begins_its_own_and_a_clip_that_is_picked_that_of_the_first(self):
        made = Effects()
        first, second = (made.effect(name, made.source(made.material(), lasts=0.5), seconds=0.5) for name in ("of the first", "of the second"))
        made.begin(first, "strike one", 0, state="Attack_01", without_state=1)
        made.begin(second, "strike one", 0, state="Elsewhere")
        picked = self.after("press L\ntype strike one\npress Enter\nwait 0.3\n", effects=made.file())
        driven = self.after("press Attack\nwait 0.3\n", effects=made.file())
        for report in (picked, driven):
            self.assertEqual(report["clip"], "strike one")
            self.assertEqual([value.split(":")[0].split(",")[0].strip('"') for key, value in report.items() if key.startswith("effect ")], ["of the first"])


class Attacks(Fighting):
    def test_pressed_again_and_again_she_attacks_in_the_order_of_the_controller(self):
        """The second follows the first from its fifth pose on, and the first the second."""
        self.assertEqual(self.clip_after("press Attack\nwait 0.3\n"), "strike one")
        again = "press Attack\nwait 0.3\npress Attack\nwait 0.3\n"
        self.assertEqual(self.clip_after(again), "strike two")
        self.assertEqual(self.clip_after(again + "press Attack\nwait 0.3\n"), "strike one")

    def test_pressed_once_she_ends_it_by_its_own_clip_and_stands_as_in_a_fight(self):
        film = self.film("press Attack\nwait 0.02\n", 2.5)
        self.assertEqual(self.in_turn(film), ["strike one", "strike, end", "ready"])
        self.assertEqual(self.in_turn(film, "driven"), ["yes", "no"])
        self.assertEqual(self.clip_after("press Attack\nwait 30\n"), "ready")

    def test_a_key_pressed_too_early_waits_and_only_the_last_one_does(self):
        """As a trigger of the controller it stays until the attack can be left for it: at its fifth pose, after 0.4 s."""
        self.assertEqual(self.clip_after("press Attack\nwait 0.05\npress Attack\nwait 0.3\n"), "strike one")
        self.assertEqual(self.clip_after("press Attack\nwait 0.05\npress Attack\nwait 0.4\n"), "strike two")
        # She can evade out of the second from its eighth pose on alone, and attack again from its fifth.
        second = "press Attack\nwait 0.3\npress Attack\nwait 0.2\n"
        self.assertEqual(self.clip_after(second + "press Attack\nwait 0.05\npress Evade\nwait 0.4\n"), "strike two")
        self.assertEqual(self.clip_after(second + "press Attack\nwait 0.05\npress Evade\nwait 0.7\n"), "evade back")

    def test_she_evades_backwards_as_she_stands_and_forwards_as_she_is_driven_also_out_of_an_attack(self):
        for script, clip in (("press Evade\n", "evade back"), ("hold W\npress Evade\n", "evade ahead"), ("hold W\nwait 1\npress Evade\n", "evade ahead"),
                             ("press Attack\nwait 0.1\npress Evade\n", "evade back"), ("press Attack\nwait 0.1\nhold W\npress Evade\n", "evade ahead")):
            with self.subTest(script=script):
                self.assertEqual(self.clip_after(script + "wait 0.1\n"), clip)

    def test_each_of_the_other_attacks_has_a_key_of_its_own(self):
        for key, clip in (("Special", "shoot"), ("ExSpecial", "throw"), ("SecondExSpecial", "spin"), ("Counter", "strike back"), ("Ultimate", "begin"), ("ChainAttack", "chain")):
            for script in ("", "hold W\nwait 1\n", "press Attack\nwait 2\n"):
                with self.subTest(key=key, script=script):
                    self.assertEqual(self.clip_after(f"{script}press {key}\nwait 0.1\n"), clip)
                    self.assertEqual(self.clip_after(f"{script}press {key}\nwait 3\nlet go W\nwait 2\n"), "ready")

    def test_one_leads_into_another_at_one_pose_alone_and_once_that_is_past_from_a_later_one_on(self):
        """At its fourth pose, or from its eighth on: after 0.3 s, or 0.7. Pressed in between it waits for the later."""
        for pressed_after, left_at in ((0.1, 0.3), (0.4, 0.7), (0.8, 0.8)):
            with self.subTest(pressed_after=pressed_after):
                film = self.film(f"press ExSpecial\nwait {pressed_after}\npress SecondExSpecial\nwait 0.01\n", 1)
                spins = next(i for i, report in enumerate(film) if report["clip"] == "spin")
                self.assertAlmostEqual(pressed_after + 0.01 + spins * 0.02, left_at, delta=0.021)

    def test_out_of_it_she_goes_on_as_in_a_fight_and_once_it_is_over_too(self):
        self.assertEqual(self.in_turn(self.film("hold W\nwait 1\npress Attack\nwait 0.02\n", 1.5)), ["strike one", "jog"])
        self.assertEqual(self.in_turn(self.film("press Evade\nwait 5\nhold W\nwait 0.2\nlet go W\n", 1.5)), ["jog", "ready"])

    def test_she_goes_where_her_clip_takes_her_without_a_jump(self):
        """Never further than her fastest clip goes. An attack takes her as far as its clip does, but for the tenth of a second in which it is mixed
        into how she stood: of the first 0.1 m that is half."""
        for script, seconds in (("hold W\nwait 1\npress Attack\n", 1), ("hold W\nwait 1\npress Evade\nwait 0.5\npress Attack\n", 2), ("press Attack\n", 3)):
            with self.subTest(script=script):
                places = [self.place(report) for report in self.film(script, seconds)]
                self.assertLess(max(math.dist(a, b) for a, b in zip(places, places[1:])) / 0.02, 5.2)
        x, z = self.place(self.after("press Attack\nwait 5\n"))
        self.assertAlmostEqual(x, 0, delta=0.005)
        self.assertAlmostEqual(z, 0.55, delta=0.005)

    def test_she_attacks_the_way_she_is_asked_to_go_and_otherwise_ahead(self):
        self.assertAlmostEqual(float(self.after("press Attack\nwait 0.5\n")["facing"].split()[0]), 0, delta=0.1)
        self.assertAlmostEqual(float(self.after("hold D\npress Attack\nwait 0.5\n")["facing"].split()[0]), -90, delta=2)
        # Asked another way when the attack is under way, she goes on with it, and turns no more once it is over.
        report = self.after("press Attack\nwait 0.35\nhold D\nwait 0.1\nlet go D\nwait 3\n")
        self.assertEqual(report["clip"], "ready")
        self.assertAlmostEqual(float(report["facing"].split()[0]), 0, delta=0.1)

    def test_whatever_is_picked_takes_her_back_to_her_everyday_self(self):
        for key, clip in (("0", "stand"), ("1", "dance")):
            for script in ("press Attack\nwait 0.2\n", "press Attack\nwait 5\n"):
                with self.subTest(key=key, script=script):
                    self.assertEqual(self.clip_after(f"{script}press Town\npress {key}\nwait 1\n"), clip)
                    self.assertEqual(self.clip_after(f"{script}press Town\npress {key}\nwait 1\nhold W\nwait 0.3\n"), "run")


class Camera(Fighting):
    def test_it_goes_up_with_her_as_she_leaps_and_comes_down_again(self):
        """In each view of all of her. Otherwise it stays as high as it is, however she steps."""
        for view in ("", "press F1\nwait 2\n", "press F4\nwait 2\n"):
            with self.subTest(view=view):
                high = [float(self.after(view + script)["camera looks at"].split()[1]) for script in
                        ("", "hold S\nwait 0.93\n", "press Attack\nwait 0.3\npress Attack\nwait 0.5\n", "press Attack\nwait 0.3\npress Attack\nwait 4\n")]
                self.assertEqual((high[1], high[3]), (high[0], high[0]))
                self.assertGreater(high[2], high[0] + 1)
        self.after("press Attack\nwait 0.3\npress Attack\nwait 0.5\npicture now.png\n")
        _, top, _, bottom = self.picture("now.png").box_of(lambda r, g, b: b > 120 and r < 150 and g < 110)
        self.assertTrue(0 < top < bottom < 359, (top, bottom))  # none of her is cut off

    def test_it_keeps_up_with_her_however_fast_she_leaps(self):
        """At 16 m/s, over two metres up and two ahead, towards the camera: her head never leaves the picture. Where all of her is seen, the camera
        does not set off with a jerk either."""
        def head_above(report):
            """How far the top of her is above the point looked at, in halves of the height that is seen."""
            eye, at = ([float(x) for x in report[line].split()] for line in ("camera", "camera looks at"))
            x, y, z = (float(x) for x in report["bone hips"].split())
            ahead = [(b - a) / math.dist(eye, at) for a, b in zip(eye, at)]
            up = [-ahead[1] * ahead[0], ahead[0] ** 2 + ahead[2] ** 2, -ahead[1] * ahead[2]]
            to = [x - eye[0], y + 0.8 - eye[1], z - eye[2]]
            return sum(a * b for a, b in zip(to, up)) / math.hypot(*up) / sum(a * b for a, b in zip(to, ahead)) / math.tan(0.305)
        fast = fighter(leap=([0, 0, 0, 0.4, 2, 2.6, 2, 1, 0, 0], [0, 0, 0, 0.2, 1, 2, 2, 2, 2, 2]))
        for view in ("", "press F1\nwait 2\n", "press F2\nwait 2\n", "press F4\nwait 2\n"):
            with self.subTest(view=view):
                film = self.film(f"resize 480 360\n{view}press Attack\nwait 0.3\npress Attack\nwait 0.2\n", 0.6, 1 / 60, character=fast)
                self.assertEqual({report["clip"] for report in film}, {"strike two"})
                self.assertLess(max(map(head_above, film)), 1)
                if "F2" not in view:  # that shows her upper body, and goes with it
                    heights = [float(report["camera looks at"].split()[1]) for report in film]
                    ways = [b - a for a, b in zip(heights, heights[1:])]
                    self.assertLess(max(b - a for a, b in zip(ways, ways[1:])), 0.14)  # metres from one picture to the next; she goes 0.27
        film = self.film("press F1\nwait 1\npress 1\n", 0.6, character=fast)
        self.assertEqual({report["clip"] for report in film}, {"dance"})  # which has her most of a metre up
        self.assertEqual(len({report["camera looks at"].split()[1] for report in film}), 1)  # and is seen from one height


class Weapons(Fighting):
    def sees_blade(self, report):
        return "blade" in report["shown parts"].split(", ")

    def test_they_are_seen_at_the_moments_the_clip_has_them_and_at_no_others(self):
        """In the clips of everyday they have a size, and are not seen all the same."""
        for report in self.film("wait 0.5\npress Attack\nwait 0.02\n", 1.4):
            now = float(report["moment"].split()[0])
            if report["clip"] == "strike one" and (0.14 < now < 0.48 or now < 0.09 or now > 0.52):
                self.assertEqual(self.sees_blade(report), 0.14 < now < 0.48, now)
            elif report["clip"] != "strike one":
                self.assertFalse(self.sees_blade(report), report["clip"])
        self.assertEqual({self.sees_blade(report) for report in self.film("press Evade\n", 0.5)}, {False})
        for script in ("", "press 1\nwait 0.4\n", "hold W\nwait 1\n", "press Attack\nwait 0.3\npress Town\npress 1\nwait 0.05\n", "press Attack\nwait 0.3\npress Town\npress 0\nwait 1\n"):
            with self.subTest(script=script):
                self.assertFalse(self.sees_blade(self.after(script)))

    def test_they_are_in_the_picture_then(self):
        def width(script):
            self.after(script + "picture now.png\n")
            left, _, right, _ = self.picture("now.png").box_of(lambda r, g, b: b > 120 and r < 150 and g < 110)
            return right - left
        still = width("press Attack\nwait 0.05\n")
        self.assertGreater(width("press Attack\nwait 0.3\n"), still + 20)
        self.assertLess(abs(width("press Attack\nwait 0.7\n") - still), 6)

    def test_an_attack_picked_from_the_list_shows_them_too(self):
        self.assertTrue(self.sees_blade(self.after("press L\ntype strike one\npress Enter\nwait 0.3\n")))


class InHerHand(Fighting):
    """Her blade is at her hips in every clip but some of her attacks: there it is above her, and goes further up. Where the clip she leaves does not show it, it is at once
    where the next has it; and where the next does not, it stays where it was. It grows and shrinks there in the tenth of a second in which the two are mixed."""
    HIGH = {SHOOT: 1, SPIN: 1.5, ONE: 2, TWO: 3}
    LASTS = 0.9  # each of them, but for its last tenth of a second
    PICKED = "resize 480 360\npress L\ntype shoot\npress Enter\npress L\nresize 64 64\n"  # the list has no room in a smaller window

    def hers(self):
        """In the evade ahead it has a size too, but is said not to be seen."""
        ahead = {FORWARDS: [track(SEEN, 1, *[(0,)] * 10)]}
        return fighter(own={number: [track(POSITION, 10, *[(0.3, high + frame / 10, 0) for frame in range(10)])] for number, high in self.HIGH.items()} | ahead,
                       sizes={number: [1] * 10 for number in [*self.HIGH, FORWARDS]})

    def film(self, script, seconds, step=0.01, **more):
        return super().film(script, seconds, step, character=self.hers(), **more)

    def above(self, report):  # how far it is above its place at her hips
        hilt, hips = ([float(x) for x in report[f"bone {name}"].split()] for name in ("hilt", "hips"))
        self.assertAlmostEqual(math.hypot(hilt[0] - hips[0], hilt[2] - hips[2]), 0.3, delta=0.001)
        return hilt[1] - hips[1]

    def sees_it(self, report):
        return "blade" in report["shown parts"].split(", ")

    def assert_as_its_clip_has_it(self, film, number, clip):
        seen = [report for report in film if self.sees_it(report)]
        self.assertGreater(len(seen), len(film) - 3)
        for report in seen:
            self.assertEqual(report["clip"], clip)
            self.assertAlmostEqual(self.above(report), self.HIGH[number] + float(report["moment"].split()[0]), delta=0.002, msg=report["moment"])

    def test_it_is_there_from_the_first_whatever_she_did_before(self):
        for before in ("wait 1\n", "hold W\nwait 1\n", "press 1\nwait 0.5\n", "press 1\nwait 0.05\n", "press Attack\nwait 4\n", "press Attack\nwait 2\nhold W\nwait 1\n"):
            for key, number, clip in (("Special", SHOOT, "shoot"), ("Attack", ONE, "strike one")):
                with self.subTest(before=before, key=key):
                    self.assert_as_its_clip_has_it(self.film(f"{before}press {key}\n", 0.3), number, clip)
        for evade in ("press Evade\n", "hold W\npress Evade\n"):
            with self.subTest(evade=evade):
                self.assert_as_its_clip_has_it(self.film(f"{evade}wait 0.35\npress Attack\n", 0.3), TWO, "strike two")

    def test_picked_from_the_list_it_is_there_too(self):
        film = self.film("wait 1\n" + self.PICKED, 0.8)
        self.assert_as_its_clip_has_it(film, SHOOT, "shoot")
        self.assertGreater(float(film[-1]["moment"].split()[0]), 0.1)

    def test_it_stays_where_it_was_as_she_goes_on_without_it(self):
        for script, clip, high in ((f"press Special\nwait {self.LASTS - 0.02}\n", "ready", None), ("press Attack\nwait 0.3\npress Evade\n", "evade back", None),
                                   ("press Attack\nwait 0.04\npress Evade\n", "evade back", self.HIGH[ONE] + 0.04)):  # hardly begun: it is held as it was
            with self.subTest(script=script):
                film = [report for report in self.film(script, 0.2) if report["clip"] == clip]
                seen = [report for report in film if self.sees_it(report)]
                self.assertIn(len(seen), range(8, 12))
                self.assertEqual(seen, film[:len(seen)])
                for report in seen:
                    into = float(report["moment"].split()[0])
                    now = high or (self.HIGH[ONE] + 0.3 + into if clip == "evade back" else self.HIGH[SHOOT] + self.LASTS)  # the clip she left plays on, to its last pose
                    self.assertAlmostEqual(self.above(report), now, delta=0.012)

    def test_what_both_have_goes_from_the_one_place_to_the_other(self):
        """Also out of an attack from the list, which is no state of hers, whatever she left before it: a metre in a tenth of a second is ten centimetres in each of these steps."""
        out_of_it = self.PICKED + "wait 0.6\npress Attack\n"
        for script, last, then in (("press Attack\nwait 0.38\npress Attack\n", ONE, TWO), (out_of_it, SHOOT, ONE), ("hold W\npress Evade\nwait 0.35\npress Attack\nlet go W\nwait 0.3\n" + out_of_it, SHOOT, ONE)):
            with self.subTest(script=script):
                film = self.film("wait 0.5\n" + script + "report first.txt\n", 0.2)
                places = [self.above(report) for report in [self.report("first.txt"), *film]]
                self.assertTrue(all(self.sees_it(report) for report in film[1:]))  # as the key goes down she is still in the clip before, or stands
                self.assertLess(max(abs(b - a) for a, b in zip(places, places[1:])), 0.16)
                self.assertTrue(self.HIGH[last] < places[0] < self.HIGH[then] < places[-1], places)


class SeenInSomeFrames(Fighting):
    """A clip can say of a part in which of its frames it is seen at all: a charm of hers that is not there while she holds her blade."""
    BLADE, CHARM = 1, 2  # by their numbers among her parts

    def hers(self, **more):
        charm = part("charm", *made_up.box((-0.5, 0.2, -0.05), (-0.3, 0.4, 0.05)), joints=[joint(1)])
        return fighter(parts=[charm], own={ONE: [track(SEEN, self.CHARM, *[(frame not in (2, 3, 4, 5),) for frame in range(10)]),
                                                 track(SEEN, self.BLADE, *[(frame in (0, 1, 2, 5, 6),) for frame in range(10)])]}, **more)

    def test_it_is_seen_in_those_and_in_no_others(self):
        """And in every clip that says nothing of it. The blade has a size from the third frame to the fifth: it is seen where both are so."""
        film = self.film("press Attack\nwait 0.01\n", 1.4, character=self.hers())
        for report in film:
            now, parts = float(report["moment"].split()[0]), report["shown parts"].split(", ")
            if report["clip"] == "strike one":
                self.assertEqual("charm" in parts, not 0.2 <= now < 0.6, now)
                if not 0.1 < now < 0.2:  # where the blade grows
                    self.assertEqual("blade" in parts, 0.2 <= now < 0.3, now)
            else:
                self.assertIn("charm", parts)
        self.assertEqual(self.in_turn(film), ["strike one", "strike, end", "ready"])

    def test_a_state_can_have_it_seen_otherwise_than_its_clip(self):
        """The controller can play one clip in two states, and the game's table is by states. Of the blade the state says nothing: that goes by the clip, and so does all of a clip that is picked from the list."""
        always, late = [track(SEEN, self.CHARM, (1,))], [track(SEEN, self.CHARM, *[(frame > 7,) for frame in range(10)])]
        for seen, hidden in ((always, ()), (late, range(8)), ([], range(2, 6))):
            hers = self.hers(seen={ONE: seen})
            for report in self.film("press Attack\nwait 0.01\n", 0.88, character=hers):
                now, parts = float(report["moment"].split()[0]), report["shown parts"].split(", ")
                self.assertEqual("charm" in parts, int(now * 10 + 1e-4) not in hidden, now)
                if not 0.1 < now < 0.2:
                    self.assertEqual("blade" in parts, 0.2 <= now < 0.3, now)
            self.assertNotIn("charm", self.after("press L\ntype strike one\npress Enter\nwait 0.35\n", character=hers)["shown parts"])
        self.do("resize 64 64\npress Attack\n" + "wait 0.02\n" * 20 + "report live.txt\n" + "wait 0.02\n" * 60 + "press Pause\n" + "press Comma\n" * 60 + "report back.txt\n", character=self.hers(seen={ONE: always}))
        self.assertEqual([self.report(f"{when}.txt")["shown parts"] for when in ("live", "back")], ["body, charm"] * 2)

    def test_the_picture_goes_by_it_and_what_is_looked_back_at_too(self):
        """The charm stands out to one side of her: live, and 90 pictures later, back at the same one."""
        def width(name):
            left, _, right, _ = self.picture(name).box_of(lambda r, g, b: b > 120 and r < 150 and g < 110)
            return right - left
        self.do("resize 480 360\npress Attack\n" + "wait 0.02\n" * 5 + "picture with.png\n" + "wait 0.02\n" * 11 + "picture without.png\nreport live.txt\n" +
                "wait 0.02\n" * 90 + "report later.txt\npress Pause\n" + "press Comma\n" * 90 + "picture back.png\nreport back.txt\n" +
                "press Comma\n" * 11 + "picture before.png\nreport before.txt\n", character=self.hers(), effects=Effects().file())
        live, later, back, before = (self.report(f"{name}.txt")["shown parts"] for name in ("live", "later", "back", "before"))
        self.assertEqual((live, later, back, before), ("body", "body, charm", "body", "body, charm"))
        self.assertGreater(width("with.png"), width("without.png") + 10)
        self.assertGreater(width("before.png"), width("back.png") + 10)  # the camera has gone along with her since


class WhatSheIsDoing(Fighting):
    """One place says which state of the controller she is in, since when, and how far into it: effects and the cat go by it."""

    def test_the_report_names_the_state_since_when_and_the_frames(self):
        report = self.after("wait 1\npress Attack\nwait 0.35\n")
        self.assertEqual((report["state"], report["in a fight"]), ("Attack_01, since 1.000 s, from frame 0.0, now frame 3.5", "yes"))
        self.assertEqual(self.after("wait 1\n")["in a fight"], "no")
        self.assertNotIn("state", self.after("wait 1\npress 1\nwait 0.5\n"))

    def test_the_same_attack_again_is_another(self):
        film = self.film("press Attack\nwait 0.02\n" + "wait 0.4\npress Attack\n" * 3 + "wait 0.05\n", 0.1)
        self.assertEqual({report["state"].split(",")[0] for report in film}, {"Attack_02"})
        since = [report["state"].split("since ")[1].split(" s")[0] for report in self.film("press Attack\nwait 0.3\npress Attack\nwait 0.3\npress Attack\nwait 0.3\n", 0.2)]
        self.assertEqual(since, ["0.800"] * 10)

    def test_looked_back_at_it_is_as_it_was(self):
        """Her weapon as well."""
        self.do("press Attack\n" + "wait 0.02\n" * 15 + "report live.txt\n" + "wait 0.02\n" * 100 + "report later.txt\npress Pause\n" +
                "press Comma\n" * 100 + "report back.txt\npicture back.png\n", character=fighter())
        live, later, back = (self.report(name) for name in ("live.txt", "later.txt", "back.txt"))
        self.assertIn("looking back", back["seen"])
        self.assertEqual(later["clip"], "ready")
        for what in ("clip", "moment", "state", "in a fight", "shown parts", "place"):
            self.assertEqual(back[what], live[what], what)
        self.assertIn("blade", back["shown parts"])


    def test_it_slows_down_and_goes_on_picture_by_picture(self):
        """A quarter as fast for four times as long, or paused and 18 pictures on, a sixtieth of a second each: it is the same attack, with her weapon."""
        whole = self.after("press Attack\nwait 0.3\n")
        for script in ("press Minus\npress Minus\npress Attack\nwait 1.2\n", "press Attack\npress Pause\n" + "press Period\n" * 18):
            with self.subTest(script=script):
                other = self.after(script)
                for what in ("clip", "state", "shown parts"):
                    self.assertEqual(other[what], whole[what], what)


class Keys(Fighting):
    def test_each_has_its_button_that_is_lit_as_long_as_it_is_done(self):
        report = self.after("press H\npress Attack\nwait 0.2\n", "1280 720")
        self.assertRegex(report["button Fight - Attack"], "key Left button, on$")
        self.assertRegex(report["button Fight - Evade"], "key Right button, off$")
        self.assertRegex(self.after("press Attack\nwait 1.1\n", "1280 720")["button Fight - Attack"], "off$")
        for asked, key, name in (("Special", "E", "Special"), ("ExSpecial", "E", "Special"), ("SecondExSpecial", "E", "Special"), ("Counter", "8", "Counter"), ("Ultimate", "Q", "Ultimate"),
                                 ("ChainAttack", "M", "Chain attack")):
            with self.subTest(button=name):
                report = self.after(f"press H\npress {asked}\nwait 0.2\n", "1280 720")
                lit = [button for button, about in report.items() if button.startswith("button Fight") and about.endswith("on") and button != "button Fight - Effects"]
                self.assertEqual((lit, report[f"button Fight - {name}"].split(", ")[1]), ([f"button Fight - {name}"], f"key {key}"))
        left, top, right, bottom = map(int, report["button Fight - Evade"].split(",")[0].split())
        self.assertEqual(self.after(f"press H\npress Combat\nclick {(left + right) // 2} {(top + bottom) // 2}\nwait 0.1\n", "1280 720")["clip"], "evade back")

    def test_a_heavy_blow_has_a_key_and_a_button_for_who_meets_one_and_for_nobody_else(self):
        """Standing, driven and out of an evade whose key is kept down."""
        heavy = [dict(of_driven=here, at=0, last=4, when=ALL | 128, to=to, pressed=pressed) for here in (IDLE, RUN, JOG, READY, BACK) for to, pressed in ((SMASH, HEAVY_BLOW), (STRIKE_BACK, COUNTER))]
        for before in ("", "hold W\nwait 1\n", "press Attack\nwait 2.5\n", "hold Evade\nwait 0.1\n"):
            for blow, button, clip in (("HeavyBlow", "Heavy blow", "smash"), ("Counter", "Counter", "strike back")):
                with self.subTest(before=before, blow=blow):
                    report = self.after(f"{before}press H\npress {blow}\nwait 0.1\n", "1280 720", character=fighter(ways=heavy))
                    self.assertEqual(report["clip"], clip)
                    self.assertRegex(report[f"button Fight - {button}"], "key [89], on$")
        report = self.after("press H\npress HeavyBlow\nwait 0.1\n", "1280 720")
        self.assertEqual((report["clip"], "button Fight - Heavy blow" in report), ("ready", False))

    def test_there_are_none_for_who_cannot_fight(self):
        report = self.after("press Attack\npress Evade\nwait 0.1\n", character=walker())
        self.assertEqual((report["clip"], [name for name in report if "Fight" in name]), ("stand", []))

    def test_the_mouse_does_both_in_combat_through_the_real_window(self):
        for script, clip in (("press Tab\ntouch 240 100\n", "strike one"), ("touch 240 100\n", "stand"), ("press Tab\ndrag right 1 0\n", "evade back"),
                             ("drag right 1 0\n", "stand"), ("press Tab\npress Tab\ntouch 240 100\n", "stand"), ("press Tab\nhold LeftMouse\n", "strike one"), ("press Tab\npress RightMouse\n", "evade back")):
            with self.subTest(script=script):
                done = self.run_viewer(f"resize 480 360\n{script}wait 0.1\nreport now.txt\n", "--window", character=fighter())
                self.assertEqual((done.returncode, done.stderr), (0, ""))
                self.assertEqual(self.report("now.txt")["clip"], clip)

    def test_a_click_does_nothing_for_who_cannot_fight(self):
        """Not even that what is paused goes on."""
        for click in ("touch 240 100\n", "drag right 1 0\n"):
            with self.subTest(click=click):
                done = self.run_viewer(f"resize 480 360\npress Tab\nwait 0.5\npress Pause\n{click}wait 0.5\nreport now.txt\n", "--window", character=walker())
                self.assertEqual((done.returncode, done.stderr), (0, ""))
                self.assertEqual(self.report("now.txt")["seen"], "paused, live")


if __name__ == "__main__":
    unittest.main()
