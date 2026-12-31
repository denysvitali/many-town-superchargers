"""Original Highland exterior loft. Metres, nose along +X, left along +Y."""

import itertools
from bisect import bisect_right
from functools import lru_cache
from math import cos, exp, hypot, pi, sin

# Longitudinal stations: crown, roof rail, rail half-width, window sill,
# shoulder crease, body half-width. The rail continues as a wing ridge.
_SECTIONS = [
    (-2.36, 1.004, 0.985, 0.693, 0.958, 0.924, 0.854),
    (-2.30, 1.018, 1.002, 0.696, 0.971, 0.929, 0.872),
    (-2.18, 1.014, 1.008, 0.708, 0.982, 0.935, 0.896),
    (-1.92, 1.034, 1.026, 0.722, 0.993, 0.942, 0.918),
    (-1.72, 1.088, 1.065, 0.716, 0.999, 0.940, 0.925),
    (-1.46, 1.184, 1.147, 0.675, 0.995, 0.929, 0.925),
    (-1.15, 1.301, 1.251, 0.638, 0.982, 0.910, 0.920),
    (-0.83, 1.389, 1.334, 0.614, 0.971, 0.888, 0.907),
    (-0.53, 1.430, 1.375, 0.602, 0.962, 0.866, 0.903),
    (-0.26, 1.436, 1.385, 0.600, 0.955, 0.849, 0.902),
    (0.02, 1.424, 1.370, 0.608, 0.948, 0.834, 0.901),
    (0.26, 1.376, 1.324, 0.625, 0.941, 0.821, 0.902),
    (0.52, 1.277, 1.229, 0.651, 0.935, 0.811, 0.904),
    (0.8, 1.141, 1.106, 0.690, 0.929, 0.804, 0.908),
    (1.05, 1.014, 0.990, 0.726, 0.920, 0.800, 0.914),
    (1.23, 0.937, 0.947, 0.739, 0.900, 0.799, 0.918),
    (1.50, 0.892, 0.911, 0.744, 0.865, 0.791, 0.921),
    (1.80, 0.841, 0.852, 0.747, 0.810, 0.750, 0.914),
    (2.02, 0.783, 0.786, 0.743, 0.746, 0.675, 0.901),
    (2.22, 0.700, 0.715, 0.729, 0.679, 0.610, 0.873),
    (2.32, 0.643, 0.665, 0.707, 0.636, 0.569, 0.844),
    (2.36, 0.598, 0.620, 0.692, 0.602, 0.555, 0.820),
]
_AXLES = (-1.383, 1.492)
_END = 2.36


def _mix(a, b, t):
    return a + (b - a) * t


def _ramp(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def _steps(n):
    return [i / n for i in range(n + 1)]


def _curve(table, x):
    """Cubic Hermite interpolation through unequally spaced sections."""
    i = min(len(table) - 2, max(0, bisect_right(table, (x, float("inf"))) - 1))
    a, b = table[i : i + 2]
    p, q = table[max(0, i - 1)], table[min(len(table) - 1, i + 2)]
    t = (x - a[0]) / (b[0] - a[0])
    h = t * (1 - t) * (b[0] - a[0])
    return tuple(
        _mix(a[j], b[j], _ramp(t))
        + h
        * ((1 - t) * (b[j] - p[j]) / (b[0] - p[0]) - t * (q[j] - a[j]) / (q[0] - a[0]))
        for j in range(1, len(a))
    )


@lru_cache(maxsize=1024)
def _section(x):
    return _curve(_SECTIONS, x)


def _arch(x):
    return min(abs(x - a) for a in _AXLES)


def _floor(x):
    return 0.138 + 0.067 * _ramp((abs(x) - 1.87) / 0.49)


def _nose(x, y, z):
    # Round off each end in plan, rolling the valances under the bumpers.
    if x > 1.89:
        setback = _curve(
            [
                (0.20, 0.09),
                (0.24, 0.058),
                (0.32, 0.074),
                (0.39, 0.031),
                (0.50, 0),
                (0.555, 0.002),
                (0.63, 0.029),
                (0.95, 0.16),
            ],
            min(z, 0.95),
        )[0]
        return x - ((x - 1.89) / 0.47) ** 1.26 * (0.274 * (y / 0.86) ** 4 + setback)
    if x < -1.81:
        setback = _curve(
            [
                (0.20, 0.125),
                (0.32, 0.062),
                (0.46, 0.009),
                (0.54, 0),
                (0.60, 0.022),
                (0.66, 0.070),
                (0.82, 0.084),
                (0.91, 0.053),
                (0.98, 0.027),
                (1.03, 0.039),
            ],
            min(z, 1.03),
        )[0]
        return x + ((-x - 1.81) / 0.55) ** 1.32 * (0.252 * (y / 0.86) ** 4 + setback)
    return x


def _side(x, z, s, lift=0):
    *_, shoulder, width = _section(x)
    # Rocker, shallow dished door skin, and a sharp upper character line.
    t = (z - 0.138) / (shoulder - 0.138)
    inset = _curve(
        [
            (0, 0.088),
            (0.075, 0.044),
            (0.104, 0.042),
            (0.16, 0.026),
            (0.29, 0.014),
            (0.355, 0.015),
            (0.45, 0.029),
            (0.63, 0.031),
            (0.90, 0.007),
            (1, 0),
        ],
        t,
    )[0]
    d = hypot(_arch(x), max(0, z - 0.34))
    inset *= 0.21 + 0.79 * _ramp((d - 0.38) / 0.21)
    # Flat lip and a shallow bevel just outside the stamped arch.
    inset += (
        0.005
        * _ramp((d - 0.399) / 0.035)
        * (1 - _ramp((d - 0.434) / 0.09))
        * (1 - t**6)
    )
    y = width - inset + lift
    return _nose(x, y, z), s * y, z


def _flank(x, t, s, lift=0):
    _, _, _, belt, shoulder, width = _section(x)
    z = _mix(shoulder, belt, t)
    y = width - 0.071 * t**1.75 + lift
    return _nose(x, y, z), s * y, z


def _pillar(x, t, s, lift=0):
    _, rail, yr, belt, _, width = _section(x)
    y = _mix(width - 0.071, yr, t) + 0.071 * t * (1 - t) + lift
    z = _mix(belt, rail, t)
    return _nose(x, y, z), s * y, z


def _top(x, u, lift=0):
    crown, rail, yr, *_ = _section(x)
    y = yr * u
    z = _mix(crown, rail, u * u * (0.65 + 0.35 * u * u)) + lift
    return _nose(x, y, z), y, z


def _end(e, u, z, lift=0):
    x = e * _END
    y = u * _side(x, z, 1)[1]
    return _nose(x, y, z) + e * lift, y, z


def _grid(m, mat, rows, flip=False):
    """Rows advance along the first tangent, columns along the second."""
    n = len(rows[0])
    faces = []
    for i in range(len(rows) - 1):
        for j in range(n - 1):
            k = i * n + j
            f = (k, k + n, k + n + 1, k + 1)
            faces.append(f[::-1] if flip else f)
    m.mesh(mat, [v for row in rows for v in row], faces)


def _body(m):
    # Add angular samples at the vertical tangents of both wheel openings.
    xs = {
        _mix(-_END, _END, t) for t in _steps(122) if _arch(_mix(-_END, _END, t)) > 0.374
    }
    for a in _AXLES:
        xs.update(a + 0.374 * cos(pi * t) for t in _steps(32))
    xs = sorted(xs)
    _grid(m, "paint", [[_top(x, 2 * u - 1) for u in _steps(24)] for x in xs])
    for s in (-1, 1):
        _grid(
            m,
            "paint",
            [
                [_flank(x, t, s) for t in _steps(5)]
                + [_pillar(x, t, s) for t in _steps(8)[1:]]
                for x in xs
            ],
            s > 0,
        )
        for a in _AXLES:
            m.wheel((a, s * 0.792, 0.335), 0.335, 0.235, "model3")
            opening = [(a - 0.374, _floor(a - 0.374))]
            opening += [
                (a - 0.374 * cos(pi * t), 0.34 + 0.374 * sin(pi * t))
                for t in _steps(32)
            ]
            opening += [(a + 0.374, _floor(a + 0.374))]
            rim = [_side(x, z, s) for x, z in opening]
            _grid(
                m,
                "paint",
                [[p, (x, s * 0.875, z)] for p, (x, z) in zip(rim, opening)],
                s < 0,
            )
            liner = [(x, s * 0.614, z) for x, z in opening]
            _grid(
                m,
                "rubber",
                [[(x, s * 0.875, z), p] for p, (x, z) in zip(liner, opening)],
                s < 0,
            )
            m.mesh(
                "rubber", liner, [(0, i, i + 1)[::s] for i in range(1, len(liner) - 1)]
            )

        # Duplicate boundary stations so each arch has straight lower jambs.
        edges = [-_END] + [a + d for a in _AXLES for d in (-0.374, 0.374)] + [_END]
        for i, (lo, hi) in enumerate(itertools.pairwise(edges)):
            stations = [x for x in xs if lo <= x <= hi]
            rows = []
            for x in stations:
                base = _floor(x)
                if i % 2:
                    base = 0.34 + max(0, 0.374**2 - _arch(x) ** 2) ** 0.5
                rows.append(
                    [_side(x, _mix(base, _section(x)[4], t), s) for t in _steps(15)]
                )
            _grid(m, "paint", rows, s > 0)
            if not i % 2:
                _grid(
                    m,
                    "trim",
                    [
                        [
                            (_nose(x, y, z), y, z)
                            for t in _steps(4)
                            for y in [_mix(row[0][1], s * 0.614, t)]
                        ]
                        for x, row in zip(stations, rows)
                        for z in [_floor(x)]
                    ],
                    s < 0,
                )
        _grid(
            m,
            "trim",
            [
                [_side(x, z, s, 0.003) for z in (0.138, 0.18, 0.199)]
                for x in [_mix(-1.009, 1.118, t) for t in _steps(40)]
            ],
            s > 0,
        )
    for lo, hi, n in [(-_END, -1.81, 16), (-1.81, 1.89, 1), (1.89, _END, 16)]:
        stations = [lo] + [x for x in xs if lo < x < hi] + [hi]
        _grid(
            m,
            "black",
            [
                [
                    (_nose(x, y, _floor(x)), y, _floor(x))
                    for y in [0.614 * (2 * u - 1) for u in _steps(n)]
                ]
                for x in stations
            ],
            True,
        )
    for e in (-1, 1):
        x = e * _END
        shoulder = _section(x)[4]
        _grid(
            m,
            "paint",
            [
                [_end(e, 2 * u - 1, _mix(_floor(x), shoulder, t)) for t in _steps(24)]
                for u in _steps(48)
            ],
            e < 0,
        )
        # Close the curved brow above the bumper, matching the loft boundary.
        for s in (-1, 1):
            border = [_top(x, s * t) for t in _steps(12)]
            border += [_pillar(x, t, s) for t in reversed(_steps(8)[:-1])]
            border += [_flank(x, t, s) for t in reversed(_steps(5)[1:-1])]
            rows = [
                [
                    (_nose(x, y, z), y, z)
                    for t in _steps(5)
                    for z in [_mix(shoulder, h, t)]
                ]
                for _, y, h in border
            ]
            _grid(m, "paint", rows, e * s < 0)
            m.mesh(
                "paint",
                rows[-1] + [_flank(x, 0, s)],
                [(i, 6, i + 1)[:: e * s] for i in range(5)],
            )


def _line(m, material, points, radius):
    m.tube(material, points, radius, 6)


def _windows(m):
    # Swept screen edges and black ceramic frit around the panoramic roof.
    for begin, end, bow1, bow2 in [
        (-1.884, -0.71, 0.186, 0.025),
        (-0.692, 0.278, 0.025, -0.032),
        (0.296, 1.282, -0.032, -0.182),
    ]:

        def screen(t, u, begin=begin, end=end, bow1=bow1, bow2=bow2):
            return _top(
                _mix(begin + bow1 * u * u, end + bow2 * u * u, t), 0.968 * u, 0.004
            )

        _grid(
            m, "glass", [[screen(t, 2 * u - 1) for u in _steps(26)] for t in _steps(23)]
        )
        for t in (0, 1):
            _line(m, "trim", [screen(t, 2 * u - 1) for u in _steps(32)], 0.008)
        for s in (-1, 1):
            _line(m, "trim", [screen(t, s) for t in _steps(28)], 0.009)

    shape = [
        (-1.633, 0.55, 0.57),
        (-1.59, 0.383, 0.655),
        (-1.43, 0.155, 0.765),
        (-1.26, 0.072, 0.835),
        (-0.94, 0.034, 0.878),
        (-0.45, 0.022, 0.895),
        (0.1, 0.022, 0.891),
        (0.42, 0.032, 0.854),
        (0.72, 0.058, 0.759),
        (0.89, 0.083, 0.583),
        (1.0, 0.114, 0.335),
        (1.045, 0.15, 0.17),
    ]
    for s in (-1, 1):

        def pane(x, t, lift=0.006, s=s):
            low, high = _curve(shape, x)
            return _pillar(x, _mix(low, high, t), s, lift)

        samples = [_mix(-1.633, 1.045, t) for t in _steps(62)]
        _grid(m, "glass", [[pane(x, t) for t in _steps(9)] for x in samples], s > 0)
        for t in (0, 1):
            _line(m, "trim", [pane(x, t) for x in samples], 0.012)
        for x1, x2, w in [
            (-1.268, -1.314, 0.022),
            (-0.269, -0.352, 0.069),
            (0.871, 0.793, 0.017),
        ]:
            _grid(
                m,
                "black",
                [
                    [
                        pane(_mix(x1, x2, t) + w * (2 * u - 1), t, 0.011)
                        for t in _steps(12)
                    ]
                    for u in _steps(4)
                ],
                s > 0,
            )
            _line(
                m,
                "rubber",
                [pane(_mix(x1, x2, t) + w, t, 0.014) for t in _steps(12)],
                0.003,
            )


def _doors(m, s):
    # Gaps across three distinct zones of the side skin.
    for x, lean, path in [
        (
            -1.268,
            -0.079,
            [
                (0.21, -0.847),
                (0.235, -0.93),
                (0.34, -1.04),
                (0.62, -1.208),
                (0.78, -1.306),
                (0.90, -1.357),
            ],
        ),
        (
            -0.269,
            0.045,
            [(0.21, -0.172), (0.42, -0.178), (0.67, -0.194), (0.84, -0.224)],
        ),
        (0.975, 0.047, [(0.21, 0.989), (0.38, 1.013), (0.62, 1.024), (0.80, 1.022)]),
    ]:
        seam = [_flank(x + lean * (1 - t), t, s, 0.002) for t in reversed(_steps(8))]
        # Follow the concave door rather than bridging it with straight chords.
        seam += [
            _side(_curve(path, z)[0], z, s, 0.002)
            for t in _steps(25)
            for z in [_mix(path[-1][0], path[0][0], t)]
        ]
        _line(m, "rubber", seam, 0.003)
    _line(
        m,
        "rubber",
        [_side(_mix(-0.847, 0.989, t), 0.21, s, 0.002) for t in _steps(42)],
        0.003,
    )
    for x in (-1.085, -0.032):

        def handle(t, u, x=x):
            a = x + 0.211 * t
            v = 0.51 + 0.15 * t + (0.06 + 0.049 * exp(-(((t - 0.17) / 0.23) ** 2))) * u
            return _flank(a, v, s, 0.005)

        _grid(
            m, "trim", [[handle(t, u) for u in (-1, 0, 1)] for t in _steps(14)], s > 0
        )
        _line(
            m,
            "black",
            [
                handle(t, u)
                for u in (-1, 1)
                for t in (_steps(14) if u < 0 else reversed(_steps(14)))
            ],
            0.003,
        )
    # Repeater camera and side indicator.
    _grid(
        m,
        "trim",
        [
            [
                _side(
                    1.067 + 0.166 * t,
                    0.776 - 0.044 * t + u * (0.004 + 0.047 * t),
                    s,
                    0.006,
                )
                for u in (0, 1)
            ]
            for t in _steps(10)
        ],
        s > 0,
    )
    _line(m, "silver", [_side(x, 0.776, s, 0.011) for x in (1.083, 1.205)], 0.004)
    m.ellipsoid("black", _side(1.183, 0.76, s, 0.01), (0.022, 0.011, 0.012), 12, 6)
    # Mirror on its swept pedestal, with a painted cap and recessed rear face.
    m.tube(
        "trim",
        [
            (0.887, s * 0.812, 0.944),
            (0.850, s * 0.911, 0.967),
            (0.791, s * 0.957, 0.987),
        ],
        0.024,
    )
    m.ellipsoid("trim", (0.795, s * 0.948, 0.993), (0.077, 0.0965, 0.055), 18, 10)
    m.ellipsoid("paint", (0.801, s * 0.948, 1.008), (0.074, 0.096, 0.052), 18, 10)
    m.ellipsoid("silver", (0.743, s * 0.948, 1.003), (0.024, 0.081, 0.041), 18, 10)


def _front(m, s):
    # Lamp lens follows the rolled wing. Coordinates continue past the hood
    # ridge onto the adjacent wing, so the tip is visible in profile.
    def wing(x, u, lift):
        if u <= 1:
            return _top(x, s * u, lift)
        if u <= 1.14:
            a, y, z = _pillar(x, 1 - (u - 1) / 0.14, s)
        else:
            a, y, z = _flank(x, 1 - (u - 1.14) / 0.10, s)
        return a, y + s * lift * (u - 1) * 4, z + lift

    outline = [
        (0, 2.301, 2.307),
        (0.19, 2.177, 2.286),
        (0.42, 2.104, 2.247),
        (0.70, 2.008, 2.18),
        (0.88, 1.922, 2.084),
        (1, 1.867, 1.877),
    ]

    def lens(t, v, h=0.006):
        a, b = _curve(outline, t)
        return wing(_mix(a, b, v), 0.553 + 0.633 * t, h)

    _grid(m, "black", [[lens(t, v) for v in _steps(8)] for t in _steps(32)], s > 0)
    _grid(
        m,
        "glass",
        [
            [lens(t, v, 0.009) for v in (0.08, 0.4, 0.67, 0.93)]
            for t in [0.035 + 0.935 * u for u in _steps(32)]
        ],
        s > 0,
    )
    for v, r, mat in [(0.78, 0.008, "headlight"), (0.62, 0.004, "silver")]:
        _line(
            m,
            mat,
            [
                lens(t, v - 0.48 * _ramp((t - 0.78) / 0.18), 0.014)
                for t in [0.077 + 0.872 * u for u in _steps(36)]
            ],
            r,
        )
    for t in (0.39, 0.51, 0.63):
        _line(m, "chrome", [lens(t + a, 0.31, 0.014) for a in (-0.042, 0.042)], 0.009)
    _line(
        m,
        "trim",
        [wing(_mix(1.10, 2.246, t), 0.952 - 0.312 * t**3, 0.002) for t in _steps(32)],
        0.003,
    )
    _line(
        m,
        "trim",
        [_top(2.278 - 0.032 * t * t, s * 0.64 * t, 0.002) for t in _steps(14)],
        0.003,
    )

    # Thin under-bumper air slot, flared lip and horizontal internal vanes.
    def slot(t, v):
        h = 0.082 * (1 - 0.97 * t**8)
        return _end(1, s * 0.785 * t, 0.286 + 0.028 * t * t + h * (v - 0.5), 0.005)

    _grid(m, "black", [[slot(t, v) for v in _steps(6)] for t in _steps(28)], s < 0)
    for v in (0.08, 0.36, 0.68):
        _line(m, "trim", [slot(t, v) for t in _steps(24)], 0.005)
    _line(
        m,
        "paint",
        [_end(1, s * t, 0.236 + 0.027 * t * t, 0.002) for t in _steps(32)],
        0.011,
    )


def _rear(m, s):
    # Smoked C-shaped lamp with a red perimeter, inner light guide and
    # separate wraparound reflector on the rear quarter.
    def lamp(u, z, h=0.007):
        return _end(-1, s * u, z, h)

    shape = [
        (0.36, 0.891, 0.895),
        (0.43, 0.875, 0.911),
        (0.62, 0.871, 0.917),
        (0.755, 0.855, 0.919),
        (0.80, 0.787, 0.919),
        (0.85, 0.77, 0.917),
        (0.93, 0.774, 0.91),
        (1, 0.793, 0.906),
    ]

    def housing(t, v):
        u = 0.36 + 0.64 * t
        return lamp(u, _mix(*_curve(shape, u), v))

    _grid(m, "black", [[housing(t, v) for v in _steps(10)] for t in _steps(48)], s > 0)
    lower = [
        (0.55, 0.780, 0.783),
        (0.64, 0.769, 0.790),
        (0.78, 0.768, 0.799),
        (0.85, 0.77, 0.80),
    ]
    _grid(
        m,
        "black",
        [
            [lamp(u, _mix(*_curve(lower, u), v), 0.006) for v in _steps(3)]
            for u in [0.55 + 0.30 * t for t in _steps(20)]
        ],
        s > 0,
    )
    for mat, r, h, path in [
        (
            "tail",
            0.011,
            0.015,
            [
                (0.399, 0.894),
                (0.55, 0.901),
                (0.715, 0.902),
                (0.801, 0.90),
                (0.841, 0.89),
                (0.86, 0.872),
                (0.89, 0.79),
                (0.832, 0.782),
                (0.685, 0.78),
                (0.598, 0.783),
            ],
        ),
        (
            "red",
            0.012,
            0.016,
            [(0.86, 0.895), (0.887, 0.873), (0.924, 0.793), (0.893, 0.79)],
        ),
        (
            "silver",
            0.008,
            0.016,
            [
                (0.483, 0.885),
                (0.72, 0.885),
                (0.786, 0.882),
                (0.823, 0.867),
                (0.845, 0.804),
            ],
        ),
    ]:
        points = []
        for (u, z), (a, b) in itertools.pairwise(path):
            points.extend(lamp(_mix(u, a, t), _mix(z, b, t), h) for t in _steps(6)[:-1])
        _line(m, mat, points + [lamp(*path[-1], h)], r)
    for mat, lo, hi, start, length in [
        ("black", 0.793, 0.906, 0, 0.36),
        ("red", 0.815, 0.857, 0.018, 0.224),
    ]:
        _grid(
            m,
            mat,
            [
                [
                    _side(
                        -_END + start + length * t,
                        _mix(lo + (hi - lo) * 0.93 * t**2, hi + 0.014 * t, v),
                        s,
                        0.005 if mat == "black" else 0.009,
                    )
                    for v in _steps(4)
                ]
                for t in _steps(22)
            ],
            s > 0,
        )
    _line(
        m,
        "trim",
        [
            lamp(u, z, 0.003)
            for u, z in [
                (0.60, 0.77),
                (0.56, 0.679),
                (0.54, 0.652),
                (0.51, 0.642),
                (0, 0.642),
            ]
        ],
        0.003,
    )
    _line(
        m,
        "trim",
        [_flank(_mix(-2.33, -1.66, t), 0.06 + 0.88 * t, s, 0.002) for t in _steps(20)],
        0.003,
    )

    # Lower diffuser and outboard reflectors.
    def skirt(t, v):
        return lamp(t, _mix(0.206, 0.395 - 0.167 * _ramp((t - 0.68) / 0.29), v), 0.005)

    _grid(m, "trim", [[skirt(t, v) for v in _steps(9)] for t in _steps(36)], s > 0)
    _line(m, "black", [skirt(t, 0.94) for t in _steps(34)], 0.009)
    _line(
        m,
        "red",
        [lamp(0.431 + 0.264 * t, 0.361 - 0.012 * t, 0.014) for t in _steps(12)],
        0.012,
    )
    _line(
        m,
        "black",
        [lamp(0.73 * t, 0.252 - 0.02 * t * t, 0.009) for t in _steps(24)],
        0.013,
    )


def _badges(m):
    # Split arc and tapered stem on the hood.
    for s in (-1, 1):
        _line(
            m,
            "chrome",
            [_top(2.14 + 0.015 * t * t, s * 0.077 * t, 0.004) for t in _steps(10)],
            0.003,
        )
        _grid(
            m,
            "chrome",
            [
                [
                    _top(
                        2.152 + 0.014 * t * t + v * (0.009 + 0.054 * (1 - t) ** 9),
                        s * 0.073 * t,
                        0.005,
                    )
                    for v in (0, 1)
                ]
                for t in _steps(20)
            ],
            s > 0,
        )
    # Spaced trunk lettering, drawn directly on the curved lid.
    strokes = [
        [[(0, 1), (1, 1)], [(0.5, 1), (0.5, 0)]],
        [[(0, y), (1, y)] for y in (0, 0.5, 1)],
        [[(1, 1), (0, 1), (0, 0.5), (1, 0.5), (1, 0), (0, 0)]],
        [[(0, 1), (0, 0), (1, 0)]],
        [[(0, 0), (0.5, 1), (1, 0)], [(0.24, 0.42), (0.76, 0.42)]],
    ]
    for i, letter in enumerate(strokes):
        for stroke in letter:
            _line(
                m,
                "chrome",
                [
                    _end(
                        -1,
                        (2 - i) * 0.115 + (0.5 - x) * 0.050,
                        0.852 + 0.024 * y,
                        0.005,
                    )
                    for x, y in stroke
                ],
                0.0024,
            )
    for e, z, x in [(-1, 0.734, -2.284), (1, 0.414, 2.334)]:
        m.box("trim", (x, 0, z), (0.041, 0.542, 0.133))
        m.box("plate", (x + e * 0.022, 0, z), (0.007, 0.52, 0.11))
        for s in (-1, 1):
            m.ellipsoid(
                "silver", (x + e * 0.026, s * 0.198, z), (0.002, 0.004, 0.004), 8, 4
            )


def build(m):
    """Emit a graphite Model 3 using the host's paint and wheel materials."""
    _body(m)
    _windows(m)
    for s in (-1, 1):
        _doors(m, s)
        _front(m, s)
        _rear(m, s)
    _badges(m)
