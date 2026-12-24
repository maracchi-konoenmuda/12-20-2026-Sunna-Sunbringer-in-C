"""That a character's data file which is not whole, or makes no sense, is refused with a reason and never crashes the viewer."""

import concurrent.futures
import math
import os
import random
import struct
import subprocess
import unittest

import made_up
from hidden_run import VIEWER, HiddenRun
from test_driving import walker
from test_fighting import ONE, fighter
from those_here import ASSETS, FILES
from made_up import (BLINK, CAMERA, DANCE, EXPRESSION, MOOD, NO_BONE, OTHER, POSITION, ROTATION, SCALE, SEEN, SHAPE, STAND, TURN, WAY, body, bone, box, camera, character, clip,
                     clip_not_to_be_played, cloth, gaze, joint, material, part, plain, point, sealed, shape, spring, stuff,
                     sway, texture, track, vertex)

HEAD = made_up.HEAD.size
NAN, INFINITE = float("nan"), float("inf")


def drawn(of_texture=0, **more):
    return material(of_texture, **{"look": made_up.DRAWN, "normals": 0, "made_of": 0, "finish": 0, **more})


def face(look=made_up.FACE, **more):
    return material(0, **{"look": look, "face_map": 0, "eye_colours": 0, **more})


def whole():
    """Somebody with something of everything in the file."""
    bones = [bone("root"), bone("arm", 0, (0, 1, 0)), bone("hand", 1, (0.2, 0, 0)), bone("other hand", 1, (-0.2, 0, 0))]
    textures = [plain(255, 0, 0, 255), texture(bytes(range(84)), 4, 4, mips=3, called="with mips"),
                texture(bytes([0x40]) + bytes(47), 8, 4, made_up.BC7, mips=2, called="packed")]
    materials = [material(0), material(1, over=1, both_sides=1),
                 drawn(2, made_of=1, matcaps=(0, 1, 2, -1, -1), glows=1, fades=1), material(), face(shows_through=1), face(made_up.EYES, over=1)]
    vertices, indices = box((-0.2, -0.2, -0.2), (0.2, 0.2, 0.2), (0, 1, 0, 0), (0.75, 0.25, 0, 0))
    parts = [part("body", vertices, indices, joints=[joint(0), joint(1)],
                  sections=[(0, 12, 0), (12, 12, 1), (24, 6, 2), (30, 6, made_up.NO_MATERIAL), (0, 12, 4), (6, 6, 5), (0, 6, made_up.SHADES_FACE)], head=2),
             part("tool", vertices, indices, joints=[joint(2), joint(1)], sections=[(0, 36, 3)], shown=0)]
    shapes = [shape("smile", [(0, (0, 0.1, 0)), (23, (0.1, 0, 0))]), shape("spin", [], 1)]
    turns = [(0, 0, 0, 1), (0, 1, 0, 0), (0, 0, 0, -1)]
    clips = [clip("stand", STAND, [track(POSITION, 1, (0, 1, 0)), track(ROTATION, 1, *turns), track(SHAPE, 0, (0,), (1.5,), (-1,))], 3),
             clip("dance", DANCE, [track(SCALE, 2, (1, 1, 1), (2, 2, 2)), track(SHAPE, 1, (1,))], 2), clip("nothing", DANCE, [], 1, length=0.05),
             clip("glad", MOOD, [track(POSITION, 1, (0, 2, 0))], 2, goes_round=0, then=4), clip("glad on", OTHER, [], 2, then=5),
             clip("glad no more", OTHER, [track(WAY, 0, (1, 0, 0)), track(TURN, 0, (0, 1, 0, 0))], 2, goes_round=0),
             clip("face", EXPRESSION, [track(SHAPE, 0, (1,))], 2, then=7), clip("shut", EXPRESSION, [track(BLINK, 0, (0,), (1,))], 2, goes_round=0),
             clip_not_to_be_played("lost", "It cannot be read.")]
    cloths = [cloth("tail", [point(0), point(1, 0), point(2, 1), point(2, 2, (0.1, 0, 0))], [body(0, (0, 0, 0), 0.1, (0, 1, 0), 0.2)], weight=0.5,
                    springs=[spring(1, 3)], sways=[sway(1, 1.5, up=(20, 0), sideways=(5, -5))]),
              cloth("nothing", [])]
    return character("Somebody", bones, textures, materials, parts, shapes, clips, cloths, felt=(0, 0.25, 0.5), looks=gaze(0, 1, (2, 3)))


DRIVING_SIZE = 5200  # about as much of the end of walker() says how she is driven
DRIVE = """hold W
hold Shift
wait 1
hold S
let go W
wait 1
hold Ctrl
let go Shift
wait 1
press F3
wait 0.7
press Space
press Period
press End
let go S
wait 2
"""


class Damaged(HiddenRun):
    def told(self, body):
        """What the owner is told of such a file, which is to be refused."""
        self.do("resize 320 240\npicture told.png\nreport told.txt\n", character=body)
        report = self.report("told.txt")
        self.assertEqual(report["game data"], "refused")
        self.assertNotIn("character", report)
        self.assertIn("somebody.character", report["told"])
        self.assertIn("README.md", report["told"])
        return report["told"]

    def test_one_that_is_whole_is_taken(self):
        self.do("report whole.txt\npicture whole.png\n", character=whole())
        self.assertEqual(self.report("whole.txt")["character"], "Somebody")

    def test_the_reason_is_told(self):
        good = whole()
        for body, reason in (
            (b"", "not a character's data file"),
            (b"anything else, and long enough to hold a head", "not a character's data file"),
            (good[:8] + struct.pack("<I", 999) + good[12:], "version 999"),
            (good[:-1], "cut off"), (good[:HEAD], "cut off"), (good[:HEAD - 1], "not a character's data file"),
            (good + b"\0", "more in it"),
            (good[:200] + bytes([good[200] ^ 1]) + good[201:], "damaged"),
            (sealed(good[HEAD:-4]), "ends in the middle"),
            (sealed(good[HEAD:] + bytes(4)), "more in it"),
        ):
            with self.subTest(reason=reason, length=len(body)):
                self.assertIn(reason, self.told(body))

    def test_it_is_written_on_the_stage(self):
        self.told(whole()[:-1])
        self.assertIsNotNone(self.picture("told.png").box_of(lambda *colour: max(colour) < 150))

    def test_what_makes_no_sense_is_refused_though_the_file_is_whole(self):
        plate = [vertex((0, 0, 0)), vertex((0, 1, 0)), vertex((1, 1, 0))]
        turn = [0, 1, 2]
        good = part("plate", plate, turn)
        four = [bone("neck"), bone("head", 0), bone("left eye", 1), bone("right eye", 1)]
        cases = {
            "its own parent": dict(bones=[bone("root", 0)]),
            "a parent that comes later": dict(bones=[bone("root", 1), bone("other")]),
            "a bone nowhere": dict(bones=[bone("root", -1, (NAN, 0, 0))]),
            "a bone without a turn": dict(bones=[bone("root", -1, (0, 0, 0), (0, 0, 0, 0))]),
            "a bone scaled without end": dict(bones=[bone("root", -1, (0, 0, 0), (0, 0, 0, 1), (INFINITE, 1, 1))]),
            "a bone without a name": dict(bones=[bone("")]),
            "a name that does not end": dict(bones=[bone("a" * 64)]),
            "a name with a line break": dict(bones=[bone("a\nb")]),
            "no bones": dict(bones=[]),
            "an unknown format": dict(textures=[texture(bytes(4), 1, 1, 71)]),
            "a texture of no size": dict(textures=[texture(b"", 0, 1)]),
            "a texture too large": dict(textures=[texture(bytes(4), 100_000, 100_000)]),
            "fewer bytes than its size": dict(textures=[texture(bytes(60), 4, 4)]),
            "too many mips": dict(textures=[texture(bytes(24), 2, 2, mips=3)]),
            "packed, but not by fours": dict(textures=[texture(bytes(16), 3, 3, made_up.BC7)]),
            "a texture that is not there": dict(materials=[material(1)]),
            "a texture before the first": dict(materials=[material(-2)]),
            "a colour that is none": dict(materials=[material(colour=(NAN, 0, 0, 1))]),
            "neither laid over nor not": dict(materials=[material(over=2)]),
            "a look nobody knows": dict(materials=[material(0, look=4)]),
            "the drawn look without its textures": dict(materials=[material(0, look=1)]),
            "a drawn look's texture that is not there": dict(materials=[material(0, look=1, normals=0, made_of=0, finish=1)]),
            "a matcap that is not there": dict(materials=[drawn(matcaps=(-1, -1, 1, -1, -1))]),
            "a matcap laid on in no known way": dict(materials=[drawn(stuffs=[stuff()] * 4 + [stuff(matcap_blend=3)])]),
            "a highlight of no known shape": dict(materials=[drawn(stuffs=[stuff(streaks=2)] + [stuff()] * 4)]),
            "a shadow that is no colour": dict(materials=[drawn(stuffs=[stuff()] * 3 + [stuff(shadow=(1, NAN, 1))] + [stuff()])]),
            "a highlight that is none": dict(materials=[drawn(highlights=NAN)]),
            "skin beyond the last stuff": dict(materials=[drawn(skin=6)]),
            "a face without its map": dict(materials=[face(face_map=-1)]),
            "a face whose map is not there": dict(materials=[face(face_map=1)]),
            "a face without colours": dict(materials=[material(look=made_up.FACE, face_map=0)]),
            "eyes without their colours": dict(materials=[face(made_up.EYES, eye_colours=-1)]),
            "eyes whose colours are not there": dict(materials=[face(made_up.EYES, eye_colours=1)]),
            "a nose line that is never to be seen": dict(materials=[face(nose_line=(NAN, 1))]),
            "a face whose shadow is no colour": dict(materials=[face(stuffs=[stuff(shadow=(NAN, 1, 1))] + [stuff()] * 4)]),
            "a face outlined without end": dict(materials=[face(line_width=INFINITE)]),
            "neither seen through hair nor not": dict(materials=[face(shows_through=2)]),
            "neither fading nor not": dict(materials=[drawn(fades=2)]),
            "fading and laid over": dict(materials=[drawn(fades=1, over=1)]),
            "a head that is not there": dict(parts=[part("p", plate, turn, head=1)]),
            "a face that looks nowhere": dict(parts=[part("p", plate, turn, head=0, faces=(0, 0, 0))]),
            "a face without a top": dict(parts=[part("p", plate, turn, head=0, top=(NAN, 1, 0))]),
            "a vertex that faces nowhere": dict(parts=[part("p", [vertex((0, 0, 0), normal=(0, 0, 0))] * 4, turn)]),
            "a vertex with its texture askew": dict(parts=[part("p", [vertex((0, 0, 0), tangent=(1, 0, 0, 0))] * 4, turn)]),
            "a corner that is not there": dict(parts=[part("p", plate, [0, 1, 3])]),
            "a corner nowhere": dict(parts=[part("p", [vertex((0, INFINITE, 0))] * 3, turn)]),
            "a texture's place nowhere": dict(parts=[part("p", [vertex((0, 0, 0), (NAN, 0))] * 3, turn)]),
            "a joint that is not there": dict(parts=[part("p", [vertex((0, 0, 0), joints=(1, 0, 0, 0))] * 3, turn)]),
            "a joint that is not there, unused": dict(parts=[part("p", [vertex((0, 0, 0), joints=(0, 9, 0, 0))] * 3, turn)]),
            "held by nothing": dict(parts=[part("p", [vertex((0, 0, 0), weights=(0, 0, 0, 0))] * 3, turn)]),
            "held by less than nothing": dict(parts=[part("p", [vertex((0, 0, 0), weights=(2, -1, 0, 0))] * 3, turn)]),
            "a bone that is not there": dict(parts=[part("p", plate, turn, joints=[joint(1)])]),
            "a joint nowhere": dict(parts=[part("p", plate, turn, joints=[joint(0, (NAN,) * 12)])]),
            "triangles past the end": dict(parts=[part("p", plate, turn, sections=[(3, 3, 0)])]),
            "triangles past all numbers": dict(parts=[part("p", plate, turn, sections=[(0xFFFFFFFF, 3, 0)])]),
            "two thirds of a triangle": dict(parts=[part("p", plate, turn, sections=[(0, 2, 0)])]),
            "a material that is not there": dict(parts=[part("p", plate, turn, sections=[(0, 3, 1)])]),
            "neither shown nor hidden, nor in a fight alone, nor the cat": dict(parts=[good, part("p", plate, turn, shown=5)]),
            "nothing to be seen": dict(parts=[]),
            "a shape of no part": dict(shapes=[shape("s", [], 1)]),
            "a shape without a name": dict(shapes=[shape("", [])]),
            "a shape that shifts no vertex": dict(shapes=[shape("s", [(3, (0, 0, 0))])]),
            "a shape that shifts to nowhere": dict(shapes=[shape("s", [(0, (NAN, 0, 0))])]),
            "a clip for nothing": dict(clips=[clip("c", 0, [], 2)]),
            "a clip without a name": dict(clips=[clip("", STAND, [], 2)]),
            "a clip without a frame": dict(clips=[clip("c", STAND, [], 0, length=1)]),
            "a clip of no length": dict(clips=[clip("c", STAND, [], 2, length=0)]),
            "a clip of next to no length": dict(clips=[clip("c", STAND, [], 2, length=1e-30)]),
            "a clip without end": dict(clips=[clip("c", STAND, [], 2, length=INFINITE)]),
            "a clip longer than its frames": dict(clips=[clip("c", STAND, [], 2, length=0.2)]),
            "a clip that stands still": dict(clips=[clip("c", STAND, [], 2, rate=0, length=1)]),
            "a clip of no speed at all": dict(clips=[clip("c", STAND, [], 2, rate=NAN, length=1)]),
            "a bone that is not there, moved": dict(clips=[clip("c", STAND, [track(POSITION, 1, (0, 0, 0))], 2)]),
            "a shape that is not there, moved": dict(clips=[clip("c", STAND, [track(SHAPE, 0, (0,))], 2)]),
            "something else moved": dict(clips=[clip("c", STAND, [track(9, 0, (0,))], 2)]),
            "a camera that sees nothing": dict(clips=[clip("c", STAND, [track(CAMERA, 0, camera((0, 1, 2), view=0.1))], 2)]),
            "a camera that sees all round": dict(clips=[clip("c", STAND, [track(CAMERA, 0, camera((0, 1, 2), view=180))], 2)]),
            "a camera that is not turned": dict(clips=[clip("c", STAND, [track(CAMERA, 0, (0, 1, 2, 0, 0, 0, 0, 1, 1))], 2)]),
            "a camera before which it is half dark": dict(clips=[clip("c", STAND, [track(CAMERA, 0, camera((0, 1, 2), dark=0.5))], 2)]),
            "a second camera": dict(clips=[clip("c", STAND, [track(CAMERA, 1, camera((0, 1, 2)))], 2)]),
            "a part that is not there, seen": dict(clips=[clip("c", STAND, [track(SEEN, 1, (0,))], 2)]),
            "a part that is more than seen": dict(clips=[clip("c", STAND, [track(SEEN, 0, (1.5,))], 2)]),
            "too few keys": dict(clips=[clip("c", STAND, [track(POSITION, 0, (0, 0, 0), (0, 0, 0))], 3)]),
            "no key": dict(clips=[clip("c", STAND, [track(POSITION, 0)], 3)]),
            "a key nowhere": dict(clips=[clip("c", STAND, [track(POSITION, 0, (0, 0, 0), (0, NAN, 0))], 2)]),
            "a clip without a plain name": dict(clips=[clip("c", STAND, [], 2, plain="")]),
            "a clip in no group": dict(clips=[clip("c", STAND, [], 2, group="")]),
            "a button with a line break": dict(clips=[clip("c", STAND, [], 2, button="a\nb")]),
            "a clip that goes round more than round": dict(clips=[clip("c", DANCE, [], 2, goes_round=2)]),
            "a change into another form with nobody gone": dict(clips=[clip("c", OTHER, [], 11, becomes="Other", gone_at=0)]),
            "a change into another form that ends before they are gone": dict(clips=[clip("c", OTHER, [], 11, becomes="Other", gone_at=1.5)]),
            "a change into another form that never has them gone": dict(clips=[clip("c", OTHER, [], 11, becomes="Other", gone_at=NAN)]),
            "somebody gone without another form": dict(clips=[clip("c", OTHER, [], 11, gone_at=0.5)]),
            "another form with a line break": dict(clips=[clip("c", OTHER, [], 11, becomes="a\nb", gone_at=0.5)]),
            "a clip that is neither of a fight nor not": dict(clips=[clip("c", DANCE, [], 2, fights=2)]),
            "an idle clip that ends": dict(clips=[clip("c", STAND, [], 2, goes_round=0)]),
            "a clip that is followed by none there is": dict(clips=[clip("c", OTHER, [], 2, then=1)]),
            "a clip that is followed by one before the first": dict(clips=[clip("c", OTHER, [], 2, then=-2)]),
            "a clip that is followed by itself": dict(clips=[clip("c", OTHER, [], 2, goes_round=0, then=0)]),
            "clips that follow one another for ever": dict(clips=[clip("a", OTHER, [], 2, goes_round=0, then=1),
                                                                  clip("b", OTHER, [], 2, goes_round=0, then=0)]),
            "a clip that is followed by what cannot be played": dict(clips=[clip("c", OTHER, [], 2, then=1), clip_not_to_be_played("d", "Why.")]),
            "an idle clip that cannot be played": dict(clips=[clip_not_to_be_played("c", "Why.", STAND)]),
            "one with frames that cannot be played": dict(clips=[clip_not_to_be_played("c", "Why.", frames=2)]),
            "a second way to go": dict(clips=[clip("c", STAND, [track(WAY, 1, (0, 0, 0))], 2)]),
            "a way that turns by nothing": dict(clips=[clip("c", STAND, [track(TURN, 0, (0, 0, 0, 0))], 2)]),
            "a key that is no turn": dict(clips=[clip("c", STAND, [track(ROTATION, 0, (0, 0, 0, 0))], 2)]),
            "felt of a bone that is not there": dict(felt=(1, 0, 0)),
            "less than nothing felt": dict(felt=(0, -1, 0)),
            "a cloth without a name": dict(cloths=[cloth("", [])]),
            "a cloth of no weight that is a number": dict(cloths=[cloth("c", [], weight=NAN)]),
            "a point on a bone that is not there": dict(cloths=[cloth("c", [point(1)])]),
            "a point that hangs from a later one": dict(cloths=[cloth("c", [point(0, 1, (0, 1, 0)), point(0)])]),
            "a point that hangs from itself": dict(cloths=[cloth("c", [point(0, 0, (0, 1, 0))])]),
            "an end that hangs from nothing": dict(cloths=[cloth("c", [point(0, -1, (0, 1, 0))])]),
            "something hanging from an end": dict(cloths=[cloth("c", [point(0), point(0, 0, (0, 1, 0)), point(0, 1, (0, 1, 0))])]),
            "a point of a bone that does not hang below": dict(bones=[bone("root"), bone("other")], cloths=[cloth("c", [point(0), point(1, 0)])]),
            "the end of another bone": dict(bones=[bone("root"), bone("other", 0)], cloths=[cloth("c", [point(0), point(1, 0, (0, 1, 0))])]),
            "an end nowhere": dict(cloths=[cloth("c", [point(0), point(0, 0, (0, NAN, 0))])]),
            "a point without a mass": dict(cloths=[cloth("c", [point(0, mass=0)])]),
            "a pull without end": dict(cloths=[cloth("c", [point(0, to_pose=1)])]),
            "slowed by more than all": dict(cloths=[cloth("c", [point(0, slowing=1.5)])]),
            "a limit that is no angle": dict(cloths=[cloth("c", [point(0, furthest=0)])]),
            "kept out of a bone that is not there": dict(cloths=[cloth("c", [point(0)], [body(1, (0, 0, 0), 1, (0, 0, 0), 1)])]),
            "tied to a point that is not there": dict(cloths=[cloth("c", [point(0), point(0, 0, (0, 1, 0))], springs=[spring(1, 2)])]),
            "tied to itself": dict(cloths=[cloth("c", [point(0), point(0, 0, (0, 1, 0))], springs=[spring(1, 1)])]),
            "tied by more than all": dict(cloths=[cloth("c", [point(0), point(0, 0, (0, 1, 0))], springs=[spring(0, 1, 1)])]),
            "a sway of what is not there": dict(cloths=[cloth("c", [point(0), point(0, 0, (0, 1, 0))], sways=[sway(2, 1)])]),
            "a sway of an end": dict(cloths=[cloth("c", [point(0), point(0, 0, (0, 1, 0))], sways=[sway(1, 1)])]),
            "a sway in no time": dict(cloths=[cloth("c", [point(0), point(0, 0, (0, 1, 0))], sways=[sway(0, 0)])]),
            "a sway to nowhere": dict(cloths=[cloth("c", [point(0), point(0, 0, (0, 1, 0))], sways=[sway(0, 1, up=(NAN, 0))])]),
            "eyes that are not there": dict(bones=four, looks=gaze(0, 1, (2, 9))),
            "eyes without a head": dict(bones=four, looks=gaze(0, NO_BONE, (2, 3))),
            "a head that is not on the neck": dict(bones=four, looks=gaze(1, 0, (2, 3))),
            "eyes that are not in the head": dict(bones=four, looks=gaze(0, 2, (1, 3))),
            "turned by more than all of the way": dict(bones=four, looks=gaze(0, 1, (2, 3), neck_share=1.5)),
            "a share of the way that is no number": dict(bones=four, looks=gaze(0, 1, (2, 3), clamps=(0.5, NAN, 0.5))),
            "kept out of less than nothing": dict(cloths=[cloth("c", [point(0)], [body(0, (0, 0, 0), -1, (0, 0, 0), 1)])]),
        }
        for name, wrong in cases.items():
            with self.subTest(name):
                self.told(character(**{"parts": [good], **wrong}))

    def test_a_fight_that_makes_no_sense_is_refused(self):
        """What her first attack is, and what key the last crossing in the file asks for."""
        good = fighter()
        attack, last_pressed = good.index(made_up.name("Attack_01")), len(good) - 48 + 20
        for wrong, at, number in (("doing what nobody does", attack + 68, 7), ("standing by what does not go round", attack + 68, 0), ("a state without a name", attack, 0),
                                  ("more to be seen in it than there are parts", attack + 80, 9),
                                  ("a key there is not", last_pressed, 512), ("two keys at once", last_pressed, 3)):
            with self.subTest(wrong):
                self.told(sealed(good[HEAD:at] + struct.pack("<I", number) + good[at + 4:]))
        for wrong, its in (("a part that is not there", track(SEEN, 9, (1,))), ("less than nothing seen", track(SEEN, 0, (-1,))), ("not a key for each frame", track(SEEN, 0, (1,), (0,))),
                           ("a state that moves a bone", track(POSITION, 0, (0, 0, 0)))):
            with self.subTest(wrong):
                self.told(fighter(seen={ONE: [its]}))

    def test_numbers_of_things_that_cannot_be(self):
        good = whole()
        for at in range(HEAD + 132, HEAD + 160, 4):
            for number in (0x7FFFFFFF, 0xFFFFFFFF, 0x10000):
                with self.subTest(at=at, number=number):
                    self.told(sealed(good[HEAD:at] + struct.pack("<I", number) + good[at + 4:]))

    def test_many_damaged_files_never_crash_it(self):
        """Cut off, or with a few numbers changed; half of them with a checksum that fits, so that the damage gets past it. Every other two
        are of somebody who is driven, with the damage mostly in what says how. None takes longer than the time that is set."""
        lots, plain_one, driven_one = random.Random(20261220), whole(), walker()
        strange = [0, 1, 2, 3, 0x7F, 0xFFFF, 0x10000, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFE, 0xFFFFFFFF, 0x7F800000, 0x7FC00000]
        cases = []
        for number in range(int(os.environ.get("DAMAGED_FILES", "300"))):
            good = driven_one if number % 4 < 2 else plain_one
            driving = len(good) - DRIVING_SIZE if good is driven_one and lots.random() < 0.8 else HEAD
            body = bytearray(good)
            if number % 5 == 0:
                del body[lots.randrange(len(body)):]
            for _ in range(lots.randint(1, 4)):
                if len(body) > driving + 4:
                    at = lots.randrange(driving, len(body) - 4) & ~3
                    body[at:at + 4] = struct.pack("<I", lots.choice(strange) if lots.random() < 0.7 else lots.getrandbits(32))
            cases.append(sealed(bytes(body[HEAD:])) if number % 2 else bytes(body))

        def show(number):
            folder = self.folder / str(number)
            (folder / "characters").mkdir(parents=True)
            (folder / "characters" / "somebody.character").write_bytes(cases[number])
            (folder / "script.txt").write_text("resize 480 360\npress 1\nwait 0.05\npress L\npicture seen.png\ntype a\npress Enter\nwait 2\npress Escape\n"
                                              "press R\npress 3\nwait 0.05\npicture seen.png\n" + DRIVE + "report seen.txt\n")
            done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--assets", folder], cwd=folder,
                                  capture_output=True, text=True, encoding="utf-8", timeout=60)
            return number, done, dict(line.split(": ", 1) for line in (folder / "seen.txt").read_text("utf-8").splitlines()) \
                if done.returncode == 0 else {}

        ends = {"found": 0, "refused": 0}
        with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as several:
            for number, done, report in several.map(show, range(len(cases))):
                with self.subTest(number=number):
                    self.assertEqual((done.returncode, done.stderr), (0, ""))
                    ends[report["game data"]] += 1
                    self.assertEqual("told" in report, report["game data"] == "refused")
        self.assertGreater(ends["refused"], len(cases) // 2, ends)


class ThoseThatAreHere(HiddenRun):
    """The real ones, which only those have who took them out of their own game."""

    def test_they_are_whole_and_seen(self):
        if not FILES:
            self.skipTest("there is no game data here")
        for file in FILES:
            with self.subTest(file.stem):
                (self.folder / "script.txt").write_text("resize 320 240\npress H\npicture seen.png\nreport seen.txt\n")
                done = subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--assets", ASSETS, "--character", file.stem], cwd=self.folder,
                                      capture_output=True, text=True, encoding="utf-8", timeout=60)
                self.assertEqual((done.returncode, done.stderr), (0, ""))
                self.assertEqual(self.report("seen.txt")["character"], file.stem.replace("-", " "))  # a file's name has a dash for a blank
                left, top, right, bottom = self.picture("seen.png").box_of(lambda *colour: max(colour) < 150)
                self.assertGreater(bottom - top, 60)

    def test_their_dances_go_round_without_a_jump(self):
        """From just before the end to just after the beginning nothing goes as far as a millimetre, where from frame to frame it is
        centimetres, and no shape changes by a hundredth."""
        lengths = {}
        for file in FILES:
            for key in "12":
                self.see(file.stem, f"press {key}\nreport begin.txt\n")
                if not any(name.startswith("button Dance - ") and f", key {key}," in about for name, about in self.report("begin.txt").items()):
                    continue  # the game has none for them
                length = float(self.report("begin.txt")["moment"].split()[2])
                passage = self.report("begin.txt")["passing into it"].split()[2]
                self.see(file.stem, f"press {key}\nwait {passage}\nwait {length - 0.00005:.5f}\nreport before.txt\nwait 0.0001\nreport after.txt\n")
                self.assertIn("Dancing", self.report("begin.txt")["clip"])
                before, after = self.report("before.txt"), self.report("after.txt")
                self.assertTrue(after["moment"].endswith("round 2"), after["moment"])
                lengths.setdefault(file.stem, []).append(length)
                for bone in (name for name in before if name.startswith("bone ")):
                    here, there = ([float(x) for x in report[bone].split()] for report in (before, after))
                    self.assertLess(math.dist(here, there), 0.001, f"{file.stem} {key} {bone}")
                for shape in (name for name in before if name.startswith("shape ")):
                    self.assertAlmostEqual(float(before[shape]), float(after[shape]), delta=0.01, msg=f"{file.stem} {key} {shape}")
        if any(file.stem == "Sunna" for file in FILES):
            self.assertEqual(lengths.get("Sunna"), [12.3, 13.5], "the game has two dances for her, of these lengths")
        if not lengths:
            self.skipTest("there is no game data with dances here")

    def test_what_hangs_on_them_neither_stretches_nor_trembles(self):
        """As long as ever, and at rest again soon after they stop dancing. Sunbringer's two straps, which are taken off in her dance, grow back first, within 0.35 s. Of Sunna's the animators moved nearly all by hand."""
        if not FILES:
            self.skipTest("there is no game data here")
        for file in FILES:
            times = [0.02 * i for i in range(50)] + [2 + i / 60 for i in range(60)]
            waits = "".join(f"wait {b - a:.6f}\nreport {i}.txt\n" for i, (a, b) in enumerate(zip([0, *times], times)))
            self.see(file.stem, f"resize 64 64\npress 1\nwait 11\nreport dance.txt\npress 0\n{waits}")
            reports = [self.report(f"{i}.txt") for i in range(len(times))]
            at = [{name[len("end of "):]: [float(x) for x in report[name].split()] for name in report if name.startswith("end of ")}
                  for report in reports]
            dance = self.report("dance.txt")
            off = {name for name in at[0] if dance[f"end of {name}"] == dance[f"bone {name}"]}
            self.assertEqual(off, {"Skn_L_Cape_B_06", "Skn_R_Cape_B_06"} if file.stem == "Sunbringer" else set(), file.stem)
            for name in at[0]:
                lengths = [math.dist(ends[name], [float(x) for x in report[f"bone {name}"].split()]) for when, ends, report in zip(times, at, reports) if name not in off or when > 0.35]
                self.assertLess(max(lengths) - min(lengths), 0.0004, f"{file.stem} {name}")
                if name in reports[0]["swings"].split(", "):
                    self.assertLess(max(math.dist(a[name], b[name]) for a, b in zip(at[50:], at[51:])), 0.002, f"{file.stem} {name}")
            if file.stem == "Sunna":
                keyed = [set(self.report(name)["keyed"].split(", ")) for name in ("dance.txt", "0.txt")]
                self.assertEqual(keyed[0] - keyed[1], {"Ctr_Huan_01"})  # the ring on her backpack, which her idle clip leaves still

    def see(self, character, script):
        (self.folder / "script.txt").write_text(script)
        subprocess.run([VIEWER, "--script", "script.txt", "--processor", "--assets", ASSETS, "--character", character], cwd=self.folder, check=True, timeout=60)


if __name__ == "__main__":
    unittest.main()
