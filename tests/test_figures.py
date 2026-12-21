"""More than one figure on the stage: each is drawn as it would be alone, they hide and shadow one another, and what the graphics card has
of one stays there while they are not seen. The others are set down by the script; the viewer itself knows nothing of them."""

import made_up
from made_up import DRAWN, FACE, RGBA8, character, material, part, plain, stuff
from test_character import BLUE, GREEN, RED, OnStage
from test_drawn_look import DULL, EVEN, GREY, DrawnLook, ball, made_of
from test_face import HEAD, PINK, OnAFace, face_map, is_shaded, on_head, plate


def block(name, colour, low, high):
    return character(called=name, textures=[plain(*colour, 255)], parts=[part("block", *made_up.box(low, high))])


class Figures(OnStage):
    def others(self, **bodies):
        for name, body in bodies.items():
            (self.folder / f"{name}.character").write_bytes(body)

    def test_as_many_stand_there_as_are_set_down_each_with_its_own_colours_and_bones(self):
        upright = (-0.1, 0.5, -0.05), (0.1, 1, 0.05)
        self.others(green=block("Green", GREEN, *upright), blue=block("Blue", BLUE, *upright))
        seen = self.see(block("Red", RED, *upright), "figure green.character -0.5 0\nfigure blue.character 0.5 0\n")
        for colour, middle in ((GREEN, 160 + 45), (RED, 160), (BLUE, 160 - 45)):
            self.assert_box(seen, colour, (middle - 9, 101, middle + 9, 148))

    def test_who_is_nearer_hides_who_is_further_whoever_comes_first(self):
        upright = (-0.1, 0.5, -0.05), (0.1, 1, 0.05)
        self.others(green=block("Green", GREEN, *upright))
        for z, colour in ((0.3, GREEN), (-0.3, RED)):
            seen = self.see(block("Red", RED, *upright), f"figure green.character 0 {z}\n")
            self.assertEqual(seen.pixel(160, 125), colour, z)

    def test_who_lies_behind_what_is_seen_through_is_seen_through_it_whoever_comes_first(self):
        pane = character(called="Pane", materials=[material(over=1, colour=(1, 1, 1, 0.5))], textures=[plain(*RED, 255)],
                         parts=[part("pane", *made_up.box((-0.3, 0.4, -0.01), (0.3, 1.1, 0.01)))])
        wall = block("Wall", BLUE, (-0.1, 0.5, -0.05), (0.1, 1, 0.05))
        self.others(pane=pane, wall=wall)
        found = []
        for first, other, z in ((pane, "wall", -0.4), (wall, "pane", 0.4)):
            red, green, blue = self.see(first, f"figure {other}.character 0 {z}\n").pixel(160, 125)
            self.assertGreater(min(red, blue), 100, f"{other}: not both are seen")
            found.append((red, green, blue))
        self.assertEqual(*found)

    def test_who_is_hidden_is_not_seen_and_casts_no_shadow_but_stays_on_the_graphics_card(self):
        upright = (-0.1, 0, -0.05), (0.1, 1, 0.05)
        self.others(green=block("Green", GREEN, *upright))
        red = block("Red", RED, *upright)
        alone = self.see(red)
        self.assertEqual(self.report("seen.txt")["on the graphics card"], "Red")
        self.do("resize 320 240\nfigure green.character 0.5 0\npicture both.png\nhide green.character\npicture hidden.png\nreport hidden.txt\n"
                "figure green.character 0.5 0\npicture again.png\nreport again.txt\n", character=red)
        self.assertEqual(self.picture("hidden.png").rows, alone.rows)
        self.assertNotEqual(self.picture("both.png").rows, alone.rows)
        self.assertEqual(self.picture("again.png").rows, self.picture("both.png").rows)
        for report in ("hidden.txt", "again.txt"):
            self.assertEqual(self.report(report)["on the graphics card"], "Red, Green")

    def test_each_casts_a_shadow_on_the_ground(self):
        upright = (-0.1, 0, -0.05), (0.1, 1, 0.05)
        self.others(green=block("Green", GREEN, *upright))
        red, look_down = block("Red", RED, *upright), "drag 0 60\n"
        one = self.see(red, look_down, (900, 240))
        both = self.see(red, look_down + "figure green.character -2.9 0\n", (900, 240))
        shaded = lambda picture, left, right: sum(
            sum(picture.pixel(x, y)) for y in range(75, 100) for x in range(left, right)) / (25 * (right - left))
        self.assertLess(shaded(both, 690, 710), shaded(one, 690, 710) - 2, "nothing of the second falls on the ground")


class AsIfAlone(DrawnLook):
    def test_who_else_is_there_changes_nothing_of_a_figure_in_the_drawn_look(self):
        """Seen as before down to each pixel, apart from the shadows, whose picture is then a wider one."""
        look = dict(look=made_up.DRAWN, normals=1, made_of=2, finish=3, stuffs=[stuff((0.6, 0.6, 0.6), shadow=(0.3, 0.3, 0.3))] * 5)
        textures = [GREY, EVEN, made_of(), DULL]
        one = character(textures=textures, materials=[material(0, **look)], parts=[part("ball", *ball())])
        small = character(called="Small", textures=[plain(*RED, 255), *textures[1:]], materials=[material(0, **look)],
                          parts=[part("ball", *ball(0.1))])
        (self.folder / "small.character").write_bytes(small)
        alone, both = self.see(one, size=(240, 240)), self.see(one, "figure small.character 0.9 0\n", (240, 240))
        moved = [(x, y) for x, y in self.differ(alone, both) if (x - 120) ** 2 + (y - 120) ** 2 < 44 ** 2]
        self.assertLess(len(moved), 120, "of the 6000 pixels of the ball")


class FacesOfTheirOwn(OnAFace):
    def head(self, name, *parts, materials):
        return character(called=name, bones=[HEAD], textures=[GREY, face_map(255), plain(40, 20, 10, 255), EVEN, made_of(shine=0),
                                                              plain(0, 0, 0, 255, form=RGBA8), plain(230, 190, 180, 255)],
                         materials=materials, parts=parts)

    def test_the_shade_of_the_hair_on_each_face_is_that_of_its_own_hair(self):
        """Two faces side by side, each with hair at another height."""
        def body(name, low):
            shade = on_head("shade", plate((-0.2, low, 0.02), (0.2, low + 0.1, 0.02), marks=(32, 0, 0, 0)), sections=[(0, 6, made_up.SHADES_FACE)])
            return self.head(name, on_head("face", plate((-0.3, 0.3, 0), (0.3, 1.3, 0))), shade,
                             materials=[material(0, look=FACE, face_map=1, stuffs=[PINK] * 5, line_width=0)])

        def shaded(picture, middle):
            return [y for y in range(75, 170) if is_shaded(picture.pixel(middle, y))]
        first, second = body("First", 0.85), body("Second", 0.6)
        (self.folder / "second.character").write_bytes(second)
        both = self.see(first, "figure second.character -0.8 0\n")
        one, other = shaded(both, 160), shaded(both, 160 + round(0.8 * 90.7))
        self.assertTrue(one and other, (one, other))
        self.assertGreater(min(other), max(one), "both have the shade of the same hair")

    def test_a_brow_shows_through_the_hair_of_its_own_head_alone(self):
        hair = on_head("hair", plate((-0.4, 0.5, 0.1), (0.4, 1.1, 0.1), marks=(0, 128, 32, 0)), sections=[(0, 6, 1)])
        brow = on_head("brow", plate((-0.3, 0.3, 0), (0.3, 1.3, 0)))
        looks = [material(2, look=FACE, face_map=1, line_width=0, shows_through=1),
                 material(6, look=DRAWN, normals=3, made_of=4, finish=5, fades=1)]
        own, hair_alone, brow_alone = (self.head(name, *parts, materials=looks)
                                       for name, parts in (("Own", (hair, brow)), ("Hair", (hair,)), ("Brow", (brow,))))
        (self.folder / "hair.character").write_bytes(hair_alone)
        (self.folder / "brow.character").write_bytes(brow_alone)
        through = sum(self.see(own).pixel(160, 120))
        plain_hair = sum(self.see(hair_alone).pixel(160, 120))
        self.assertLess(through, 0.85 * plain_hair)
        for body, other in ((brow_alone, "figure hair.character 0 0\n"), (hair_alone, "figure brow.character 0 0\n")):
            self.assertAlmostEqual(sum(self.see(body, other).pixel(160, 120)), plain_hair, delta=12)


if __name__ == "__main__":
    import unittest
    unittest.main()
