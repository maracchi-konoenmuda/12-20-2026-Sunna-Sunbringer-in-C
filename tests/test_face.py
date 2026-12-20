"""How a face is drawn: its painted shadow, its nose line and its mouth, on a made-up plate that faces as a face does.

The light is set by eye, so nothing here asks for its colour. It comes from before the one on the stage and from their right, which is the
left of the picture; and a face has its first column of colours on its right as well."""

import math

import made_up
from made_up import DRAWN, EYES, FACE, RGBA8, ROTATION, STAND, bone, character, clip, joint, material, part, plain, stuff, texture, track, vertex
from test_character import OnStage
from test_drawn_look import DULL, EVEN, made_of

GREY = plain(150, 150, 150, 255)
PINK = stuff(half_shadow=(1, 0.4, 0.4), shadow=(1, 0.4, 0.4))  # its shadow takes two thirds of all but the red
USUAL, MOUTH = 16, 64  # what is marked in blue: by the painted map, or by the way it faces


def turned(degrees):
    """Round y, the way from what is before one to what is on one's right."""
    half = math.radians(degrees) / 2
    return (0, math.sin(half), 0, math.cos(half))


def face_map(*columns, soft=128, spot=0, painted=255):
    """How far round the light may go before a column is in shadow: 0 not at all, 255 as far as it likes."""
    return texture(b"".join(bytes([far, soft, spot, painted]) * 8 for far in columns) * 2, 8 * len(columns), 2, RGBA8)


def plate(low=(-0.5, 0.3, 0), high=(0.5, 1.3, 0), marks=(0, 255, USUAL, 0), normal=(0, 0, 1), back_uv=None):
    """Seen from before it. Its u grows from its own right to its left."""
    corners = ((high[0], low[1], (0, 0)), (high[0], high[1], (0, 1)), (low[0], high[1], (1, 1)), (low[0], low[1], (1, 0)))
    return [vertex((x, y, low[2]), uv, back_uv, marks=marks, normal=normal) for x, y, uv in corners], [0, 1, 2, 0, 2, 3]


HEAD = bone("head", position=(0, 0.8, 0))  # in the middle of the picture
ON_HEAD = [joint(0, (1, 0, 0, 0, 0, 1, 0, -0.8, 0, 0, 1, 0))]  # for what is given as it stands on the stage


def on_head(called, shape, **more):
    return part(called, *shape, joints=ON_HEAD, head=0, **more)


def is_shaded(pixel):
    """Whether the light on something grey has gone to where PINK takes most of its green."""
    return pixel[1] < 0.85 * pixel[0]


class OnAFace(OnStage):
    """A metre is 90.7 pixels, the middle of the plate that of the picture. The light is kept where it is on the stage, so that a face
    is seen in it from all sides."""

    def run_viewer(self, script, *options, **more):
        return super().run_viewer(script, *options, "--light-on-stage", **more)

    def face(self, script="", textures=(), shape=None, degrees=0, more=(), **look):
        """A picture of a plate on a head that is turned so far. Its textures are its colours and its map."""
        textures = [*textures, *[GREY, face_map(255)][len(textures):]]
        look = {"look": FACE, "face_map": 1, "stuffs": [PINK] * 5, "line_width": 0, **look}
        body = character(bones=[HEAD], textures=textures, materials=[material(0, **look)],
                         parts=[on_head("face", shape or plate()), *more],
                         clips=[clip("stand", STAND, [track(ROTATION, 0, turned(degrees))], 2)])
        return self.see(body, script)


class ItsShadow(OnAFace):
    def test_it_is_where_the_painted_map_has_it_on_the_side_away_from_the_light(self):
        """One map serves both sides: light from the left of the face finds it as it is painted, light from the right mirrored."""
        for degrees, wanted in ((0, [False, True]), (64, [True, False])):
            with self.subTest(degrees=degrees):
                seen = self.face(textures=[GREY, face_map(0, 255)], degrees=degrees)
                self.assertEqual([is_shaded(seen.pixel(x, 120)) for x in (148, 172)], wanted)


    def test_it_stays_where_it_is_from_wherever_the_face_is_seen(self):
        found = set()
        for pixels in (-70, -35, 0, 35, 70):
            seen = self.face(f"drag {pixels} 20\n", [GREY, face_map(0, 0, 0, 0, 255, 255, 255, 255)])
            found.add((is_shaded(seen.pixel(150, 120)), is_shaded(seen.pixel(170, 120)), seen.pixel(150, 120), seen.pixel(170, 120)))
        self.assertEqual([one[:2] for one in found], [(False, True)], found)

    def test_the_way_a_point_faces_counts_only_where_the_map_says_so(self):
        """As under the jaw, where it hands over."""
        for painted, wanted in ((255, False), (0, True)):
            with self.subTest(painted=painted):
                seen = self.face(textures=[GREY, face_map(255, painted=painted)], shape=plate(normal=(0, -1, 0)))
                self.assertEqual(is_shaded(seen.pixel(160, 120)), wanted)

    def test_what_the_map_is_not_for_has_it_on_its_corners(self):
        """Once for light from each side: first for that from the left of the face."""
        for degrees, back_uv, wanted in ((0, (1, 0), True), (0, (0, 1), False), (64, (1, 0), False), (64, (0, 1), True)):
            with self.subTest(degrees=degrees, back_uv=back_uv):
                seen = self.face(textures=[GREY, face_map(255)], degrees=degrees, shape=plate(marks=(0, 255, 0, 0), back_uv=back_uv))
                self.assertEqual(is_shaded(seen.pixel(160, 120)), wanted)

    def test_skin_and_what_is_in_the_mouth_have_shadows_of_their_own(self):
        """Which of the three stuffs something is of is marked on it."""
        shades = [(1, 0.2, 0.2), (0.2, 1, 0.2), (0.2, 0.2, 1)]
        for number, shade in enumerate(shades):
            seen = self.face(textures=[GREY, face_map(0)], shape=plate(marks=(0, 255, MOUTH + number, 255), back_uv=(0, 0)),
                             stuffs=[stuff(half_shadow=one) for one in shades] + [stuff()] * 2)
            brightest = max(range(3), key=lambda i: seen.pixel(160, 120)[i])
            self.assertEqual(brightest, number, seen.pixel(160, 120))


class ItsNose(OnAFace):
    LINE = [texture(bytes([200, 200, 200, 255] * 3 + [200, 200, 200, 0] * 2 + [200, 200, 200, 255] * 3), 8, 1), face_map(255)]

    def dark(self, script, **more):
        seen = self.face(script, self.LINE, stuffs=[stuff(line=(1, 0.5, 0.5))] * 5, **more)
        return sum(seen.pixel(160, 120)) < 0.8 * sum(seen.pixel(160 + 22, 120))

    def test_its_line_is_seen_from_the_front_alone(self):
        for script, wanted in (("", True), ("drag 60 0\n", False), ("drag -60 0\n", False), ("drag 15 0\n", True)):
            with self.subTest(script=script):
                self.assertEqual(self.dark(script), wanted)

    def test_how_squarely_it_has_to_be_looked_at_is_the_materials_own(self):
        self.assertFalse(self.dark("", nose_line=(1, 1)))
        self.assertTrue(self.dark("drag 60 0\n", nose_line=(0.5, 0.5)))

    def test_a_spot_on_it_shines_while_the_light_is_before_it(self):
        for degrees, shines in ((32, True), (-100, False)):
            with self.subTest(degrees=degrees):
                script = f"drag {round(degrees / 180 * 240)} 0\n"  # to look at it straight
                dull, bright = (sum(self.face(script, [plain(100, 100, 100, 255), face_map(255, spot=spot)], degrees=degrees).pixel(160, 120))
                                for spot in (0, 255))
                self.assertEqual(bright > dull + 30, shines, (dull, bright))


class WhatIsInTheEyes(OnAFace):
    def eyes(self, number, colours, alpha=255, behind=(150, 150, 150, 255)):
        """A piece of an eye before the face, with one of those colours, which stand in the last row of the table."""
        table = texture(bytes([255, 255, 255, 255]) * 16 * 15 + b"".join(bytes(c) for c in colours) + bytes(4) * (16 - len(colours)), 16, 16, RGBA8)
        textures = [plain(*behind), face_map(255), table, plain(100, 100, 100, alpha)]
        piece = on_head("eye", plate((-0.2, 0.6, 0.1), (0.2, 1, 0.1), marks=(number, 0, 0, 255), back_uv=(1, 1)), sections=[(0, 6, 1)])
        body = character(bones=[HEAD], textures=textures, materials=[
            material(0, look=FACE, face_map=1, line_width=0), material(3, over=1, look=EYES, face_map=1, eye_colours=2, line_width=0)],
            parts=[on_head("face", plate()), piece])
        return self.see(body).pixel(160, 120)

    def test_each_piece_has_the_colour_of_its_number(self):
        colours = [(128, 10, 10, 255), (10, 128, 10, 255), (10, 10, 128, 255)]
        for number in range(3):
            seen = self.eyes(number, colours)
            self.assertEqual(max(range(3), key=lambda i: seen[i]), number, seen)
            self.assertGreater(max(seen), 2 * min(seen))

    def test_they_are_up_to_twice_as_bright_as_they_are_painted(self):
        """What stands for half in the table is as painted."""
        once, twice = (self.eyes(0, [(value,) * 3 + (255,)])[1] for value in (128, 255))
        light = lambda seen: ((seen / 255 + 0.055) / 1.055) ** 2.4
        self.assertTrue(1.5 < light(twice) / light(once) < 2.3, (once, twice))

    def test_what_is_behind_shows_through_by_both_alphas(self):
        behind, solid = (250, 0, 0, 255), (128, 128, 128, 255)
        red = [self.eyes(0, colours, alpha, behind)[0] for colours, alpha in
               (([solid], 255), ([solid], 128), ([(128, 128, 128, 128)], 255), ([(128, 128, 128, 128)], 128), ([solid], 0))]
        self.assertEqual(red, sorted(red), red)
        self.assertLess(abs(red[1] - red[2]), 4)
        self.assertGreater(red[3], red[1] + 10)


class WhatIsBroughtForward(OnAFace):
    def test_what_lies_in_the_head_is_seen_only_when_a_clip_brings_it_out(self):
        """As eyes pressed shut are, which have a bone of their own."""
        bones = [HEAD, bone("pressed shut", 0)]
        shut = part("shut", *plate((-0.2, 0.6, -0.05), (0.2, 1, -0.05), marks=(0, 255, 0, 0), back_uv=(1, 1)), joints=[joint(1, (1, 0, 0, 0, 0, 1, 0, -0.8, 0, 0, 1, 0))], sections=[(0, 6, 1)], head=0)
        moves = clip("press them shut", STAND, [track(made_up.POSITION, 1, (0, 0, 0), (0, 0, 0.1), (0, 0, 0))], 3, rate=1)
        body = character(bones=bones, textures=[GREY, face_map(255), plain(20, 20, 20, 255)], clips=[moves], parts=[on_head("face", plate()), shut],
                         materials=[material(0, look=FACE, face_map=1, line_width=0), material(2, look=FACE, face_map=1, line_width=0)])
        seen = [max(self.see(body, script).pixel(160, 120)) < 60 for script in ("", "wait 1\n", "wait 2\n")]
        self.assertEqual(seen, [False, True, False])


class ThroughTheHair(OnAFace):
    BROWN, SKIN, GREEN = (40, 20, 10, 255), (230, 190, 180, 255), (150, 200, 150, 255)

    def bangs(self, script="", lets_through=128, fades=1, shows_through=1, degrees=0):
        """A face of two halves, a brow on the left of the picture and skin on its right, with hair before both."""
        textures = [plain(*self.BROWN), face_map(255), plain(*self.SKIN), plain(*self.GREEN), EVEN, made_of(shine=0),
                    plain(lets_through, 0, 0, 255, form=RGBA8)]
        face = {"look": FACE, "face_map": 1, "line_width": 0}
        hair = on_head("hair", plate((-0.4, 0.5, 0.1), (0.4, 1.1, 0.1), marks=(0, 128, 32, 0)), sections=[(0, 6, 2)])
        body = character(bones=[HEAD], textures=textures, parts=[
            hair, on_head("brow", plate((0, 0.3, 0), (0.5, 1.3, 0))),
            on_head("skin", plate((-0.5, 0.3, 0), (0, 1.3, 0)), sections=[(0, 6, 1)])],
            materials=[material(0, shows_through=shows_through, **face), material(2, **face),
                       material(3, look=DRAWN, normals=4, made_of=5, finish=6, fades=fades)],
            clips=[clip("stand", STAND, [track(ROTATION, 0, turned(degrees))], 2)])
        self.seen = self.see(body, script)
        return self.seen.pixel(145, 120), self.seen.pixel(175, 120)

    def test_a_brow_shows_through_the_bangs_and_skin_does_not(self):
        brow, skin = self.bangs()
        self.assertLess(sum(brow), 0.85 * sum(skin))
        self.assertGreater(min(brow), 60, "the hair is gone")
        through_nothing = self.bangs(lets_through=255)
        self.assertEqual(skin, through_nothing[1])
        self.assertEqual(*through_nothing)

    def test_how_much_is_painted(self):
        amounts = [sum(self.bangs(lets_through=amount)[0]) for amount in (0, 100, 200, 255)]
        self.assertEqual(amounts, sorted(amounts))
        self.assertGreater(amounts[3], amounts[0] + 200)

    def test_only_what_is_to_be_seen_through_only_what_fades(self):
        for more in (dict(fades=0), dict(shows_through=0)):
            with self.subTest(more):
                self.assertEqual(*self.bangs(**more))

    def test_from_the_front_alone(self):
        """Seen from far aside of where the face looks, it makes no difference how much is painted."""
        for degrees, script, alike in ((0, "", False), (0, "drag 107 0\n", True), (80, "", True), (80, "drag 107 0\n", False)):
            with self.subTest(degrees=degrees, script=script):
                pictures = []
                for amount in (0, 255):
                    self.bangs(script, lets_through=amount, degrees=degrees)
                    pictures.append(self.seen.rows)
                self.assertEqual(pictures[0] == pictures[1], alike)


class ShadeOfTheHair(OnAFace):
    """What casts it is a plate before the upper half of the face, and is not seen itself."""

    def shade(self, script="", degrees=0, marked=32, where=(0.75, 0.95), as_hair=made_up.SHADES_FACE, face=None):
        hair = on_head("shade", plate((-0.2, where[0], 0.02), (0.2, where[1], 0.02), marks=(marked, 0, 0, 0)), sections=[(0, 6, as_hair)])
        return self.face(script, degrees=degrees, more=[hair], shape=face)

    @staticmethod
    def rows(seen, x=160):
        return [y for y in range(80, 160) if is_shaded(seen.pixel(x, y))]

    def test_it_falls_on_the_face_a_little_aside_of_the_hair(self):
        straight, aside = self.rows(self.shade(marked=0)), self.rows(self.shade(marked=255))
        self.assertTrue(16 <= len(straight) <= 20, straight)
        self.assertTrue(16 <= len(aside) <= 20, aside)
        self.assertGreater(aside[0], straight[0] + 8, "it does not fall")
        self.assertEqual(self.rows(self.shade(as_hair=made_up.NO_MATERIAL)), [])

    def test_it_stays_there_from_wherever_the_face_is_seen(self):
        found = {tuple(self.rows(self.shade(f"drag {pixels} 0\n"))) for pixels in (-60, 0, 60)}
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found.pop(), "there is none")

    def test_there_is_none_while_the_light_is_behind(self):
        script = f"drag {round(150 / 180 * 240)} 0\n"
        seen = [self.shade(script, degrees=150, as_hair=what) for what in (made_up.SHADES_FACE, made_up.NO_MATERIAL)]
        self.assertEqual(seen[0].rows, seen[1].rows)

    def test_it_is_on_skin_alone(self):
        for marks, wanted in (((0, 255, USUAL, 0), True), ((0, 255, USUAL, 255), False), ((0, 255, USUAL + 1, 0), False)):
            with self.subTest(marks=marks):
                self.assertEqual(bool(self.rows(self.shade(face=plate(marks=marks)))), wanted)


class ItsOutline(OnAFace):
    def test_it_has_the_colour_of_its_stuff_and_is_as_thick_as_is_marked(self):
        """The outline of a box, left of it, seen from close by."""
        found = []
        for thick, number, width in ((0, 0, 1), (255, 0, 1), (255, 1, 1), (255, 0, 0)):
            lines = [stuff(line=(1, 0.2, 0.2)), stuff(line=(0.2, 1, 0.2))] + [stuff()] * 3
            body = character(bones=[HEAD], textures=[plain(255, 255, 255, 255), face_map(255)],
                             materials=[material(0, look=FACE, face_map=1, stuffs=lines, line_width=width)],
                             parts=[on_head("box", made_up.box((-0.3, 0.3, -0.3), (0.3, 1.3, 0.3), marks=(thick, 128, USUAL + number, 255)))])
            seen = self.see(body, "scroll 9\n", (900, 900))
            row = [seen.pixel(x, 450) for x in range(450)]
            found.append(min(row, key=sum))
        none, red, green, off = found
        self.assertGreater(min(none), 180)
        self.assertEqual(none, off)
        self.assertGreater(red[0], red[1] + 50)
        self.assertGreater(green[1], green[0] + 50)


if __name__ == "__main__":
    import unittest
    unittest.main()
