"""Changing somebody's outfit while they go on with what they do, with made-up characters who have a file for each outfit."""

import math
import pathlib
import random
import struct
import subprocess
import unittest
from unittest import mock

import made_up
import test_driving
import test_gaze
import test_playing
import test_time
from hidden_run import VIEWER, HiddenRun
from made_up import (DANCE, MOOD, NO_BONE, OTHER, POSITION, ROTATION, SEEN, SHAPE, STAND, TURN, body, bone, box, character, clip, cloth, joint, material, part, plain,
                     point, sealed, shape, sway, track, with_tracks, worn)

RED, BLUE = (255, 0, 0), (0, 0, 255)
SAME = ("clip", "moment", "passing into it", "facing", "place", "driven", "marks on the ground", "looks at the camera", "expression")


def lists_of(make):
    """What a test makes up somebody of, before it is a file."""
    with mock.patch.dict(make.__globals__, character=lambda **lists: lists):
        return make()


def dressed(make, *others):
    """Somebody, and the same in another outfit: it is blue, and has a sash that the default outfit has not and no clip knows of. Or in several,
    each with its name, its colour and how many sashes it has."""
    lists = lists_of(make)
    default = character(**{**lists, "textures": [plain(*RED, 255)]})
    count = len(lists["bones"])
    same = [range(len(lists.get("shapes", ()))), range(len(lists["clips"]))]
    who = [default]
    for name, colour, sashes in others or [("Blue", BLUE, 1)]:
        bones = [bone(f"sash {i}" if i else "sash", 0, (0, 0.2 + 0.1 * i, 0.1)) for i in range(sashes)]
        parts = [part(f"sash {i}" if i else "sash", *box((-0.05, -0.05, -0.05), (0.05, 0.05, 0.05)), joints=[joint(count + i)]) for i in range(sashes)]
        who.append(character(**{**lists, "textures": [plain(*colour, 255)], "bones": [*lists["bones"], *bones], "parts": [*lists["parts"], *parts],
                                "clips": [worn(one) for one in lists["clips"]]},
                             outfit=name, over=(default, [[*range(count), *[-1] * sashes], [-1], *same])))
    return who


def of_two_boxes(hidden=()):
    """Her default outfit has a hat, and in the other she has a bag: each on a bone that the other has not. Her hand is another bone in each by its
    number. In her dance her hand and her bag go up and down. The default outfit's hides the parts there of these numbers."""
    small = box((-0.1, -0.1, -0.1), (0.1, 0.1, 0.1))
    hip, hat, hand = bone("hip", -1, (0, 0.5, 0)), bone("hat", 0, (0, 0.6, 0)), bone("hand", 0, (0.5, 0, 0))
    up = [track(POSITION, 2, (0.5, 0, 0), (0.5, 0.4, 0), (0.5, 0, 0)), track(SHAPE, 1, (0,), (1,), (0,))]
    clips = [clip("stand", STAND, [], 2), clip("dance", DANCE, [*up, *(track(SEEN, number, (0,)) for number in hidden)], 3)]
    grin = shape("grin", [(0, (0, 0.1, 0))], 1)
    default = character(bones=[hip, hat, hand], textures=[plain(*RED, 255)], shapes=[shape("tilt", [(0, (0, 0.1, 0))], 0), grin],
                        parts=[part("hat", *small, joints=[joint(1)]), part("hand", *small, joints=[joint(2)])], clips=clips)
    blue = character(bones=[hip, hand, bone("bag", 0, (-0.5, 0, 0))], textures=[plain(*RED, 255), plain(*BLUE, 255)][1:], materials=[material(1)],
                     shapes=[grin], parts=[part("bag", *small, joints=[joint(2)]), part("hand", *small, joints=[joint(1)])],
                     clips=[worn(clips[0]), worn(clips[1], track(POSITION, 2, (-0.5, 0, 0), (-0.5, 0.2, 0), (-0.5, 0, 0)))],
                     outfit="Blue", over=(default, [[0, 2, -1], [0, -1], [1], [0, 1]]))
    return default, blue


def with_a_longer_wave(*more_in_default):
    """She has a clip in which her hand goes up and down again, round and round: in the default outfit within 0.4 s, and in Blue by a clip of its own, within 0.6 s and higher. Besides, the
    default outfit's turns the bones of these numbers."""
    bones, parts = [bone("hip", -1, (0, 0.5, 0)), bone("hand", 0, (0.5, 0, 0))], [part("glove", *box((-0.1, -0.1, -0.1), (0.1, 0.1, 0.1)), joints=[joint(1)])]

    def wave(high, frames, *more):
        up = [(0.5, high * (1 - abs(1 - 2 * i / (frames - 1))), 0) for i in range(frames)]
        return clip("wave", OTHER, [track(POSITION, 1, *up), *more], frames)
    stand = clip("stand", STAND, [], 2)
    default = character(bones=bones, parts=parts, clips=[stand, wave(0.4, 5, *[track(ROTATION, number, *map(turn, range(5))) for number in more_in_default])])
    return default, character(bones=bones, parts=parts, clips=[worn(stand), wave(0.6, 7)], textures=[], outfit="Blue", over=(default, [[0, 1], [0], [], [0, 1]]))


def with_a_nod_of_its_own():
    """Only in her other outfit she has a clip in which she nods."""
    parts, stand = [part("body", *box((-0.1, -0.1, -0.1), (0.1, 0.1, 0.1)), joints=[joint(0)])], clip("stand", STAND, [], 2)
    default = character(parts=parts, clips=[stand])
    return default, character(parts=parts, clips=[worn(stand), clip("nod", OTHER, [track(POSITION, 0, (0, 0, 0), (0, 0.4, 0), (0, 0, 0))], 3)], textures=[], outfit="Blue",
                              over=(default, [[0], [0], [], [0, -1]]))


def turn(degrees):
    half = math.radians(degrees) / 2
    return (0, 0, math.sin(half), math.cos(half))


def with_pendants():
    """In both outfits a pendant hangs from her, and in the other one a second, which is upside down as she was built. She stands for long; in her dance
    she goes to and fro within a second."""
    small, long = box((-0.02, -0.02, -0.02), (0.02, 0.02, 0.02)), 0.3
    end = (0, -long, 0)
    bones = [bone("hip", -1, (0, 0.5, 0)), bone("strap", 0, (0, 1, 0)), bone("bell", 1, end)]
    clips = [clip("stand", STAND, [], 2, rate=0.05),
             clip("dance", DANCE, [track(POSITION, 0, *[(0.3 * math.sin(i * math.pi / 5), 0.5, 0) for i in range(11)])], 11)]
    hangs = {"weight": 1}
    swings = cloth("pendant", [point(1, to_pose=0), point(1, 0, end, to_pose=0)], **hangs)
    default = character(bones=bones, parts=[part("bell", *small, joints=[joint(2)])], clips=clips, cloths=[swings])
    other = character(textures=[], bones=[*bones, bone("second strap", 0, (0.2, 1, 0), turn(170)), bone("second bell", 3, end)],
                      parts=[part("bell", *small, joints=[joint(2)]), part("second bell", *small, joints=[joint(4)])], clips=[worn(c) for c in clips],
                      cloths=[cloth("second", [point(3, to_pose=0), point(3, 0, end, to_pose=0)], **hangs), swings],
                      outfit="Blue", over=(default, [[0, 1, 2, -1, -1], [0], [], [0, 1]]))
    return default, other


def with_rails():
    """In her outfit Blue two pendants hang from her, each where a rail is in its way; as she stands, to the left of it. The first rail is on her arm. Each of two moods begins by taking
    the first pendant into it, a little to one side: the one to the left and the other to the right. Then it lets go of it, so that it is pressed out there, and her arm follows by
    5 cm, which is further than the mood had taken it. As the mood ends it takes it further to that side. The second pendant is touched only as the mood to the right begins: that
    takes it to the right of its rail. Her dance leaves both where they are. From each clip to the next her hand goes half a metre, so that every passage takes as long as any does,
    whichever outfit she wears."""
    end, small, hand = (0, -0.3, 0), box((-0.02, -0.02, -0.02), (0.02, 0.02, 0.02)), lambda up: track(POSITION, 1, (0.6, 0.5 * up, 0))
    into, out, over = (30, 5, 5, 5, 5, 5), (60, 60, 60, 40, 20, 0), (30, 20, 20, 20, 20, 20)
    clips, held = [clip("stand", STAND, [hand(0)], 2), clip("dance", DANCE, [hand(1)], 2)], [[track(ROTATION, strap, turn(-30)) for strap in (3, 5)], []]

    def taken(strap, side, angles):
        return track(ROTATION, strap, *[turn(side * angle) for angle in angles])
    for name, side in (("left", -1), ("right", 1)):
        follows = track(POSITION, 2, *[(side * far, 0.75, 0) for far in (0, 0.02, 0.05, 0.05, 0.02, 0)])
        clips += [clip(f"{name}, start", MOOD, [hand(1)], 6, goes_round=0, then=len(clips) + 1), clip(f"{name}, loop", OTHER, [hand(0), follows], 6, rate=2.5, then=len(clips) + 2),
                  clip(f"{name}, end", OTHER, [hand(1)], 6, goes_round=0)]
        held += [[taken(3, side, into), *[taken(5, 1, over)] * (side > 0)], [], [taken(3, side, out)]]
    bones = [bone("hip", -1, (0, 0.5, 0)), bone("hand", 0, (0.6, 0, 0)), bone("arm", 0, (0, 0.75, 0))]
    parts = [part("glove", *small, joints=[joint(1)])]
    default = character(bones=bones, parts=parts, clips=clips)

    def pendant(strap, on, x, y):
        return cloth(f"pendant {strap}", [point(strap), point(strap, 0, end)], [body(on, (x, y, -0.3), 0.1, (x, y, 0.3), 0.1)], weight=1)
    blue = character(textures=[], bones=[*bones, bone("strap", 0, (0, 1, 0)), bone("bell", 3, end), bone("second strap", 0, (-0.6, 1, 0)), bone("second bell", 5, end)],
                     parts=[*parts, part("bell", *small, joints=[joint(4)]), part("second bell", *small, joints=[joint(6)])],
                     clips=[worn(one, *keys) for one, keys in zip(clips, held)], cloths=[pendant(3, 2, -0.01, 0), pendant(5, 0, -0.61, 0.75)],
                     outfit="Blue", over=(default, [[0, 1, 2, -1, -1, -1, -1], [0], [], range(len(clips))]))
    return default, blue


def with_a_tie():
    """She can be driven and has two dances. On her hips are a tie, which her outfit Blue lacks and Green has again, a ring that both have, and an apron that
    only Green has, with a tassel that swings from its end and sways by itself. Each clip keys the tie and the apron in a way of its own; the ring is keyed in the dances,
    and swings in all other clips; as she stands its weight draws it down from where the clip holds it."""
    small, tip = box((-0.02, -0.02, -0.02), (0.02, 0.02, 0.02)), (0, -0.3, 0)
    lists = lists_of(test_driving.walker)
    first = len(lists["bones"])
    clips = [*lists["clips"], clip("other dance", DANCE, [track(POSITION, 1, (0, 0.8, 0), (0, 0.9, 0), (0, 0.8, 0))], 3)]

    def keys(number, which):
        """How that bone turns in the clip of that number: about another angle in each, there and back."""
        middle, far = (-1) ** which * 30 * (number % 4 - 1.5), 8 + number
        return lambda frames: track(ROTATION, first + which, *[turn(middle + far * math.sin(math.tau * i / (frames - 1))) for i in range(frames)])
    clips = [with_tracks(one, lambda frames, n=n: [keys(n, 0)(frames), *[keys(n, 1)(frames)] * (n in (7, 9)),
                                                          *[track(ROTATION, first + 1, turn(60))] * (n == 0)]) for n, one in enumerate(clips)]
    aprons = [with_tracks(worn(one), lambda frames, n=n: [keys(n, 2)(frames)]) for n, one in enumerate(clips)]

    def of(names, clips, **more):
        """With these on her hips, each with an end by which it is found."""
        bones = [bone(name, 1, (0.1 * i, 0.3, 0)) for i, name in enumerate(names)] + [bone(f"end of the {name}", first + i, tip) for i, name in enumerate(names)]
        hanging = [(first + 1, ())] * ("ring" in names) + [(first + 5, [sway(0, 1.7, (-10, 10))])] * ("apron" in names)
        swings = [cloth(f"swinging {i}", [point(i), point(i, 0, tip)], weight=1, sways=sways) for i, sways in hanging]
        return character(**{**lists, "bones": [*lists["bones"], *bones], "clips": clips, "cloths": swings,
                            "parts": [*lists["parts"], *(part(name, *small, joints=[joint(first + i)]) for i, name in enumerate(names))], **more})
    default, shapes = of(["tie", "ring"], clips), range(len(lists["shapes"]))
    same = [[0], shapes, range(len(clips))]
    blue = of([], [worn(one) for one in clips], textures=[], outfit="Blue", over=(default, [range(first), *same]))
    green = of(["tie", "ring", "apron"], aprons, textures=[], outfit="Green", over=(default, [[*range(first + 2), -1, first + 2, first + 3, -1], *same]))
    return default, {"Blue": blue, "Green": green}


def with_a_rail_in_one(loose):
    """She can be driven. In both outfits a pendant hangs from her hips, and in the default one alone a rail is in its way, so that it hangs to one side. All clips but the one of this
    number key it."""
    small, tip = box((-0.02, -0.02, -0.02), (0.02, 0.02, 0.02)), (0, -0.3, 0)
    lists = lists_of(test_driving.walker)
    strap = len(lists["bones"])
    clips = [one if n == loose else with_tracks(one, lambda frames: [track(ROTATION, strap, *[turn(5 * math.sin(math.tau * i / (frames - 1))) for i in range(frames)])])
             for n, one in enumerate(lists["clips"])]
    lists.update(bones=[*lists["bones"], bone("strap", 1, (0, 0.5, 0.5)), bone("bell", strap, tip)], parts=[*lists["parts"], part("bell", *small, joints=[joint(strap + 1)])])

    def of(rails, clips, **more):
        return character(**{**lists, "clips": clips, "cloths": [cloth("pendant", [point(strap), point(strap, 0, tip)], rails, weight=1)], **more})
    default = of([body(1, (-0.03, 0.25, 0.2), 0.1, (-0.03, 0.25, 0.8), 0.1)], clips)
    same = [range(len(lists["bones"])), [0], range(len(lists["shapes"])), range(len(clips))]
    return default, of([], [worn(one) for one in clips], textures=[], outfit="Blue", over=(default, same))


def with_a_dance_of_its_own():
    """She can be driven. In her other outfit she smiles less in her dance and as she walks, and is turned less. In both she leaps in the dance, so far up that it takes as long as it can to
    pass into it and out of it."""
    lists = lists_of(test_driving.walker)
    lists["clips"][7] = clip("dance", DANCE, [track(POSITION, 1, (0, 1.2, 0), (0, 1.3, 0), (0, 1.2, 0))], 3)

    def much(clips, by):
        tracks = [track(SHAPE, 0, (by,)), track(ROTATION, 1, turn(60 * by))]
        return [with_tracks(one, lambda frames: tracks) if n in (4, 7) else one for n, one in enumerate(clips)]
    default = character(**{**lists, "clips": much(lists["clips"], 0.8)})
    same = [range(len(lists[what])) for what in ("bones", "textures", "shapes", "clips")]
    return default, character(**{**lists, "clips": much([worn(one) for one in lists["clips"]], 0.2), "textures": [], "outfit": "Blue", "over": (default, same)})


def with_a_bell_on_her_head():
    """She looks at the camera when she is asked to. Only in her other outfit a bell hangs from her head, in front of it."""
    lists = lists_of(test_gaze.somebody)
    default, first, tip = character(**lists), len(lists["bones"]), (0, -0.3, 0)
    bones = [*lists["bones"], bone("strap", 2, (0, 0, 0.5)), bone("bell", first, tip)]
    parts = [*lists["parts"], part("bell", *box((-0.02, -0.02, -0.02), (0.02, 0.02, 0.02)), joints=[joint(first + 1)])]
    return default, character(**{**lists, "bones": bones, "parts": parts, "clips": [worn(one) for one in lists["clips"]], "textures": [], "outfit": "Blue",
                                 "cloths": [cloth("bell", [point(first), point(first, 0, tip)], weight=1)], "over": (default, [[*range(first), -1, -1], [0], [], [0]])})


class Outfits(HiddenRun):
    def after(self, script, who, *options, **more):
        """Of somebody and their other outfit. The buttons are there."""
        done = self.run_viewer(f"resize 640 480\n{script}report now.txt\n", *options, **{"character": who[0], "outfits": {"Blue": who[1]}, "buttons": True, **more})
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return self.report("now.txt")

    @staticmethod
    def at(report, called):
        return [float(x) for x in report[f"bone {called}"].split()]

    def button(self, report):
        """What the button of the outfits says, and whether it is on; None if there is none."""
        says = report.get("button Outfit")
        return says and (says.split(": ")[0], says.split(", ")[-1])

    @staticmethod
    def middle_of_button(report):
        left, top, right, bottom = map(int, report["button Outfit"].split(": ")[1].split(",")[0].split())
        return f"{(left + right) // 2} {(top + bottom) // 2}"


class Changing(Outfits):
    def test_a_key_and_a_button_change_it_and_say_which_she_wears(self):
        two = of_two_boxes()
        before = self.after("", two)
        self.assertEqual((before["outfit"], self.button(before)), ("Default", ("Default", "off")))
        blue = self.after("press V\n", two)
        self.assertEqual((blue["outfit"], self.button(blue)), ("Blue", ("Blue", "on")))
        self.assertEqual(self.button(self.after("press V\npress V\n", two)), ("Default", "off"))
        self.assertEqual(self.after(f"click {self.middle_of_button(before)}\n", two)["outfit"], "Blue")

    def test_who_has_one_outfit_has_no_button_for_it(self):
        report = self.after("press V\n", of_two_boxes(), outfits={})
        self.assertEqual((report["outfit"], self.button(report)), ("Default", None))

    def test_all_that_is_seen_is_of_the_outfit_she_wears(self):
        two = of_two_boxes()
        self.after("press H\npicture default.png\npress V\npicture blue.png\nreport blue.txt\npress V\npicture again.png\n", two)
        default, blue, again = (self.picture(f"{name}.png") for name in ("default", "blue", "again"))
        is_red, is_blue = (lambda *c: c == RED), (lambda *c: c == BLUE)
        self.assertIsNone(default.box_of(is_blue))
        self.assertIsNone(blue.box_of(is_red))
        self.assertEqual(default.rows, again.rows)
        left, _, right, _ = blue.box_of(is_blue)
        self.assertGreater(right - left, 200, "bag and hand are over a metre from one end to the other")
        self.assertEqual(self.report("blue.txt")["shown parts"], "bag, hand")

    def test_the_graphics_card_has_all_outfits_before_one_is_worn(self):
        report = self.after("picture x.png\n", of_two_boxes())
        self.assertEqual(report["on the graphics card"], "Somebody, Somebody in Blue")

    def test_a_clip_moves_what_both_have_and_what_only_the_other_has(self):
        """The hand goes by the track in the default outfit's file, by whichever number it is there, and so does its shape. The bag goes by a track that only
        the file of the other outfit has, as nothing of the default outfit is on that bone: that is how Sunna's shoulders are."""
        two = of_two_boxes()
        for script, hand, bag in (("press V\npress 1\nwait 3.1\n", 0.9, 0.7), ("press 1\nwait 3.1\npress V\n", 0.9, 0.7), ("press V\nwait 3\n", 0.5, 0.5)):
            report = self.after(script + "press Space\n", two)
            seconds = float(report["moment"].split()[0])
            share = 1 - abs(seconds - 0.1) / 0.1 if report["clip"] == "dance" else 0
            self.assertAlmostEqual(self.at(report, "hand")[1], 0.5 + 0.4 * share, delta=0.001)
            self.assertAlmostEqual(self.at(report, "bag")[1], 0.5 + 0.2 * share, delta=0.001)
            self.assertAlmostEqual(float(report["shape hand grin"]), share, delta=0.01)

    def test_which_parts_a_clip_has_seen_each_outfit_says_of_its_own(self):
        """The first of her parts is another thing in each."""
        two = of_two_boxes(hidden=(0,))
        for script, seen in (("press 1\nwait 3.1\n", "hand"), ("press V\npress 1\nwait 3.1\n", "bag, hand"), ("press 1\nwait 3.1\npress 0\nwait 3\n", "hat, hand")):
            with self.subTest(script=script):
                self.assertEqual(self.after(script, two)["shown parts"], seen)


    def test_a_clip_that_an_outfit_has_instead_goes_by_its_own_length(self):
        """It goes round by itself, in whichever outfit it was picked; and what follows it does so in both."""
        who = with_a_longer_wave()
        pick = "press L\ntype wave\npress Enter\npress Escape\npress Escape\nwait 0.35\nwait 0.95\npress Space\n"
        for script, outfit, length, high in ((pick, "Default", 0.4, 0.4), (pick + "press V\n", "Blue", 0.6, 0.6), ("press V\n" + pick, "Blue", 0.6, 0.6)):
            with self.subTest(script=script):
                report = self.after(script, who)
                self.assertEqual((report["outfit"], report["clip"]), (outfit, "wave"))
                seconds = float(report["moment"].split()[0])
                self.assertAlmostEqual(self.at(report, "hand")[1], 0.5 + high * (1 - abs(1 - 2 * seconds / length)), delta=0.001)
        rounds = [self.after(f"{on}{pick}{then}", who)["moment"] for on, then in (("press V\n", ""), ("", "press V\n"))]
        self.assertEqual(*rounds)
        self.assertNotEqual(rounds[0], self.after(pick, who)["moment"])

    def test_a_clip_that_only_her_other_outfit_has_is_played_there(self):
        """In the default one she is in no clip then."""
        report = self.after("press V\npress L\ntype nod\npress Enter\npress Escape\npress Escape\nwait 0.15\nreport blue.txt\npress V\nwait 0.1\n", with_a_nod_of_its_own())
        self.assertEqual((self.report("blue.txt")["outfit"], self.report("blue.txt")["clip"]), ("Blue", "nod"))
        self.assertEqual((report["outfit"], report.get("clip")), ("Default", None))


class GoingOn(Outfits):
    """With the change she is just where, and as, she is without it: then, a moment later, and long after."""

    def assert_goes_on(self, make, script):
        who = dressed(make)
        for later in (0, 0.05, 0.4, 2.5):
            with self.subTest(script=script, later=later):
                without = self.after(f"{script}wait {later}\n" if later else script, who)
                changed = self.after(f"{script}press V\nwait {later}\n" if later else f"{script}press V\n", who)
                self.assertEqual((without["outfit"], changed["outfit"]), ("Default", "Blue"))
                self.assertEqual([changed.get(what) for what in SAME], [without.get(what) for what in SAME])
                for what, was in without.items():
                    if what.startswith(("bone ", "shape ", "camera")):
                        for a, b in zip(was.split(), changed[what].split()):
                            self.assertAlmostEqual(float(a), float(b), delta=0.0003, msg=what)

    def test_standing_and_in_a_dance(self):
        for script in ("wait 0.33\n", "press 1\nwait 1.23\n"):
            self.assert_goes_on(test_playing.actor, script)

    def test_while_one_clip_passes_into_the_next(self):
        self.assert_goes_on(test_playing.actor, "wait 0.3\npress 1\nwait 0.1\n")

    def test_in_a_mood_that_is_held_and_as_it_ends(self):
        self.assert_goes_on(test_playing.actor, "hold 3\nwait 1.7\n")
        self.assert_goes_on(test_playing.actor, "hold 3\nwait 1.7\nlet go\nwait 0.1\n")

    def test_a_key_still_holds_what_it_began(self):
        who = dressed(test_playing.actor)
        self.assertEqual(self.after("hold 3\nwait 1\npress V\nwait 5\n", who)["clip"], "glad, loop")
        self.assertEqual(self.after("hold 3\nwait 1\npress V\nwait 5\nlet go 3\nwait 3\n", who)["clip"], "stand")

    def test_with_an_expression_that_is_worn_comes_or_goes(self):
        for script in ("press R\nwait 1\n", "press R\nwait 0.07\n", "press R\nwait 1\npress R\nwait 0.07\n"):
            self.assert_goes_on(test_playing.actor, script)

    def test_while_she_looks_at_the_camera(self):
        for seconds in (0.2, 3):
            self.assert_goes_on(test_gaze.somebody, f"drag -100 0\npress G\nwait {seconds}\n")

    def test_while_she_is_driven(self):
        """As she sets off, on her way, as one clip is mixed into another, as another crossing cuts that short, as she turns back and as she stops."""
        for script in ("hold S\nwait 0.13\n", "hold S\nwait 1.5\n", "hold S\nhold D\nwait 1.55\nlet go D\nhold Ctrl\nwait 0.05\n",
                       "hold S\nwait 1.5\nhold Ctrl\nwait 0.03\nlet go Ctrl\nwait 0.03\n", "hold S\nwait 1.5\nlet go S\nhold W\nwait 0.2\n",
                       "press 1\nwait 0.35\nhold D\nwait 0.1\n", "hold S\nwait 1.5\nlet go S\nwait 0.2\n"):
            self.assert_goes_on(test_driving.walker, script)

    def test_driven_she_goes_on_by_the_crossings_of_the_outfit_she_puts_on(self):
        """Blue has one more before all the others, to turn left as she walks, which she does not do here: so each of them has another number there. She changes while one is chosen already,
        and not yet taken."""
        default, driving = test_driving.walker(), made_up.driving
        with mock.patch.object(made_up, "driving", lambda legs, clips, crossings: driving(legs, clips, [made_up.crossing(0, 0, 32, 1), *crossings])):
            lists = lists_of(test_driving.walker)
        same = [range(len(lists[what])) for what in ("bones", "textures", "shapes", "clips")]
        who = default, character(**{**lists, "clips": [worn(one) for one in lists["clips"]], "textures": [], "outfit": "Blue", "over": (default, same)})
        for script in ("hold S\nwait 0.2\n", "hold S\nwait 1.5\nlet go S\nwait 0.3\n", "hold S\nwait 1.5\nlet go S\nhold W\nwait 0.2\n"):
            with self.subTest(script=script):
                without, changed = (self.after(f"{script}{change}wait 0.6\n", who) for change in ("", "press V\n"))
                self.assertEqual((changed["outfit"], *map(changed.get, SAME)), ("Blue", *map(without.get, SAME)))

    def test_an_outfit_put_on_again_goes_on_from_now_and_not_from_when_it_was_taken_off(self):
        who = dressed(test_playing.actor)
        without = self.after("wait 1\npress 1\nwait 1.9\n", who)
        self.assertEqual(self.at(self.after("wait 1\npress V\npress 1\nwait 0.7\npress V\nwait 1.2\n", who), "hand"), self.at(without, "hand"))


class WhatTheOutfitLeftHasNot(Outfits):
    """In the midst of a passage it is, and goes on, as if the outfit had been worn all along."""

    TIE, RING, APRON, TASSEL = "bone end of the tie", "bone end of the ring", "bone end of the apron", "end of end of the apron"

    def ends(self, before, script, ends):
        """Where these are, seen from her hips, right after both and at four moments more. Default is worn first, and Green at last."""
        default, others = self.who
        film = "".join(f"report {i}.txt\nwait 0.04\n" for i in range(5))
        report = self.after(before + "wait 1\n" + script + film, (default, None), outfits=others)
        reports = [self.report(f"{i}.txt") for i in range(5)]
        return report["outfit"], [[float(a) - b for a, b in zip(r[end].split(), self.at(r, "hips"))] for r in reports for end in ends]

    PASSAGES = {"one clip to the next": "press 1\nwait 0.33\npress 2\nwait 0.05\n",
                "standing to a dance": "press 1\nwait 0.05\n",
                "a passage cut short": "press 1\nwait 0.33\npress 2\nwait 0.07\npress 1\nwait 0.05\n",
                "and again": "press 1\nwait 0.33\npress 2\nwait 0.07\npress 1\nwait 0.06\npress 2\nwait 0.05\n",
                "driving begins": "press 1\nwait 0.33\nhold S\nwait 0.05\n",
                "driving begins in a passage": "press 1\nwait 0.33\npress 2\nwait 0.07\nhold S\nwait 0.05\n",
                "a mixing cut short as she is driven": "hold S\nwait 1.5\nhold Ctrl\nwait 0.05\nlet go Ctrl\nwait 0.01\n",
                "and again as she is driven": "hold S\nwait 1.5\nhold Ctrl\nwait 0.05\nlet go Ctrl\nwait 0.05\nhold Shift\nwait 0.01\n",
                "a clip as she was driven": "hold S\nwait 1.33\nlet go S\npress 1\nwait 0.05\n",
                "a clip as one was mixed into another": "hold S\nwait 1.5\nhold Ctrl\nwait 0.05\npress 1\nwait 0.05\n",
                "a clip as a mixing was cut short": "hold S\nwait 1.5\nhold Ctrl\nwait 0.05\nlet go Ctrl\nwait 0.04\npress 1\nwait 0.05\n",
                "a clip as driving had just begun": "press 1\nwait 0.33\nhold S\nwait 0.08\npress 2\nwait 0.05\n",
                "driven, standing again within one wait, and a dance": "hold S\nwait 1.5\nlet go S\nwait 1.15\npress 1\nwait 0.05\n",
                "out of standing, while it still swings": "press 1\nwait 1\npress 0\nwait 0.3\npress 1\nwait 0.05\n",
                "twenty picks": "press 1\nwait 0.33\n" + "press 2\nwait 0.04\npress 1\nwait 0.02\n" * 9 + "press 2\nwait 0.04\npress 0\nwait 0.04\n",
                "picked and driven, over and over": "press 1\nwait 0.33\n" + "hold S\nwait 0.08\npress 2\nwait 0.05\nlet go S\npress 1\nwait 0.06\n" * 3}

    @classmethod
    def setUpClass(cls):
        cls.who = with_a_tie()

    def assert_as_all_along(self, changes_before, script, changes, *ends):
        there, all_along = self.ends(changes_before, script, ends)
        outfit, now = self.ends("", script + changes, ends)
        self.assertEqual(outfit, there)
        self.assertGreater(max(math.dist(a, b) for a, b in zip(all_along, all_along[len(ends):])), 0.01, "nothing moves")
        for a, b in zip(now, all_along):
            self.assertLess(math.dist(a, b), 0.0002)

    def test_all_of_it_is_where_it_would_be(self):
        """What is keyed, what swings or swung before the passage, and what sways by itself. The way to Green goes through Blue, which has neither tie nor ring, and none of the
        others has the apron with its tassel."""
        for name, script in self.PASSAGES.items():
            with self.subTest(name):
                self.assert_as_all_along("press V\npress V\n", script, "press V\npress V\n", self.TIE, self.RING, self.APRON, self.TASSEL)

    def test_at_whatever_moment_she_changes_nothing_is_flung(self):
        """A millisecond apart: just before, as and just after a passage ends, a clip goes round, driving has begun, a clip is mixed into the next, another cuts that short, and it is over.
        All is as if Green had been worn all along, also the tassel, which only that has, though a mixing throws the apron round within a tenth of a second."""
        default, others = self.who
        passage = round(1000 * float(self.after("wait 1\npress 1\n", (default, None), outfits=others)["passing into it"].split()[2]))
        later = (0, 8, 40)
        for name, script, first, last in (
                ("a passage ends", "press 1\n", passage - 4, passage + 9), ("into standing", "press 1\nwait 1\npress 0\n", 347, 358),
                ("a dance goes round", "press 1\n", passage + 197, passage + 208), ("driving has begun", "hold S\n", 295, 311),
                ("a mixing begins", "hold S\nwait 1.5\nhold Ctrl\n", 0, 12), ("a mixing is cut short", "hold S\nwait 1.5\nhold Ctrl\nwait 0.05\nlet go Ctrl\n", 0, 12),
                ("a mixing is over", "hold S\nwait 1.5\nhold Ctrl\n", 96, 116)):
            film = f"wait {first / 1000:.3f}\n" + "".join(f"report {i}.txt\nwait 0.001\n" for i in range(first, last + later[-1] + 1))
            self.after("press V\npress V\nwait 1\n" + script + film, (default, None), outfits=others)
            all_along = {i: self.report(f"{i}.txt") for i in range(first, last + later[-1] + 1)}
            for at in range(first, last + 1):
                changed = "press V\npress V\nreport 0.txt\nwait 0.008\nreport 8.txt\nwait 0.032\nreport 40.txt\n"
                self.after("wait 1\n" + script + f"wait {at / 1000:.3f}\n" + changed, (default, None), outfits=others)
                for after in later:
                    now, then = self.report(f"{after}.txt"), all_along[at + after]
                    self.assertEqual((now["outfit"], now["moment"]), ("Green", then["moment"]))
                    for what in (self.TIE, self.RING, self.APRON, self.TASSEL):
                        apart = math.dist(*([float(x) for x in there[what].split()] for there in (now, then)))
                        self.assertLess(apart, 0.0003, f"{what}, {name}, changed at {at} ms, {after} ms later")

    def test_all_the_way_round_it_is_where_it_was(self):
        for name, script in self.PASSAGES.items():
            with self.subTest(name):
                self.assert_as_all_along("", script, "press V\n" * 3, self.TIE, self.RING)


class AllGoAlong(Outfits):
    """All that she does she does in each of her outfits, and one of them is seen. So it makes no difference since when that is worn."""

    def reports(self, who, script):
        """Right after the script, and after two more waits."""
        default, others = who
        self.after(script + "report 0.txt\nwait 0.012\nreport 1.txt\nwait 0.2\nreport 2.txt\n", (default, None), outfits=others)
        return [self.report(f"{i}.txt") for i in range(3)]

    def assert_the_same(self, one, other):
        for was, now in zip(one, other):
            self.assertEqual([now.get(what) for what in ("outfit", *SAME)], [was.get(what) for what in ("outfit", *SAME)])
            for what, value in was.items():
                if what.startswith(("bone ", "shape ", "end of ")):
                    for a, b in zip(value.split(), now[what].split()):
                        self.assertAlmostEqual(float(a), float(b), delta=0.0002, msg=what)

    def both_ways(self, who, wishes, first=0, seen=1):
        """The outfit to be seen is put on at the end alone; or after each wish, until the next. All is asked while she wears the first one, as that decides how long a passage takes. For the
        same reason it is worn again before she has stood so long that she is no longer driven. Time passes in the same steps in both."""
        count = 1 + len(who[1])
        there, back = ("press V\n" * ((b - a) % count) for a, b in ((first, seen), (seen, first)))
        return [self.reports(who, "press V\n" * first + "wait 0.7\n" +
                             "".join(f"{keys}{on}wait {min(wait, 0.2)}\n{off}wait {max(wait - 0.2, 0):.3f}\n" for keys, wait in wishes) + there) for on, off in (("", ""), (there, back))]

    @staticmethod
    def asked(chance, wishes):
        """Up to a dozen wishes, and how long after each she is let be: a moment, or so long that nobody works out all of it."""
        return [(chance.choice(wishes), chance.choice((0.001, 0.02, 0.05, 0.1, 0.2, 0.3, 1.3, 2.7, 13))) for _ in range(chance.randint(2, 12))]

    def test_if_it_is_seen_from_every_wish_on_or_only_at_the_end(self):
        """Wishes at random."""
        drives = [f"hold {key}\n" for key in ("S", "W", "A", "Shift", "Ctrl")] + ["let go S\nlet go W\nlet go A\n", "let go Shift\nlet go Ctrl\n"]
        for who, wishes in (((with_a_tie(), ["press 1\n", "press 2\n", "press 0\n", *drives]),
                             ((lambda one, other: (one, {"Blue": other}))(*with_rails()), ["press 1\n", "press 0\n", "hold 3\n", "hold 4\n", "let go 3\nlet go 4\n"]))):
            for seed in range(24):
                chance = random.Random(seed)
                first, seen = chance.sample(range(1 + len(who[1])), 2)
                asked = self.asked(chance, wishes)
                with self.subTest(seed=seed, first=first, seen=seen, asked=asked):
                    self.assert_the_same(*self.both_ways(who, asked, first, seen))

    def test_what_both_have_and_hangs_otherwise_in_the_outfit_she_puts_on(self):
        """A rail is in its way in the default outfit, and in the other none. She changes as it swings; as she passes from a clip in which it swings into one that keys it; as one such clip is
        mixed into another; and as she begins to be driven by a clip that keys it."""
        for loose, wishes in ((0, [("", 1)]), (7, [("press 1\n", 1), ("press 0\n", 0.08)]), (0, [("", 1), ("hold S\n", 0.03)]), (7, [("press 1\n", 1), ("hold S\n", 0.08)])):
            with self.subTest(loose=loose, wishes=wishes):
                default, blue = with_a_rail_in_one(loose)
                at_the_end, all_the_time = self.both_ways((default, {"Blue": blue}), wishes)
                before = self.after("wait 0.7\n" + "".join(f"{keys}wait {wait}\n" for keys, wait in wishes), (default, blue))
                self.assertGreater(math.dist(self.at(before, "bell"), self.at(at_the_end[0], "bell")), 0.02, "the rail makes no difference")
                self.assert_the_same(at_the_end, all_the_time)

    def test_what_a_clip_has_otherwise_in_the_outfit_she_puts_on(self):
        """She changes as she passes into such a clip, in the midst of it, as she passes out of it, as she begins to be driven after it, as she walks and as that is cut short."""
        default, blue = with_a_dance_of_its_own()
        for script in ("press 1\nwait 0.1\n", "press 1\nwait 0.2\n", "press 1\nwait 1\n", "press 1\nwait 1\npress 0\nwait 0.08\n", "press 1\nwait 1\nhold S\nwait 0.08\n",
                       "hold S\nwait 1.5\nhold Ctrl\nwait 0.05\n", "hold S\nwait 1.5\nhold Ctrl\nwait 0.05\nlet go Ctrl\nwait 0.02\n"):
            with self.subTest(script=script):
                before, all_along, changed = (self.reports((default, {"Blue": blue}), keys) for keys in (script, "press V\n" + script, script + "press V\n"))
                for what, far in (("shape body smile", 0.05), ("bone thigh 0.1", 0.004)):
                    self.assertGreater(math.dist(*([float(x) for x in films[0][what].split()] for films in (before, all_along))), far, f"{what} is alike in both")
                self.assert_the_same(all_along, changed)

    def test_asked_to_go_in_a_clip_that_turns_her_otherwise_there_she_comes_round_to_the_way_she_is_seen_to_face(self):
        """In her default outfit the dance has turned her by 40 degrees, in the other by 10. She changes as she is asked: there she is still turned as the dance has her, and nothing jumps."""
        lists = lists_of(test_driving.walker)

        def turned(clips, by):
            key = (0, math.sin(math.radians(by) / 2), 0, math.cos(math.radians(by) / 2))
            return [with_tracks(one, lambda frames: [track(ROTATION, 0, key), track(TURN, 0, key)]) if n == 7 else one for n, one in enumerate(clips)]
        default, same = character(**{**lists, "clips": turned(lists["clips"], 40)}), [range(len(lists[what])) for what in ("bones", "textures", "shapes", "clips")]
        who = default, character(**{**lists, "clips": turned([worn(one) for one in lists["clips"]], 10), "textures": [], "outfit": "Blue", "over": (default, same)})
        default_dances, dances = (self.after("press 1\nwait 1\n" + change, who) for change in ("", "press V\n"))
        self.after("press 1\nwait 1\nhold S\npress V\n" + "".join(f"report {i}.txt\nwait 0.008\n" for i in range(13)), who)
        film = [self.report(f"{i}.txt") for i in range(13)]
        self.assertEqual((film[0]["outfit"], film[0]["driven"], film[0]["facing"]), ("Blue", "yes", "40.0 degrees"))
        thighs = [self.at(report, "thigh 0.1") for report in (default_dances, dances, *film)]
        self.assertGreater(math.dist(*thighs[:2]), 0.05, "the dance turns her as far in both")
        self.assertLess(math.dist(*thighs[1:3]), 0.0002)
        self.assertLess(max(map(math.dist, thighs[2:], thighs[3:])), 0.02)

    def test_what_hangs_on_her_head_feels_it_turn_to_the_camera_in_an_outfit_that_is_not_worn(self):
        default, blue = with_a_bell_on_her_head()
        for turning in ("wait 0.25\n", "wait 0.6\n", "wait 1\npress G\nwait 0.2\n"):
            script = "wait 1\ndrag -100 0\npress G\n" + turning
            with self.subTest(turning):
                all_along, at_the_end = (self.reports((default, {"Blue": blue}), way) for way in ("press V\n" + script, script + "press V\n"))
                self.assertGreater(math.dist(self.at(all_along[0], "bell"), self.at(all_along[2], "bell")), 0.005, "it does not swing")
                self.assert_the_same(all_along, at_the_end)


class WhatSwings(Outfits):
    def film(self, script, seconds, who, *options, outfit=None):
        names = range(round(seconds * 100) + 1)
        self.after(script + "".join(f"report {i}.txt\nwait 0.01\n" for i in names), who, *options)
        self.assertEqual(self.report("now.txt")["outfit"], outfit or ("Blue" if "press V" in script else "Default"))
        return [self.report(f"{i}.txt") for i in names]

    def test_what_both_have_swings_on_as_it_did(self):
        who = with_pendants()
        without, changed = self.film("press 1\nwait 1.37\n", 1, who), self.film("press 1\nwait 1.37\npress V\n", 1, who)
        self.assertGreater(max(math.dist(self.at(a, "bell"), self.at(b, "bell")) for a, b in zip(without, without[20:])), 0.1, "it does not swing")
        for a, b in zip(without, changed):
            self.assertLess(math.dist(self.at(a, "bell"), self.at(b, "bell")), 0.0002)

    def test_what_swings_in_one_outfit_alone_does_not_go_by_the_other(self):
        """In both a strap hangs from her, and in the default one a tag from that. Her dance moves the tag, and so the strap is keyed there, but in Blue it swings."""
        small, tip = box((-0.02, -0.02, -0.02), (0.02, 0.02, 0.02)), (0, -0.3, 0)
        bones = [bone("hip", -1, (0, 0.5, 0)), bone("strap", 0, (0, 1, 0)), bone("tag", 1, tip)]
        to_and_fro = track(POSITION, 0, *[(0.3 * math.sin(i * math.pi / 5), 0.5, 0) for i in range(11)])
        clips = [clip("stand", STAND, [], 2), clip("dance", DANCE, [to_and_fro, track(ROTATION, 2, *[turn(i) for i in range(11)])], 11)]
        swings = cloth("strap", [point(1, to_pose=0), point(1, 0, tip, to_pose=0)], weight=1)
        default = character(bones=bones, parts=[part("tag", *small, joints=[joint(2)])], clips=clips, cloths=[swings])
        who = default, character(textures=[], bones=bones[:2], parts=[part("strap", *small, joints=[joint(1)])], clips=[worn(one) for one in clips], cloths=[swings],
                                 outfit="Blue", over=(default, [[0, 1], [0], [], [0, 1]]))
        self.assertEqual([self.after(f"press 1\nwait 1\n{change}", who)["swings"] for change in ("", "press V\n")], ["", "strap"])
        for a, b in zip(self.film("press V\npress 1\nwait 1.37\n", 0.5, who), self.film("press 1\nwait 1.37\npress V\n", 0.5, who)):
            self.assertLess(math.dist(*([float(x) for x in there["end of strap"].split()] for there in (a, b))), 0.0002)

    def test_what_she_puts_on_has_swung_along(self):
        """She stands: it is at rest from the first, and as she was built it points up. She dances: it is where it would be had she worn it from the first."""
        who = with_pendants()
        for report in self.film("wait 1\npress V\n", 1, who):
            self.assertLess(math.dist(self.at(report, "second bell"), (0.2, 1.2, 0)), 0.002)
        for a, b in zip(self.film("press V\npress 1\nwait 1.37\n", 1, who), self.film("press 1\nwait 1.37\npress V\n", 1, who)):
            self.assertLess(math.dist(self.at(a, "second bell"), self.at(b, "second bell")), 0.0002)

    def test_nothing_flies_off_as_the_viewer_opens_in_an_outfit(self):
        """It opens in the one that was worn last. Nor if she is changed in the very first moment, which has none before it that tells how fast she goes."""
        who = with_rails()
        self.after("press V\n", who, "--choices", "kept.txt")
        for script, *options in (("", "--choices", "kept.txt"), ("press V\n",), ("wait 0.003\npress V\n",)):
            with self.subTest(script=script, options=options):
                for report in self.film(script, 0.5, who, *options, outfit="Blue"):
                    for bell, x in (("bell", 0), ("second bell", -0.6)):
                        self.assertLess(math.dist(self.at(report, bell), (x - 0.1455, 1.2376, 0)), 0.002, bell)

    def test_what_she_puts_on_hangs_on_the_side_to_which_the_last_clip_took_it(self):
        """As if she had worn it all along: in the midst of a mood; as that ends, when it sets out from where it hung; after the other mood, which had taken it to the
        other side; and in a dance that comes after the mood and does not touch it. What the mood does not touch is where the one before had taken it."""
        who = with_rails()
        for key, other, side in (("3", "4", -1), ("4", "3", 1)):
            mood = f"hold {key}\nwait 2.3\n"
            for clip, asked in (("loop", mood), ("end", f"{mood}let go {key}\nwait 0.95\n"), ("loop", f"hold {other}\nwait 2\nlet go {other}\n{mood}"),
                                ("dance", f"{mood}press 1\nwait 2\n")):
                with self.subTest(asked=asked):
                    all_along, changed = self.film("press V\nwait 1\n" + asked, 0.25, who), self.film("wait 1\n" + asked + "press V\n", 0.25, who)
                    self.assertEqual((all_along[0]["clip"].split(", ")[-1], "passing into it" in all_along[0]), (clip, clip == "end"))
                    self.assertGreater(side * self.at(all_along[0], "bell")[0], 0.09)
                    self.assertGreater((1 if "hold 4" in asked else -1) * (self.at(all_along[0], "second bell")[0] + 0.6), 0.09)
                    for a, b in zip(all_along, changed):
                        self.assertEqual(a["moment"], b["moment"])
                        for bell in ("bell", "second bell"):
                            self.assertLess(math.dist(self.at(a, bell), self.at(b, bell)), 0.0002, bell)


class Remembered(Outfits):
    def test_the_viewer_starts_with_the_outfit_that_was_worn_last(self):
        who = of_two_boxes()
        self.after("press V\n", who, "--choices", "kept.txt")
        again = self.after("", who, "--choices", "kept.txt")
        self.assertEqual((again["outfit"], self.button(again)), ("Blue", ("Blue", "on")))
        self.assertNotIn("card", again)
        self.after("press V\n", who, "--choices", "kept.txt")
        self.assertEqual(self.after("", who, "--choices", "kept.txt")["outfit"], "Default")

    def test_one_that_is_gone_is_told_and_she_wears_the_one_that_is_there(self):
        who = of_two_boxes()
        self.after("press V\n", who, "--choices", "kept.txt")
        without = self.after("press 1\n", who, "--choices", "kept.txt", outfits={})
        self.assertEqual((without["outfit"], without["clip"]), ("Default", "dance"))
        for word in ("Blue", "not there any more", "Default", "README.md"):
            self.assertIn(word, without["card"])
        self.assertEqual(self.after("", who, "--choices", "kept.txt")["outfit"], "Blue", "it is back, and so is the choice")

    def test_a_damaged_one_is_told_and_passed_over(self):
        who = of_two_boxes()
        self.after("press V\n", who, "--choices", "kept.txt")
        for options in ((), ("--choices", "kept.txt")):
            report = self.after("press V\n", who, *options, outfits={"Blue": who[1][:-1]})
            self.assertEqual((report["game data"], report["outfit"], self.button(report)), ("found", "Default", None))
            for word in ("somebody.Blue.outfit", "cut off", "Default"):
                self.assertIn(word, report["card"])
        report = self.after("press V\n", who, outfits={"Blue": who[1], "Azure": who[1][:-1], "Torn-Dress": b""})
        self.assertEqual(report["outfit"], "Blue", "the others are there all the same")
        self.assertIn("Torn Dress", report["card"])


    def test_one_too_many_or_with_too_long_a_name_is_told_and_the_others_are_there(self):
        """There is room for eight besides the default outfit, and for a path of 259 letters."""
        who = of_two_boxes()
        eight = {f"Dress-{i}": who[1] for i in range(8)}
        self.assertNotIn("card", self.after("press V\n", who, outfits=eight))
        report = self.after("press V\n", who, outfits={**eight, "Dress-8": who[1], "Dress-9": who[1]})
        self.assertEqual(report["outfit"], "Blue")
        for word in ("somebody.Dress-8.outfit", "somebody.Dress-9.outfit", "8 outfits", "Default"):
            self.assertIn(word, report["card"])
        self.assertNotIn("Dress-7", report["card"])
        characters = self.folder / "with data" / "characters"
        long = f"somebody.{'x' * (259 - len(str(characters)) - len('/somebody..outfit'))}{{}}.outfit"
        for more, there in (("", True), ("x", False)):
            name = long.format(more)
            self.do("wait 0\n", character=who[0])
            pathlib.Path(f"\\\\?\\{characters / name}").write_bytes(who[1])
            (self.folder / "script.txt").write_text("resize 640 480\npress V\nreport now.txt\n", encoding="utf-8")
            subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--assets", self.folder / "with data"], cwd=self.folder, check=True, timeout=60)
            report = self.report("now.txt")
            self.assertEqual((report["outfit"], "card" in report), ("Blue", False) if there else ("Default", True))
            if not there:
                self.assertIn(name, report["card"])
                self.assertIn("too long", report["card"])
            pathlib.Path(f"\\\\?\\{characters / name}").unlink()


class ThatDoNotGoTogether(Outfits):
    def told(self, body, who):
        report = self.after("press V\n", who, outfits={"Blue": body})
        self.assertEqual(report["outfit"], "Default")
        return report["card"]

    def test_an_outfit_of_another_file_is_refused(self):
        who = of_two_boxes()
        self.assertIn("not made together", self.told(dressed(test_playing.actor)[1], who))
        self.assertIn("not made together", self.told(who[0], who))
        done = self.after("", (who[1], who[1]), outfits={})
        self.assertIn("that of an outfit", done["told"])

    def test_what_it_says_of_the_default_outfit_has_to_be_so(self):
        who = of_two_boxes()
        first = made_up.HEAD.size + 64 + 64 + 32
        for number, value in ((0, 3), (0, -2), (1, 0), (3, 1), (5, 2), (6, 1), (6, 2)):
            with self.subTest(number=number, value=value):
                body = bytearray(who[1][made_up.HEAD.size:])
                struct.pack_into("<i", body, first - made_up.HEAD.size + 4 * number, value)
                self.told(sealed(bytes(body)), who)

    def test_a_clip_of_another_length_has_to_have_all_that_the_default_one_moves(self):
        """What it borrowed would have keys for the frames of the other."""
        who = with_a_longer_wave(0)
        self.assertIn("clip wave", self.told(who[1], who))

    def test_one_in_which_she_is_driven_otherwise_is_refused(self):
        lists = lists_of(test_driving.walker)
        default = character(**lists)
        count = len(lists["bones"])
        other = character(**{**lists, "clips": [worn(c) for c in lists["clips"]], "driving": made_up.NOT_DRIVEN, "textures": []}, outfit="Blue",
                          over=(default, [range(count), [0], [0], range(len(lists["clips"]))]))
        self.assertIn("driven otherwise", self.told(other, (default, other)))

    def test_no_change_in_it_brings_the_viewer_down(self):
        random.seed(18)
        default, good = dressed(test_driving.walker)
        for _ in range(60):
            body = bytearray(good[made_up.HEAD.size:])
            for _ in range(random.choice((1, 3))):
                at = random.randrange(128, len(body) // 4) * 4 if random.random() < 0.5 else random.randrange(128, 128 + 32 + 4 * 24)
                struct.pack_into("<I", body, at // 4 * 4, random.choice((0, 1, 2, 7, 0x7FFFFFFF, 0xFFFFFFFF, 0x7FC00000, random.getrandbits(32))))
            self.after("press V\nhold S\nwait 0.5\npress V\npress V\npress 1\nwait 0.3\npress R\nwait 0.1\npicture x.png\n", (default, sealed(bytes(body))))


class OfOneOutfitAlone(Outfits):
    """A clip that the game has for the outfit Blue alone, in which her hand goes round and round: it can be picked in no other, but she is in it in all of them."""
    WAVE = "press L\ntype wave\npress Enter\npress Escape\npress Escape\nwait 0.35\nwait 0.6\n"

    @classmethod
    def setUpClass(cls):
        bones, parts = [bone("hip", -1, (0, 0.5, 0)), bone("hand", 0, (0.5, 0, 0))], [part("glove", *box((-0.1, -0.1, -0.1), (0.1, 0.1, 0.1)), joints=[joint(1)])]
        up, stand = [track(POSITION, 1, *[(0.5, 0.1 * i, 0) for i in (0, 1, 2, 1, 0)])], clip("stand", STAND, [], 2)
        default = character(bones=bones, parts=parts, clips=[stand, clip("wave", OTHER, up, 5, why="Wear Blue for it.")])
        cls.who = default, character(bones=bones, parts=parts, clips=[worn(stand), worn(clip("wave", OTHER, up, 5))], textures=[], outfit="Blue",
                                     over=(default, [[0, 1], [0], [], [0, 1]]))

    def test_it_is_picked_there_and_in_no_other_which_says_why(self):
        default, blue = self.after(self.WAVE, self.who), self.after("press V\n" + self.WAVE, self.who)
        self.assertEqual((default["outfit"], default["clip"], blue["outfit"], blue["clip"]), ("Default", "stand", "Blue", "wave"))
        for on, why in (("", "Wear Blue for it."), ("press V\n", "")):
            rows = [v for k, v in self.after(f"{on}press L\ntype wave\n", self.who).items() if k.startswith("row ")]
            self.assertTrue(any(row.endswith(f"| wave | wave | {why}") for row in rows), rows)

    def test_changed_in_the_midst_of_it_she_goes_on_with_it(self):
        there, changed, back = (self.after(f"press V\n{self.WAVE}{more}", self.who) for more in ("", "press V\n", "press V\npress V\n"))
        self.assertEqual((there["outfit"], changed["outfit"], back["outfit"]), ("Blue", "Default", "Blue"))
        for report in (changed, back):
            for what in (*SAME, "bone hand"):
                self.assertEqual(report.get(what), there.get(what), what)
        self.assertGreater(self.at(there, "hand")[1], 0.51)


class LookingBack(Outfits):
    """Over three outfits, each with other bones and more or fewer of them."""

    SEEN = ("outfit", "shown parts", "bone", "shape", "part", "end of", "clip", "moment", "expression", "facing", "place", "passing", "keyed", "swings", "button")
    CHANGES = (7, 15, 23, 24, 31)  # after these pictures, each into the next outfit

    @classmethod
    def setUpClass(cls):
        cls.who = dressed(test_time.somebody, ("Blue", BLUE, 1), ("Green", (0, 255, 0), 3))

    def seen(self, script, *options, **more):
        return self.after(script, self.who, *options, **{"outfits": {"Blue": self.who[1], "Green": self.who[2]}, **more})

    def lived(self, pictures=40, changes=CHANGES):
        """She puts on a face, begins to dance in the middle of that, and changes. Each picture is reported as it is seen."""
        return "press R\nwait 0.1\npress 1\n" + "".join(
            f"wait 0.02\nreport live {i}.txt\n" + ("press V\n" if i in changes else "") for i in range(pictures))

    def told(self, name, pictures=40):
        return [{k: v for k, v in self.report(f"{name} {i}.txt").items() if k.startswith(self.SEEN)} for i in range(pictures)]

    def test_what_is_seen_again_is_just_what_was_seen_in_the_outfit_she_wore(self):
        """Played backwards, forwards, and picture by picture both ways: bones, swing, face, clip, and what the buttons say."""
        script = self.lived() + "press Backspace\n" + "".join(f"report back {i}.txt\nwait 0.02\n" for i in reversed(range(40)))
        script += "press End\npress Space\n" + "".join(f"report step back {i}.txt\npress Comma\n" for i in reversed(range(40)))
        script += "".join(f"press Period\nreport step on {i}.txt\n" for i in range(40))
        script += "press Comma\n" * 39 + "press Space\n" + "".join(f"report ahead {i}.txt\nwait 0.02\n" for i in range(40))
        for options in ((), ("--window",)):
            self.seen(script, *options)
            live = self.told("live")
            worn = [report["outfit"] for report in live]
            self.assertEqual(worn, ["Default"] * 8 + ["Blue"] * 8 + ["Green"] * 8 + ["Default"] + ["Blue"] * 7 + ["Green"] * 8)
            self.assertEqual(len({report["bone bell"] for report in live}), 40)
            for way in ("back", "step back", "step on", "ahead"):
                self.assertEqual(self.told(way), live, way)

    def test_so_is_the_picture_with_what_the_buttons_and_the_list_say(self):
        """On both sides of a change, and the change goes both ways. The bar along the lower edge says where she is looked at, and so is left out."""
        script = "resize 1280 720\npress L\nclick 640 300\n" + self.lived(12, (3, 7))
        for i in range(12):
            script = script.replace(f"report live {i}.txt\n", f"picture live {i}.png\n")
        now = self.seen(script + "press Space\n" + "".join(f"picture again {i}.png\npress Comma\n" for i in reversed(range(12))))
        bar = int(now["replay bar all"].split(", ")[0].split()[1])
        self.assertTrue(400 < bar < 720 and now["list"].startswith("open"), (bar, now["list"]))
        live, again = ([self.picture(f"{name} {i}.png").rows[:bar] for i in range(12)] for name in ("live", "again"))
        for i in range(12):
            self.assertTrue(live[i] == again[i], i)
        for i in (3, 7):
            self.assertFalse(live[i] == live[i + 1])

    def test_the_camera_goes_by_how_she_is_seen_then(self):
        """Paused at the last picture before a change she is seen from just where she would be if nothing had come after it: where a view has her, and
        as near as the camera may come without being in her, from ahead and from her side."""
        for view in ("press F2\nwait 3\n", "press F2\nwait 3\nscroll 60\n", "press F2\nwait 3\ndrag 160 0\nwait 3\nscroll 60\n"):
            with self.subTest(view=view):
                then = self.seen(self.lived(14, ()) + "press Space\n" + view)
                back = self.seen(self.lived(26, (13,)) + "press Space\n" + "press Comma\n" * 12 + view)
                self.assertEqual((back["outfit"], back["bone hip"]), ("Default", then["bone hip"]))
                self.assertNotEqual(self.report("live 25.txt")["bone hip"], then["bone hip"])
                for what in ("camera", "camera looks at"):
                    for x, y in zip(back[what].split(), then[what].split()):
                        self.assertAlmostEqual(float(x), float(y), delta=0.0011, msg=what)

    def test_in_slow_motion_nothing_is_mixed_between_two_outfits(self):
        """At a tenth of her pace, four times between any two pictures. Before a change she stays as she was seen last, and then is as she was seen
        after it; elsewhere she is in between."""
        for way, first, step in (("Space", 13, 1), ("Backspace", 18, -1)):
            script = self.lived(20, (15,)) + "press Minus\n" * 3 + "press Space\n" + "press Comma\n" * (19 - first) + f"press {way}\n"
            self.seen(script + "".join(f"wait 0.05\nreport slow {i}.txt\n" for i in range(20)))
            live, slow = self.told("live", 20), self.told("slow", 20)
            for i, report in enumerate(slow):
                share = (i + 1) / 4 * step + first
                before = int(share)
                self.assertEqual(report["outfit"], "Default" if before <= 15 else "Blue")
                if share == before or before == 15:
                    self.assertEqual(report, live[before], (way, share))
                else:
                    a, b, x = (self.at(there, "hip")[0] for there in (live[before], live[before + 1], report))
                    self.assertAlmostEqual(x, a + (b - a) * (share - before), delta=0.00011)
                    self.assertNotIn(x, (a, b))

    def test_live_again_she_goes_on_in_the_outfit_she_was_left_in(self):
        """As if nobody had looked back at another: also what swings on her, though half a minute went by."""
        looked = "press Backspace\nwait 0.21\nreport back.txt\npress Space\nwait 30\npress Comma\n"
        after = "".join(f"wait 0.02\nreport after {i}.txt\n" for i in range(20))
        for back in ("press End\n", "press 1\n", "press R\n", "press 0\n"):
            with self.subTest(back=back):
                self.seen(self.lived() + looked + back + "report then.txt\n" + after)
                then, went_on = self.report("then.txt"), self.told("after", 20)
                self.assertEqual((then["outfit"], then["seen"], then["their time"]), ("Green", "live", "0.900000 s"))
                self.assertEqual(then["bone bell"], self.told("live")[39]["bone bell"])
                self.assertNotEqual(self.report("back.txt")["outfit"], "Green")
                self.seen(self.lived() + back.replace("press End\n", "") + after)
                self.assertEqual(went_on, self.told("after", 20))

    def test_with_the_change_the_next_outfit_after_the_one_she_wears_is_put_on_live(self):
        """As with any other wish it goes by how she was left, and not by what is looked back at."""
        looked = self.lived(20, (4, 9)) + "press Backspace\nwait 0.35\nreport back.txt\n"
        for way in ("press V\n", None):
            before = self.seen(looked)
            self.assertEqual((before["outfit"], self.button(before)), ("Default", ("Default", "off")))
            now = self.seen(looked + (way or f"click {self.middle_of_button(before)}\n") + "report then.txt\nwait 0.02\n")
            then, last = self.report("then.txt"), self.told("live", 20)[19]
            self.assertEqual((last["outfit"], then["outfit"], now["outfit"]), ("Green", "Default", "Default"))
            self.assertEqual((then["seen"], then["their time"], now["their time"]), ("live", "0.500000 s", "0.520000 s"))
            self.assertEqual((then["bone bell"], then["moment"]), (last["bone bell"], last["moment"]))

    def test_paused_at_the_very_moment_of_a_change_she_is_seen_in_the_new_outfit_and_before_it_in_the_old(self):
        now = self.seen("press 1\nwait 0.3\nreport old.txt\npress V\nreport new.txt\npress Space\nreport paused.txt\nwait 1\npress Comma\n")
        old, new, paused = (self.report(f"{name}.txt") for name in ("old", "new", "paused"))
        self.assertEqual((paused["outfit"], paused["seen"], now["outfit"], now["seen"]), ("Blue", "paused, live", "Default", "paused, looking back"))
        for there, then in ((paused, new), (now, old)):
            self.assertEqual({k: v for k, v in there.items() if k.startswith(self.SEEN)}, {k: v for k, v in then.items() if k.startswith(self.SEEN)})

    def test_two_minutes_are_kept_over_any_number_of_changes(self):
        now = self.seen("press 1\n" + "wait 0.5\npress V\n" * 399 + "wait 0.5\n")
        self.assertTrue(now["recorded"].startswith("80.000000 to 200.000000 s, 241 pictures, "), now["recorded"])
        first = self.seen("press 1\n" + "wait 0.5\npress V\n" * 399 + "wait 0.5\npress Backspace\nwait 500\n")
        self.seen("press 1\n" + "wait 0.5\npress V\n" * 159 + "wait 0.5\nreport live 0.txt\n")
        self.assertEqual({k: v for k, v in first.items() if k.startswith(self.SEEN)}, self.told("live", 1)[0])

    def test_all_outfits_together_take_no_more_than_256_mb(self):
        """With 4000 bones a picture of her takes nearly 200 KB, and with 1000 a quarter of that. Whichever she wears last, the largest or the smallest, the
        rest makes room for it."""
        body = part("body", *box((-0.1, -0.1, -0.1), (0.1, 0.1, 0.1)))
        clips = [clip("stand", STAND, [track(POSITION, 0, (0, 0, 0), (0, 9, 0))], 2, rate=0.01)]
        bones = [bone("hip"), *(bone(f"bone {i}", 0) for i in range(3999))]
        large = character(bones=bones, parts=[body], clips=clips)
        small = character(bones=bones[:1000], parts=[body], clips=[worn(one) for one in clips], textures=[],
                          outfit="Blue", over=(large, [range(1000), [0], [], [0]]))
        for often, count in ((60, 2600), (700, 2700), (700, 3300)):
            with self.subTest(often=often, count=count):
                look = count - 600
                script = "".join("wait 0.01\n" + ("report live.txt\n" if i == look else "") + ("press V\n" if i % often == 0 else "") for i in range(1, count + 1))
                now = self.after(script + "report last.txt\npress Space\n" + "press Comma\n" * 600, (large, small))
                taken = int(self.report("last.txt")["recorded"].split(", ")[-1].split()[0])
                self.assertTrue(250e6 < taken <= 256 * 1024 * 1024, taken)
                live = self.report("live.txt")
                self.assertEqual((now["their time"], now["outfit"], now["bone hip"]), (live["their time"], live["outfit"], live["bone hip"]))

    def test_whoever_changes_it_while_she_is_looked_back_at_has_her_live_again(self):
        who = dressed(test_playing.actor)
        for back in ("press Space\n", "press Comma\npress Comma\n", "press Backspace\nwait 0.3\n"):
            report = self.after("press 1\n" + "wait 0.1\n" * 10 + back + "press V\nreport then.txt\nwait 0.1\n", who)
            then = self.report("then.txt")
            self.assertEqual((then["seen"], then["their time"], then["outfit"]), ("live", "1.000000 s", "Blue"))
            self.assertEqual((report["seen"], report["their time"]), ("live", "1.100000 s"))


class TheList(Outfits):
    def test_it_stays_open_and_searched_and_picks_for_the_outfit_she_wears(self):
        who = dressed(test_playing.actor)
        script = "press L\ntype j\nwait 0.1\n"
        self.assertEqual(self.after(script + "press Enter\nwait 0.1\n", who)["clip"], "jump")
        change = f"click {self.middle_of_button(self.after(script, who))}\n"
        report = self.after(script + change, who)
        self.assertEqual((report["outfit"], report["list"], report["search"]), ("Blue", "open", "j"))
        self.assertIn("chosen", next(v for v in report.values() if v.endswith("| jump | jump | ")))
        self.assertEqual(self.after(script + change + "press Enter\nwait 0.1\n", who)["clip"], "jump")

    def test_of_a_dance_it_says_in_which_outfits_there_is_one_and_what_becomes_of_the_clothes_that_no_clip_moves(self):
        """Blue has a clip for all that only it has. The others have none but for the face: a sash of theirs that a clip moves elsewhere stays as built, a ring
        swings. What no clip ever moves, such as a button, is not worth a word, nor is what hangs on something that swings."""
        lists = lists_of(test_playing.actor)
        default = character(**lists)
        count, which = len(lists["bones"]), range(len(lists["clips"]))
        sash, ring, button, bead = bone("sash", 0), bone("ring", 0), bone("button", 0), bone("bead", count + 1)

        def of(called, bones, leaves, rings=()):
            """The sash is its first bone, and moves in the clip of her face alone. As from the game, a clip that is laid over others leaves nothing out."""
            clips = [with_tracks(worn(one, leaves_outfit=leaves and n not in (5, 6)), lambda frames: [track(ROTATION, count, *[turn(i) for i in range(frames)])] * (
                bones[:1] == [sash] and (n == 5 or not leaves and n < 8))) for n, one in enumerate(lists["clips"])]
            cloths = [cloth("ring", [point(count + i), point(count + i, 0, (0, -0.1, 0))]) for i in rings]
            return character(**{**lists, "textures": [], "clips": clips, "bones": [*lists["bones"], *bones], "cloths": cloths}, outfit=called,
                             over=(default, [[*range(count), *[-1] * len(bones)], [0], range(len(lists.get("shapes", ()))), which]))
        outfits = {"Blue": of("Blue", [sash], 0), "Both": of("Both", [sash, ring, button, bead], 1, [1]), "Red": of("Red", [ring, button], 1, [0]),
                   "Stiff": of("Stiff", [sash, button], 1), "Bare": of("Bare", [button], 1)}
        dance = ("In the outfits Default, Bare, Blue, Both, Red and Stiff. In Both nothing moves its own clothes: some swing, some stay as built. "
                 "In Red nothing moves its own clothes: they only swing. In Stiff nothing moves its own clothes: they stay as built.")
        said = {"Both": "some of it swings, some stays as built.", "Red": "it only swings.", "Stiff": "it stays as built."}
        for changes, wears in enumerate(["Default", *sorted(outfits)]):
            report = self.after("press V\n" * changes + "press L\ntype a\n", (default, b""), outfits=outfits)
            self.assertEqual((report["outfit"], "card" in report), (wears, False))
            rows = {v.split(" | ")[1]: report.get("about " + k) for k, v in report.items() if k.startswith("row ") and v.count(" | ") == 3}
            self.assertGreater(len(rows), 4)
            self.assertEqual(rows.pop("dance"), dance)
            for name, about in rows.items():
                left_out = wears in said and name not in ("face", "face, blinking")
                self.assertEqual(about, f"No clip moves what only {wears} has here: {said[wears]}" if left_out else None, name)


if __name__ == "__main__":
    unittest.main()
