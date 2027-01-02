import unittest

import numpy as np

import rectify

VIEW = np.array([[0.9, 0.3, 40], [-0.1, 1.4, 20], [0.0001, 0.0009, 1]])
GROUND = np.array([[100, 900], [400, 850], [900, 800], [200, 500], [700, 450], [1000, 300], [500, 200]], float)


def pairs():
    return np.c_[GROUND, rectify.apply(VIEW, GROUND)]


class Rectify(unittest.TestCase):
    def test_recovers_points_outside_the_control(self):
        control = pairs()
        matrix = rectify.fit(control[:, :2], control[:, 2:])
        target = [[650, 650], [1100, 700]]
        np.testing.assert_allclose(rectify.apply(matrix, target), rectify.apply(VIEW, target), atol=1e-6)

    def test_left_out_error_exposes_a_wrong_pair(self):
        control = pairs()
        control[3, 2:] += 30
        residual, unseen = rectify.errors(control)
        self.assertGreater(unseen[3], residual[3])
        self.assertGreater(unseen[3], 30)

    def test_refuses_control_on_one_line(self):
        line = np.array([[x, 2 * x + 5] for x in range(0, 700, 100)], float)
        with self.assertRaisesRegex(ValueError, "one line"):
            rectify.check(np.c_[line, line])

    def test_refuses_a_line_saved_by_a_single_point(self):
        line = np.array([[x, 5] for x in range(0, 700, 100)] + [[300, 900]], float)
        with self.assertRaisesRegex(ValueError, "one line"):
            rectify.check(np.c_[line, line])

    def test_refuses_too_few_pairs(self):
        with self.assertRaisesRegex(ValueError, "at least"):
            rectify.check(pairs()[:5])


if __name__ == "__main__":
    unittest.main()
