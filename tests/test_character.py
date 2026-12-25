"""Who stands on the stage: that all of a character's data file comes to be seen as it says, with made-up characters of a few boxes."""

import re
import shutil
import subprocess
import unittest

import made_up
from hidden_run import ROOT, VIEWER, HiddenRun
from made_up import bone, box, character, joint, material, part, plain, texture, vertex

RED, GREEN, BLUE, YELLOW, BLACK = (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (0, 0, 0)
HALF_TURN = (0, 1, 0, 0)  # round y


class OnStage(HiddenRun):
    """Pictures are 240 pixels high, and at the start the camera sees 2.645 m from top to bottom at the middle of the stage, with the
    point 0.8 m above the ground in its middle: so a metre there is 90.7 pixels."""

    def see(self, body, script="", size=(320, 240)):
        self.do(f"resize {size[0]} {size[1]}\n{script}picture seen.png\nreport seen.txt\n", character=body)
        return self.picture("seen.png")

    def box_of(self, picture, colour):
        return picture.box_of(lambda *seen: seen == colour)

    def assert_box(self, picture, colour, wanted, delta=3):
        found = self.box_of(picture, colour)
        self.assertIsNotNone(found, f"nothing is {colour}")
        for a, b in zip(found, wanted):
            self.assertAlmostEqual(a, b, delta=delta, msg=f"{found}, not {wanted}")


class WhatIsSeen(OnStage):
    def test_a_part_stands_where_it_is_with_its_own_texture(self):
        both = [part("low", *box((-0.5, 0.3, -0.05), (0.5, 0.5, 0.05))),
                part("high", *box((-0.1, 0.9, -0.05), (0.1, 1.3, 0.05)), sections=[(0, 36, 1)])]
        seen = self.see(character(textures=[plain(*RED, 255), plain(*BLUE, 255)], materials=[material(0), material(1)], parts=both))
        self.assert_box(seen, RED, (160 - 46, 147, 160 + 46, 167))
        self.assert_box(seen, BLUE, (160 - 9, 74, 160 + 9, 111))

    def test_what_is_only_there_at_times_is_not_shown(self):
        there = part("body", *box((-0.1, 0.5, -0.1), (0.1, 1, 0.1)))
        at_times = part("hammer", *box((0.4, 0.5, -0.1), (0.6, 1, 0.1)), sections=[(0, 36, 1)], shown=0)
        seen = self.see(character(textures=[plain(*RED, 255), plain(*BLUE, 255)], materials=[material(0), material(1)],
                                  parts=[there, at_times]))
        self.assertIsNotNone(self.box_of(seen, RED))
        self.assertIsNone(self.box_of(seen, BLUE))
        report = self.report("seen.txt")
        self.assertEqual((report["shown parts"], report["hidden parts"]), ("body", "hammer"))
        self.assertEqual(report["fills"], "-0.1000 0.5000 -0.1000 to 0.1000 1.0000 0.1000")

    def test_what_has_no_material_is_never_seen(self):
        vertices, indices = box((-0.1, 0.5, -0.1), (0.1, 1, 0.1))
        seen = self.see(character(materials=[material(colour=(0, 0, 0, 1))],
                                  parts=[part("marker", vertices, indices, sections=[(0, 30, made_up.NO_MATERIAL), (30, 3, 0)])]))
        left, top, right, bottom = self.box_of(seen, BLACK)
        # Nothing is darker than the stage but that one triangle, where it is to be seen; and the rim of one pixel round that, as edges are smooth.
        for found, wanted in zip(seen.box_of(lambda *colour: max(colour) < 200), (151, 102, 169, 148)):
            self.assertAlmostEqual(found, wanted, delta=1)
        self.assertNotEqual(seen.pixel(right - 1, top), seen.pixel(left, bottom - 1), "more than one triangle is seen")

    def test_a_part_of_which_nothing_is_drawn_is_not_called_shown(self):
        vertices, indices = box((-0.1, 0.5, -0.1), (0.1, 1, 0.1))
        self.see(character(parts=[part("body", vertices, indices),
                                  part("marker", vertices, indices, sections=[(0, 36, made_up.NO_MATERIAL)])]))
        report = self.report("seen.txt")
        self.assertEqual((report["shown parts"], report["hidden parts"]), ("body", "marker"))

    def test_what_is_nearer_hides_what_is_further_whatever_comes_first(self):
        near, far = box((-0.2, 0.5, 0.2), (0.2, 1, 0.3)), box((-0.2, 0.5, -0.3), (0.2, 1, -0.2))
        for order in (("near", "far"), ("far", "near")):
            with self.subTest(order=order):
                parts = [part(name, *(near if name == "near" else far), sections=[(0, 36, 0 if name == "near" else 1)]) for name in order]
                seen = self.see(character(textures=[plain(*RED, 255), plain(*BLUE, 255)], materials=[material(0), material(1)],
                                          parts=parts))
                self.assertEqual(seen.pixel(160, 125), RED)

    def test_a_texture_lies_the_right_way_round_and_a_piece_of_it_can_be_taken(self):
        """Its first row is at v 0, which the plate has below; and u goes from the left to the right of the picture."""
        sheet = texture(bytes([*RED, 255] * 8 + [*GREEN, 255] * 8) * 8 + bytes([*BLUE, 255] * 8 + [*YELLOW, 255] * 8) * 8, 16, 16)
        plate = [vertex((x, y, 0), uv) for x, y, uv in
                 ((0.5, 0.3, (0, 0)), (0.5, 1.3, (0, 1)), (-0.5, 1.3, (1, 1)), (-0.5, 0.3, (1, 0)))]
        whole = self.see(character(textures=[sheet], parts=[part("plate", plate, [0, 1, 2, 0, 2, 3])]))
        corners = [whole.pixel(x, y) for x, y in ((130, 150), (190, 150), (130, 90), (190, 90))]
        self.assertEqual(corners, [RED, GREEN, BLUE, YELLOW])
        piece = self.see(character(textures=[sheet], materials=[material(0, piece=(0.25, 0.25, 0.125, 0.625))],
                                   parts=[part("plate", plate, [0, 1, 2, 0, 2, 3])]))
        self.assertEqual({piece.pixel(x, y) for x, y in ((130, 150), (190, 150), (130, 90), (190, 90))}, {BLUE})

    def test_a_texture_goes_on_round_and_round(self):
        """So the game has fingernails 1111 rounds of it off."""
        two = texture(bytes([*RED, 255] * 8 + [*BLUE, 255] * 8), 16, 1)
        for u, colour in ((1111.25, RED), (1111.75, BLUE), (-7.25, BLUE)):
            plate = [vertex((x, y, 0), (u, 0)) for x, y in ((0.5, 0.3), (0.5, 1.3), (-0.5, 1.3), (-0.5, 0.3))]
            self.assertEqual(self.see(character(textures=[two], parts=[part("plate", plate, [0, 1, 2, 0, 2, 3])])).pixel(160, 120), colour)

    def test_the_back_is_seen_only_where_it_is_to_be_and_by_its_own_piece(self):
        two = texture(bytes([*RED, 255] * 8 + [*BLUE, 255] * 8), 16, 1)
        plate = [vertex((x, y, 0), (0.25, 0), (0.75, 0)) for x, y in ((0.5, 0.3), (0.5, 1.3), (-0.5, 1.3), (-0.5, 0.3))]
        for both_sides, behind in ((0, False), (1, BLUE)):
            with self.subTest(both_sides=both_sides):
                body = character(textures=[two], materials=[material(0, both_sides=both_sides)],
                                 parts=[part("plate", plate, [0, 1, 2, 0, 2, 3])])
                self.assertEqual(self.see(body).pixel(160, 120), RED)
                from_behind = self.see(body, "drag 240 0\n").pixel(160, 120)
                self.assertEqual(from_behind if both_sides else from_behind in (RED, BLUE), behind)

    def test_what_is_laid_over_lets_through_as_much_as_it_says(self):
        under = part("under", *box((-0.2, 0.5, -0.1), (0.2, 1, 0.1)), sections=[(0, 36, 0)])
        over = part("over", *box((-0.2, 0.5, 0.2), (0.2, 1, 0.3)), sections=[(0, 36, 1)])
        for alpha, wanted in ((0, RED), (255, BLUE)):
            with self.subTest(alpha=alpha):
                seen = self.see(character(textures=[plain(*RED, 255), plain(*BLUE, alpha)],
                                          materials=[material(0), material(1, over=1)], parts=[over, under]))
                self.assertEqual(seen.pixel(160, 125), wanted)

    def test_half_of_what_is_behind_shows_through_what_is_half_there(self):
        """Light is mixed, not its numbers: half the light of 255 is written down as 188."""
        under = part("under", *box((-0.2, 0.5, -0.1), (0.2, 1, 0.1)), sections=[(0, 36, 0)])
        over = part("over", *box((-0.2, 0.5, 0.2), (0.2, 1, 0.3)), sections=[(0, 36, 1)])
        seen = self.see(character(textures=[plain(*RED, 255), plain(*BLUE, 128)], materials=[material(0), material(1, over=1)],
                                  parts=[under, over]))
        for found, wanted in zip(seen.pixel(160, 125), (188, 0, 188)):
            self.assertAlmostEqual(found, wanted, delta=2)

    def test_a_texture_is_read_in_its_own_format(self):
        """Colours as seen come out as they are; those that are light come out as light of that strength looks."""
        solid = box((-0.2, 0.5, -0.1), (0.2, 1, 0.1))
        # One block of BC7 in mode 5, written by hand: both its ends red 100, green 50 and blue 20 of 127, and alpha 255.
        bits, at = 1 << 5, 8
        for value, width in ((100, 7), (100, 7), (50, 7), (50, 7), (20, 7), (20, 7), (255, 8), (255, 8)):
            bits, at = bits | value << at, at + width
        block = bits.to_bytes(16, "little")
        # And one of BC6H in its mode of two plain ends, which are numbers with a point: both a half of red, a quarter of green and no blue.
        floating = (3 | 462 << 5 | 429 << 15 | 462 << 35 | 429 << 45).to_bytes(16, "little")
        for what, wanted in ((plain(128, 64, 200, 255), (128, 64, 200)),
                             (plain(128, 64, 200, 255, form=made_up.RGBA8), (188, 137, 229)),
                             (texture(block, 4, 4, made_up.BC7_SRGB), (201, 100, 40)),
                             (texture(floating, 4, 4, made_up.BC6H), (188, 137, 0))):
            with self.subTest(wanted=wanted):
                seen = self.see(character(textures=[what], parts=[part("solid", *solid)]))
                for found, value in zip(seen.pixel(160, 125), wanted):
                    self.assertAlmostEqual(found, value, delta=1)

    def test_from_afar_the_smaller_sizes_of_a_texture_are_used(self):
        sizes = bytes([*RED, 255] * 64 * 64) + bytes([*BLUE, 255] * 32 * 32) + bytes([*GREEN, 255] * 16 * 16)
        body = character(textures=[texture(sizes, 64, 64, mips=3)], parts=[part("solid", *box((-0.2, 0.6, -0.1), (0.2, 1, 0.1)))])
        self.assertEqual(self.see(body, "scroll 20\n").pixel(160, 120), RED)
        self.assertEqual(self.see(body, "scroll -20\n", (320, 120)).pixel(160, 60), GREEN)

    def test_the_one_whose_name_is_given_is_shown_or_else_the_first(self):
        folder = self.folder / "with data" / "characters"
        folder.mkdir(parents=True)
        for name in ("Zoe", "Abby"):
            (folder / f"{name}.character").write_bytes(character(name, parts=[part("all", *box((0, 0, 0), (1, 1, 1)))]))
        for options, wanted in (((), "Abby"), (("--character", "Zoe"), "Zoe"), (("--character", "Mia"), None)):
            with self.subTest(options=options):
                done = self.run_viewer("report who.txt\n", *options)  # beside them stands "somebody"
                self.assertEqual((done.returncode, done.stderr), (0, ""))
                self.assertEqual(self.report("who.txt").get("character"), wanted)

    def test_sunna_is_shown_if_nobody_is_named_whoever_else_is_there(self):
        """The viewer opened with her while she was the only one. Sunbringer's file, which comes before hers by name, changes nothing in that:
        without a name it is the one whom the program is called after."""
        folder = self.folder / "with data" / "characters"
        folder.mkdir(parents=True)
        for name in ("Sunbringer", "Sunna"):
            (folder / f"{name}.character").write_bytes(character(name, parts=[part("all", *box((0, 0, 0), (1, 1, 1)))]))
        for options, wanted in (((), "Sunna"), (("--character", "Sunbringer"), "Sunbringer"), (("--character", "Sunna"), "Sunna")):
            with self.subTest(options=options):
                done = self.run_viewer("report who.txt\n", *options)
                self.assertEqual((done.returncode, done.stderr), (0, ""))
                self.assertEqual(self.report("who.txt").get("character"), wanted)
        hers = shutil.copy(VIEWER, self.folder / "sunbringer_viewer.exe")
        subprocess.run([hers, "--script", "script.txt", "--processor", "--assets", "with data"], cwd=self.folder, check=True, timeout=60)
        self.assertEqual(self.report("who.txt")["character"], "Sunbringer")


class HowItStands(OnStage):
    """Bones hang from one another, and the parts on them."""

    def test_a_bone_is_moved_turned_and_scaled_by_those_it_hangs_from(self):
        quarter = 0.5 ** 0.5
        bones = [bone("hip", -1, (0, 1, 0)),
                 bone("arm", 0, (0.5, 0, 0), (0, 0, quarter, quarter), (2, 2, 2)),  # a quarter turn from x to y
                 bone("hand", 1, (0.1, 0, 0)), bone("tail", 0, (0, 0, -0.25))]
        self.see(character(bones=bones, parts=[part("all", *box((0, 0, 0), (1, 1, 1)))]))
        report = self.report("seen.txt")
        self.assertEqual([report[f"bone {name}"] for name in ("hip", "arm", "hand", "tail")],
                         ["0.0000 1.0000 0.0000", "0.5000 1.0000 0.0000", "0.5000 1.2000 0.0000", "0.0000 1.0000 -0.2500"])

    def test_a_part_goes_with_the_bones_it_hangs_on(self):
        """The box is given round 0 0 0 and half of it hangs on each of two bones: one a metre up, one 0.4 m aside of that."""
        bones = [bone("up", -1, (0, 1, 0)), bone("aside", 0, (0.4, 0, 0))]
        joints = [joint(1), joint(0)]
        whole = part("whole", *box((-0.1, -0.1, -0.1), (0.1, 0.1, 0.1), (0, 1, 0, 0), (0.5, 0.5, 0, 0)), joints=joints)
        seen = self.see(character(bones=bones, textures=[plain(*RED, 255)], parts=[whole]))
        self.assertEqual(self.report("seen.txt")["fills"], "0.1000 0.9000 -0.1000 to 0.3000 1.1000 0.1000")
        self.assert_box(seen, RED, (160 - 28, 92, 160 - 9, 111))  # whoever faces us has +x on our left

    def test_a_part_is_seen_from_its_bone_first(self):
        """A mesh made a metre up on a bone that is there stays where it was made, though the bone is turned about by then."""
        from_mesh = (1, 0, 0, 0, 0, 1, 0, -1, 0, 0, 1, 0)
        half = part("arm", *box((0.2, 0.9, -0.1), (0.4, 1.1, 0.1)), joints=[joint(0, from_mesh)])
        seen = self.see(character(bones=[bone("up", -1, (0, 1, 0), HALF_TURN)], textures=[plain(*RED, 255)], parts=[half]))
        self.assert_box(seen, RED, (160 + 18, 92, 160 + 37, 111))
        self.assertEqual(self.report("seen.txt")["fills"], "-0.4000 0.9000 -0.1000 to -0.2000 1.1000 0.1000")

    def test_each_part_has_joints_of_its_own(self):
        bones = [bone("left", -1, (-0.5, 0.8, 0)), bone("right", -1, (0.5, 0.8, 0))]
        small = box((-0.1, -0.1, -0.1), (0.1, 0.1, 0.1))
        seen = self.see(character(bones=bones, textures=[plain(*RED, 255), plain(*BLUE, 255)], materials=[material(0), material(1)],
                                  parts=[part("one", *small, joints=[joint(0)]),
                                         part("other", *small, joints=[joint(1)], sections=[(0, 36, 1)])]))
        self.assert_box(seen, RED, (196, 111, 214, 129))
        self.assert_box(seen, BLUE, (106, 111, 124, 129))


class Camera(OnStage):
    """Four plates stand round the middle, each of its own colour: red before, green behind, blue to +x and yellow to -x."""

    @staticmethod
    def plates():
        places = (((-0.3, 0.5, 0.3), (0.3, 1.1, 0.32)), ((-0.3, 0.5, -0.32), (0.3, 1.1, -0.3)),
                  ((0.3, 0.5, -0.3), (0.32, 1.1, 0.3)), ((-0.32, 0.5, -0.3), (-0.3, 1.1, 0.3)))
        return character(textures=[plain(*c, 255) for c in (RED, GREEN, BLUE, YELLOW)], materials=[material(i) for i in range(4)],
                         parts=[part(f"plate {i}", *box(*at), sections=[(0, 36, i)]) for i, at in enumerate(places)])

    def test_a_drag_goes_all_the_way_round(self):
        for pixels, wanted in ((0, RED), (120, BLUE), (240, GREEN), (360, YELLOW), (480, RED), (-120, YELLOW)):
            with self.subTest(pixels=pixels):
                self.assertEqual(self.see(self.plates(), f"drag {pixels} 0\n").pixel(160, 120), wanted)

    def test_what_is_near_goes_the_way_the_mouse_goes(self):
        before = self.box_of(self.see(self.plates()), RED)
        aside = self.box_of(self.see(self.plates(), "drag 20 0\n"), RED)
        self.assertGreater(aside[2], before[2])
        self.see(self.plates(), "drag 0 60\n")
        x, y, z = map(float, self.report("seen.txt")["camera"].split())
        self.assertGreater(y, 3, "dragged down, it should look from above")

    def test_the_wheel_comes_closer_and_goes_back(self):
        sizes = []
        for script in ("scroll -3\n", "", "scroll 3\n", "scroll 6\n"):
            left, _, right, _ = self.box_of(self.see(self.plates(), script), RED)
            sizes.append(right - left)
        self.assertEqual(sizes, sorted(set(sizes)))
        self.see(self.plates(), "scroll 2\nscroll -2\n")
        self.assertEqual(self.report("seen.txt")["camera"], "0.000 1.093 4.190")

    def test_the_right_button_moves_it_aside_and_up_and_down_without_turning(self):
        """Along its own axes: looking down by 4 degrees, up is a little ahead. What is seen goes with the mouse."""
        before = self.box_of(self.see(self.plates()), RED)
        for aside, pixels in ((30, 50), (-40, -50)):
            with self.subTest(pixels=pixels):
                after = self.box_of(self.see(self.plates(), f"drag right {aside} {pixels}\n"), RED)
                report = self.report("seen.txt")
                eye, target = ([float(x) for x in report[name].split()] for name in ("camera", "camera looks at"))
                metres = 2.645 / 240
                for found, wanted in zip(eye, (aside * metres, 1.093 + pixels * metres * 0.9976, 4.19 - pixels * metres * 0.0698)):
                    self.assertAlmostEqual(found, wanted, delta=0.005)
                for found, wanted in zip(eye, target):
                    self.assertAlmostEqual(found - wanted, (0, 0.293, 4.19)[eye.index(found)], delta=0.002)
                for side, moved in ((0, aside), (2, aside), (1, pixels), (3, pixels)):
                    self.assertAlmostEqual(after[side] - before[side], moved, delta=6)  # the plate is 0.3 m nearer than the point looked at

    def test_it_stays_above_the_ground_and_at_a_distance(self):
        for script in ("drag 0 -5000\n", "drag right 0 -5000\ndrag 0 -5000\n", "drag 0 -5000\ndrag right 0 -5000\n",
                       "drag 0 -5000\nscroll -200\n", "scroll 200\ndrag right 0 -5000\ndrag 0 -5000\n", "drag 0 5000\nscroll 200\n"):
            with self.subTest(script=script):
                self.see(self.plates(), script)
                report = self.report("seen.txt")
                eye, target = ([float(x) for x in report[name].split()] for name in ("camera", "camera looks at"))
                self.assertGreaterEqual(eye[1], 0.049)
                distance = sum((a - b) ** 2 for a, b in zip(eye, target)) ** 0.5
                self.assertTrue(0.09 < distance < 12.01, distance)  # how near it comes to them: test_camera.py

    def test_a_drag_means_the_same_at_every_size_of_the_window(self):
        places = set()
        for height in (120, 480):
            self.see(self.plates(), f"drag {height // 4} {height // 8}\n", (320, height))
            places.add(self.report("seen.txt")["camera"])
        self.assertEqual(len(places), 1, places)

    def test_the_mouse_does_the_same_in_the_real_window(self):
        script = "resize 640 480\ndrag 100 40\nscroll 3\ndrag right -10 60\nscroll -1\nscroll right 2\nscroll left -3\npicture {0}.png\nreport {0}.txt\n"
        self.do(script.format("without"), character=self.plates())
        done = self.run_viewer(script.format("with"), "--window", character=self.plates())
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual(self.report("with.txt")["camera"], self.report("without.txt")["camera"])
        self.assertNotEqual(self.report("with.txt")["camera"], "0.000 1.093 4.190")
        self.assertEqual(*((self.folder / f"{name}.png").read_bytes() for name in ("with", "without")))

    def test_what_a_script_cannot_ask_of_the_mouse(self):
        for wrong in ("drag", "drag 1", "drag left 1 1", "drag 1 1 1", "drag 99999 0", "scroll", "scroll right", "scroll up 1", "scroll nan", "scroll 1e9", "scroll up"):
            with self.subTest(wrong=wrong):
                done = self.run_viewer(f"{wrong}\n")
                self.assertEqual(done.returncode, 1)
                self.assertIn("line 1", done.stderr)


class OneEngineForAll(unittest.TestCase):
    def test_nobody_is_named_in_the_viewers_code(self):
        """What differs between characters is in their files. The names here are those the game's files use."""
        for path in sorted((ROOT / "src").iterdir()):
            text = path.read_text(encoding="utf-8")
            for project in ("Sunna in C", "SunnaViewer", "SunnaInC", "sunna_viewer"):
                text = text.replace(project, "")
            named = re.findall(r"(?i)sunna|summer|sunbringer|lindverne|campus|robin|cuteness|tea.?break|bip001|bone_root|\b(?:skn|ctr|mat)_\w+", text)
            self.assertEqual(named, [], path.name)


if __name__ == "__main__":
    unittest.main()
