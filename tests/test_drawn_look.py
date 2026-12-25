"""The game's drawn look: steps from lit to shadowed, outlines, shine and light along the edges, on a made-up ball and boxes.

What the light itself is like is set by eye, so nothing here asks for its colour: each test holds one picture against another."""

import math

import made_up
from made_up import DRAWN, box, character, material, part, plain, stuff, texture, vertex
from test_character import OnStage

BANDS = 5  # a texture is divided into as many stuffs; on the ball they lie one below the other, the first at the top
ROWS = 8   # of a texture for each band


def ball(radius=0.5, middle=(0, 0.8, 0), around=48, up=24, marks=(255, 128, 0, 0)):
    """Its texture goes once round it, from u 0 behind, and from its first row at the top to its last at the bottom."""
    vertices, indices = [], []
    for y in range(up + 1):
        down = math.pi * y / up
        for x in range(around + 1):
            turn = 2 * math.pi * x / around
            out = (math.sin(down) * -math.sin(turn), math.cos(down), math.sin(down) * -math.cos(turn))
            along = (-math.cos(turn), 0, math.sin(turn))
            vertices.append(vertex([m + radius * o for m, o in zip(middle, out)], (x / around, (0.5 + y / up * (BANDS * ROWS - 1)) / (BANDS * ROWS)), normal=out,
                                   tangent=(*along, 1), marks=marks))
    for y in range(up):
        for x in range(around):
            a, b = y * (around + 1) + x, (y + 1) * (around + 1) + x
            indices += [a, b + 1, a + 1, a, b, b + 1]
    return vertices, indices


def bands(*colours, form=made_up.RGBA8):
    """A texture with a band of its own for each stuff."""
    return texture(b"".join(bytes(colour) * 2 * ROWS for colour in colours), 2, BANDS * ROWS, form)


def made_of(metal=0, shine=255):
    """Each band is of its own stuff: the first from red 230 up, the last below 51."""
    return bands(*((red, metal, shine, 255) for red in (230, 180, 128, 77, 20)))


GREY, EVEN, DULL = plain(150, 150, 150, 255), plain(128, 128, 128, 255, form=made_up.RGBA8), plain(255, 64, 0, 255, form=made_up.RGBA8)


class DrawnLook(OnStage):
    """The ball is 91 pixels wide in a picture of 240 x 240, its middle in the middle."""

    light_on_stage = True

    def run_viewer(self, script, *options, **more):
        """Without the glow, which is laid over the whole picture and would blur what is told apart here; test_stage.py is about it. With the
        light kept where it is on the stage, so that its shaded side is seen by going round to it."""
        on_stage = ("--light-on-stage",) if self.light_on_stage else ()
        return super().run_viewer(script, *options, "--without-glow", *on_stage, **more)

    def look(self, script="", textures=(), shape=None, **more):
        """A picture of the ball, or of other vertices and indices. Its textures are its colours, normals, stuffs, finish and matcap."""
        textures = [*textures, *[GREY, EVEN, made_of(), DULL, plain(255, 255, 255, 255)][len(textures):]]
        stuffs = {"look": DRAWN, "normals": 1, "made_of": 2, "finish": 3, **more}
        return self.see(character(textures=textures, materials=[material(0, **stuffs)], parts=[part("ball", *(shape or ball()))]),
                        script, (240, 240))

    @staticmethod
    def differ(one, other):
        """The pixels that are not alike in two pictures."""
        return [(x, y) for y in range(one.height) if one.rows[y] != other.rows[y]
                for x in range(one.width) if one.pixel(x, y) != other.pixel(x, y)]


class FromLitToShadowed(DrawnLook):
    def test_each_band_of_a_texture_has_the_shadow_of_its_own_stuff(self):
        shades = [(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0), (0, 1, 1)]
        seen = self.look("drag 240 0\n", stuffs=[stuff(half_shadow=shade, shadow=shade) for shade in shades])
        for number, shade in enumerate(shades):
            height = math.cos(math.pi * (number + 0.5) / BANDS)  # of the middle of the band, as seen from its middle
            found = seen.pixel(120, round(120 - 45 * height))
            self.assertEqual([x > 90 for x in found], [x == 1 for x in shade], f"stuff {number} is {found}")

    def test_the_light_falls_in_steps(self):
        """Round the ball at the height of its middle there are two places where it changes at once, and next to nothing between."""
        seen = self.look("drag 180 0\n", stuffs=[stuff((0.6, 0.6, 0.6), shadow=(0.3, 0.3, 0.3))] * 5)
        row = [seen.pixel(x, 120)[1] for x in range(80, 161)]
        steep = [x for x, (one, other) in enumerate(zip(row, row[1:])) if abs(one - other) > 3]
        places = 1 + sum(other - one > 4 for one, other in zip(steep, steep[1:]))
        self.assertEqual(places, 2, row)
        self.assertLess(len(steep), 16, row)

    def test_both_steps_of_shadow_are_the_materials_own(self):
        """Where it is dark, half as much of the light is half as much."""
        light = lambda seen: ((seen / 255 + 0.055) / 1.055) ** 2.4
        found = []
        for shade in (1, 0.5):
            seen = self.look("drag 240 0\n", colour=(1, 1, 1, 1), stuffs=[stuff((shade,) * 3, shadow=(shade,) * 3)] * 5)
            found.append(light(seen.pixel(105, 120)[1]))
        self.assertLess(found[1], 0.62 * found[0])
        self.assertGreater(found[1], 0.4 * found[0])

    def test_hair_and_skin_take_the_light_in_ways_of_their_own(self):
        dark = [stuff((0.8, 0.7, 0.7), shadow=(0.6, 0.5, 0.5))] * 5
        cloth = self.look("drag 240 0\n", stuffs=dark).pixel(105, 120)
        skin = self.look("drag 240 0\n", stuffs=dark, skin=2).pixel(105, 120)
        hair = self.look("drag 240 0\n", stuffs=dark, shape=ball(marks=(255, 128, 32, 0))).pixel(105, 120)
        self.assertEqual(len({cloth, skin, hair}), 3, (cloth, skin, hair))


class OverTheTop(DrawnLook):
    """The light goes round with the camera, as it does for the owner."""
    light_on_stage = False

    def test_the_light_does_not_leap_to_the_other_side(self):
        """From 76 degrees above to 104, by steps of 1.5: from each to the next less than a third of the ball becomes much lighter or darker."""
        self.look("drag 0 94\n" + "".join(f"drag 0 2\npicture {i}.png\n" for i in range(20)), stuffs=[stuff((0.6, 0.6, 0.6), shadow=(0.3, 0.3, 0.3))] * 5)
        seen = [self.picture(f"{i}.png") for i in range(20)]
        bright = [[sum(one.pixel(x, y)) for x in range(80, 161, 4) for y in range(80, 161, 4)] for one in seen]
        others = [sum(abs(a - b) > 60 for a, b in zip(one, other)) / len(one) for one, other in zip(bright, bright[1:])]
        self.assertLess(max(others), 0.3, others)
        self.assertNotEqual(bright[0], bright[-1])


class EveryValueCounts(DrawnLook):
    """Each value the file has for the drawn look is changed by itself, and has to be seen: an unread one would leave the picture as it was."""

    # The first half round the ball shines by itself, the second mirrors.
    TEXTURES = [texture(bytes([120, 170, 220, 255] * 2 + [200, 140, 90, 255] * 2), 4, 1), EVEN, made_of(metal=100),
                texture(bytes([255, 150, 200, 255, 255, 150, 30, 255] * 2), 4, 1, made_up.RGBA8),
                texture(bytes([255, 60, 60, 255, 60, 60, 255, 255] * 2), 2, 2)]

    ROUND = dict(half_shadow=(0.7, 0.7, 0.8), shadow=(0.5, 0.5, 0.6), highlight=(1, 1, 1), glow=(0.2, 0.2, 0.2), rim=(0.5, 0.5, 0.5),
                 matcap_opacity=0.5, sun=(1, 0.92, 0.9))
    STREAK = {**ROUND, "streaks": 1}

    def whole(self, textures=None, changed=None, script="drag 40 0\n", shape=None, **more):
        """Its stuffs are round and streaked in turn; changed says which of them has another value for what."""
        kinds = [self.ROUND, self.STREAK, self.ROUND, self.STREAK, self.ROUND]
        stuffs = [stuff(**{**kind, **(changed or {}).get(i, {})}) for i, kind in enumerate(kinds)]
        return self.look(script, textures or self.TEXTURES, shape,
                         **{"stuffs": stuffs, "matcaps": (4,) * 5, "glows": 1, "matcaps_painted": 1, "skin": 4, "highlights": 1, **more})

    def test_those_of_each_stuff_and_only_in_its_own_band(self):
        before = {}
        for script in ("drag 40 0\n", "drag 200 0\n"):
            before[script] = self.whole(script=script)
        for number, changed in ((0, dict(half_shadow=(0.4, 0.7, 0.8))), (1, dict(shadow=(0.2, 0.5, 0.6))), (2, dict(softness=0.4)),
                                (1, dict(streaks=0)), (2, dict(highlight=(0, 1, 0))), (2, dict(reach=0.5)), (1, dict(reach=0.5)),
                                (3, dict(glow=(1, 0, 0))), (3, dict(streak_softness=0.9)), (2, dict(line=(4, 1, 1))), (2, dict(spot=0.2)),
                                (1, dict(rim=(0, 2, 0))), (4, dict(sun=(0.3, 1, 1))), (2, dict(sun=(0.1, 0.1, 0.1))), (3, dict(matcap_opacity=0)),
                                (1, dict(matcap_strength=2)), (1, dict(matcap_tint=(0, 1, 1))), (2, dict(matcap_blend=1)),
                                (2, dict(matcap_blend=2))):
            with self.subTest(number=number, changed=changed):
                found = [pixel for script, seen in before.items()
                         for pixel in self.differ(seen, self.whole(changed={number: changed}, script=script))]
                self.assertGreater(len(found), 5, "nothing is seen of it")
                top, bottom = (120 - 46 * math.cos(math.pi * edge / BANDS) for edge in (number, number + 1))
                within = sum(top - 12 < y < bottom + 12 for _, y in found)  # seen from a little above, the bands are bent
                self.assertGreater(within, 0.9 * len(found))  # at its very edge the rows of the texture run into one another

    def test_those_of_the_whole_material(self):
        bumpy = texture(bytes([60, 128, 128, 255, 200, 100, 110, 255]), 2, 1, made_up.RGBA8)
        textures = [self.TEXTURES[0], bumpy, *self.TEXTURES[2:]]
        before = self.whole(textures)
        self.assertEqual(self.differ(before, self.whole(textures)), [], "the same twice is not the same")
        for changed in (dict(bumps=0), dict(metallic=0), dict(glossiness=0), dict(highlights=0), dict(line_width=3), dict(skin=5),
                        dict(glows=0), dict(matcaps_painted=0), dict(colour=(1, 0.5, 1, 1)), dict(normals=2), dict(made_of=1),
                        dict(finish=1), dict(matcaps=(4, 4, -1, 4, 4))):
            with self.subTest(changed=changed):
                self.assertGreater(len(self.differ(before, self.whole(textures, **changed))), 5)

    def test_what_shines_by_itself_and_only_where_the_texture_says(self):
        half, black = (texture(bytes([0, 0, 0, 255, red, 0, 0, 255]), 2, 1, made_up.RGBA8) for red in (255, 0))
        shines = dict(shines_where=5, shines=(0.5, 0.5, 0.5))
        before = self.whole([*self.TEXTURES, half])
        found = self.differ(before, self.whole([*self.TEXTURES, half], **shines))
        self.assertGreater(len(found), 500)
        self.assertLess(len(found), 0.9 * math.pi * 45 ** 2, "it shines where the texture is black too")
        self.assertEqual(self.differ(before, self.whole([*self.TEXTURES, black], **shines)), [])
        self.assertEqual(self.differ(before, self.whole([*self.TEXTURES, half], shines=(0.5, 0.5, 0.5))), [], "it shines where nothing says so")

    def test_a_light_along_its_edges_that_is_its_own(self):
        """It takes the place of the other, all round alike, whatever the light."""
        before, own = self.whole(edge=(0, 0, 0)), self.whole(edge=(0, 1, 0))
        self.assertGreater(len(self.differ(self.whole(), before)), 5, "the other is still there")
        greener = [(x, y) for x, y in self.differ(before, own) if own.pixel(x, y)[1] > before.pixel(x, y)[1] + 6]
        for x, y in greener:
            self.assertTrue(40 < math.hypot(x - 120, y - 120) < 50, (x, y))
        around = {round(math.degrees(math.atan2(y - 120, x - 120)) / 45) % 8 for x, y in greener}
        self.assertEqual(around, set(range(8)))

    def test_what_is_marked_on_the_vertices(self):
        before = self.whole()
        for what, marks in (("outline", (60, 128, 0, 0)), ("hair", (255, 128, 32, 0)), ("how far the light goes round", (255, 128, 0, 255))):
            with self.subTest(what=what):
                self.assertGreater(len(self.differ(before, self.whole(shape=ball(marks=marks)))), 5)

    def test_an_outline_can_be_pushed_back(self):
        """Behind a wall just behind the ball, where then nothing of it is left; how far is for the material and the vertex to say."""
        wall = box((-0.8, 0.1, -0.22), (0.8, 1.5, -0.02))
        textures = [plain(255, 255, 255, 255), EVEN, made_of(), DULL]
        lines = []
        for back, mark in ((0, 255), (0.5, 128), (0.5, 255)):
            parts = [part("wall", *wall, sections=[(0, 36, 1)]), part("ball", *ball(middle=(0, 0.8, 0.02), marks=(255, mark, 0, 0)))]
            seen = self.see(character(textures=textures, materials=[
                material(0, look=DRAWN, normals=1, made_of=2, finish=3, line_back=back), material(0)], parts=parts), "", (240, 240))
            lines.append(min(sum(seen.pixel(x, 120)) for x in range(70, 80)))
        self.assertLess(abs(lines[0] - lines[1]), 30)
        self.assertGreater(lines[2], lines[0] + 30)


class Outlines(DrawnLook):
    def line(self, script, size=(240, 240), **more):
        """How many pixels of line there are left of a white box, by how dark they are, and the darkest of them."""
        shape = box((-0.3, 0.3, -0.3), (0.3, 1.3, 0.3))
        textures = [plain(255, 255, 255, 255), EVEN, made_of(shine=0), DULL, plain(255, 255, 255, 255)]
        body = character(textures=textures, materials=[material(0, look=DRAWN, normals=1, made_of=2, finish=3, **more)],
                         parts=[part("box", *shape)])
        seen = self.see(body, script, size)
        row = [seen.pixel(x, size[1] // 2) for x in range(size[0] // 2)]
        light = [((pixel[1] / 255 + 0.055) / 1.055) ** 2.4 for pixel in row]
        return sum(max(0, light[0] - there) for there in light) / light[0], min(row, key=sum)

    def test_they_are_thin_and_there_from_near_and_far(self):
        near, _ = self.line("scroll 9\n", (900, 900))
        usual, _ = self.line("", (900, 900))
        far, _ = self.line("scroll -8\n", (900, 900))
        self.assertTrue(1 < near < 5, near)
        self.assertTrue(0.4 < usual < 2, usual)
        self.assertTrue(0.1 < far < usual, far)
        none, _ = self.line("", (900, 900), line_width=0)
        self.assertLess(none, 0.1)

    def test_they_have_a_colour(self):
        _, darkest = self.line("scroll 9\n", (900, 900), stuffs=[stuff(line=(1, 0.2, 0.2))] * 5)
        self.assertGreater(darkest[0], darkest[1] + 50)


class Shine(DrawnLook):
    def brightest(self, **more):
        seen = self.look("drag -40 0\n", **more)
        return max(sum(seen.pixel(x, y)) for x in range(90, 150) for y in range(90, 150))

    def test_what_is_painted_as_glossy_shines_and_the_rest_does_not(self):
        shining = [stuff(highlight=(1, 1, 1))] * 5
        dull = self.brightest(textures=[GREY, EVEN, made_of(shine=0)], stuffs=shining)
        glossy = self.brightest(textures=[GREY, EVEN, made_of(), plain(255, 200, 0, 255, form=made_up.RGBA8)], stuffs=shining, highlights=0.5)
        self.assertGreater(glossy, dull + 60)

    def test_metal_mirrors_a_ball_that_turns_with_the_camera(self):
        """The left half of the matcap is red and the right half blue; so is what is seen, from wherever it is."""
        matcap = texture(bytes([255, 0, 0, 255, 0, 0, 255, 255] * 2), 2, 2)
        for script in ("", "drag 90 30\n"):
            with self.subTest(script=script):
                seen = self.look(script, [GREY, EVEN, made_of(), DULL, matcap], matcaps=(4,) * 5)
                left, right = seen.pixel(90, 120), seen.pixel(150, 120)
                self.assertGreater(left[0], left[2] + 80)
                self.assertGreater(right[2], right[0] + 80)


class AlongTheEdges(DrawnLook):
    def brighter(self, behind=(), shape=None):
        """The pixels that light along its edges makes brighter, with something behind it or not."""
        pictures = []
        for rim in (0, 1):
            textures = [plain(60, 60, 60, 255), EVEN, made_of(shine=0), DULL]
            stuffs = [stuff(rim=(rim,) * 3)] * 5
            body = character(textures=textures, materials=[material(0, look=DRAWN, normals=1, made_of=2, finish=3, stuffs=stuffs), material()],
                             parts=[part("ball", *(shape or ball())), *behind])
            pictures.append(self.see(body, "", (240, 240)))
        return [(x, y) for y in range(240) for x in range(240) if sum(pictures[1].pixel(x, y)) > sum(pictures[0].pixel(x, y)) + 6]

    def test_it_runs_along_the_silhouette_alone(self):
        found = self.brighter()
        self.assertGreater(len(found), 30)
        for x, y in found:
            self.assertTrue(40 < math.hypot(x - 120, y - 120) < 50, (x, y))

    def test_there_is_none_where_something_lies_close_behind(self):
        """A plate that faces aside, as the border of something round does, before a wall."""
        aside = (0.9, 0.39, 0.195)
        plate = [vertex((x, y, 0.5), uv, normal=aside, tangent=(-0.212, 0, 0.977, 1)) for x, y, uv in
                 ((0.3, 0.5, (0, 0)), (0.3, 1.1, (0, 1)), (-0.3, 1.1, (1, 1)), (-0.3, 0.5, (1, 0)))]
        for behind, wanted in ((0.01, False), (0.2, True)):
            wall = part("wall", *box((-1, 0, 0), (1, 1.6, 0.5 - behind)), sections=[(0, 36, 1)])
            with self.subTest(behind=behind):
                self.assertEqual(len(self.brighter([wall], (plate, [0, 1, 2, 0, 2, 3]))) > 5, wanted)


class SmoothEdges(DrawnLook):
    def test_an_edge_that_moves_by_less_than_a_pixel_does_not_jump(self):
        """A metre is 98 pixels there: 13 steps of an eighth of a pixel, and never more than a third of what there is to change at once."""
        light = lambda value: ((value / 255 + 0.055) / 1.055) ** 2.4
        seen = []
        for step in range(13):
            edge = 0.2 + step / 8 / 98
            shape = box((-0.2, 0.5, -0.3), (edge, 1.1, 0.3))
            body = character(textures=[plain(0, 0, 0, 255)], parts=[part("box", *shape)])
            row = self.see(body, "", (240, 240))
            seen.append([light(row.pixel(x, 120)[1]) for x in range(90, 115)])
        changes = [max(abs(a - b) for a, b in zip(one, other)) for one, other in zip(seen, seen[1:])]
        self.assertLess(max(changes), 0.35)
        self.assertGreater(sum(changes), 0.8, "it did not move at all")


class TheLightGoesRoundWithTheCamera(DrawnLook):
    light_on_stage = False

    def differing(self, script):
        """How many points of the ball look otherwise from there than from before it."""
        inside = [(x, y) for y in range(80, 161) for x in range(80, 161) if (x - 120) ** 2 + (y - 120) ** 2 < 40 ** 2]
        before, there = self.look(), self.look(script)
        return sum(max(abs(a - b) for a, b in zip(before.pixel(x, y), there.pixel(x, y))) > 6 for x, y in inside), len(inside)

    def test_from_every_side_what_is_seen_is_lit_alike(self):
        for pixels in (80, 240, -160):
            with self.subTest(pixels=pixels):
                differing, all_of_it = self.differing(f"drag {pixels} 0\n")
                self.assertLess(differing, all_of_it / 50)

    def test_kept_on_the_stage_it_is_not(self):
        self.light_on_stage = True
        differing, all_of_it = self.differing("drag 240 0\n")
        self.assertGreater(differing, all_of_it / 2)

