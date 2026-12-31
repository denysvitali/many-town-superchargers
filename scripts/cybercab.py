"""Gold show car, closed doors. Coordinates in metres, nose along +X."""

import itertools
from bisect import bisect_right
from math import cos, pi, sin, sqrt


def _span(a, b, n):
    return [a + (b - a) * i / n for i in range(n + 1)]


def _curve(samples):
    """Shape-preserving cubic through the measured silhouette stations."""
    xs, ys = zip(*samples)
    slopes = [(v - u) / (b - a) for a, b, u, v in zip(xs, xs[1:], ys, ys[1:])]
    tangents = [slopes[0]]
    for a, b in itertools.pairwise(slopes):
        tangents.append(2 * a * b / (a + b) if a * b > 0 else 0)
    tangents.append(slopes[-1])

    def sample(x):
        i = max(0, min(len(xs) - 2, bisect_right(xs, x) - 1))
        h = xs[i + 1] - xs[i]
        t = (x - xs[i]) / h
        return (
            ys[i]
            + (ys[i + 1] - ys[i]) * t * t * (3 - 2 * t)
            + h * t * (1 - t) * ((1 - t) * tangents[i] - t * tangents[i + 1])
        )

    return sample


def build(m):
    rear, front = -2.04, 1.92
    # Axle, tyre radius, opening radius, tyre width. Staggered show wheels.
    wheels = [(-1.29, 0.389, 0.453, 0.225), (1.40, 0.337, 0.408, 0.205)]
    # Station, half beam, shoulder, sill of glass, top of glass, crown.
    stations = [
        (rear, 0.790, 0.963, 0.963, 0.963, 0.963),
        (-1.75, 0.847, 0.978, 1.011, 1.036, 1.051),
        (-1.29, 0.874, 0.982, 1.054, 1.131, 1.182),
        (-1.07, 0.868, 0.977, 1.123, 1.165, 1.237),
        (-1.01, 0.865, 0.975, 1.081, 1.179, 1.251),
        (-0.78, 0.849, 0.964, 1.037, 1.231, 1.304),
        (-0.46, 0.835, 0.941, 1.009, 1.294, 1.365),
        (-0.10, 0.833, 0.909, 0.978, 1.320, 1.408),
        (0.14, 0.836, 0.887, 0.958, 1.302, 1.393),
        (0.38, 0.842, 0.860, 0.936, 1.237, 1.324),
        (0.74, 0.852, 0.822, 0.905, 1.045, 1.142),
        (1.02, 0.862, 0.793, 0.879, 0.889, 0.957),
        (1.18, 0.868, 0.777, 0.858, 0.865, 0.911),
        (1.40, 0.870, 0.754, 0.827, 0.843, 0.861),
        (1.68, 0.853, 0.709, 0.746, 0.756, 0.768),
        (front, 0.782, 0.624, 0.624, 0.624, 0.624),
    ]
    beam, shoulder, belt, window, crown = [
        _curve([(row[0], row[k]) for row in stations]) for k in range(1, 6)
    ]
    rocker = _curve(
        [
            (rear, 0.551),
            (-1.76, 0.519),
            (-0.83, 0.383),
            (1.0, 0.316),
            (1.80, 0.322),
            (front, 0.327),
        ]
    )
    floor = _curve(
        [
            (rear, 0.262),
            (-1.76, 0.237),
            (-0.84, 0.151),
            (0.95, 0.144),
            (1.81, 0.174),
            (front, 0.197),
        ]
    )
    rail = _curve(
        [
            (rear, 0.58),
            (-1.4, 0.633),
            (-0.3, 0.610),
            (0.31, 0.602),
            (1.1, 0.692),
            (front, 0.523),
        ]
    )

    def grid(mat, rows, reverse=False):
        n = len(rows[0])
        faces = []
        for i in range(len(rows) - 1):
            for j in range(n - 1):
                k = i * n + j
                face = (k, k + n, k + n + 1, k + 1)
                faces.append(face[::-1] if reverse else face)
        m.mesh(mat, [p for row in rows for p in row], faces)

    def cut(x):
        for axle, radius, opening, _ in wheels:
            d = abs(x - axle)
            if d < opening - 1e-9:
                return (
                    floor(x)
                    + (radius - floor(x)) * min(1, (opening - d) / 0.009)
                    + sqrt(max(0, (opening - 0.009) ** 2 - d * d))
                )
        return floor(x)

    body_x = sorted(
        {round(x, 8) for x in _span(rear, front, 100) + [row[0] for row in stations]}
    )
    xs = body_x.copy()
    for axle, _, opening, _ in wheels:
        xs.extend(axle + (opening - 0.009) * cos(t) for t in _span(0, pi, 54))
        xs.extend([axle - opening, axle + opening])
    xs = sorted({round(x, 8) for x in xs})

    # Insert the exact intersections so the sill and arch meet cleanly.
    sills = []
    start = rear
    for a, b in itertools.pairwise(xs):
        inside = cut(a) < rocker(a)
        if inside != (cut(b) < rocker(b)):
            for _ in range(36):
                mid = (a + b) / 2
                if (cut(mid) < rocker(mid)) == inside:
                    a = mid
                else:
                    b = mid
            if inside:
                sills.append((start, a))
            else:
                start = b
    sills.append((start, front))
    xs = sorted(set(xs + [x for pair in sills for x in pair]))

    def side(x, z, offset=0):
        t = (shoulder(x) - z) / (shoulder(x) - floor(x))
        y = beam(x) + 0.011 * t - 0.045 * t * t
        if z < rocker(x):
            y -= 0.032 * ((rocker(x) - z) / (rocker(x) - floor(x))) ** 3
        return x, s * (y + offset), z

    def line(mat, points, radius):
        m.tube(mat, points, radius, sides=6)

    def end_x(x, u):
        # Sweep the hood and tail in plan without distorting the arch cutouts.
        return x + (
            0.245 * max(0, (x - 1.52) / 0.40) ** 2
            - 0.11 * max(0, (-x - 1.78) / 0.26) ** 2
        ) * (1 - 0.32 * u * u - 0.68 * u**6)

    def upper(x, band, t):
        b = beam(x)
        a = rail(x)
        w = a + 0.048
        low = b - 0.048
        if band == 0:  # creased shoulder to window
            y = b - (b - low) * (0.42 * t + 0.58 * t * t)
            z = shoulder(x) + (belt(x) - shoulder(x)) * t
        elif band == 1:
            y = low + (w - low) * t + 0.009 * sin(pi * t)
            z = belt(x) + (window(x) - belt(x)) * t
        elif band == 2:
            y = w - 0.048 * t
            z = window(x) + (crown(x) - window(x)) * 0.58 * (2 * t - t * t)
        else:
            y = a * (1 - t)
            z = crown(x) - (crown(x) - window(x)) * 0.42 * (1 - t) ** 2
            # Shallow longitudinal swages in the hood and gold roof.
            z -= (
                0.009 * sin(pi * t) ** 2 * min(1, abs(x - rear) * 3, abs(x - front) * 4)
            )
        return end_x(x, y / b), s * y, z

    def roof(x, t):
        # Convex windshield header and cowl.
        warp = max(0, min(1, (x + 0.12) * 3, (1.50 - x) * 3))
        return upper(x + 0.088 * t * (2 - t) * warp, 3, t)

    def tapered_panel(mat, run, bottom, top, steps):
        # Fan into one vertex wherever the strip tapers to a point.
        rows = [
            [(x, bottom(x))]
            if top(x) - bottom(x) < 1e-7
            else [(x, z) for z in _span(bottom(x), top(x), steps)]
            for x in run
        ]
        faces = []
        k = 0
        for row, following in itertools.pairwise(rows):
            for j in range(steps):
                if len(row) == 1:
                    face = (k, k + j + 1, k + j + 2)
                elif len(following) == 1:
                    face = (k + j, k + steps + 1, k + j + 1)
                else:
                    face = (k + j, k + steps + j + 1, k + steps + j + 2, k + j + 1)
                faces.append(face[::-1] if s > 0 else face)
            k += len(row)
        vertices = [
            side(x, z) if mat == "trim" else (x, s * 0.566, z)
            for row in rows
            for x, z in row
        ]
        m.mesh(mat, vertices, faces)

    for s in (-1, 1):
        for axle, radius, opening, width in wheels:
            m.wheel((axle, s * (0.854 - width / 2), radius), radius, width, "cybercab")
            path = [x for x in xs if abs(x - axle) <= opening + 1e-7]
            edge = [side(x, cut(x)) for x in path]
            line("paint", edge, 0.005)
            grid(
                "rubber", [[p, (x, s * 0.566, p[2])] for x, p in zip(path, edge)], s < 0
            )
            # Close the inner face of the wheelhouse above the floor.
            tapered_panel("black", path, floor, cut, 1)

        grid(
            "paint",
            [
                [side(x, z) for z in _span(max(rocker(x), cut(x)), shoulder(x), 7)]
                for x in xs
            ],
            s > 0,
        )
        for left, right in sills:
            run = [x for x in xs if left <= x <= right]
            tapered_panel("trim", run, cut, rocker, 5)
            line("black", [side(x, rocker(x), 0.001) for x in run], 0.006)
        for left, right in [(rear, -1.743), (-0.837, 0.992), (1.808, front)]:
            run = [x for x in xs if left <= x <= right]
            grid(
                "black",
                [[side(x, floor(x)), (x, s * 0.566, floor(x))] for x in run],
                s < 0,
            )
        grid("black", [[(x, 0, floor(x)), (x, s * 0.566, floor(x))] for x in xs], s > 0)

        for band, cuts, steps in [
            (0, [rear, front], 5),
            (1, [rear, -1.07, 1.02, front], 9),
            (2, [rear, front], 5),
            (3, [rear, 0.295, 1.093, front], 16),
        ]:
            for i, (a, b) in enumerate(itertools.pairwise(cuts)):
                run = [a] + [x for x in body_x if a < x < b] + [b]
                grid(
                    "glass" if i == 1 else "paint",
                    [
                        [
                            roof(x, t) if band == 3 else upper(x, band, t)
                            for t in _span(0, 1, steps)
                        ]
                        for x in run
                    ],
                    s > 0,
                )

        for t in (0, 1):
            line("black", [upper(x, 1, t) for x in _span(-1.07, 1.02, 80)], 0.008)
        for x in (-1.07, 1.02):
            line("black", [upper(x, 1, t) for t in _span(0, 1, 10)], 0.007)
        for x in (0.295, 1.093, -0.763):
            line(
                "black",
                [roof(x, t) for t in _span(0, 1, 24)],
                0.006 if x > 0 else 0.003,
            )
        line("black", [roof(x, 0) for x in _span(0.295, 1.093, 40)], 0.007)
        for a, b in [(rear, -1.07), (1.093, front)]:
            line("trim", [upper(x, 2, 1) for x in _span(a, b, 48)], 0.003)

        # Butterfly door, fixed triangular quarter light and camera repeater.
        line(
            "trim",
            [
                side(x, z, 0.001)
                for x, z in zip(
                    _span(-0.242, -0.428, 26),
                    _span(rocker(-0.242), shoulder(-0.428), 26),
                )
            ]
            + [upper(-0.428 - 0.022 * t, 0, t) for t in _span(0.1, 1, 10)],
            0.0035,
        )

        def pillar(t, d, s=s):
            x, y, z = upper(-0.45 - 0.09 * t + d, 1, t)
            return x, y + s * 0.003, z

        grid(
            "black",
            [[pillar(t, d) for d in (-0.033, 0.033)] for t in _span(0, 1, 16)],
            s < 0,
        )
        line("trim", [pillar(t, 0) for t in _span(0, 1, 16)], 0.003)
        line("trim", [upper(-0.54 - 0.02 * t, 2, t) for t in _span(0, 1, 12)], 0.004)
        line(
            "trim",
            [upper(1.02 + 0.061 * t, 0, 1 - t) for t in _span(0, 1, 10)]
            + [
                side(x, z)
                for x, z in zip(
                    _span(1.081, 1.21, 12)[1:],
                    _span(shoulder(1.081), cut(1.21), 12)[1:],
                )
            ],
            0.004,
        )
        pod = [
            side(x, z, 0.007)
            for x, z in [(1.11, 0.747), (1.237, 0.719), (1.165, 0.674)]
        ]
        m.mesh("black", pod, [(0, 1, 2) if s > 0 else (2, 1, 0)])
        line("chrome", pod[:2], 0.004)
        m.ellipsoid("glass", side(1.139, 0.723, 0.011), (0.018, 0.009, 0.014))

        for x, direction in [(front, 1), (rear, -1)]:
            nose = direction == 1
            top = shoulder(x)
            base = rocker(x)

            def fascia(u, z, depth=0, x=x, base=base, direction=direction, s=s):
                y = abs(side(x, z)[1]) * u
                inset = max(0, (base - z) / (base - floor(x))) ** 2
                return (
                    end_x(x, u) + direction * (depth - 0.057 * inset * (1 - u**4)),
                    s * y,
                    z,
                )

            # Keep the plan-view edge shared with the final roof section.
            us = [0.0]
            for band, steps in [(3, 16), (2, 5), (1, 9), (0, 5)]:
                us.extend(
                    abs(upper(x, band, t)[1]) / beam(x) for t in _span(1, 0, steps)[1:]
                )
            for mat, z0, z1 in [("trim", floor(x), base), ("paint", base, top)]:
                grid(
                    mat,
                    [[fascia(u, z) for z in _span(z0, z1, 12)] for u in us],
                    s != direction,
                )

            grid(
                "black",
                [
                    [(x, u * side(x, floor(x))[1], floor(x)), fascia(u, floor(x))]
                    for u in us[:-1]
                ],
                s != direction,
            )

            corner = [
                (x, us[-2] * side(x, floor(x))[1], floor(x)),
                fascia(us[-2], floor(x)),
                side(x, floor(x)),
            ]
            m.mesh("black", corner, [(0, 2, 1) if s == direction else (0, 1, 2)])

            def ribbon(mat, lo, hi, depth, span=1.0, top=top, s=s, direction=direction):
                grid(
                    mat,
                    [
                        [fascia(u, top + k, depth) for k in (lo, hi)]
                        for u in _span(0, span, 48)
                    ],
                    s != direction,
                )

            line("black", [fascia(u, base, 0.002) for u in us], 0.009)
            line("trim", [fascia(u, floor(x) + 0.025, 0.005) for u in us], 0.013)
            if nose:
                ribbon("black", -0.049, -0.002, 0.002)
                ribbon("chrome", -0.045, -0.038, 0.004)
                ribbon("headlight", -0.035, -0.011, 0.005)
                for i in range(5):
                    u = 0.792 + 0.043 * i
                    grid(
                        "headlight",
                        [
                            [fascia(v, top + k, 0.007) for k in (-0.04, -0.006)]
                            for v in (u, u + 0.033)
                        ],
                        s != direction,
                    )
                for mat, width, offset in [
                    ("black", 0.024, 0.002),
                    ("headlight", 0.012, 0.005),
                ]:
                    grid(
                        mat,
                        [
                            [
                                side(
                                    a, shoulder(a) - 0.023 + k * (1 - 0.88 * t), offset
                                )
                                for k in (-width, width)
                            ]
                            for t in _span(0, 1, 14)
                            for a in [front - 0.122 * t]
                        ],
                        s < 0,
                    )
                # Recessed lower cooling slot.
                grid(
                    "black",
                    [
                        [
                            fascia(u * (1 - 0.072 * t), base - 0.086 + 0.073 * t, 0.003)
                            for t in _span(0, 1, 5)
                        ]
                        for u in _span(0, 0.82, 38)
                    ],
                    s != direction,
                )
                for z in (base - 0.065, base - 0.039):
                    line(
                        "trim", [fascia(u, z, 0.007) for u in _span(0, 0.76, 28)], 0.004
                    )
            else:
                ribbon("black", -0.093, -0.003, 0.002)
                ribbon("glass", -0.054, -0.012, 0.004)
                ribbon("red", -0.092, -0.056, 0.005)
                ribbon("tail", -0.083, -0.064, 0.007, 0.985)
                line("black", [side(rear, z) for z in _span(base, top, 24)], 0.004)
                line(
                    "red",
                    [
                        side(a, rocker(a) + 0.016, 0.002)
                        for a in _span(rear, -1.825, 16)
                    ],
                    0.009,
                )
                line("black", [fascia(u, base - 0.039, 0.005) for u in us], 0.018)
                line("trim", [fascia(u, base - 0.069, 0.009) for u in us], 0.012)

    # Dark show plate and small central reversing camera.
    m.box("black", (-2.125, 0, 0.393), (0.070, 0.326, 0.168))
    m.box("trim", (-2.161, 0, 0.393), (0.004, 0.305, 0.149))
    # Narrow gold "019" numerals on the Petersen display car.
    for y, z, height in [(0.052, 0.384, 0.039), (-0.052, 0.402, 0.021)]:
        line(
            "paint",
            [
                (-2.164, y + 0.017 * cos(t), z + height * sin(t))
                for t in _span(0, 2 * pi, 24)
            ],
            0.003,
        )
    line(
        "paint",
        [(-2.164, y, z) for y, z in [(0.011, 0.412), (0, 0.423), (0, 0.345)]],
        0.003,
    )
    line(
        "paint",
        [
            (-2.164, y, z)
            for y, z in [
                (-0.069, 0.402),
                (-0.068, 0.359),
                (-0.06, 0.346),
                (-0.043, 0.345),
            ]
        ],
        0.003,
    )
    for y in (-0.089, 0.089):
        m.ellipsoid("silver", (-2.164, y, 0.453), (0.002, 0.004, 0.004), 10, 6)
    m.ellipsoid("black", (-2.155, 0, 0.93), (0.012, 0.023, 0.014), 16, 8)
    m.ellipsoid("glass", (-2.165, 0, 0.93), (0.005, 0.01, 0.01), 16, 8)
