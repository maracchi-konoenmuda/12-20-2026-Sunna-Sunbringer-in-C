"""What passes between clips, moods and gestures that are held and let go, and expressions laid over them, with a made-up character."""

import math
import unittest

from hidden_run import HiddenRun
from made_up import (BLINK, DANCE, EXPRESSION, MOOD, OTHER, POSITION, ROTATION, SHAPE, STAND, TURN, WAY, bone, box, character, clip,
                     clip_not_to_be_played, joint, part, shape, track)


def up(*keys):
    return track(POSITION, 0, *[(0, y, 0) for y in keys])


def actor(faces=(), **more):
    """She stands at 1 m. Her mood goes up to 1.4 m within 0.4 s, sways there by 0.1 m for 0.5 s, and comes down again within 0.4 s. Her
    expression lifts her brow and narrows her eyes, and with it she blinks by shutting them whole; as she stands she blinks at 1 s. More faces
    come after her other clips, from the ninth on."""
    small = box((-0.1, -0.1, -0.1), (0.1, 0.1, 0.1))
    lift, shut = shape("brow", [(0, (0, 0.1, 0))]), shape("eyes", [(1, (0, 0.1, 0))])
    blinks = [(0,)] * 9 + [(0,), (1,), (0,)] + [(0,)] * 9
    clips = [
        clip("stand", STAND, [up(1), track(SHAPE, 1, *blinks), track(BLINK, 0, *blinks)], 21),
        clip("dance", DANCE, [up(0, 0.1, 0.3, 0.1, 0)], 5),
        clip("glad, start", MOOD, [up(1, 1.1, 1.2, 1.3, 1.4)], 5, goes_round=0, then=3, button="glad"),
        clip("glad, loop", OTHER, [up(1.4, 1.45, 1.5, 1.5, 1.45, 1.4)], 6, then=4),
        clip("glad, end", OTHER, [up(1.4, 1.3, 1.2, 1.1, 1)], 5, goes_round=0),
        clip("face", EXPRESSION, [track(SHAPE, 0, (0.6,)), track(SHAPE, 1, (0.2,))], 2, then=6),
        clip("face, blinking", EXPRESSION, [track(SHAPE, 0, (0.6,)), track(SHAPE, 1, (0.2,), (0.9,), (0.2,)), track(BLINK, 0, (0,), (1,), (0,))], 3,
             goes_round=0, button=""),
        clip("jump", OTHER, [up(1, 2, 1)], 3, goes_round=0),
        clip_not_to_be_played("lost", "Nobody can read it."),
        *faces,
    ]
    return character(**{"bones": [bone("hip"), bone("hand", 0, (0.5, 0, 0))], "shapes": [lift, shut], "clips": clips,
                        "parts": [part("body", *small), part("glove", *small, joints=[joint(1)])], **more})


class Playing(HiddenRun):
    def after(self, script, body=None, *options):
        done = self.run_viewer(f"resize 480 360\n{script}report now.txt\n", *options, character=actor() if body is None else body)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return self.report("now.txt")

    def along(self, script, seconds, steps, body=None):
        """Reports at even steps through so many seconds after the script."""
        each = "".join(f"report {i}.txt\nwait {seconds / steps:.6f}\n" for i in range(steps + 1))
        self.after(script + each, body)
        return [self.report(f"{i}.txt") for i in range(steps + 1)]

    @staticmethod
    def at(report, called="hip"):
        return [float(x) for x in report[f"bone {called}"].split()]

    def assert_no_jump(self, reports, most, called="hip"):
        for before, after in zip(reports, reports[1:]):
            self.assertLess(math.dist(self.at(before, called), self.at(after, called)), most, f"at {after['time']}, {after['clip']}")

    def pick(self, name, body=None):
        """The script that has a clip picked from the list."""
        return f"press L\ntype {name}\npress Enter\npress Escape\npress Escape\n"


class FromOneToTheNext(Playing):
    def test_there_is_no_jump_also_when_another_is_picked_midway(self):
        """The dance begins a metre below where she stands; half way there she is asked to stand again, and then for her mood."""
        reports = self.along("press 1\n", 0.1, 50) + self.along("press 1\nwait 0.1\npress 0\n", 0.1, 50) + \
            self.along("press 1\nwait 0.1\npress 0\nwait 0.1\npress 3\n", 0.6, 300)
        self.assert_no_jump(reports, 0.016)  # 2 ms apart, so at most 8 m/s
        self.assertEqual(reports[-1]["clip"], "glad, start")

    def test_she_sets_out_and_arrives_as_fast_as_she_was_going(self):
        """Her jump goes up at 10 m/s when she is asked to dance: she does not stop dead."""
        jumping = self.pick("jump") + "wait 0.05\n"
        before, after = self.along(jumping + "press 1\n", 0.002, 1)
        self.assertGreater(self.at(after)[1] - self.at(before)[1], 0.001)

    def test_a_bone_that_turns_far_arrives_turning_as_the_clip_goes_on(self):
        """In her dance her hip is turned a quarter round to the side; as she stands it turns about the upright at 1.57 rad/s. Where the
        passage hands over to standing, her hand, 5 m out, goes on at the speed and in the direction it had: it does not kink. How fast it
        goes on each side is worked out for the moment of the handing over, from the three reports nearest to it on that side."""
        def about(x, y, z, angle):
            return (x * math.sin(angle / 2), y * math.sin(angle / 2), z * math.sin(angle / 2), math.cos(angle / 2))

        def speed_at(when, reports):  # of the curve through three of them
            times, places = [float(report["their time"].split()[0]) for report in reports], [self.at(report, "hand") for report in reports]
            weights = [sum(when - times[k] for k in range(3) if k != i) / math.prod(times[i] - times[k] for k in range(3) if k != i)
                       for i in range(3)]
            return [sum(weight * place[axis] for weight, place in zip(weights, places)) for axis in range(3)]

        small = box((-0.1, -0.1, -0.1), (0.1, 0.1, 0.1))
        clips = [clip("stand", STAND, [track(ROTATION, 0, *[about(0, 1, 0, k * math.pi / 20) for k in range(81)])], 81),
                 clip("dance", DANCE, [track(ROTATION, 0, about(0, 0, 1, math.pi / 2))], 2)]
        body = character(bones=[bone("hip"), bone("hand", 0, (5, 0, 0))], clips=clips, parts=[part("body", *small)])
        dancing = "press 1\nwait 1\npress 0\n"
        passage = float(self.after(dancing, body)["passing into it"].split()[2])
        reports = self.along(dancing + f"wait {passage - 0.02:.6f}\n", 0.04, 20, body)
        over = next(i for i, report in enumerate(reports) if "passing into it" not in report)
        self.assertGreater(over, 3)
        last = reports[over - 1]
        gone, whole = (float(x) for x in last["passing into it"].split()[0:3:2])
        handed_over = float(last["their time"].split()[0]) + whole - gone
        before, after = speed_at(handed_over, reports[over - 3:over]), speed_at(handed_over, reports[over:over + 3])
        self.assertAlmostEqual(math.hypot(*after), 5 * math.pi / 2, delta=0.1)
        self.assertLess(math.dist(before, after), 0.3, f"{before} then {after}")

    def test_a_bone_that_was_turning_is_not_thrown_past_where_she_goes(self):
        """In her dance her hip turns round at 3.14 rad/s; as she stands it does not turn. She is asked to stand when the dance has it
        just as standing has it: it sets out as fast as it was going, but soon stops, and does not go out 8 degrees and back."""
        def about_up(angle):
            return (0, math.sin(angle / 2), 0, math.cos(angle / 2))
        small = box((-0.1, -0.1, -0.1), (0.1, 0.1, 0.1))
        clips = [clip("stand", STAND, [track(POSITION, 0, (0, 0.3, 0))], 2),
                 clip("dance", DANCE, [track(ROTATION, 0, *[about_up(k * math.pi / 10) for k in range(41)])], 41)]
        body = character(bones=[bone("hip"), bone("hand", 0, (1, 0, 0))], clips=clips, parts=[part("body", *small)])
        passage = float(self.after("press 1\n", body)["passing into it"].split()[2])
        reports = self.along(f"press 1\nwait {passage + 2:.6f}\npress 0\n", 0.4, 40, body)
        self.assertIn("passing into it", reports[1])
        out = [[a - b for a, b in zip(self.at(report, "hand"), self.at(report))] for report in reports]
        turned = [math.degrees(abs(math.atan2(-z, x))) for x, _, z in out]
        self.assertGreater(turned[1], 0.5)  # it does set out
        self.assertLess(max(turned), 4, turned)

    def test_the_clip_is_played_from_its_beginning_once_the_passage_is_over(self):
        passage = float(self.after("press 1\n")["passing into it"].split()[2])
        self.assertLess(passage, 0.4)
        report = self.after(f"press 1\nwait {passage / 2:.6f}\n")
        self.assertEqual(report["moment"], "0.0000 of 0.4000 s, round 1")
        report = self.after(f"press 1\nwait {passage:.6f}\nwait 0.2\n")
        self.assertEqual((report["moment"], report["bone hip"]), ("0.2000 of 0.4000 s, round 1", "0.0000 0.3000 0.0000"))
        self.assertNotIn("passing into it", report)

    def test_what_begins_where_the_other_ends_follows_it_at_once(self):
        self.assertNotIn("passing into it", self.after("press 3\nwait 0.400001\n"))

    def test_after_a_clip_that_ends_she_stands_again(self):
        self.assertEqual(self.after(self.pick("jump") + "wait 0.19\n")["clip"], "jump")
        self.assertEqual(self.after(self.pick("jump") + "wait 0.21\n")["clip"], "stand")

    def test_it_is_the_same_whatever_the_rate_of_pictures(self):
        alike = set()
        for waits in ([1500000], [16667] * 89 + [16637], [6944] * 216 + [96], [1, 399999, 900000, 200000]):
            self.assertEqual(sum(waits), 1500000)
            report = self.after("wait 0.95\npress R\npress 3\n" + "".join(f"wait {wait / 1e6:.6f}\n" for wait in waits))
            alike.add(tuple(report[x] for x in ("clip", "moment", "bone hip", "shape body eyes")))
        self.assertEqual(len(alike), 1, alike)


class Moods(Playing):
    def test_a_key_pressed_plays_beginning_middle_and_end_in_turn_and_she_stands_again(self):
        clips = []
        for report in self.along("press 3\n", 1.8, 90):
            if report["clip"] not in clips[-1:]:
                clips.append(report["clip"])
        self.assertEqual(clips, ["glad, start", "glad, loop", "glad, end", "stand"])

    def test_held_it_goes_on_until_it_is_let_go_and_ends_by_its_own_clip(self):
        report = self.after("hold 3\nwait 60\n")
        self.assertEqual(report["clip"], "glad, loop")
        self.assertGreater(int(report["moment"].split()[-1]), 50)
        self.assertEqual(self.after("hold 3\nwait 60\nlet go\nwait 0.1\n")["clip"], "glad, end")
        self.assertEqual(self.after("hold 3\nwait 60\nlet go\nwait 0.8\n")["clip"], "stand")

    def test_the_button_is_held_by_the_mouse_as_the_key_is(self):
        left, top, *_ = self.button("glad")
        touch = f"touch {left + 5} {top + 5}\nwait 60\n"
        for options in ((), ("--window",)):
            with self.subTest(options=options):
                def now(script):
                    self.do_shown(script, *options)
                    return self.report("now.txt")
                self.assertEqual(now(touch)["clip"], "glad, loop")
                self.assertEqual(now(touch + "let go\nwait 0.1\n")["clip"], "glad, end")

    def button(self, called):
        self.do_shown("")
        return [int(x) for x in next(v for k, v in self.report("now.txt").items() if k.endswith(called)).split(",")[0].split()]

    def do_shown(self, script, *options):
        done = self.run_viewer(f"resize 480 400\n{script}report now.txt\n", *options, character=actor(), buttons=True)
        self.assertEqual((done.returncode, done.stderr), (0, ""))

    def test_in_the_window_a_key_is_held_until_it_goes_up(self):
        self.assertEqual(self.after("hold 3\nwait 60\n", None, "--window")["clip"], "glad, loop")
        self.assertEqual(self.after("hold 3\nwait 60\nlet go\nwait 0.1\n", None, "--window")["clip"], "glad, end")

    OTHER_KEYS = ("R", "G", "B", "H", "L", "F3", "Space", "Minus", "F11", "Shift")

    def test_held_it_goes_on_whatever_other_key_is_pressed_until_its_own_goes_up(self):
        for key in self.OTHER_KEYS:
            with self.subTest(key=key):
                more = "wait 1\npress Space\n" if key == "Space" else ""
                held = f"hold 3\nwait 1\npress {key}\n{more}wait 5\n"
                self.assertEqual(self.after(held)["clip"], "glad, loop")
                self.assertEqual(self.after(held + "let go 3\nwait 0.1\n")["clip"], "glad, end")
        self.assertEqual(self.after("hold 3\nwait 1\npress R\nwait 1\n")["expression"], "face")

    def test_held_by_the_mouse_it_goes_on_too(self):
        left, top, *_ = self.button("glad")
        for key in set(self.OTHER_KEYS) - {"F11", "Space"}:
            with self.subTest(key=key):
                self.do_shown(f"touch {left + 5} {top + 5}\nwait 1\npress {key}\nwait 5\n")
                self.assertEqual(self.report("now.txt")["clip"], "glad, loop")
                self.do_shown(f"touch {left + 5} {top + 5}\nwait 1\npress {key}\nwait 5\nlet go\nwait 0.1\n")
                self.assertEqual(self.report("now.txt")["clip"], "glad, end")

    def test_held_by_a_key_it_goes_on_whatever_button_is_clicked(self):
        left, top, *_ = self.button("face")
        self.do_shown(f"hold 3\nwait 1\nclick {left + 5} {top + 5}\nwait 5\n")
        self.assertEqual((self.report("now.txt")["clip"], self.report("now.txt")["expression"]), ("glad, loop", "face"))

    def test_another_clip_takes_its_place_and_its_key_then_lets_go_of_nothing(self):
        self.assertEqual(self.after("hold 3\nwait 1\npress 1\nwait 1\nlet go 3\nwait 1\n")["clip"], "dance")
        self.assertEqual(self.after("hold 4\nhold 3\nlet go 4\nwait 5\n")["clip"], "glad, loop")
        again = self.after("hold 3\nwait 1\npress 0\nwait 2\nhold 3\nwait 5\n")
        self.assertEqual(again["clip"], "glad, loop")

    def test_asked_to_stand_she_ends_it_by_its_own_clip(self):
        self.assertEqual(self.after("hold 3\nwait 0.2\npress 0\n")["clip"], "glad, end")
        self.assertEqual(self.after("hold 3\nwait 0.2\npress 0\npress 0\n")["clip"], "stand")

    def test_there_is_no_jump_from_one_part_of_it_to_the_next(self):
        self.assert_no_jump(self.along("press 3\n", 1.8, 360), 0.008)


# A face on T that shuts her eyes whole and lifts her brow a little. It comes by a clip of its own, in which her lids wait a tenth of a second and then go down within two.
# It goes by another, in which her brow first goes up further, as no plain passage would have it, while her lids open.
SHUT = [
    clip("shut, coming", EXPRESSION, [track(SHAPE, 1, (0,), (0,), (0.5,), (1,))], 4, goes_round=0, then=10, button=""),
    clip("shut", EXPRESSION, [track(SHAPE, 0, (0.3,)), track(SHAPE, 1, (1,))], 2, then=11),
    clip("shut, going", EXPRESSION, [track(SHAPE, 0, (0.3,), (0.8,), (0.8,), (0.2,), (0,)), track(SHAPE, 1, (1,), (0.6,), (0.2,), (0,), (0,))], 5, goes_round=0, button=""),
]
ASLEEP = clip("asleep", DANCE, [up(1, 1), track(SHAPE, 0, (0.3,)), track(SHAPE, 1, (1,))], 2)  # a second dance, which has her face just as that one
# Another such face: it lifts her brow further, and the clip that it goes by moves her lids alone.
SMILE = [
    clip("smile, coming", EXPRESSION, [track(SHAPE, 1, (0,), (1,))], 2, goes_round=0, then=10, button=""),
    clip("smile", EXPRESSION, [track(SHAPE, 0, (0.4,)), track(SHAPE, 1, (1,))], 2, then=11),
    clip("smile, going", EXPRESSION, [track(SHAPE, 1, (1,), (1,), (0.5,), (0,), (0,))], 5, goes_round=0, button=""),
]


class Expressions(Playing):
    def shapes(self, script, body=None):
        report = self.after(script, body)
        return float(report["shape body brow"]), float(report["shape body eyes"])

    def test_it_is_laid_over_whatever_she_does_and_taken_off_again(self):
        self.assertEqual(self.shapes("wait 0.3\n"), (0, 0))
        self.assertEqual(self.shapes("press R\nwait 0.3\n"), (0.6, 0.2))
        begun = self.after("press R\npress 1\nwait 2\n")
        self.assertEqual((begun["clip"], begun["shape body brow"], begun["expression"]), ("dance", "0.6000", "face"))
        self.assertEqual(begun["bone hip"], self.after("press 1\nwait 2\n")["bone hip"])
        self.assertEqual(self.shapes("press R\nwait 0.3\npress R\nwait 0.3\n"), (0, 0))

    def test_it_comes_and_goes_without_a_jump(self):
        reports = self.along("press R\n", 0.1, 50) + self.along("press R\nwait 0.1\npress R\n", 0.3, 150)
        values = [float(report["shape body brow"]) for report in reports]
        self.assertGreater(max(values), 0.25)
        self.assertEqual(values[-1], 0)
        for before, after in zip(values, values[1:]):
            self.assertLess(abs(after - before), 0.02)

    def test_she_blinks_with_it_when_her_clip_has_her_blink(self):
        self.assertEqual(self.shapes("wait 1\n"), (0, 1))
        self.assertEqual(self.shapes("press R\nwait 1\n"), (0.6, 0.9))
        self.assertAlmostEqual(self.shapes("press R\nwait 0.95\n")[1], 0.55, delta=0.001)
        self.assertEqual(self.shapes("press R\nwait 1.1\n"), (0.6, 0.2))

    def test_one_that_has_a_clip_to_come_by_comes_as_that_clip_has_it(self):
        """Her lids wait and go down as in that clip. What it does not move comes as ever, and then the face is held."""
        body = actor(faces=SHUT)
        self.assertEqual(self.shapes("press T\nwait 0.1\n", body)[1], 0)
        self.assertEqual(self.shapes("press T\nwait 0.2\n", body), (0.3, 0.5))
        for seconds in (0.3, 0.7):
            report = self.after(f"press T\nwait {seconds}\n", body)
            self.assertEqual((report["expression"], report["shape body brow"], report["shape body eyes"]), ("shut", "0.3000", "1.0000"))

    def test_one_that_has_a_clip_to_go_by_goes_as_that_clip_has_it(self):
        """Taken off, or as another is chosen: what that clip moves is as it has it, and only as it ends as whatever comes then. Nothing jumps: in a hundredth of
        a second that clip goes by 0.05 at most, and nothing here by twice as much."""
        body, worn = actor(faces=SHUT), "press T\nwait 0.3\n"
        for then, at_last in (("press T\n", ("that of the clip", "0.0000", "0.0000")), ("press R\n", ("face", "0.6000", "0.2000"))):
            with self.subTest(then=then):
                self.assertEqual(self.shapes(f"{worn}{then}wait 0.1\n", body), (0.8, 0.6))
                self.assertEqual(self.shapes(f"{worn}{then}wait 0.2\n", body), (0.8, 0.2))
                over = self.after(f"{worn}{then}wait 0.4\n", body)
                self.assertEqual((over["expression"], over["shape body brow"], over["shape body eyes"]), at_last)
                film = [(float(report["shape body brow"]), float(report["shape body eyes"])) for report in self.along(worn + then, 0.5, 50, body)]
                self.assertEqual(film[0], (0.3, 1))
                for before, after in zip(film, film[1:]):
                    self.assertLess(max(abs(a - b) for a, b in zip(before, after)), 0.1, (before, after))

    def test_one_chosen_while_her_clip_has_her_face_as_such_a_clip_begins_comes_by_that(self):
        """Her dance has her eyes shut. What is laid over it then comes as the clip has it by which that face goes, whoever had her so."""
        body, asleep = actor(faces=[*SHUT, ASLEEP]), "press 2\nwait 1\n"
        self.assertEqual(self.shapes(asleep, body), (0.3, 1))
        self.assertEqual(self.shapes(f"{asleep}press R\nwait 0.1\n", body), (0.8, 0.6))
        self.assertEqual(self.shapes(f"{asleep}press R\nwait 0.2\n", body), (0.8, 0.2))
        self.assertEqual(self.shapes(f"{asleep}press R\nwait 0.4\n", body), (0.6, 0.2))

    def test_her_face_stays_as_it_is_where_such_a_clip_would_only_lead_back_to_it(self):
        """Her dance has her eyes shut as that face does. Put on over it, and taken off again, nothing of her face moves: neither clip is gone through."""
        body, asleep = actor(faces=[*SHUT, ASLEEP]), "press 2\nwait 1\n"
        for script in (f"{asleep}press T\n", f"{asleep}press T\nwait 1\npress T\n"):
            with self.subTest(script=script):
                film = {(report["shape body brow"], report["shape body eyes"]) for report in self.along(script, 0.5, 25, body)}
                self.assertEqual(film, {("0.3000", "1.0000")})

    def test_one_without_a_clip_to_come_by_is_not_left_by_the_clip_after_it(self):
        """The clip after such a face is the same face as it blinks, also when it has no blink in it, as some of the game's have not. Only a face of three parts, as a mood
        has them, goes by the last."""
        calm = [clip("calm", EXPRESSION, [track(SHAPE, 0, (0.3,)), track(SHAPE, 1, (1,))], 2, then=10), SHUT[2]]
        film = [float(report["shape body brow"]) for report in self.along("press T\nwait 0.3\npress T\n", 0.5, 25, actor(faces=calm))]
        self.assertEqual((film[0], film[10], max(film)), (0.3, 0, 0.3))

    def test_taken_off_before_it_has_come_it_goes_as_any_other_does(self):
        """After a tenth of a second her lids have not moved yet: there is nothing for the clip that it goes by to lead back from."""
        film = [self.shapes("press T\nwait 0.1\npress T\n" + (f"wait {seconds}\n" if seconds else ""), actor(faces=SHUT)) for seconds in (0, 0.05, 0.1, 0.15, 0.2, 0.4)]
        self.assertEqual((film[0], film[4], film[5]), ((0.15, 0), (0, 0), (0, 0)))
        self.assertEqual(max(film), film[0])

    def test_what_the_clip_that_it_goes_by_does_not_move_takes_as_long_to_go(self):
        """Her lids take two fifths of a second by that clip. Her brow, which a face else lets go of within one fifth, is half gone after one, and gone with them: taken off, and
        as another face comes."""
        body, worn = actor(faces=SMILE), "press T\nwait 0.3\n"
        self.assertEqual(self.shapes(worn, body), (0.4, 1))
        self.assertEqual([self.shapes(f"{worn}press T\nwait {seconds}\n", body) for seconds in (0.1, 0.2, 0.4)], [(0.3375, 1), (0.2, 0.5), (0, 0)])
        self.assertEqual([self.shapes(f"{worn}press R\nwait {seconds}\n", body) for seconds in (0.2, 0.4)], [(0.5, 0.5), (0.6, 0.2)])

    def test_her_face_is_as_such_a_clip_begins_if_no_shape_is_a_tenth_off(self):
        """Her lids five hundredths less shut than that: what is laid over them comes by the clip, and from just how they are. Three tenths less: it comes as ever."""
        dozing, drowsy = (clip("asleep", DANCE, [up(1, 1), track(SHAPE, 0, (0.3,)), track(SHAPE, 1, (shut,))], 2) for shut in (0.95, 0.7))
        asleep = "press 2\nwait 1\npress R\n"
        self.assertEqual([self.shapes(f"{asleep}{wait}", actor(faces=[*SHUT, dozing])) for wait in ("", "wait 0.2\n")], [(0.3, 0.95), (0.8, 0.2)])
        self.assertEqual(self.shapes(f"{asleep}wait 0.1\n", actor(faces=[*SHUT, drowsy])), (0.45, 0.45))

    def test_one_that_is_over_in_a_moment_takes_itself_off(self):
        self.assertEqual(self.after(self.pick("blinking") + "wait 0.1\n")["expression"], "face, blinking")
        report = self.after(self.pick("blinking") + "wait 0.5\n")
        self.assertEqual((report["expression"], report["shape body brow"], report["clip"]), ("that of the clip", "0.0000", "stand"))


class WhereSheIs(Playing):
    def test_a_clip_that_goes_somewhere_is_played_where_she_stands(self):
        """It goes 3 m a round, and she bobs up by 0.2 m in it: that is kept."""
        steps = [(0, 1 + y, z) for y, z in ((0, 0), (0.2, 1.5), (0, 3))]
        run = clip("run", OTHER, [track(POSITION, 0, *steps), track(WAY, 0, (0, 0, 0), (0, 0, 1.5), (0, 0, 3))], 3)
        body = actor(clips=[clip("stand", STAND, [up(1)], 2), run])
        for report in self.along(self.pick("run") + "wait 1\n", 0.4, 20, body):
            x, y, z = self.at(report)
            self.assertLess(abs(x) + abs(z), 0.0002)
        self.assertAlmostEqual(self.at(self.after(self.pick("run") + "wait 0.1\n", body))[1], 1.2, delta=0.0002)

    def test_who_has_turned_round_goes_on_facing_that_way_until_she_is_asked_to_stand(self):
        half = math.sqrt(0.5)
        turns = [(0, 0, 0, 1), (0, math.sin(math.pi / 8), 0, math.cos(math.pi / 8)), (0, half, 0, half)]
        turn = clip("turn", OTHER, [up(1), track(ROTATION, 0, *turns), track(TURN, 0, *turns)], 3, goes_round=0)
        body = actor(clips=[clip("stand", STAND, [up(1)], 2), turn])
        reports = self.along(self.pick("turn"), 0.6, 300, body)
        self.assert_no_jump(reports, 0.02, "hand")
        self.assertEqual((reports[-1]["clip"], reports[-1]["facing"]), ("stand", "90.0 degrees"))
        for found, wanted in zip(self.at(reports[-1], "hand"), (0, 1, -0.5)):
            self.assertAlmostEqual(found, wanted, delta=0.0002)
        back = self.after(self.pick("turn") + "wait 1\npress 0\nwait 1\n", body)
        self.assertEqual((back["facing"], back["bone hand"]), ("0.0 degrees", "0.5000 1.0000 0.0000"))


if __name__ == "__main__":
    unittest.main()
