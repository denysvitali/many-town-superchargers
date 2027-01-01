"""Build GLBs of the Supercharger posts for the public explorer. No external assets.

Metres, +X towards the parked car, +Y left, +Z up, origin on the pavement.
V4 follows integration/stations.rs. The V2/V3 hoop is measured from photographs.
"""

import argparse
from math import cos, pi, sin, sqrt, tau
from pathlib import Path

from vehicles import Model

# Letters as strokes in a unit cell: left, right, bottom, top.
LETTERS = (
    ((-0.5, 0.5, 0.32, 0.5), (-0.09, 0.09, -0.5, 0.32)),
    tuple((-0.5, 0.5, z, z + 0.18) for z in (-0.5, -0.09, 0.32)),
    (
        *((-0.5, 0.5, z, z + 0.18) for z in (-0.5, -0.09, 0.32)),
        (-0.5, -0.32, 0.09, 0.32),
        (0.32, 0.5, -0.32, -0.09),
    ),
    ((-0.5, -0.32, -0.32, 0.5), (-0.5, 0.5, -0.5, -0.32)),
    (
        (-0.5, 0.5, 0.32, 0.5),
        (-0.5, 0.5, -0.09, 0.09),
        (-0.5, -0.32, -0.5, -0.09),
        (0.32, 0.5, -0.5, -0.09),
    ),
)


def wordmark(m, place, width, height, pitch):
    """Place maps a rightward offset and a height, both from the word centre."""
    for i, strokes in enumerate(LETTERS):
        for a, b, c, d in strokes:
            corners = [
                place((i - 2) * pitch + u * width, v * height)
                for u, v in ((a, c), (b, c), (b, d), (a, d))
            ]
            m.mesh("wordmark", corners, [(0, 1, 2, 3)])


def band(m, material, a, b):
    """Join two closed contours with equal point counts."""
    n = len(a)
    m.mesh(material, [*a, *b], [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])


def hoop(m, n=96):
    """V2 and V3 share a white frame around a red-lined opening."""
    deep = 0.135

    def outer(angle, half, inset=0.0):
        # A tall rounded box under a shallow crowned top.
        c, s = cos(angle), sin(angle)
        w, h, r = half - inset, 0.93 - inset, 0.07
        k = min(w / abs(c) if c else 9, h / abs(s) if s else 9)
        y, z = k * c, k * s
        cy, cz = abs(y) - (w - r), abs(z) - (h - r)
        if cy > 0 and cz > 0 and z > 0:
            f = r / sqrt(cy * cy + cz * cz)
            if f < 1:
                y = (w - r + cy * f) * (1 if y > 0 else -1)
                z = h - r + cz * f
        return y, 0.93 + z - 0.05 * (y / half) ** 2 * max(0, z / 0.93)

    def inner(angle, grow=0.0):
        # Flat-topped opening with a semicircular foot.
        c, s = cos(angle), sin(angle)
        w, top, foot = 0.225 + grow, 0.52 + grow, 0.36
        if s >= 0:
            k = min(w / abs(c) if c else 9, top / s if s else 9)
            y, z = k * c, k * s
            over = max(0, abs(y) - (w - 0.07)) + max(0, z - (top - 0.07))
            shrink = max(0, over - 0.07) * 0.6
            return y * (1 - shrink), 0.96 + z * (1 - shrink)
        y, z = w * c, 0.0
        z = -foot * min(1, -s * 3) if abs(c) > 0.94 else -foot
        drop = sqrt(max(0, w * w - y * y))
        return y, 0.96 + (z if abs(c) > 0.94 else -foot - drop + w * 0.33)

    angles = [tau * i / n for i in range(n)]
    for side in (1, -1):
        turn = angles if side > 0 else angles[::-1]

        def at(points, x, side=side):
            return [(side * x, y, z) for y, z in points]

        rim = [outer(a, 0.41, 0.012) for a in turn]
        edge = [outer(a, 0.41) for a in turn]
        lip = [inner(a, 0.032) for a in turn]
        hole = [inner(a) for a in turn]
        band(m, "enamel", at(rim, deep), at(lip, deep))
        band(m, "enamel", at(edge, deep - 0.012), at(rim, deep))
        band(m, "marker", at(lip, deep), at(lip, deep + 0.006))
        band(m, "marker", at(lip, deep + 0.006), at(hole, deep + 0.002))
        band(m, "brushed", at(edge, 0), at(edge, deep - 0.012))
        band(m, "marker", at(hole, deep + 0.002), at(hole, 0))
        wordmark(
            m,
            lambda u, v, side=side: (side * (deep + 0.002), side * u, 1.665 + v),
            0.082,
            0.066,
            0.104,
        )
    # Holster, handle and the lead looped inside the opening.
    m.box("black", (0, 0.135, 1.36), (0.15, 0.13, 0.17))
    m.box("trim", (0.02, 0.135, 1.24), (0.07, 0.055, 0.15))
    m.box("black", (0, -0.165, 1.385), (0.13, 0.08, 0.13))
    lead = []
    for i in range(33):
        t = i / 32
        z = 1.18 * (1 - sin(pi * t)) + 0.47 * sin(pi * t) + 0.13 * t
        lead.append((0.02 * sin(tau * t), 0.135 - 0.30 * (0.5 - 0.5 * cos(pi * t)), z))
    m.tube("rubber", lead, 0.017, 8)
    m.box("silver", (0, 0, 0.012), (0.36, 0.90, 0.024))


def slab(m):
    """V4 with two enamel covers on a black spine. Its broad faces look along the row."""

    def block(material, centre, size):
        # stations.rs has +X along the row and +Y towards the car.
        (x, y, z), (a, b, c) = centre, size
        m.box(material, (y, -x, z), (b, a, c))

    for side in (1, -1):
        rows = []
        for i in range(41):
            s, c = sin(pi * (i / 40 - 0.5)), cos(pi * (i / 40 - 0.5))
            y, x = 0.340 * s, 0.167 - 0.055 * s * s - 0.031 * s**8
            lo, hi = 0.526 - 0.341 * c, 1.946 - 0.027 * s * s
            rows.append(
                [
                    (y, -side * a, z)
                    for a, z in (
                        (0.070, lo),
                        (x - 0.012, lo),
                        (x, lo + 0.022),
                        (x, hi - 0.012),
                        (x - 0.009, hi),
                        (0.070, hi),
                    )
                ]
            )
        for k in range(5):
            strip = [p for row in rows for p in row[k : k + 2]]
            faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(40)]
            m.mesh("enamel", strip, faces if side < 0 else [f[::-1] for f in faces])

        def face(u, v, side=side):
            s = u / 0.340
            return side * u, -side * (0.1685 - 0.055 * s * s - 0.031 * s**8), 1.61 + v

        wordmark(m, face, 0.046, 0.040, 0.089)
    block("black", (0, 0, 0.962), (0.153, 0.624, 1.924))
    block("black", (0, 0, 0.104), (0.216, 0.678, 0.208))
    block("black", (0, -0.343, 1.75), (0.112, 0.066, 0.144))
    block("trim", (0, 0.356, 1.137), (0.114, 0.061, 0.115))
    # The parked cable wraps around the outside of the lower cover. A
    # centre-plane loop would disappear into the black spine and plinth.
    lead = []
    for i in range(65):
        t = i / 64
        arc = sin(pi * t)
        along = -0.378 * cos(pi * t)
        across = 0.197 * arc**0.65
        high = 1.68 * (1 - t) + 1.10 * t
        lead.append((along, across, high - (high - 0.15) * arc**1.6))
    m.tube("rubber", lead, 0.018, 8)


def export(dest):
    dest.mkdir(parents=True, exist_ok=True)
    for name, build in (("hoop", hoop), ("slab", slab)):
        model = Model(name)
        build(model)
        (dest / f"{name}.glb").write_bytes(model.glb())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("out/site/models"))
    export(parser.parse_args().output)
