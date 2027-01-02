import math
import unittest

from PIL import Image, ImageDraw

from caps import cap, difference, heading, model, place

SCALE = 0.125


def top(axis, long=0.9, short=0.35):
    big = Image.new("L", (640, 640), 90)
    angle, (x, y) = math.radians(axis), (324, 324)
    along = math.sin(angle), -math.cos(angle)
    corner = lambda a, b: (x + 80 * (a * along[0] - b * along[1]), y + 80 * (a * along[1] + b * along[0]))
    a, b = long / 2, short / 2
    ImageDraw.Draw(big).polygon([corner(a, b), corner(a, -b), corner(-a, -b), corner(-a, b)], fill=250)
    return big.resize((64, 64), Image.Resampling.BOX)


class CapTests(unittest.TestCase):
    def test_reads_the_long_axis(self):
        for axis in (0, 30, 75, 120, 165):
            found = cap(top(axis), (32, 32), SCALE)
            self.assertIsNotNone(found)
            self.assertLess(difference(found, axis), 8)

    def test_rejects_round_tops_plain_ground_and_image_edges(self):
        self.assertIsNone(cap(top(0, 0.6, 0.6), (32, 32), SCALE))
        self.assertIsNone(cap(Image.new("L", (64, 64), 90), (32, 32), SCALE))
        self.assertIsNone(cap(top(0), (3, 32), SCALE))

    def test_axes_wrap_at_half_a_turn(self):
        self.assertEqual(difference(178, 2), 4)
        self.assertEqual(difference(10, 280), 90)

    def test_heading_and_placement_follow_the_scene(self):
        turn = math.radians(-221 / 2)
        self.assertAlmostEqual(heading({"rotation": [0, math.sin(turn), 0, math.cos(turn)]}), 221)
        self.assertEqual(heading({}), 0)
        nodes = [{}, {"translation": [2.5, 0, -1.25]}]
        self.assertEqual(place(nodes, [[30, 0], [10, 10]], SCALE), [(10, 10), (30, 0)])
        self.assertIsNone(place(nodes, [[10, 10], [50, 50]], SCALE))

    def test_mixed_stations_have_no_single_convention(self):
        self.assertEqual(model({}, ["v2", "v3"]), "hoop")
        self.assertIsNone(model({}, ["v3", "v4"]))
        mixed = {"trace": {"model": "hoop", "posts": [{}, {"model": "slab"}]}}
        self.assertIsNone(model(mixed, []))


if __name__ == "__main__":
    unittest.main()
