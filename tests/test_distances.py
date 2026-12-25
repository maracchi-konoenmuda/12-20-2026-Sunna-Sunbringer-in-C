"""How far a place is from triangles, worked out for many at once (tools/measure_driving.py): the same as for one after another, which the checks of the dance went by before."""

import math
import random
import sys
import unittest

import numpy

from hidden_run import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import measure_driving as measured  # noqa: E402


def some(chance, count, wide=1.0):
    return [[chance.uniform(-wide, wide) for _ in range(3)] for _ in range(count)]


class ManyAtOnce(unittest.TestCase):
    def test_a_place_is_as_far_from_each_triangle_as_from_that_one_alone(self):
        """Over its middle, beside a side and beyond a corner; and from one that is only a line or a single spot."""
        chance = random.Random(1)
        a, b, c = (some(chance, 400) for _ in range(3))
        for i in range(0, 400, 20):  # squashed ones among them
            b[i] = a[i] if i % 40 else [x + 1e-12 for x in a[i]]
            c[i] = [2 * x - y for x, y in zip(b[i], a[i])]
        kinds = set()
        for place in some(chance, 40, 2):
            far = measured.far_from_each(numpy.array(place), *map(numpy.array, (a, b, c)))
            for i in range(400):
                alone, shares = measured.nearest_on(place, a[i], b[i], c[i])
                self.assertAlmostEqual(far[i], alone, delta=1e-12)
                kinds.add(sum(share > 0 for share in shares))
        self.assertEqual(kinds, {1, 2, 3})  # nearest to a corner, to a side, and to the inside of one

    def test_it_is_what_can_be_reckoned_by_hand(self):
        a, b, c = (numpy.array([corner]) for corner in ((0, 0, 0), (4, 0, 0), (0, 4, 0)))
        for place, wanted in (((1, 1, 3), 3), ((1, -2, 0), 2), ((-3, -4, 0), 5), ((4, 4, 0), math.sqrt(8)), ((6, 0, 0), 2), ((1, 1, 0), 0)):
            self.assertAlmostEqual(measured.far_from_each(numpy.array(place), a, b, c)[0], wanted, delta=1e-12, msg=str(place))

    def test_of_each_place_the_nearest_of_those_near_it_is_found_and_none_where_none_is_near(self):
        """With more places than are taken at a time."""
        chance = random.Random(2)
        corners = [numpy.array(some(chance, 300)) for _ in range(3)]
        places = numpy.array(some(chance, 200, 1.5))

        def is_near(those):
            return (numpy.abs(corners[0][None] - those[:, None]) < 0.4).all(2)
        far, nearest = measured.nearest_of_many(places, corners, is_near)
        self.assertEqual(len(far), 200)
        without = 0
        for i, place in enumerate(places):
            near = [k for k in range(300) if all(abs(x - y) < 0.4 for x, y in zip(corners[0][k], place))]
            each = {k: measured.nearest_on(list(place), *(list(corner[k]) for corner in corners))[0] for k in near}
            found = [int(k) for which, k in nearest if which == i]
            if not near:
                without += 1
                self.assertEqual((far[i], found), (math.inf, []))
            else:
                self.assertAlmostEqual(far[i], min(each.values()), delta=1e-12)
                self.assertIn(min(each, key=each.get), found)
                self.assertEqual([k for k in found if each[k] > min(each.values()) + 1e-9], [])
        self.assertGreater(without, 5)
        self.assertGreater(200 - without, 100)

    def test_those_that_are_as_near_but_for_the_rounding_are_all_told_in_their_order(self):
        """Which of them is the nearest is then asked of each alone: two with a side between them are as near to a place beside it, and a sum taken another way rounds otherwise."""
        triangle = [numpy.array([corner] * 4, float) for corner in ((0, 0, 0), (1, 0, 0), (0, 1, 0))]
        for corner in triangle:
            corner[1, 2] = -5  # the second is further away,
            corner[2, 2] = -1e-12  # the third as near as the first but for less than counts,
            corner[3, 2] = -1e-6  # and the last is not
        far, nearest = measured.nearest_of_many(numpy.array([(0.2, 0.2, 1.0)]), triangle, lambda those: numpy.ones((len(those), 4), bool))
        self.assertEqual((list(far), nearest.tolist()), ([1.0], [[0, 0], [0, 2]]))

    def test_a_closed_shape_goes_round_a_place_inside_it_once_and_not_round_one_outside(self):
        corners = numpy.array([(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)], float)
        faces = [(0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3)]  # each seen from outside
        every = [corners[[face[k] for face in faces]] for k in (0, 1, 2)]
        self.assertAlmostEqual(measured.goes_round((0.2, 0.2, 0.2), every), 1, delta=1e-12)
        self.assertAlmostEqual(measured.goes_round((0.5, 0.5, 0.5), every), 0, delta=1e-12)
        self.assertAlmostEqual(measured.goes_round((-1, 3, 0.2), every), 0, delta=1e-12)
        open_one = [corner[:3] for corner in every]  # without the side that faces away from the first corner
        self.assertTrue(0.5 < measured.goes_round((0.05, 0.05, 0.05), open_one) < 1)


if __name__ == "__main__":
    unittest.main()
