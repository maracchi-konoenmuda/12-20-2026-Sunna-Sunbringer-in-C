"""Attacks and evades by key that lead from one form of somebody into another, with made-up characters: a crossing of the one names the other and the state in which she is then."""

import struct
import unittest

import made_up
from made_up import OTHER, POSITION, WAY, box, character, clip, joint, part, plain, track
from made_up_effects import Effects
from test_driving import ALL, DOWN, GOES, STANDS, TO_STAND
from test_fighting import ACTS, ATTACK, EVADE, Fighting
from test_fighting import MOVING as TO_GO

TO_STAND_HOLDING, TO_SPRINT = 128, 8
MOVING = TO_GO & ~TO_STAND_HOLDING
STILL = TO_STAND | TO_STAND_HOLDING
IDLE, RUN, READY, EVADES, STRIKES, DASHES = range(6)


def one(called, colour, ways_out=(), leads=None, by_bone="hand"):
    """Of two forms: she evades, strikes and dashes, 1, 0 and 6 m a second. At the third pose of her evade she goes into another form, if a way out says so: while evading is still asked for."""
    legs = [made_up.bone("root"), made_up.bone("hips", 0, (0, 0.8, 0))]
    for side in (-0.1, 0.1):
        at = len(legs)
        legs += [made_up.bone(f"thigh {side}", 1, (side, 0, 0)), made_up.bone(f"calf {side}", at, (0, -0.4, 0)), made_up.bone(f"foot {side}", at + 1, (0, -0.39, 0)),
                 made_up.bone(f"ball {side}", at + 2, (0, -0.1, 0.1))]
    legs.append(made_up.bone(by_bone, 1, (0.3, 0, 0)))

    def going(name, speed, frames, fights=1, **more):
        ways = [(0, 0, speed * i / 10) for i in range(frames)]
        return clip(f"{called} {name}", more.pop("use", OTHER), [track(POSITION, 0, *ways), track(WAY, 0, *ways)], frames, fights=fights, **more)

    clips = [going("stands", 0, 21, 0, use=made_up.STAND), going("runs", 4, 6, 0), going("is ready", 0, 21), going("evades", 1, 11, goes_round=0), going("strikes", 0, 11, goes_round=0), going("dashes", 6, 11)]
    kinds = [(STANDS, 0, 20), (GOES, 1, 5), (STANDS, 0, 20), (ACTS, 0, 11), (ACTS, 0, 11), (GOES, 2, 10)]
    names = ["Idle", "Run", "Ready", "Evade", "Strike", "Dash"]
    driven = [made_up.driven(i, kind, pace, [0 if kind == GOES else DOWN] * poses, names[i]) for i, (kind, pace, poses) in enumerate(kinds)]

    def leaves(here, to, when=ALL | TO_STAND_HOLDING, first=0, last=None, exits=0, pressed=0, start=0, blend=0.1):
        return made_up.crossing(here, first, when, to, last=first if exits else kinds[here][2] - 1 if last is None else last, exits=exits, blend=blend, pressed=pressed, start=start)

    acts = lambda here: [leaves(here, EVADES, pressed=EVADE), leaves(here, STRIKES, pressed=ATTACK)]
    out = [leaves(EVADES, len(clips) + i, TO_SPRINT | TO_STAND_HOLDING, 3, exits=1, start=0.2, blend=0) for i in range(len(ways_out))]
    crossings = [*acts(IDLE), leaves(IDLE, RUN, MOVING), *acts(RUN), leaves(RUN, IDLE, TO_STAND), *acts(READY), leaves(READY, DASHES, MOVING), *out, leaves(EVADES, READY, first=10, exits=1),
                 *acts(STRIKES), leaves(STRIKES, READY, first=10, exits=1), *acts(DASHES), leaves(DASHES, READY, STILL, 5)]
    return character(called, legs, [plain(*colour, 255)], parts=[part("body", *box((-0.15, -0.8, -0.1), (0.15, 0.8, 0.1)), joints=[joint(1)])], clips=clips,
                     driving=made_up.driving([[2, 3, 4, 5], [6, 7, 8, 9]], driven, crossings, ways_out=ways_out))


OUT = made_up.way_out("Night", "Dash")


class IntoAnotherForm(Fighting):
    day, night = one("Somebody", (255, 0, 0), [OUT]), one("Night", (0, 255, 0), by_bone="claw")
    both = {"character": day, "forms": {"Night": night}}

    def seen(self, script, seconds=1.0, step=0.02, **more):
        return self.film(script, seconds, step, **{**self.both, "effects": Effects().file(), **more})

    def test_an_evade_that_is_held_leads_into_her_at_its_pose_and_one_that_is_let_go_does_not(self):
        """0.3 s into it, and 0.2 s into her state: there at once, where the other had got to, and she goes on from there."""
        film = self.seen("hold W\nwait 0.5\nhold X\nwait 0.001\n")
        self.assertEqual(self.in_turn(film, "character"), ["Somebody", "Night"])
        self.assertEqual(self.in_turn(film), ["Somebody evades", "Night dashes"])
        came = next(i for i, report in enumerate(film) if report["character"] == "Night")
        self.assertAlmostEqual(came * 0.02, 0.3, delta=0.021)
        self.assertIn("state: Dash, since", "state: " + film[came]["state"])
        self.assertIn("from frame 2.0", film[came]["state"])
        ahead = [float(report["place"].split()[1]) for report in film]
        steps = [b - a for a, b in zip(ahead, ahead[1:])]
        self.assertLess(max(map(abs, steps)), 6 * 0.02 + 0.01)
        self.assertEqual(self.in_turn(self.seen("hold W\nwait 0.5\npress X\n"), "character"), ["Somebody"])

    def test_standing_it_is_held_too_and_a_way_that_is_not_there_is_none(self):
        self.assertEqual(self.in_turn(self.seen("wait 0.2\nhold X\n", 0.6), "character"), ["Somebody", "Night"])
        self.assertEqual(self.in_turn(self.seen("wait 0.2\nhold X\n", 0.6, forms={}), "character"), ["Somebody"])
        nowhere = one("Somebody", (255, 0, 0), [made_up.way_out("Night", "Nothing"), made_up.way_out("Nobody", "Dash")])
        self.assertEqual(self.in_turn(self.seen("wait 0.2\nhold X\n", 0.6, character=nowhere), "character"), ["Somebody"])

    def test_shift_holds_it_as_well(self):
        self.assertEqual(self.in_turn(self.seen("hold Shift\nhold W\nwait 0.5\npress X\n"), "character"), ["Somebody", "Night"])

    def test_the_buttons_are_hers_and_she_does_what_is_asked_next(self):
        report = self.after("hold X\nwait 0.6\nlet go X\npress F\nwait 0.1\n", "800 700", buttons=True, **self.both)
        self.assertEqual((report["clip"], report["character"]), ("Night strikes", "Night"))
        self.assertTrue(report["button Form"].startswith("Night: "))

    def test_it_is_the_same_at_any_rate_and_looked_back_at(self):
        script = "hold W\nwait 0.5\nhold X\n"
        at_once = self.after(script + "wait 0.7\n", **self.both)
        often = self.after(script + "wait 0.007\n" * 100, **self.both)
        for what in ("character", "clip", "place", "state"):
            self.assertEqual(at_once[what], often[what])
        back = self.after(script + "wait 0.02\n" * 20 + "press Space\n" + "press Comma\n" * 10, **self.both)
        self.assertEqual((back["character"], back["clip"]), ("Somebody", "Somebody evades"))

    def test_the_effects_of_each_begin_with_her_and_none_when_they_are_off(self):
        """Each form has her own, on bones that the other has not."""
        made = Effects()
        day, night = (made.effect(called, made.source(made.material(), size=0.1, lasts=0.6), seconds=0.6, with_place=1) for called in ("day spark", "night spark"))
        made.begin(day, "Somebody evades", 0.1, figure="Somebody")
        made.begin(night, "Night dashes", 0.3, figure="Night", on_bone="claw")

        def sparks(film):
            return {(report["character"], value.split(",")[0]) for report in film for key, value in report.items() if key.startswith("effect ")}

        script = "hold W\nwait 0.5\nhold X\n"
        self.assertEqual(sparks(self.seen(script, effects=made.file())), {("Somebody", "day spark"), ("Night", "night spark")})
        self.assertEqual(sparks(self.seen("press N\n" + script, effects=made.file())), set())


class Damaged(Fighting):
    def test_a_way_out_that_makes_no_sense_is_told(self):
        for ways in ([struct.pack("<64s64s", b"", b"Dash")], [struct.pack("<64s64s", b"x" * 64, b"Dash")]):
            done = self.run_viewer("wait 0.1\nreport now.txt\n", character=one("Somebody", (255, 0, 0), ways))
            self.assertEqual(done.returncode, 0)
            self.assertEqual(self.report("now.txt")["game data"], "refused")


if __name__ == "__main__":
    unittest.main()
