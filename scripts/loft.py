"""Cubic sections for the vehicle bodywork, in authoring coordinates."""

from bisect import bisect_right
from itertools import pairwise


def spline(samples):
    """Natural cubic through unevenly spaced samples. Return a scalar function.

    Curvature changes show up as distinct kinks in reflected light strips,
    especially when a glossy bonnet spans many small cross sections.
    """
    xs, ys = zip(*samples)
    h = [b - a for a, b in pairwise(xs)]
    if not h or min(h) <= 0:
        raise ValueError("a spline needs at least two strictly increasing stations")
    d = [(v - u) / w for (u, v), w in zip(pairwise(ys), h)]
    # Tridiagonal system for second derivatives, zero at the two ends.
    c = [0.0]
    q = [0.0]
    for i in range(1, len(xs) - 1):
        den = 2 * (h[i - 1] + h[i]) - h[i - 1] * c[-1]
        c.append(h[i] / den)
        q.append((6 * (d[i] - d[i - 1]) - h[i - 1] * q[-1]) / den)
    q.append(0.0)
    for i in range(len(xs) - 2, 0, -1):
        q[i] -= c[i] * q[i + 1]

    def sample(x):
        i = max(0, min(len(h) - 1, bisect_right(xs, x) - 1))
        t = (x - xs[i]) / h[i]
        return (
            ys[i]
            + t * (ys[i + 1] - ys[i])
            - h[i] ** 2 * t * (1 - t) * ((2 - t) * q[i] + (1 + t) * q[i + 1]) / 6
        )

    return sample


def sections(table):
    """Run independent splines along each channel of a common set of stations."""
    xs, *cols = zip(*table)
    curves = [spline(zip(xs, col)) for col in cols]
    return lambda x: tuple(sample(x) for sample in curves)


def camber(x, start, end, rise):
    """Height of a convex pane above its chord, measured in physical X."""
    t = (x - start[0]) / (end[0] - start[0])
    return start[2] + (end[2] - start[2]) * t + 4 * rise * t * (1 - t)
