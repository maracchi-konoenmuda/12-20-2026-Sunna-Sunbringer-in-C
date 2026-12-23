"""What a character does: her idle clip and her dances, played as they are keyed, with made-up clips of a few frames."""

import math
import unittest

import made_up
from hidden_run import HiddenRun
from made_up import DANCE, POSITION, ROTATION, SCALE, SHAPE, STAND, bone, box, character, clip, joint, material, part, plain, shape, track

RED = (255, 0, 0)
NO_TURN = (0, 0, 0, 1)


def heights(*keys):
    return [(0, y, 0) for y in keys]


def dancer(**more):
    """Two bones and a small box on each. She stands at 1 m; her first dance takes the first bone up and down again within 0.4 s,
    her second takes it along x within 1 s, at 5 frames a second."""
    small = box((-0.1, -0.1, -0.1), (0.1, 0.1, 0.1))
    stand = clip("stand", STAND, [track(POSITION, 0, (0, 1, 0))], 11)
    first = clip("first dance", DANCE, [track(POSITION, 0, *heights(0, 0.1, 0.3, 0.1, 0))], 5)
    second = clip("second dance", DANCE, [track(POSITION, 0, *[(x, 0, 0) for x in (0, 0.2, 0.4, 0.4, 0.2, 0)])], 6, rate=5)
    return character(**{"bones": [bone("hip"), bone("hand", 0, (0.5, 0, 0))], "textures": [plain(*RED, 255)],
                        "parts": [part("body", *small), part("glove", *small, joints=[joint(1)])],
                        "clips": [stand, first, second], **more})


class Clips(HiddenRun):
    def after(self, script, body=None, *options):
        """The report of what is so once the script is done."""
        done = self.run_viewer(f"resize 320 240\n{script}report now.txt\n", *options, character=dancer() if body is None else body)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return self.report("now.txt")

    def place(self, script, called="hip", body=None):
        return [float(x) for x in self.after(script, body)[f"bone {called}"].split()]

    def into(self, key, body=None, before=""):
        """What has the key pressed and waits until the passage into its clip is over."""
        seconds = self.after(f"{before}press {key}\n", body).get("passing into it", "0 of 0 s").split()[2]
        return f"{before}press {key}\nwait {seconds}\n"

    def assert_place(self, found, wanted, delta=0.0002):
        for a, b in zip(found, wanted, strict=True):
            self.assertAlmostEqual(a, b, delta=delta, msg=f"{found}, not {wanted}")


class WithoutSize(Clips):
    """What is there in some clips alone, such as a weapon, is built without size, far under the ground, and those clips give it one."""

    @staticmethod
    def armed(size=(0, 0, 0), shown=1):
        small, staff = box((-0.1, -0.1, -0.1), (0.1, 0.1, 0.1)), box((-0.05, -0.5, -0.05), (0.05, 0.5, 0.05))
        with_it = [track(POSITION, 0, (0, 1, 0)), track(POSITION, 1, (0.5, 0.6, 0)), track(SCALE, 1, (1, 1, 1))]
        return character(bones=[bone("hip", -1, (0, 1, 0)), bone("staff", -1, (0, -3, 0), scale=size)], textures=[plain(*RED, 255), plain(0, 0, 255, 255)],
                         materials=[material(0), material(1)], parts=[part("body", *small), part("staff", staff[0], staff[1], [(0, len(staff[1]), 1)], [joint(1)], shown)],
                         clips=[clip("stand", STAND, [track(POSITION, 0, (0, 1, 0))], 11), clip("with a staff", DANCE, with_it, 11)])

    def test_until_then_all_is_as_if_she_had_none(self):
        script = "picture stand.png\npress F1\nwait 2\npicture whole.png\n"
        reports, pictures = [], []
        for body in (self.armed(), self.armed((1, 1, 1), shown=0)):
            reports.append(self.after(script, body))
            pictures.append([self.picture(name).rows for name in ("stand.png", "whole.png")])
        self.assertEqual(pictures[0], pictures[1])
        for what in ("shown parts", "hidden parts", "fills", "camera", "camera looks at"):
            self.assertEqual(reports[0][what], reports[1][what], what)

    def test_in_such_a_clip_it_is_seen_and_no_longer_afterwards(self):
        def blue(*c):
            return c[2] > 200 and c[0] < 60
        self.after("press 1\nwait 1\npicture with.png\nreport with.txt\npress 0\nwait 1\npicture after.png\n", self.armed())
        self.assertEqual(self.report("with.txt")["shown parts"], "body, staff")
        self.assertIsNotNone(self.picture("with.png").box_of(blue))
        self.assertIsNone(self.picture("after.png").box_of(blue))


class AsKeyed(Clips):
    def test_at_first_she_stands_in_her_idle_clip(self):
        report = self.after("")
        self.assertEqual(report["clip"], "stand")
        self.assertEqual(report["bone hip"], "0.0000 1.0000 0.0000")
        self.assertEqual(report["bone hand"], "0.5000 1.0000 0.0000")

    def test_between_two_frames_she_is_between_their_poses(self):
        begun = self.into(1)
        for seconds, height in ((0, 0), (0.1, 0.1), (0.15, 0.2), (0.175, 0.25), (0.2, 0.3), (0.35, 0.05)):
            with self.subTest(seconds=seconds):
                self.assert_place(self.place(f"{begun}wait {seconds}\n"), (0, height, 0))

    def test_a_turn_goes_the_short_way_round_however_it_is_written_down(self):
        """The same turn times -1 is the same turn: between two frames she must not whirl round by way of the other side."""
        eighth = (0, 0, math.sin(math.pi / 8), math.cos(math.pi / 8))
        for sign in (1, -1):
            with self.subTest(sign=sign):
                turn = track(ROTATION, 0, NO_TURN, tuple(sign * x for x in eighth), NO_TURN)
                body = dancer(clips=[clip("stand", STAND, [turn], 3, rate=1)])
                half = math.pi / 8  # of the way to an eighth of a round
                self.assert_place(self.place("wait 0.5\n", "hand", body), (0.5 * math.cos(half), 0.5 * math.sin(half), 0))

    def test_what_a_clip_does_not_move_stays_as_built(self):
        body = dancer(bones=[bone("hip", -1, (0, 0.7, 0)), bone("hand", 0, (0.5, 0, 0))],
                      clips=[clip("stand", STAND, [track(SCALE, 0, (2, 2, 2), (4, 4, 4), (2, 2, 2))], 3, rate=1)])
        self.assert_place(self.place("wait 0.5\n", "hip", body), (0, 0.7, 0))
        self.assert_place(self.place("wait 0.5\n", "hand", body), (1.5, 0.7, 0))

    def test_who_is_taken_beyond_all_numbers_is_not_said_to_fill_anything(self):
        chain = [bone("0", -1)] + [bone(str(i), i - 1, (1, 0, 0), scale=(1000, 1000, 1000)) for i in range(1, 17)]
        body = dancer(bones=chain, parts=[part("body", *box((0, 0, 0), (1, 1, 1)), joints=[joint(16)])], clips=[])
        self.assertNotIn("fills", self.after("", body))


class ByKey(Clips):
    def test_a_key_starts_each_dance_and_another_has_her_stand_again(self):
        for script, wanted in (("press 1\n", "first dance"), ("press 2\n", "second dance"), ("press 1\npress 2\n", "second dance"),
                               ("press 2\nwait 0.3\npress 0\n", "stand")):
            with self.subTest(script=script):
                self.assertEqual(self.after(script)["clip"], wanted)

    def test_a_dance_begins_at_its_beginning_whenever_it_is_started(self):
        for before in ("wait 7.77\n", "press 2\nwait 0.3\n", "press 1\nwait 0.15\n"):
            with self.subTest(before=before):
                self.assertEqual(self.after(before + "press 1\n")["moment"], "0.0000 of 0.4000 s, round 1")

    def test_nothing_of_one_clip_is_left_in_the_next(self):
        """The dance moves her hand and a shape, of which her idle clip says nothing."""
        dance = clip("dance", DANCE, [track(POSITION, 1, (0, 2, 0)), track(SHAPE, 0, (1,))], 5)
        body = dancer(shapes=[shape("lift", [(0, (0, 1, 0))])], clips=[clip("stand", STAND, [track(POSITION, 0, (0, 1, 0))], 5), dance])
        dancing = self.into(1, body)
        report = self.after(dancing, body)
        self.assertEqual((report["bone hand"], report["shape body lift"]), ("0.0000 2.0000 0.0000", "1.0000"))
        report = self.after(self.into(0, body, dancing), body)
        self.assertEqual((report["bone hand"], report["shape body lift"]), ("0.5000 1.0000 0.0000", "0.0000"))

    def test_asked_to_stand_while_she_stands_she_goes_on(self):
        self.assertEqual(self.after("wait 0.3\npress 0\nwait 0.1\n")["moment"], "0.4000 of 1.0000 s, round 1")

    def test_the_keys_reach_her_in_the_real_window(self):
        """0x30 to 0x32 are the numbers Windows documents for the keys 0 to 2."""
        for script, wanted in (("send 0x31\n", "first dance"), ("send 0x32\n", "second dance"), ("send 0x31\nsend 0x30\n", "stand")):
            with self.subTest(script=script):
                self.run_viewer(f"resize 640 480\n{script}report now.txt\n", "--window", character=dancer())
                self.assertEqual(self.report("now.txt")["clip"], wanted)

    def test_who_has_no_such_clip_goes_on_as_they_are(self):
        body = dancer(clips=[])
        self.assertNotIn("clip", self.after("press 1\nwait 1\npress 0\n", body))
        self.assertEqual(self.report("now.txt")["bone hand"], "0.5000 0.0000 0.0000")


class OnAndOn(Clips):
    def test_a_dance_goes_round_and_says_where_it_is(self):
        begun = self.into(1, before="wait 1\n")
        for seconds, moment, height in ((0.15, "0.1500 of 0.4000 s, round 1", 0.2), (0.55, "0.1500 of 0.4000 s, round 2", 0.2),
                                        (4.1, "0.1000 of 0.4000 s, round 11", 0.1), (400.2, "0.2000 of 0.4000 s, round 1001", 0.3)):
            with self.subTest(seconds=seconds):
                report = self.after(f"{begun}wait {seconds}\n")
                self.assertEqual(report["moment"], moment)
                self.assert_place([float(x) for x in report["bone hip"].split()], (0, height, 0))

    def test_it_is_as_long_as_the_clip_says_not_as_it_has_frames(self):
        """The game's clips have a frame more than they need: that one is never reached."""
        body = dancer(clips=[clip("stand", STAND, [track(POSITION, 0, *heights(0, 0.1, 0.3, 0, 9))], 5, length=0.3)])
        self.assertEqual(self.after("wait 0.35\n", body)["moment"], "0.0500 of 0.3000 s, round 2")
        self.assert_place(self.place("wait 0.2999\n", body=body), (0, 0, 0), delta=0.001)

    def test_round_the_end_there_is_no_jump(self):
        begun = self.into(1)
        places = [self.place(f"{begun}wait {0.4 + step / 1000}\n") for step in range(-4, 5)]
        for before, after in zip(places, places[1:]):
            self.assertLess(abs(after[1] - before[1]), 0.0012)

    def test_it_is_the_same_whatever_the_rate_of_pictures(self):
        """The same stretch of time in one wait, as 30 pictures a second, as 144, and unevenly."""
        alike = set()
        for waits in ([1234567], [33333] * 37 + [1246], [6944] * 177 + [5479], [1, 500000, 16667, 17, 700000, 17882]):
            self.assertEqual(sum(waits), 1234567)
            report = self.after("press 1\n" + "".join(f"wait {wait / 1e6:.6f}\npicture seen.png\n" for wait in waits))
            alike.add((report["moment"], report["bone hip"], (self.folder / "seen.png").read_bytes()))
        self.assertEqual(len(alike), 1)


class HerFace(Clips):
    """A plate before her that a shape lifts by 0.4 m; the clip has a tenth, then all, then more than all, then less than none of it.

    The game holds shapes between none and all of them (its own player settings have legacyClampBlendShapeWeights on), though its clips
    are keyed beyond: an eye that shuts has its opening keyed below 0."""

    def dancer(self):
        plate = part("face", *box((-0.1, 0.8, 0), (0.1, 1, 0.1)))
        still = part("still", *box((0.3, 0.8, 0), (0.5, 1, 0.1)), sections=[(0, 36, 1)])
        lift = shape("lift", [(v, (0, 0.4, 0)) for v in range(24)], 1)
        return character(textures=[plain(*RED, 255), plain(0, 0, 255, 255)], materials=[material(0), material(1)], parts=[still, plate],
                         shapes=[lift], clips=[clip("stand", STAND, [track(SHAPE, 0, (0.1,), (1,), (1.4,), (-0.5,), (0.1,))], 5, rate=1)])

    def test_it_moves_as_keyed_and_is_seen_to(self):
        for seconds, share in ((0, 0.1), (0.5, 0.55), (1, 1), (2, 1), (2.5, 0.45), (3, 0)):
            with self.subTest(seconds=seconds):
                report = self.after(f"wait {seconds}\npicture face.png\n", self.dancer())
                low = 0.8 + 0.4 * share
                self.assertEqual(report["shape face lift"], f"{share:.4f}")
                self.assertEqual(report["part face fills"], f"-0.1000 {low:.4f} 0.0000 to 0.1000 {low + 0.2:.4f} 0.1000")
                self.assertEqual(report["part still fills"], "0.3000 0.8000 0.0000 to 0.5000 1.0000 0.1000")
                seen = self.picture("face.png")
                _, top, _, bottom = seen.box_of(lambda *colour: colour == RED)
                # A metre is 90.7 pixels of 240 here, and 0.8 m above the ground is in the middle.
                self.assertAlmostEqual((top + bottom) / 2, 120 - (low + 0.1 - 0.8) * 92, delta=3)
                _, top, _, bottom = seen.box_of(lambda *colour: colour == (0, 0, 255))
                self.assertAlmostEqual((top + bottom) / 2, 120 - 0.1 * 92, delta=3)


if __name__ == "__main__":
    unittest.main()
