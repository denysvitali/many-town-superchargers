"""Original Highland exterior loft. Metres, nose along +X, left along +Y."""

import itertools
from bisect import bisect_right
from functools import lru_cache
from math import copysign, cos, dist, exp, hypot, pi, sin

import cabin
import panels
from loft import camber, sections, spline
from vehicles import cross, sub, unit

# Longitudinal stations from the side and overhead photos. The roof spans
# between the rails. The longitudinal bow of each screen is in _glazing.
# x, crown z, rail z, rail y, belt z, shoulder z, half-width, belt y.
# fmt: off
_SECTIONS = [
 (-2.36,1.074,1.047,.558,1.012,.986,.783,.655),
 (-2.30,1.071,1.049,.558,1.019,.987,.810,.658),
 (-2.18,1.078,1.065,.547,1.026,.988,.844,.664),
 (-2.03,1.092,1.089,.531,1.035,.988,.878,.668),
 (-1.87,1.110,1.127,.519,1.052,.985,.901,.661),
 (-1.72,1.140,1.184,.520,1.080,.953,.917,.649),
 (-1.59,1.172,1.228,.530,1.118,.927,.924,.655),
 (-1.46,1.231,1.264,.545,1.091,.899,.925,.709),
 (-1.32,1.295,1.300,.559,1.057,.874,.924,.747),
 (-1.14,1.357,1.341,.572,1.023,.850,.918,.772),
 (-.86,1.409,1.380,.582,.986,.837,.908,.791),
 (-.60,1.434,1.401,.587,.967,.824,.900,.799),
 (-.41,1.440,1.402,.590,.948,.815,.897,.801),
 (-.19,1.432,1.394,.597,.935,.804,.895,.802),
 (.04,1.401,1.364,.610,.920,.792,.895,.799),
 (.27,1.336,1.305,.634,.907,.781,.896,.796),
 (.52,1.238,1.211,.662,.899,.768,.901,.795),
 (.79,1.095,1.072,.692,.898,.755,.905,.797),
 (.922,1.014,1.000,.712,.900,.748,.909,.795),
 (1.064,.936,.935,.730,.899,.747,.912,.793),
 (1.26,.897,.907,.726,.867,.770,.917,.803),
 (1.49,.856,.862,.722,.827,.783,.924,.808),
 (1.685,.815,.824,.710,.795,.757,.922,.817),
 (1.78,.793,.798,.703,.766,.713,.916,.824),
 (1.85,.777,.780,.695,.744,.662,.909,.824),
 (1.915,.758,.761,.686,.716,.636,.901,.824),
]
# fmt: on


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
        + h * ((1 - t) * (b[j] - p[j]) / (b[0] - p[0]) - t * (q[j] - a[j]) / (q[0] - a[0]))
        for j in range(1, len(a))
    )


_section = lru_cache(maxsize=1024)(sections(_SECTIONS))


def _arch(x):
    return min(abs(x - a) for a in _AXLES)


# Stations around the tail from centreline via the bumper corner to
# the rear wheel. Three plan views at the diffuser, bumper and belt.
# Parameter, x/y in millimetres at z=.20 / .56 / .96.
# fmt: off
_TAIL=[
 (0,2276,0,2360,0,2286,0),
 (.42,2244,305,2340,344,2269,333),
 (.66,2213,518,2299,542,2222,524),
 (.81,2180,647,2252,664,2172,644),
 (.917,2143,720,2199,756,2126,726),
 (1,2101,782,2138,815,2079,762),
 (1.062,2060,820,2086,851,2035,788),
 (1.14,2004,846,2027,875,1992,797),
 (1.24,1936,867,1954,894,1936,812),
 (1.337,1845,884,1861,903,1846,830),
 (1.42,1730,900,1730,910,1732,852),
 (1.50,1610,918,1610,920,1610,891),
 (1.60,1460,925,1460,925,1460,912),
 (1.72,1280,925,1280,925,1280,923),
 (1.85,1085,919,1085,919,1085,919),
]
# fmt: on


# Mirror the plan so that its spline crosses the centreline level.
_tail_section = sections(
    [(-q, a, -b, c, -d, e, -f) for q, a, b, c, d, e, f in _TAIL[6:0:-1]] + _TAIL
)


# Height, then the share of the way from the bumper crease to the apron.
_APRON_X = spline(
    [
        (0.17, 1.19),
        (0.20, 1),
        (0.255, 0.768),
        (0.34, 0.478),
        (0.389, 0.373),
        (0.442, 0.214),
        (0.492, 0.091),
        (0.536, 0.021),
        (0.56, 0),
    ]
)
_APRON_Y = spline(
    [
        (0.17, 1.37),
        (0.20, 1),
        (0.256, 0.551),
        (0.31, 0.359),
        (0.38, 0.235),
        (0.472, 0.070),
        (0.534, 0.01),
        (0.56, 0),
    ]
)
# Depth of the registration recess in millimetres, up to the crisp lip
# above it, then the cove below the spoiler.
_RECESS = [
    (0.56, 0),
    (0.563, 1.6),
    (0.577, 17),
    (0.614, 40),
    (0.644, 51),
    (0.697, 60),
    (0.78, 56),
    (0.835, 52),
    (0.858, 49),
    (0.866, 45),
    (0.870, 26),
    (0.8735, 1),
    (0.876, -5),
    (0.881, -6),
    (0.903, -4),
    (0.96, 0),
    (1.024, 10),
    (1.06, -6),
    (1.08, -4),
    (1.12, 24),
]


def _tail_q(x):
    return 1 + (x + _END) / 1.5


@lru_cache(maxsize=8192)
def _tail(q, z):
    bottom, bw, middle, mw, top, tw = _tail_section(q)
    # The lights rise out of the rear shoulders. The ledge above the
    # registration recess dies away before it reaches the wing.
    if z < 0.56:
        # Pull the lower corners inward around the ends of the valance.
        roll = 0.073 * _ramp((0.348 - z) / 0.139) * _ramp((q - 0.874) / 0.31)
        return (
            -0.001 * _mix(middle, bottom, _APRON_X(z)),
            0.001 * _mix(mw, bw, _APRON_Y(z)) - roll,
        )
    x = _mix(middle, top, _ramp((z - 0.56) / 0.344))
    y = _mix(mw, tw, _ramp((z - 0.56) / 0.485))
    x -= _curve(_RECESS, z)[0] * (1 - _ramp((q - 0.53) / 0.49))
    x += 6 * _ramp((z - 0.67) / 0.18) * _ramp((q - 0.71) / 0.23)
    # Round the crest of the wing over the outer end of the lamp.
    crest = min(1.4, max(0, (z - 0.937) / 0.049)) ** 2
    y -= 26 * crest * _ramp((q - 0.6) / 0.35) * (1 - _ramp((q - 1.12) / 0.26))
    return -0.001 * x, 0.001 * y


def _floor(x):
    if x < 0:
        # Almost level behind the tyre, then rising into the rear valance.
        return 0.177 + 0.030 * _ramp((-x - 1.46) / 0.36) + 0.036 * _ramp((-x - 1.783) / 0.574)
    return 0.177 + 0.016 * _ramp((x - 1.62) / 0.27)


# Rear bumper, belt, rear screen corner and central deck do not end
# at the same longitudinal station. The bottom of the curved backlight
# sweeps roughly 235 mm further back along the centreline than at the rail.
_deck = sections(
    [
        (-2.36, -2.112, -2.196, -2.311),
        (-2.30, -2.089, -2.163, -2.259),
        (-2.18, -2.066, -2.115, -2.192),
        (-2.03, -1.985, -2.009, -2.106),
        (-1.87, -1.865, -1.873, -2.037),
        (-1.72, -1.720, -1.720, -1.982),
        (-1.59, -1.590, -1.590, -1.851),
        (-1.32, -1.320, -1.320, -1.504),
        (-1.14, -1.140, -1.140, -1.240),
        (-0.86, -0.86, -0.86, -0.883),
        (-0.42, -0.42, -0.42, -0.42),
        (-0.19, -0.19, -0.19, -0.19),
    ]
)


_door_bow = spline(
    [
        (0, 0.058),
        (0.055, 0.043),
        (0.11, 0.032),
        (0.20, 0.02),
        (0.30, 0.012),
        (0.44, 0.014),
        (0.60, 0.018),
        (0.79, 0.013),
        (0.97, 0.003),
        (1, 0),
    ]
)


def _fold(x):
    return 0.407 - 0.034 * x + 0.016 * x * x


# Front wing and leading edge of the door, triangulated along the door shut and
# at the repeater. Half-width, start of the roll above and of the tuck below.
# fmt: off
_haunch = sections([
 (.96, .890,.613,.580,.245),(1.15,.900,.612,.540,.300),(1.26,.910,.625,.480,.420),
 (1.49, .925,.609,.420,.570),(1.685,.922,.547,.420,.570),(1.78,.916,.522,.420,.570),
 (1.85, .908,.502,.420,.570),(1.915,.894,.480,.420,.570),
])
# fmt: on


def _front_flank(x, z):
    """One taut barrel around the front wheel, with a flat band beside the tyre."""

    def barrel(x, z):
        width, upper, lower, tuck = _haunch(min(max(x, 0.96), _FRONT))
        return width - 0.66 * max(0, z - upper) ** 2 - tuck * max(0, lower - z) ** 2

    a = x - _AXLES[1]
    b = max(0, z - 0.34)
    d = hypot(a, b)
    if 0 < d < _ARCH:
        # The band is a separate plane with a crisp outer edge.
        k = _ARCH / d
        return barrel(_AXLES[1] + a * k, 0.34 + b * k if b else z)
    return barrel(x, z)


def _side(x, z, s, lift=0):
    if x < 0.62:
        return _door_side(x, z, s, lift)
    y = _front_flank(x, z)
    if x < 1.25:
        # The door pressings die out before the shut. The sill carries on below.
        blend = _ramp((x - 0.62) / 0.35)
        blend *= _mix(_ramp((z - 0.25) / 0.08), 1, _ramp((x - 1.1) / 0.15))
        y = _mix(_door_side(x, z, 1)[1], y, blend)
    # Thin rolled return around the wheel opening.
    d = hypot(x - _AXLES[1], max(0, z - 0.34))
    if d < 0.392:
        y -= _curve([(0.379, 0.008), (0.382, 0.0045), (0.386, 0.0014), (0.392, 0)], max(0.379, d))[
            0
        ]
    return x, s * (y + lift), z


def _door_side(x, z, s, lift=0):
    _, _, _, _, shoulder, width, _ = _section(x)
    t = (z - 0.17) / (shoulder - 0.17)
    # The sheet below the shoulder rolls inwards then sharply out again
    # at the ascending line across the doors. Preserve a flat arch lip.
    relief = _door_bow(t)
    d = hypot(_arch(x), max(0, z - 0.34))
    # The shelf above that line narrows as it fades towards both ends.
    fade = (1 - _ramp((x - 0.05) / 0.90)) * (1 - _ramp((-x - 0.55) / 0.42))
    wave = z - _fold(x)
    if wave > 0:
        wave /= 0.35 + 0.65 * fade
    relief += (
        _curve(
            [
                (-0.40, 0),
                (-0.157, 0),
                (-0.080, -0.0065),
                (-0.025, -0.0125),
                (-0.006, -0.0148),
                (0, -0.0145),
                (0.007, -0.0105),
                (0.023, -0.002),
                (0.060, 0.009),
                (0.105, 0.014),
                (0.24, 0),
            ],
            min(0.24, wave),
        )[0]
        * fade
    )
    # The rocker swage turns in sharply under the sill.
    relief += _curve(
        [
            (0.17, -0.007),
            (0.2, -0.010),
            (0.215, -0.009),
            (0.218, -0.008),
            (0.22, -0.007),
            (0.228, -0.006),
            (0.24, -0.005),
            (0.271, 0.000),
        ],
        min(0.271, z),
    )[0] * (1 - _ramp((abs(x) - 0.75) / 0.33))

    if x < 0 and d < 0.55:
        edge = _curve(
            [
                (0.379, 0.009),
                (0.382, 0.007),
                (0.387, 0.006),
                (0.410, 0.0005),
                (0.413, 0.00055),
                (0.418, 0.0019),
                (0.423, 0.0032),
                (0.463, 0.008),
                (0.55, 0.010),
            ],
            max(0.379, d),
        )[0]
        relief = _mix(edge, relief, _ramp((d - 0.423) / 0.127))
        relief *= 1 - _ramp((t - 0.915) / 0.085)
    if _AXLES[0] < x < _AXLES[1] and z < 0.442:
        # At the foot of each arch the lip rolls inward until it sits
        # flush with the sill. The lower face has a shallow pressed bead.
        heel = _curve(
            [
                (0.17, 0.061),
                (0.177, 0.050),
                (0.189, 0.042),
                (0.21, 0.034),
                (0.226, 0.028),
                (0.23, 0.0267),
                (0.233, 0.0259),
                (0.236, 0.0266),
                (0.246, 0.027),
                (0.26, 0.026),
                (0.285, 0.022),
                (0.331, 0.017),
                (0.442, 0.013),
            ],
            z,
        )[0]
        end = 1 - _ramp((d - 0.433) / 0.31)
        relief = _mix(relief, heel, (1 - _ramp((z - 0.276) / 0.166)) * (0.6 + 0.4 * end))
    # The fascia wraps under the vehicle. Behind the rear wheel the
    # return is deep enough to see the tyre tread from directly astern.
    if x < -1.13:
        xx, w = _tail(_tail_q(x), z)
        blend = _ramp((-x - 1.13) / 0.59) * _ramp((d - 0.421) / 0.145)
        tuck = _curve(
            [
                (0.16, 0.151),
                (0.198, 0.132),
                (0.232, 0.097),
                (0.274, 0.055),
                (0.338, 0.025),
                (0.363, 0.0171),
                (0.370, 0.0187),
                (0.4, 0.016),
                (0.444, 0.009),
                (0.523, 0.003),
                (0.554, 0),
                (0.56, 0),
            ],
            min(0.56, z),
        )[0]
        y = _mix(width - relief, w, blend) - tuck * _ramp((-x - 1.591) / 0.156) * (
            1 - _ramp((-x - 1.791) / 0.569)
        )
        a = _mix(x, xx, blend)
        seam = _AXLES[0] - _ARCH
        if x < seam and z < 0.56:
            # End the wheel opening in a smooth bumper corner. Interpolating
            # the width against the section index here caves in the haunch
            # as the sections converge around the corner. Work in metric X.
            ax, ay, _ = _side(seam, z, 1)
            bx, by = _tail(1.0, z)
            t = (a - ax) / (bx - ax)
            # Match the tangent where this section meets the diffuser.
            u, v = _tail(0.999, z)
            slope = (v - by) / (u - bx)
            outer = _mix(ay, by, _ramp(t)) + (bx - ax) * t * (1 - t) * (0.107 * (1 - t) - t * slope)
            y = _mix(outer, y, _ramp((z - 0.413) / 0.147))
        return a, s * (y + lift), z
    return x, s * (width - relief + lift), z


# The headlight is a narrow, doubly curved lens across three body panels.
# Coordinates in a frame rotated 45 degrees about the inside corner, in
# mm. Along, inner offset and height, outer offset and height.
# fmt: off
_LENS=[
 (0,0.0,616.0,-0.0,616.0),
 (41,-13.4,641.6,17.1,617.9),
 (81,-20.7,663.2,31.1,619.9),
 (122,-21.8,680.2,43.5,621.6),
 (162,-18.2,692.2,53.2,623.6),
 (203,-12.2,701.3,60.4,626.6),
 (244,-6.1,708.9,65.1,630.1),
 (284,-1.7,715.6,67.6,633.7),
 (325,0.4,722.1,68.7,636.8),
 (365,-0.2,728.0,68.3,639.7),
 (406,-3.4,733.3,65.4,643.7),
 (447,-9.0,737.7,57.7,651.4),
 (487,-16.8,741.3,42.9,665.6),
 (528,-26.8,744.5,18.0,689.1),
 (568,-38.3,747.4,-14.9,719.4),
 (609,-50.0,749.0,-50.0,749.0),
]
# fmt: on
_DIAGONAL = 2**-0.5


def _flank(x, t, s, lift=0):
    _, _, _, belt, shoulder, _, yb = _section(x)
    z = _mix(shoulder, belt, t)
    a, w, _ = _side(x, shoulder, 1)
    if x < 0.15:
        # Flatten steadily from the rounded door shoulder to the boot.
        k = 0.27 + 0.13 * _ramp((-x - 0.32) / 0.65) + 0.45 * _ramp((-x - 1.05) / 0.85)
        y = _mix(w, yb, k * t + (1 - k) * t * t)
        px = _mix(a, _deck(x)[0] if x < -1.72 else x, t * t)
        return px, s * (y + lift), z
    y = _mix(w, yb, 0.27 * t + 0.73 * t * t) + lift
    return x, s * y, z


# x, glazed lower and upper edge in the side elevation, respective depths.
# The small, fixed rear quarter pane rounds back into the C pillar.
# fmt: off
_PANE=[
 (-1.588,1.171,1.172,.628,.627),
 (-1.561,1.145,1.181,.653,.625),
 (-1.478,1.110,1.208,.692,.621),
 (-1.336,1.076,1.247,.733,.621),
 (-1.168,1.043,1.284,.763,.625),
 (-.95,1.018,1.326,.781,.630),
 (-.671,.999,1.356,.791,.638),
 (-.417,.982,1.364,.795,.648),
 (-.211,.966,1.353,.796,.657),
 (.045,.949,1.313,.795,.673),
 (.267,.937,1.251,.794,.696),
 (.477,.930,1.168,.794,.722),
 (.702,.926,1.057,.793,.757),
 (.834,.924,.981,.791,.776),
 (.918,.924,.925,.789,.788),
]
# fmt: on


_window = sections(_PANE)


def _pane(x, t, s, lift=0):
    a, b, c, d = _window(x)
    return x, s * (_mix(c, d, t) + 0.054 * t * (1 - t) * (b - a) / 0.4 + lift), _mix(a, b, t)


def _pillar(x, t, s, lift=0):
    _, _, yr, belt, _, _, yb = _section(x)
    rail = _glazing(x, s)[2]
    bow = 0.013 * min(1, abs(rail - belt) / 0.16) * (1 - 0.42 * _ramp((x - 0.72) / 0.198))
    # Fill the C pillar out to the tip of the quarter glass.
    if x < _PANE[0][0] + 0.001:
        bow = _mix(bow, 0.071, _ramp((x + 2.10) / 0.512))
    y = _mix(yb, yr, t) + bow * t * (1 - t) + lift
    z = _mix(belt, rail, t) + bow * t * (1 - t)
    if x < -1.72:
        belt_x, rail_x, _ = _deck(x)
        # Turn the end of the lid gently from the spoiler into the wing.
        turn = _ramp((-x - 2.0) / _END * 6.5) * t * (1 - t)
        return _mix(belt_x, rail_x, t) - 0.030 * turn, s * y, z + 0.018 * turn
    return x, s * y, z


def _top(x, u, lift=0):
    crown, rail, yr, *_ = _section(x)
    y = yr * u
    q = u * u
    z = _mix(crown, rail, q * (0.70 + 0.30 * q)) + lift
    if x < -0.42:
        _, edge, center = _deck(x)
        # As the window is rounded in plan its outside corners rise
        # toward the rail, with a shallower pitch through the deck lid.
        fade = _ramp((-x - 0.9) / 0.77) * _ramp((2.21 + x) / 0.42)
        r = _mix(q, 0.16 * q + 0.29 * q**3 + 0.55 * q**6, fade)
        return _mix(center, edge, r), y, _mix(z, _mix(crown, rail, r) + lift, fade)
    bow = _curve(
        [
            (-0.53, 0),
            (-0.42, 0),
            (0.03, 0.008),
            (0.48, 0.048),
            (0.81, 0.115),
            (1.064, 0.182),
            (1.49, 0.10),
            (1.80, 0),
            (2.36, 0),
        ],
        x,
    )[0]
    return x + bow * (1 - q), y, z


def _end(u, z, lift=0):
    xx, w = _tail(abs(u), z)
    return xx - lift, w if u >= 0 else -w, z


def _grid(m, mat, rows, flip=False, *, normal_at=None):
    """Rows advance along the first tangent, columns along the second."""
    n = len(rows[0])
    faces = []
    for i in range(len(rows) - 1):
        for j in range(n - 1):
            k = i * n + j
            f = (k, k + n, k + n + 1, k + 1)
            faces.append(f[::-1] if flip else f)
    m.mesh(mat, [v for row in rows for v in row], faces, normal_at=normal_at)


def _levels(x, base):
    # Put an actual mesh station on each body line. The number of samples
    # is constant for each uninterrupted span between the arches.
    top = _section(x)[4]
    if x <= -1.757 and base < 0.25:
        levels = [
            base,
            _mix(base, 0.25, 0.51),
            0.25,
            0.28,
            0.315,
            0.34,
            0.362,
            0.369,
            0.380,
            0.386,
            0.4,
            0.43,
            0.476,
            0.51,
            0.547,
            0.557,
            0.56,
            0.563,
            0.577,
            0.591,
            0.606,
            0.623,
            0.66,
            0.696,
            0.755,
            0.792,
            0.823,
            0.843,
            0.858,
            0.862,
            0.866,
            0.868,
            0.870,
            0.872,
            0.8735,
            0.876,
            0.881,
            0.898,
            0.93,
            0.947,
            top,
        ]
    elif -1.01 <= x <= 1.12 and base < 0.25:
        r = _fold(x)
        levels = [
            base,
            0.189,
            0.21,
            0.226,
            0.23,
            0.233,
            0.236,
            0.246,
            0.26,
            0.268,
            _mix(0.268, r, 0.46),
            r - 0.025,
            r - 0.006,
            r,
            r + 0.007,
            r + 0.023,
            r + 0.06,
            r + 0.105,
            _mix(r, top, 0.53),
            _mix(r, top, 0.72),
            _mix(r, top, 0.89),
            top - 0.014,
            top - 0.004,
            top,
        ]
    else:
        levels = [
            _mix(base, top, t)
            for t in (0, 0.056, 0.125, 0.23, 0.39, 0.56, 0.73, 0.86, 0.94, 0.983, 1)
        ]
    return levels


# Top of the opening is slightly higher than its width would suggest from
# a three-quarter view. Roll the painted edge back into the rubber liner.
_RIM = 0.379
_ARCH = 0.423
_JAMB_SAMPLES = (1.0, 0.925, 0.80, 0.70, 0.675, 0.655, 0.638, 0.58, 0.49, 0.29)


def _bridge(m, left, right, flip, *, normal_at=None):
    """Stitch differently sampled neighbours without T-junctions."""
    faces = []
    i = j = 0
    n = len(left)
    while i + 1 < n or j + 1 < len(right):
        if j + 1 == len(right) or (
            i + 1 < n and dist(left[i + 1], right[j]) <= dist(left[i], right[j + 1])
        ):
            f = (i, n + j, i + 1)
            i += 1
        else:
            f = (i, n + j, n + j + 1)
            j += 1
        faces.append(f[::-1] if flip else f)
    m.mesh("paint", left + right, faces, normal_at=normal_at)


def _jamb(x, s):
    levels = [_mix(0.34, _floor(x), t) for t in _JAMB_SAMPLES] + _levels(x, 0.34)
    return [_side(x, z, s) for z in levels]


def _wheelhouse(m, xs, s, a):
    m.wheel((a, s * 0.792, 0.335), 0.335, 0.241, "model3")
    # Parameterise the full annulus by angle. Ordinary vertical sampling
    # loses the bevel where the fender runs down the sides of the tyre.
    angles = [((x - a) / _ARCH, 0.0) for x in xs if a - _ARCH <= x <= a + _ARCH]
    angles = (
        [(-1.0, t) for t in _JAMB_SAMPLES] + angles + [(1.0, t) for t in reversed(_JAMB_SAMPLES)]
    )

    def profile(r):
        pts = []
        for u, jamb in angles:
            x = a + r * u
            z = 0.34 + r * max(0, 1 - u * u) ** 0.5
            pts.append((x, _mix(z, _floor(x), jamb)))
        return pts

    radii = [_RIM, 0.382, 0.387, 0.393, 0.420, _ARCH]
    rim = [[_side(x, z, s) for x, z in profile(r)] for r in radii]
    _grid(m, "paint", rim, s < 0)
    opening = profile(_RIM)
    turn = [(x, s * min(0.867, abs(y) - 0.014), z) for x, y, z in rim[0]]
    liner = [(x, s * 0.614, z) for x, z in opening]
    _grid(m, "paint", [rim[0], turn], s > 0)
    _grid(m, "rubber", [turn, liner], s > 0)
    m.mesh("rubber", liner, [(0, i, i + 1)[::s] for i in range(1, len(liner) - 1)])
    for edge in (0, -1):
        _grid(
            m,
            "trim",
            [[p[edge], (p[edge][0], s * 0.614, p[edge][2])] for p in rim],
            (s > 0) == (edge == 0),
        )


# The lower bumper is rounded in plan. Interpolate between the face,
# return, and wheel jamb to avoid a protruding flat undertray at the tail.
def _bottom(x, y, z):
    if x >= -1.806:
        return x
    u = (x + _END) / (_END - 1.806)
    r = min(abs(y), 0.614)
    x0 = _brow(r, _floor(-_END))[0]
    mid = _mix(x0, -1.806, u)
    if abs(y) <= 0.614:
        return mid
    side_x, side_y, _ = _side(x, z, 1)
    return _mix(mid, side_x, (abs(y) - 0.614) / (side_y - 0.614))


def _brow(y, z):

    lo, hi = 0, 1
    for _ in range(24):
        mid = (lo + hi) * 0.5
        if _tail(mid, z)[1] < abs(y):
            lo = mid
        else:
            hi = mid
    return _tail((lo + hi) * 0.5, z)[0], y, z


# Half-width of the battery between the rocker covers.
_TRAY = 0.722


def _underbody(m):
    """Flat battery case with two pressed ribs, the lowest part of the car."""
    rows = []
    for x, rib, w, z in [
        (-1.06, 0, 0.614, 0.177),
        (-1.0, 0, _TRAY, 0.1415),
        (-0.91, 0, _TRAY, 0.1415),
        (-0.88, 0.0035, _TRAY, 0.1415),
        (0.98, 0.0035, _TRAY, 0.1415),
        (1.01, 0, _TRAY, 0.1415),
        (1.10, 0, _TRAY, 0.1415),
        (1.16, 0, 0.614, 0.177),
    ]:
        half = [(0, z + 0.004), (0.012, z), (0.33, z), (0.345, z - rib)]
        half += [(0.385, z - rib), (0.40, z), (w, z)]
        rows.append([(x, -y, h) for y, h in reversed(half[1:])] + [(x, y, h) for y, h in half])
    _grid(m, "carrier", rows, True)
    # Air deflectors ahead of the wheels, and strakes below the rear tray.
    for s in (-1, 1):
        m.box("black", (1.920, s * 0.70, 0.173), (0.012, 0.15, 0.042))
        m.box("black", (-1.010, s * 0.765, 0.156), (0.010, 0.13, 0.036))
        for y in (0.15, 0.43):
            _grid(
                m,
                "trim",
                [
                    [(x, s * (y + d), _floor(x) - h) for d, h in ((-0.009, 0), (0, h), (0.009, 0))]
                    for x, h in ((-1.72, 0.001), (-1.80, 0.013), (-2.10, 0.015), (-2.20, 0.001))
                ],
                True,
            )


def _body(m):
    # Add angular samples at the vertical tangents of both wheel openings.
    xs = {-_END}
    for a in _AXLES:
        xs.update(a + _ARCH * cos(pi * t) for t in _steps(32))
    xs.update(r[0] for r in _SECTIONS + _PANE)
    xs.update(
        -_END + 1.5 * (u - 1)
        for u in (
            1.028,
            _CUT,
            1.047,
            1.055,
            1.1,
            1.133,
            1.173,
            1.195,
            1.207,
            *_HINGE,
            1.257,
            1.284,
            1.31,
            1.33,
            _TIP,
        )
    )
    xs.update([-1.696, -1.584, -1.67, -1.638, -0.772, -0.754, 0.214, 0.233])
    xs.update(_wing_x(609 * t) for t in _steps(42) if 609 * t > _JAMB)
    xs.add(_wing_x(_FENDER))
    # Fill the remaining spans evenly, without slivers beside a fixed station.
    even = [_mix(-_END, _END, t) for t in _steps(122)]
    xs.update([x for x in even if _arch(x) > _ARCH and min(abs(x - a) for a in xs) > 0.009])
    xs = sorted(x for x in xs if x <= _FRONT)
    hood = []
    _canopy(m, xs)
    for s in (-1, 1):
        hood.extend(_forebody(m, xs, s))
        _front(m, _lens_steps(xs), s)
        for a in _AXLES:
            _wheelhouse(m, xs, s, a)

        # Duplicate boundary stations so each arch has straight lower jambs.
        edges = [-_END] + [a + d for a in _AXLES for d in (-_ARCH, _ARCH)]
        for i, (lo, hi) in enumerate(itertools.pairwise(edges)):
            stations = [x for x in xs if lo <= x <= hi]
            rows = []
            for x in stations:
                base = _floor(x)
                if i % 2:
                    base = 0.34 + max(0, _ARCH**2 - _arch(x) ** 2) ** 0.5
                rows.append([_side(x, z, s) for z in _levels(x, base)])
            if i % 2:
                _grid(m, "paint", rows, s > 0)
            else:
                start = int(i > 0)
                if start:
                    _bridge(m, _jamb(lo, s), rows[1], s > 0)
                if s == 1 and i == 0:
                    _fixed_quarter(m, stations[:-1], rows[:-1])
                else:
                    _grid(m, "paint", rows[start:-1], s > 0)
                _bridge(m, rows[-2], _jamb(hi, s), s > 0)
            if not i % 2:
                _grid(
                    m,
                    "trim",
                    [
                        [
                            (_bottom(x, y, z), y, z)
                            for t in _steps(1)
                            for y in [_mix(row[0][1], s * 0.614, t)]
                        ]
                        for x, row in zip(stations, rows)
                        for z in [_floor(x)]
                    ],
                    s < 0,
                )
        # The rocker cover hangs below the painted sill and turns in to the
        # battery. An offset of the arch bevel would leave a tooth at each jamb.
        sill = []
        for t in _steps(40):
            x = _mix(_AXLES[0] + _RIM, _AXLES[1] - _RIM, t)
            _, y, _ = _side(x, 0.177, s)
            rail = min(abs(y) - 0.010, 0.852)
            sill.append(
                [
                    (x, s * r, z)
                    for r, z in (
                        (_TRAY, 0.1415),
                        (_TRAY + 0.020, 0.148),
                        (rail - 0.028, 0.164),
                        (rail - 0.004, 0.171),
                        (rail, 0.177),
                    )
                ]
            )
        _grid(m, "trim", sill, s > 0)
    _underbody(m)
    for lo, hi, n in [(-_END, -1.81, 8), (-1.81, -1.06, 1), (1.16, _FRONT, 1)]:
        stations = [lo] + [x for x in xs if lo < x < hi] + [hi]
        _grid(
            m,
            "black",
            [
                [
                    (_bottom(x, y, _floor(x)), y, _floor(x))
                    for y in [0.614 * (2 * u - 1) for u in _steps(n)]
                ]
                for x in stations
            ],
            True,
        )
    x = -_END
    shoulder = _section(x)[4]
    _grid(
        m,
        "paint",
        [[_end(2 * u - 1, z) for z in _levels(x, _floor(x))[:-1]] for u in _steps(50)],
        True,
    )
    # Close the curved brow above the bumper, matching the loft boundary.
    # Start on the flat face below it so that one grid covers the bend.
    foot = _levels(x, _floor(x))[-2]
    for s in (-1, 1):
        border = [_top(x, s * t) for t in _steps(14)]
        border += [_pillar(x, t, s) for t in reversed(_steps(8)[:-1])]
        border += [_flank(x, t, s) for t in (0.92, 0.78, 0.61, 0.42, 0.25, 0.12, 0.035)]
        # Hollow the cove below the spoiler and round its lip. Outboard the
        # section turns convex, so that the lip dissolves into the wing.
        ts = [*_steps(7)[:-1], 0.91, 0.94, 0.97, 1]
        rows = []
        for px, y, h in border:
            q, _, z = _brow(y, shoulder)
            blend = _ramp((abs(y) - 0.20) / 0.42)
            row = [_brow(y, foot), _brow(y, _mix(foot, z, 0.6))]
            for t in ts:
                bow = sin(pi * t)
                back, top = _mix(q, px, t) + 0.025 * bow, _mix(z, h, t) + 0.0019 * bow
                back += 0.004 * _ramp((t - 0.88) / 0.12) * _ramp((1 - t) / 0.06)
                k = 0.5 * pi * t
                row.append(
                    (
                        _mix(back, _mix(q, px, 1 - cos(k)), blend),
                        y,
                        _mix(top, _mix(z, h, sin(k)), blend),
                    )
                )
            rows.append(row)
        _grid(m, "paint", rows, s > 0)
        edge = [_end(s, foot), _end(s, _mix(foot, shoulder, 0.6)), _flank(x, 0, s)]
        _grid(m, "paint", [rows[-1][:3], edge], s > 0)
        m.mesh(
            "paint",
            rows[-1] + [_flank(x, 0, s)],
            [(i, len(ts) + 2, i + 1)[::-s] for i in range(2, len(ts) + 1)],
        )
    # Continue around the leading edge as one continuous seam.
    main = hood[0][::-1] + hood[2][1:]
    return [main, hood[1], hood[3]]


def _line(m, material, points, radius):
    # Remove redundant spans from the dense samples used to intersect
    # panel boundaries. Preserve corners and stay inside the seam radius.
    tolerance = min(0.00036, radius * 0.166)
    keep = [0]
    todo = [len(points) - 1]
    while todo:
        a, b = keep[-1], todo[-1]
        p, q = points[a], points[b]
        length = dist(p, q) ** 2
        worst = tolerance
        furthest = None
        for i in range(a + 1, b):
            r = points[i]
            if length:
                t = sum((w - v) * (u - v) for u, v, w in zip(q, p, r)) / length
                nearest = _lerp(p, q, min(1, max(0, t)))
            else:
                nearest = p
            delta = dist(nearest, r)
            if delta > worst:
                worst = delta
                furthest = i
        if furthest is None:
            keep.append(todo.pop())
        else:
            todo.append(furthest)
    m.tube(material, [points[i] for i in keep], radius, 5 if radius < 0.0025 else 6)


# The backlight meets the trunk in a compound curve. In the last
# four lateral intervals, sweep the shut line forward along an
# ellipse. Both panels use the same seam and the rail stays fixed.
def _roof_seam(x, u, h=0.0):
    blend = _ramp((x + 2.09) / 0.452) * _ramp((-1.17 - x) / 0.468)
    if not blend:
        return _top(x, u, h)
    q = abs(u)
    if q <= 10 / 14:
        v = 1.141 * q
        bow = 1
    else:
        angle = (q * 14 - 10) * pi / 8
        v = 0.815 + 0.185 * sin(angle)
        bow = cos(angle)
    q2 = q * q
    cx, cy, cz = _top(x - 0.082 * bow * blend, _mix(u, v if u >= 0 else -v, blend), h)
    return cx + 0.185 * q2 * (1 - q2) * blend * bow, cy, cz


# A single, doubly curved surface for the rear window. Its lower edge
# sweeps back over the boot, so the longitudinal arc spans a different
# distance at every point across the glass. Work in metres throughout.
_BACK = _roof_seam(-1.638, 0)
_ROOF = _roof_seam(-0.772, 0)
_RISE = 0.049
# Transverse sag per square metre tapers from the boot to the roof.
_ROLL_RATE = (0.091 - 0.172) / 0.866


def _roll(x):
    return 0.172 + _ROLL_RATE * (x + 1.638)


def _backlight(x, y):
    return camber(x, _BACK, _ROOF, _RISE) - _roll(x) * y * y


def _backlight_normal(point):
    # Analytic gradient at the rounded corners, where the boundary runs
    # almost parallel to the long edges of the quads.
    x, y, _ = point
    dx = _ROOF[0] - _BACK[0]
    t = (x - _BACK[0]) / dx
    dz = (_ROOF[2] - _BACK[2] + 4 * _RISE * (1 - 2 * t)) / dx
    return _ROLL_RATE * y * y - dz, 2 * _roll(x) * y, 1


def _glazing(x, u, h=0.0):
    p = _roof_seam(x, u, h)
    if 0.233 < x < 1.064:
        rise = 0.025 - 0.008 * u * u
        z = camber(p[0], _roof_seam(0.233, u, h), _roof_seam(1.064, u, h), rise)
    elif -1.638 <= x <= -0.772:
        z = _backlight(p[0], p[1]) + h
    elif -2.09 < x < -1.638 or -0.772 < x < -0.56:
        # Carry the change of height into the adjacent panels, keeping
        # the painted edge, ceramic border and glass on the same seam.
        a, b, c = _roof_seam(-1.638 if x < -1.638 else -0.772, u)
        z = p[2] + (_backlight(a, b) - c) * _ramp((x + 2.09) / 0.452) * _ramp((-0.56 - x) / 0.212)
    else:
        return p
    return p[0], p[1], z


def _frit(m, ends, bands, sides, radius):
    """Black ceramic border of the windscreen with rounded inner corners.

    The service manual's repair zones show its proportions: a deep band below
    the roof, narrow sides and a tapered patch around the cameras.
    """

    def at(x, y):
        return _glazing(x, y / _glazing(x, 1)[1], 0.0018)

    def strip(rows):
        _grid(m, "optic", rows, True)

    a, b = ends
    lo, hi = a + bands[0], b - bands[1]
    for p, q in ((a, lo), (hi, b)):
        strip([[_glazing(_mix(p, q, t), 2 * u - 1, 0.0018) for u in _steps(28)] for t in _steps(2)])
    corner = [radius * t for t in (0, 0.04, 0.15, 0.32, 0.55, 0.78, 1)]
    xs = [lo + d for d in corner]
    xs += [_mix(lo + radius, hi - radius, t) for t in _steps(14)[1:-1]]
    xs += [hi - d for d in reversed(corner)]
    sills = []
    for x in xs:
        d = radius - min(radius, x - lo, hi - x)
        inset = _mix(*sides, (x - a) / (b - a)) + radius - (radius**2 - d * d) ** 0.5
        outer = _glazing(x, 1)[1]
        sills.append([(x, _mix(outer - inset, outer, t)) for t in (0, 0.3, 0.65, 1)])
    strip([[at(x, y) for x, y in row] for row in sills])
    strip([[at(x, -y) for x, y in reversed(row)] for row in sills])
    # Shield in front of the camera housing.
    shield = [(0, 0.080), (0.09, 0.086), (0.125, 0.092), (0.150, 0.089), (0.160, 0.078)]
    strip([[at(lo + d, w * t) for t in (-1, -0.5, 0, 0.5, 1)] for d, w in shield])


def _canopy(m, xs):
    for a, b, material in [
        (-2.36, -1.638, "paint"),
        (-1.638, -0.772, "rear_screen"),
        (-0.772, -0.754, "trim"),
        (-0.754, 0.214, "sunroof"),
        (0.214, 0.233, "trim"),
        (0.233, 1.064, "windscreen"),
    ]:
        run = [x for x in xs if a <= x <= b]
        _grid(
            m,
            material,
            [[_glazing(x, 2 * u - 1) for u in _steps(28)] for x in run],
            normal_at=_backlight_normal if material == "rear_screen" else None,
        )
        if material in ("rear_screen", "windscreen", "sunroof"):
            if material == "windscreen":
                _frit(m, (a, b), (0.088, 0.042), (0.038, 0.047), 0.055)
            for s in [-1, 1]:
                if material != "windscreen":
                    _grid(
                        m,
                        "black",
                        [[_glazing(x, s * t, 0.002) for t in (0.965, 0.988, 1)] for x in run],
                        s < 0,
                    )
                _line(m, "trim", [_glazing(x, s, -0.001) for x in run], 0.0032)
            for x in (a, b):
                _line(m, "trim", [_glazing(x, 2 * t - 1, -0.001) for t in _steps(50)], 0.0026)
    for s in (-1, 1):
        _grid(
            m,
            "paint",
            [
                [_flank(x, t, s) for t in (0, 0.035, 0.12, 0.25, 0.42, 0.61, 0.78, 0.92, 1)]
                for x in xs
                if x <= 1.064
            ],
            s > 0,
        )
        lo, hi = _PANE[0][0], _PANE[-1][0]
        for run in [[x for x in xs if x <= lo], [x for x in xs if hi <= x <= 1.064]]:
            _grid(m, "paint", [[_pillar(x, t, s) for t in _steps(8)] for x in run], s > 0)
        run = [x for x in xs if lo <= x <= hi]
        _grid(m, "side_screen", [[_pane(x, t, s) for t in _steps(5)] for x in run], s > 0)
        for edge in [0, 1]:

            def rail(x, t, edge=edge, s=s):
                a, b = (_pillar(x, edge, s), _pane(x, edge, s))
                p, q, r = (_mix(l, h, t) for l, h in zip(a, b))
                crown = 0.009 + 0.041 * edge * _ramp((x + 0.5) / 0.5) * _ramp((0.92 - x) / 0.25)
                return p, q + s * crown * t * (1 - t), r + 0.025 * t * (1 - t) * edge

            _grid(
                m,
                "paint",
                [[rail(x, t) for t in _steps(2 + 2 * edge)] for x in run],
                (s > 0) != bool(edge),
            )

            # Satin black moulding with a bevel that falls towards the glass.
            def seal(x, q, lift, s=s, edge=edge):
                h = _window(x)[1] - _window(x)[0]
                t = min(0.5, abs(q) / max(h, 0.001))
                if q >= 0:
                    return _pane(x, 1 - t if edge else t, s, lift)
                a, b = _pane(x, edge, s), rail(x, 0)
                d = min(0.9, -q / max(0.001, hypot(b[1] - a[1], b[2] - a[2])))
                return _mix(a[0], b[0], d), _mix(a[1], b[1], d) + s * lift, _mix(a[2], b[2], d)

            _grid(
                m,
                "satin",
                [
                    [
                        seal(x, q, lift)
                        for q, lift in [
                            (-0.0112, 0.0010),
                            (-0.0085, 0.0045),
                            (0.0005, 0.0045),
                            (0.0025, 0.0040),
                            (0.0125, 0.0008),
                        ]
                    ]
                    for x in run[1:-1]
                ],
                (s > 0) == bool(edge == 0),
            )
        for end in (lo, hi):
            m.mesh(
                "paint",
                [_pillar(end, t, s) for t in _steps(8)] + [_pane(end, 0.5, s)],
                [(i, i + 1, 9) for i in range(8)],
            )
        # Mask the perimeter of the triangular fixed pane with a black
        # ceramic band. Leave a small opening into the rear compartment.
        quarter = [x for x in run if x < -1.18] + [-1.18]
        for edge in (0, 1):

            def frit(x, t, edge=edge, s=s):
                h = _window(x)[1] - _window(x)[0]
                a = min(0.501, (0.021 + 0.045 * _ramp((-x - 1.34) / 0.16)) / max(0.001, h))
                return _pane(x, 1 - a * t if edge else a * t, s, 0.0015)

            _grid(
                m,
                "optic",
                [[frit(x, t) for t in [0, 0.5, 1]] for x in quarter],
                (s > 0) != bool(edge),
            )
        # Divider, B-pillar cameras, mirror sail and outer rubber seals.
        for a, b, w0, w1 in [
            (-1.138, -1.182, 0.016, 0.013),
            (-0.239, -0.353, 0.079, 0.063),
            (0.857, 0.778, 0.024, 0.015),
        ]:

            def bar(t, u, a=a, b=b, w0=w0, w1=w1, s=s):
                return _pane(_mix(a, b, t) + _mix(w0, w1, t) * u, t, s, 0.005)

            _grid(
                m,
                "optic",
                [[bar(t, u) for t in _steps(10)] for u in [-1.0, -0.53, 0, 0.53, 1.0]],
                s > 0,
            )
            _line(m, "trim", [bar(t, 0.22) for t in _steps(10)], 0.003)

        def border(v, u, s=s):
            return _pane(-1.154 - 0.042 * v - u * 0.045, v, s, 0.0025)

        _grid(m, "optic", [[border(v, u) for v in _steps(7)] for u in (0, 1)], s < 0)
        eye = _pane(-0.323, 0.741, s, 0.008)
        m.ellipsoid("trim", eye, (0.016, 0.003, 0.016), 12, 6)
        m.ellipsoid("optic", _pane(-0.323, 0.741, s, 0.011), (0.010, 0.002, 0.010), 12, 6)


def _doors(m, s):
    # Door shuts run from the window aperture across the shoulder, then
    # around the rear haunch. All of the lines follow the door relief.
    paths = []
    for x, lean, path in [
        (
            -1.262,
            -0.003,
            [
                (0.305, -0.686),
                (0.322, -0.754),
                (0.357, -0.806),
                (0.403, -0.853),
                (0.533, -0.965),
                (0.696, -1.094),
                (0.800, -1.174),
                (0.857, -1.228),
            ],
        ),
        (
            -0.222,
            0.032,
            [(0.287, -0.183), (0.441, -0.174), (0.59, -0.175), (0.705, -0.18), (0.805, -0.19)],
        ),
        (0.917, 0.052, [(0.262, 0.943), (0.447, 0.96), (0.652, 0.97), (0.742, 0.969)]),
    ]:
        if x < -1:
            # The rear door shut turns at the light-catching edge of the
            # haunch. The fixed quarter light extends beyond the shut.
            def along(t):
                return _curve(
                    [(0, -1.228), (0.25, -1.277), (0.5, -1.299), (0.75, -1.291), (1, -1.264)], t
                )[0]
        else:

            def along(t, x=x, lean=lean):
                return x + lean * (1 - t) + (0.019 if x > 0 else 0.004) * sin(pi * t)

        tip = along(0)
        seam = [_flank(along(t), t, s) for t in reversed(_steps(14))]
        a, b = seam[0], _pane(x, 0, s)
        seam[:0] = [b, tuple(_mix(v, w, 0.46) for v, w in zip(b, a))]
        top = _section(tip)[4]
        path[-1] = (top, tip)
        seam.extend(
            _side(_curve(path, z)[0], z, s)
            for t in _steps(46)[1:]
            for z in [_mix(top, path[0][0], t)]
        )
        paths.append(seam)
    paths.append([_side(_mix(-0.686, 0.943, t), _mix(0.305, 0.262, t), s) for t in _steps(55)])
    paths.append(
        [_side(_mix(0.943, _AXLES[1] - _RIM, t), _mix(0.262, 0.26, t), s) for t in _steps(15)]
    )
    panels.recess(
        m,
        paths,
        ((1, 0, 0), (0, -0.36 * s, 0.933)),
        lambda x, y, z: (s * y > 0.568) & (z < 1.23),
        width=0.0031,
        roll=0.002,
    )

    # The narrow lever flares at the rear. Locate each independently of
    # the shoulder height (the actual door stamping sits well below it).
    for x, z in [(-1.030, 0.893), (-0.008, 0.848)]:

        def handle(t, u, x=x, z=z):
            a = x + (t - 0.5) * 0.205
            w = _curve(
                [
                    (0, 0.001),
                    (0.025, 0.01),
                    (0.09, 0.0125),
                    (0.17, 0.0125),
                    (0.30, 0.0092),
                    (0.49, 0.0082),
                    (0.86, 0.0080),
                    (0.977, 0.0065),
                    (1, 0.001),
                ],
                t,
            )[0]
            h = z + (t - 0.5) * 0.001 + 0.009 * _ramp((0.36 - t) / 0.26) + u * w
            belt, shoulder = _section(a)[3:5]
            return _flank(a, (h - shoulder) / (belt - shoulder), s, 0.002)

        ts = [0, 0.008, 0.025, *_steps(18)[1:-1], 0.977, 0.992, 1]
        _grid(m, "handle", [[handle(t, u) for u in (-1, 0, 1)] for t in ts], s > 0)
        _line(
            m,
            "trim",
            [handle(t, u) for u in (-1, 1) for t in (ts if u < 0 else reversed(ts))],
            0.00165,
        )

    # Side repeater, triangulated between the profile and three-quarter photos.
    # A glossy face rises to a curved ridge that shelters the rearward camera.
    def repeater(x, z, lift):
        x, y, z = _side(x, z, s)
        return x, y + s * lift, z

    outline = [
        (1.168, 0.7455),
        (1.160, 0.7490),
        (1.092, 0.7515),
        (1.026, 0.7550),
        (1.021, 0.7525),
        (1.068, 0.7285),
        (1.122, 0.7025),
        (1.131, 0.7015),
        (1.139, 0.7060),
    ]
    # The panel is pressed around the lamp, deepest along the lower rear edge.
    rows = []
    for (a, b), (c, d), (e, f) in zip(outline[-1:] + outline, outline, outline[1:] + outline[:1]):
        u, v = f - b, a - e
        size = hypot(u, v)
        u, v = u / size, v / size
        # Taper the pressing out before the needle tip at the rear.
        fade = 1 if c > 1.10 else 0.12
        reach = (0.013 if v < 0 else 0.005) * fade
        rows.append(
            [
                repeater(c + u * reach * r, d + v * reach * r, h * fade)
                for r, h in ((1, 0.0001), (0.62, 0.0012), (0.3, 0.0017), (0, 0.0002))
            ]
        )
    _grid(m, "paint", rows[5:] + rows[:3], s > 0)
    ridge = [(1.131, 0.7015), (1.123, 0.7180), (1.108, 0.7310), (1.080, 0.7415), (1.021, 0.7525)]
    crest = [0.0012, 0.0062, 0.0072, 0.0052, 0.0012]
    front = [(1.139, 0.7060), (1.168, 0.7455), (1.160, 0.7490), (1.092, 0.7515), (1.026, 0.7550)]
    rear = [(1.122, 0.7025), (1.105, 0.7107), (1.085, 0.7203), (1.060, 0.7324), (1.021, 0.7525)]
    curve = sections([(i, *p, h) for i, (p, h) in enumerate(zip(ridge, crest))])
    sides = [
        (sections([(i, *p) for i, p in enumerate(edge)]), material)
        for edge, material in ((front, "bezel"), (rear, "optic"))
    ]
    for index, (edge, material) in enumerate(sides):
        rows = []
        for t in _steps(10):
            x, z, h = curve(4 * t)
            a, b = edge(4 * t)
            # The front face is slightly full, the camera sits in a hollow.
            bow = -0.0036 if index else 0.0012
            rows.append(
                [
                    repeater(
                        _mix(a, x, v),
                        _mix(b, z, v),
                        _mix(0.001, h, v) + 4 * bow * v * (1 - v) * h / 0.007,
                    )
                    for v in (0, 0.3, 0.7, 1)
                ]
            )
        _grid(m, material, rows, (s > 0) != bool(index))
    m.ellipsoid("projector", repeater(1.107, 0.7205, 0.0022), (0.006, 0.0022, 0.006), 10, 4)
    _mirror(m, s)


def _mirror(m, s):
    # The rear face is canted towards the driver. Follow the moulded
    # shell around the top of the glass, ending on the satin black base.
    outline = [
        (837, 947),
        (840, 970),
        (853, 1020),
        (864, 1047),
        (872, 1054),
        (889, 1056),
        (930, 1052),
        (968, 1045),
        (993, 1033),
        (1008, 1022),
        (1023, 1001),
        (1038, 974),
        (1044.5, 957),
        (1042, 948),
        (1033, 938),
        (1004, 933),
        (948, 930),
        (880, 930),
        (849, 932),
        (838, 937),
        (837, 947),
    ]
    perimeter = sections([(i, *row) for i, row in enumerate(outline)])

    def point(t, w, off=0):
        y, h = perimeter(t)
        y = 0.001 * _mix(939, y, w)
        z = 0.001 * _mix(987, h, w)
        x = 0.621 - 0.37 * (y - 0.94) + 0.103 * (z - 0.99) + off
        return x, s * y, z

    def case(t, q):
        x, y, z = point(t, 1)
        r = 1 - q**2.8
        # Forward end of the shell is round in plan but nearly flat along
        # the lower edge at the turn into the stalk.
        k = sin(q * pi * 0.5)
        return (
            _mix(x, 0.782, k),
            _mix(s * 0.914, y, r),
            _mix(0.960, z, r) + 0.015 * sin(min(t, 12) * pi / 12) * sin(q * pi) ** 2,
        )

    top = [12 * t for t in _steps(22)]
    bottom = [12 + 8 * t for t in _steps(11)]
    for name, run in [("paint", top), ("black", bottom)]:
        _grid(
            m,
            name,
            [
                [case(t, q) for t in run]
                for q in (0, 0.04, 0.12, 0.24, 0.39, 0.56, 0.71, 0.85, 0.94, 1)
            ],
            s < 0,
        )
    edge = top + bottom[1:]
    for mat, profile in [
        (
            "black",
            [
                (1, 0),
                (0.985, -0.004),
                (0.966, -0.006),
                (0.899, -0.006),
                (0.87, -0.003),
                (0.858, 0.002),
            ],
        ),
        ("mirror", [(0.86, 0.001), (0.64, -0.0007), (0.32, -0.0018), (0, -0.002)]),
    ]:
        _grid(m, mat, [[point(t, q, h) for t in edge] for q, h in profile], s > 0)

    # A triangular sail at the foot of the A-pillar flows into the arm.
    def strip(x, y, z, w, h):
        return [
            (x + w * u, s * y, z + h * v)
            for u, v in [
                (-1, 0),
                (-0.97, -0.64),
                (-0.72, -1),
                (0.82, -1),
                (0.995, -0.48),
                (1, 0.49),
                (0.8, 1),
                (-0.84, 1),
                (-1, 0.55),
                (-1, 0),
            ]
        ]

    _grid(
        m,
        "black",
        [
            strip(0.818, 0.774, 0.916, 0.094, 0.015),
            strip(0.811, 0.799, 0.921, 0.098, 0.015),
            strip(0.780, 0.838, 0.929, 0.094, 0.015),
            strip(0.747, 0.877, 0.935, 0.082, 0.014),
            strip(0.708, 0.912, 0.942, 0.067, 0.014),
            strip(0.688, 0.926, 0.948, 0.048, 0.013),
        ],
        s < 0,
    )
    _grid(
        m,
        "black",
        [[_pane(_mix(0.772, 0.917, t), v, s, 0.004) for v in _steps(3)] for t in _steps(6)],
        s > 0,
    )


# Front end. Progress around half the nose with one parameter d, in
# millimetres. d=0 is the inboard point of the lens, d=609 the outboard
# tip, and d=-475 the centreline. All four panels share these edges.
_CENTER = -475
_JAMB = 487
_CORNER = 609
_FENDER = 737
_COWL = 1318
_FRONT = _AXLES[1] + _ARCH

# Stations along the bumper edge below the lamps and the crease above the intake.
# d, x y z of the edge, z of the crease.
# fmt: off
_FACE=[
 (-680,2340,-204,578,343),
 (-475,2360,   0,577,344),
 (-270,2340, 204,578,342),
 (-120,2311, 359,580,342),
 (   0,2275, 475,582,348),
 ( 107,2231, 574,586,370),
 ( 211,2174, 668,592,394),
 ( 311,2100, 754,600,417),
 ( 384,2035, 814,607,433),
 ( 440,1974, 852,616,445),
 ( 487,1915, 878,636,456),
 ( 540,1848, 902,663,466),
]
# d, hood shut in x y z, then x z on centreline. Each transverse line
# ends exactly at the gap. The front edge rounds into the side seam.
# The shut was triangulated between the nose and three-quarter photos.
_HOOD=[
 (   0,2240,362,650,2289,644),
 (  31,2209,395,660,2238,664),
 (  82,2160,433,681,2188,685),
 ( 166,2090,467,708,2122,714),
 ( 275,1994,508,749,2040,750),
 ( 417,1869,558,799,1926,791),
 ( 544,1752,592,829,1824,819),
 ( 686,1622,626,862,1704,845),
 ( 825,1495,657,884,1588,867),
 ( 995,1348,691,901,1461,889),
 (1150,1215,713,914,1350,909),
 (1250,1125,724,923,1287,925),
 (1318,1064,730,935,1246,936),
]
# fmt: on
_face_section = sections(_FACE)
_hood_section = sections(_HOOD)
_lens_section = sections(_LENS)
_bonnet = spline(sorted((r[4], r[5]) for r in _HOOD))


def _lerp(a, b, t):
    return tuple(_mix(v, w, t) for v, w in zip(a, b))


def _lens(d, t, s, lift=0):
    a, za, b, zb = _lens_section(d)
    q = _mix(a, b, t)
    # Small shift of the inner tip, solved over both lamps in three photos.
    f = 1 - d / _CORNER
    z = _mix(za, zb, t) + 27 * t * (1 - t) * (1 - exp((zb - za) / 25)) + 2 + f
    return (
        2.236 + 0.002 * f + 0.001 * _DIAGONAL * (q - d + lift * 0.70),
        s * (0.448 + 0.006 * f + 0.001 * _DIAGONAL * (q + d + lift * 0.70)),
        (z + lift * 0.74) * 0.001,
    )


def _hood(d, t, s, lift=0):
    ex, ey, ez, cx, _ = _hood_section(d)
    u = t * t
    # A faint longitudinal rib runs inboard of the panel gap. It fades
    # out at both ends, where the nose and the scuttle are smooth.
    end = 1 - _ramp(d / 95)
    # The leading seam is almost level through the middle then
    # sweeps aft into the two nearly straight side seams.
    g = _mix(u, 0.5 * u**2 + 0.5 * u**4, end)
    # The front edge runs almost straight into the side shut. Draw the rows
    # behind it inwards so the panel does not fold over at that corner.
    x = _mix(cx, ex, g) - 62 * min(1, d / 15) * end * u**3 * (1 - u)
    ridge = exp(-(((t - 0.852) / 0.14) ** 2)) - t**8 * exp(-((0.148 / 0.14) ** 2))
    # Crown the centreline profile across the panel. Blending heights along
    # each row instead leaves a step where the rows bunch up at the corners.
    z = _bonnet(x) - (_bonnet(ex) - ez) * g + 7 * ridge * sin(pi * d / _COWL) ** 2
    if d == _COWL:
        return _top(1.064, s * t, lift)
    return x * 0.001, s * ey * t * 0.001, z * 0.001 + lift


def _wing_x(d):
    return _mix(_FRONT, 1.064, (d - _JAMB) / (_COWL - _JAMB))


def _wing_d(x):
    return _mix(_JAMB, _COWL, (_FRONT - x) / (_FRONT - 1.064))


def _lens_steps(xs):
    return sorted(
        {round(609 * t, 8) for t in _steps(42)}
        | {_JAMB}
        | {round(_wing_d(x), 8) for x in xs if _wing_x(_CORNER) < x < _FRONT}
    )


def _brow_point(d, s):
    if d >= _JAMB:
        x = _wing_x(d)
        return _side(x, _section(x)[4], s)
    x, y, z, _ = _face_section(d)
    return x * 0.001, s * y * 0.001, z * 0.001


def _face_blend(d, start=60):
    """Fade of the central relief into the panel beside the wheel."""
    return _ramp((d - start) / (_JAMB - start))


def _shelf_fade(d):
    """The shelf over the intake narrows steadily to a point at the arch."""
    return 1 - min(1, max(0, (d - 70) / (_JAMB - 70))) ** 0.9


@lru_cache(maxsize=1024)
def _fascia_levels(d):
    """Heights in mm that follow the lip, crease and edge around the bumper."""
    top, crease = _face_section(d)[2:]
    foot = _mix(28, 54, _shelf_fade(d)) / 54
    base, ledge = _curve(
        [
            (-475, 210, 254),
            (30, 212, 257),
            (134, 205, 266),
            (247, 199, 264),
            (394, 197, 254),
            (487, 193, 246),
        ],
        d,
    )
    lip = [_mix(base, ledge, t) for t in (0, 0.08, 0.19, 0.32, 0.45, 0.57, 0.68, 0.79, 0.9, 1)]
    below = [_mix(lip[-1], crease - 26, t) for t in (0.35, 0.7, 1)]
    shelf = [crease + h for h in (-13, -5, -1.5, 0.5)]
    shelf += [crease + h * foot for h in (3, 8, 16, 26, 37, 47, 57, 72)]
    above = [_mix(shelf[-1], top, t) for t in (0.3, 0.65, 0.93, 0.985, 1)]
    return lip + below + shelf + above, foot


@lru_cache(maxsize=1024)
def _fascia_relief(d):
    """Offset in mm normal to the bumper edge in plan, against height."""
    levels, foot = _fascia_levels(d)
    top, crease = _face_section(d)[2:]
    fade = _shelf_fade(d)
    shelf = [(180, 0), (262, 0)]
    shelf += [(crease + h, v) for h, v in ((-74, 1.6), (-50, 6), (-26, 10), (-8, 12.7))]
    shelf += [
        (crease + h * foot, v)
        for h, v in (
            (-1, 13.7),
            (0.5, 13.3),
            (3, 11.6),
            (12, 5),
            (24, -2.6),
            (36, -8.7),
            (48, -11.9),
            (58, -12.4),
            (76, -11.2),
            (110, -8),
        )
    ]
    shelf += [(_mix(shelf[-1][0], top, t), v) for t, v in ((0.5, -3.4), (1, 0))]
    ledge = [
        (_mix(levels[0], levels[9], t), v)
        for t, v in (
            (0, 3),
            (0.08, 8),
            (0.17, 12),
            (0.3, 15),
            (0.43, 16),
            (0.54, 15),
            (0.65, 11.4),
            (0.76, 5.6),
            (0.87, 1.6),
            (1, 0),
            (2, 0),
            (9, 0),
        )
    ]
    return shelf, ledge, fade, 1 - _ramp((d - 330) / 150)


def _bumper(d, h, s, lift=0):
    """Point on the bumper at height h in mm."""
    x, y, top, _ = _face_section(d)
    levels = _fascia_levels(d)[0]
    shelf, ledge, fade, lip = _fascia_relief(d)
    # The lean is linear between the edge and the lip, and fades over a longer
    # span than the pressings on top of it to avoid a hollow at the corner.
    side = _face_blend(d)
    out = fade * _curve(shelf, h)[0] - (1 - side) * 13 * (top - h) / 330
    out += lip * _curve(ledge, max(levels[0], h))[0]
    u, v = (_face_section(d + 1)[i] - _face_section(d - 1)[i] for i in (0, 1))
    k = (out + 1000 * lift) / hypot(u, v)
    # Match the vertical section at the wheel opening.
    y += side * 1000 * (_side(_FRONT, h * 0.001, 1)[1] - _side(_FRONT, top * 0.001, 1)[1])
    return 0.001 * (x + v * k), s * 0.001 * (y - u * k), 0.001 * h


def _upper(d, s, bottom):
    if d < -56:
        return _hood(0, (d - _CENTER) / 419, s)
    if d < 0:
        return _lerp(_hood(0, 1, s), _lens(0, 0, s), 1 + d / 56)
    if d <= _CORNER:
        return _lens(d, int(bottom), s)
    if d >= _FENDER:
        return _brow_point(d, s)
    # Between the lamp and the arch, the shut runs across one shared surface.
    x, y, z = _shoulder_point(d, _shoulder_split(d))
    return x, s * y, z


def _hermite(section, t):
    a, b, u, v = section
    h = t * t * (3 - 2 * t)
    i, j = t * (1 - t) ** 2, -t * t * (1 - t)
    return tuple(_mix(p, q, h) + i * m + j * n for p, q, m, n in zip(a, b, u, v))


def _seam_direction(d):
    ahead = unit(sub(_hood(d, 1, 1), _hood(d, 0.97, 1)))
    return unit(_lerp(ahead, (0, 1, 0.10), 0.7))


@lru_cache(maxsize=256)
def _shoulder_section(d):
    """Cubic from the bonnet shut over the shoulder to the side of the wheel arch.

    At the lamp its fuller middle passes through the outer corner of the lens.
    """
    a, b = _hood(d, 1, 1), _brow_point(d, 1)
    x = _wing_x(d)
    z = _section(x)[4]
    side = unit(sub(_side(x, z - 0.012, 1), _side(x, z, 1)))
    width = dist(a, b)
    grow = _ramp((d - _CORNER) / 300)
    start, end = _mix(0.6, 1, grow), _mix(0.4, 0.85, grow)
    return a, b, [v * width * start for v in _seam_direction(d)], [v * width * end for v in side]


def _shoulder_split(d):
    return _mix(0.72, 1, (d - _CORNER) / (_FENDER - _CORNER))


# Slope into the body behind the lamp that keeps the reflection unbroken where
# the surface is divided. Position across the shoulder, millimetres per station.
_HOLLOW = [
    (0, 0),
    (0.108, 0.015),
    (0.216, 0.058),
    (0.36, 0.140),
    (0.504, 0.226),
    (0.612, 0.272),
    (0.72, 0.282),
    (0.84, 0.16),
    (0.95, 0.02),
    (1, 0),
]


def _shoulder_point(d, t):
    p = _hermite(_shoulder_section(d), t)
    # The remaining distance to the lens is about a millimetre.
    k = 1 - _ramp((d - _CORNER) / (_FENDER - _CORNER))
    k *= _ramp(t / 0.72) * _ramp((1 - t) / 0.28)
    if k:
        miss = sub(_lens(_CORNER, 0, 1), _hermite(_shoulder_section(_CORNER), 0.72))
        p = tuple(a + k * b for a, b in zip(p, miss))
    run = (d - _CORNER) / 200
    if 0 < run < 1:
        depth = 0.2 * run * (1 - run) ** 2 * _curve(_HOLLOW, t)[0]
        p = tuple(a - depth * n for a, n in zip(p, (0.48, 0.28, 0.83)))
    return p


@lru_cache(maxsize=1)
def _corner_slope():
    """Tangent of the shared surface at the corner of the lamp."""
    a, b = (_hermite(_shoulder_section(_CORNER), 0.72 + e) for e in (-0.01, 0.01))
    return [v / 0.02 for v in sub(b, a)]


@lru_cache(maxsize=256)
def _wing_section(d):
    """Wing between the bonnet shut and the inner edge of the lamp."""
    a, b = _hood(d, 1, 1), _lens(d, 0, 1)
    width = dist(a, b)
    chord = unit(sub(b, a))
    near = _ramp(d / 140)
    # Split the turn at the lamp between the wing and the panel beyond it.
    below = unit(sub(_brow_point(d, 1), b))
    edge = unit(tuple(0.4 * p + 0.6 * q for p, q in zip(chord, below)))
    start = _lerp(chord, _seam_direction(d), near)
    end = _lerp(chord, edge, near)
    corner = _ramp((d - 380) / (_CORNER - 380))
    u = [_mix(v * width, 0.72 * c, corner) for v, c in zip(start, _shoulder_section(_CORNER)[2])]
    v = _lerp([v * width * 0.85 for v in end], [0.72 * v for v in _corner_slope()], corner)
    return a, b, u, v


def _cowl_side(x, t):
    """Body behind the wing, across the windscreen pillar and the shoulder."""
    return _pillar(x, 1 - t / 0.32, 1) if t <= 0.32 else _flank(x, (1 - t) / 0.68, 1)


@lru_cache(maxsize=64)
def _cowl_slope(t):
    """Change in Y and Z per station that meets the body behind without a crease."""
    a, b = (_hermite(_shoulder_section(d), t) for d in (_COWL - 1, _COWL))
    p, q = _cowl_side(1.064, t), _cowl_side(1.056, t)
    run = (b[0] - a[0]) / (q[0] - p[0])
    # The foot of the pillar has a real corner of its own.
    fade = _ramp((t - 0.1) / 0.25)
    return [fade * (run * (q[k] - p[k]) - (b[k] - a[k])) for k in (1, 2)]


def _wing(d, t, s):
    """Wing outboard of the bonnet, over the lamp and the wheel."""
    if d < _CORNER:
        x, y, z = _hermite(_wing_section(d), t)
    elif d >= _COWL:
        x, y, z = _cowl_side(1.064, t)
    else:
        x, y, z = _shoulder_point(d, t * (_shoulder_split(d) if d < _FENDER else 1))
        tip = _ramp((d - 930) / 388)
        if tip:
            # Carry the difference at the windscreen base forward.
            ax, ay, az = _cowl_side(1.064, t)
            bx, by, bz = _hermite(_shoulder_section(_COWL), t)
            back = d - _COWL
            meet = back * max(0, 1 + back / 200) ** 2
            slope = _cowl_slope(t) if meet else (0, 0)
            x += tip * (ax - bx)
            y += tip * (ay - by) + meet * slope[0]
            z += tip * (az - bz) + meet * slope[1]
    # Fuller crown between the bonnet and the lamp, flat at both of its edges.
    full = 0.003 * 16 * (t * (1 - t)) ** 2 * _ramp((d - 90) / 260) * _ramp((_COWL - d) / 420)
    return x + 0.3 * full, s * (y + 0.3 * full), z + 0.9 * full


@lru_cache(maxsize=256)
def _apron_edges(d):
    """Ends of the panel below the lamp and how far they lean out of its chord."""
    a, b = _brow_point(d, 1), _upper(d, 1, True)
    blend = _ramp((d - 430) / (_CORNER - 430))
    if not blend:
        return a, b, (0, 0, 0), (0, 0, 0)
    # The crease beside the lamp dies away into the shared shoulder surface.
    chord = sub(b, a)
    side = _shoulder_section(_CORNER)[3]
    ends = ([-0.28 * v for v in side], [-0.28 * v for v in _corner_slope()])
    return a, b, *([blend * (v - c) for v, c in zip(end, chord)] for end in ends)


def _apron(d, t, s):
    if d >= _CORNER:
        x, y, z = _shoulder_point(d, 1 - t * (1 - _shoulder_split(d)))
        return x, s * y, z
    a, b, u, v = _apron_edges(d)
    i, j = t * (1 - t) ** 2, -t * t * (1 - t)
    x, y, z = (_mix(p, q, t) + i * m + j * n for p, q, m, n in zip(a, b, u, v))
    # Roll the painted return slightly into the lamp instead of over it.
    k = (d - _CENTER) / (_FENDER - _CENTER)
    bulge = t * (1 - t) * (1 - _ramp((d - 380) / 150))
    return (
        x + 0.016 * bulge * cos(1.45 * k),
        s * (y + 0.009 * bulge * sin(1.45 * k)),
        z + 0.006 * bulge,
    )


# Aperture height, sampled around the rounded end of the central intake.
# fmt: off
_GRILLE=[(-475,252,314),(-235,253,314),(-70,254,314),
         (-9,255,313),(24,256,310),(61,257,297),(86,258,283),
         (96,259,274),(100,260,267),(101,264,264)]
# fmt: on


def _sampled(surface, steps, limits, sign, fallback=None):
    """Sampler for a parametric panel with a callback for its analytic normals.

    Estimates from the mesh alone break the reflection where stations bunch up.
    """
    points = {}
    lo, hi = limits
    du, dv = steps

    def at(u, v, *lift):
        p = surface(u, v, *lift)
        points.setdefault(p, (u, v))
        return p

    def normal(p):
        u, v = points[p] if p in points else fallback(p)
        u = min(hi, max(lo, u))
        a = sub(surface(u + du, v), surface(u - du, v))
        b = sub(surface(u, v + dv), surface(u, v - dv))
        return tuple(sign * c for c in unit(cross(a, b)))

    return at, normal


def _bumper_skin(m, face, s):
    """Draw the bumper, cut the inlet and return its edge into a baffled duct."""
    stations = [d for d in face if d < 94] + [94, 97, 99, 100, 101]

    skin, normal = _sampled(
        lambda d, h, lift=0: _bumper(d, h, s, lift),
        (2, 0.6),
        (-2 * _JAMB, _JAMB - 2),
        s,
        lambda p: (_JAMB, p[2] * 1000),
    )

    def at(d, h, depth=0):
        return skin(d, h, -depth)

    rows = []
    upper = []
    duct = []
    for d in stations:
        a, b = _curve(_GRILLE, d)
        levels = _fascia_levels(d)[0]
        lip = [
            levels[0] + (a - levels[0]) * (h - levels[0]) / (levels[9] - levels[0])
            for h in levels[:9]
        ]
        rows.append([at(d, h) for h in lip + [a - 1, a]])
        w = levels[13]
        upper.append([at(d, h) for h in (b, b + 2, _mix(b, w, 0.5), *levels[13:])])
        duct.append([at(d, _mix(a, b, t), 0.033) for t in (0, 0.5, 1)])
    _grid(m, "paint", rows, s < 0, normal_at=normal)
    _grid(m, "paint", upper, s < 0, normal_at=normal)
    _grid(m, "duct", duct, s < 0)

    for edge in (0, 1):
        sections = []
        for d in stations:
            h = _curve(_GRILLE, d)[edge]
            sections.append(
                [
                    at(d, h + (edge * 2 - 1) * offset, depth)
                    for offset, depth in [(0, 0), (-1, 0.002), (0, 0.005), (0, 0.033)]
                ]
            )
        _grid(m, "paint", [r[:2] for r in sections], (s < 0) != bool(edge))
        _grid(m, "trim", [r[1:] for r in sections], (s < 0) != bool(edge))

    # Fine slats set back in the shadow, tied by thin ribs.
    for h, end in [(266, 99), (278, 88), (290, 74), (302, 49)]:
        blades = []
        for t in _steps(20):
            d = _mix(_CENTER, end, t)
            blades.append(
                [
                    at(d, h + dh, depth)
                    for dh, depth in [(-1.2, 0.032), (-0.8, 0.015), (0.8, 0.015), (1.2, 0.032)]
                ]
            )
        _grid(m, "duct", blades, s < 0)
    for d in (-396, -238, -80, 40):
        a, b = _curve(_GRILLE, d)
        _grid(m, "duct", [[at(d + w, h, 0.0145) for h in (a, b)] for w in (-1.2, 1.2)], s < 0)
    main = [rows[-1] + upper[-1][1:]]
    main += [[at(d, h) for h in _fascia_levels(d)[0]] for d in face if d > 101]
    _bridge(m, main[0], main[1], s < 0, normal_at=normal)
    _grid(m, "paint", main[1:], s < 0, normal_at=normal)
    _bridge(m, main[-1], _jamb(_FRONT, s), s < 0, normal_at=normal)
    return stations


def _forebody(m, xs, s):
    # Keep the angular stations already used for the arch bevel.
    # Finer towards the rounded corner of the bonnet.
    hood_ts = [1 - (1 - t) ** 1.5 for t in _steps(15)]
    lead = [_CENTER + 419 * t for t in hood_ts]
    ds = (
        _lens_steps(xs)
        + sorted([_wing_d(x) for x in xs if _wing_x(_FENDER) < x < _wing_x(_CORNER)])
        + [_FENDER]
    )
    front = lead + [-42, -28, -14] + ds
    face = [d for d in front if d <= _JAMB]
    stations = _bumper_skin(m, face[:-1], s)
    # Close the lower edge against the belly.
    rim = [_bumper(d, _fascia_levels(d)[0][0], s) for d in stations + [q for q in face if q > 101]]
    m.mesh("black", [(_FRONT, 0, 0.193), *rim], [(0, i, i + 1)[::-s] for i in range(1, len(rim))])
    # Sample either side of the transverse crease before the broader
    # convex face. This limits the roll of the highlight to the pressed edge.
    apron, apron_normal = _sampled(
        lambda d, t: _apron(d, t, s), (2, 0.004), (_CENTER, _FENDER - 6), s
    )
    over = [[apron(d, t) for t in (0, 0.032, 0.135, 0.38, 0.68, 1)] for d in front]
    _grid(m, "paint", over, s < 0, normal_at=apron_normal)
    run = ds + sorted([_wing_d(x) for x in xs if 1.066 < x < _wing_x(_FENDER)]) + [_COWL]
    hood, hood_normal = _sampled(lambda d, u: _hood(d, u, s), (2, 0.004), (12, _COWL - 3), -s)
    _grid(m, "paint", [[hood(d, u) for u in hood_ts] for d in run], s > 0, normal_at=hood_normal)
    small = (0, 0.08, 0.16, 0.24, 0.32, 0.47, 0.64, 0.82, 0.949, 1)
    last = [0.32 * t for t in _steps(8)] + [
        0.32 + 0.68 * t for t in (0.08, 0.22, 0.39, 0.58, 0.75, 0.88, 0.965, 1)
    ]
    start = [row[-1] for row in over[len(lead) - 1 : len(lead) + 4]]
    wing, wing_normal = _sampled(lambda d, t: _wing(d, t, s), (2, 0.004), (12, _COWL - 3), -s)
    side = [[wing(d, t) for t in small] for d in run[1:-1]]
    _bridge(m, start, side[0], s > 0)
    _grid(m, "paint", side, s > 0, normal_at=wing_normal)
    _bridge(
        m,
        [wing(run[-2], t) for t in small],
        [wing(_COWL, t) for t in last],
        s > 0,
        normal_at=wing_normal,
    )

    # Return the two cut paths so the adjacent panels can share the
    # reflection across the rolled edge before opening the joint.
    return [
        [_hood(0, u, s) for u in hood_ts] + [_hood(d, 1, s) for d in run[1:]],
        [_hood(67, 1, s), _lens(86, 0, s)],
    ]


# Light guide in lens coordinates: station, transverse centre, half-width in mm.
# The slim inner blade steps down and doubles in width towards the corner.
# fmt: off
_GUIDE=[(60,.14,3.0),(84,.33,3.1),(107,.43,3.3),(138,.505,3.3),(170,.555,3.3),(201,.59,3.3),
        (249,.632,3.3),(276,.662,3.5),(294,.705,4.2),(308,.765,5.4),(325,.808,6.1),(366,.822,6.2),
        (438,.825,6.2),(480,.805,6.1),(520,.75,6.2),(545,.705,6.2),(565,.64,6.1),(582,.56,5.1),
        (592,.50,4.6)]
# Chrome edge above the guide, which turns up between the two modules.
_TRIM=[(80,.13),(120,.31),(174,.43),(252,.515),(308,.56),(334,.55),(352,.46),(380,.29),(408,.10)]
# fmt: on


def _between(a, b, n):
    return [_mix(a, b, t) for t in _steps(n)]


def _nested(m, corners, rings, point, flip, sides=8):
    """Dish or dome made of rings that shrink towards the middle of an outline."""
    outline = [
        _lerp(a, b, t / sides)
        for a, b in itertools.pairwise(corners + corners[:1])
        for t in range(sides)
    ]
    middle = tuple(sum(v) / len(corners) for v in zip(*corners))
    for (material, a, ha), (_, b, hb) in itertools.pairwise(rings):
        if material:
            loops = [
                [point(*_lerp(p, middle, q), h) for p in outline] for q, h in ((a, ha), (b, hb))
            ]
            _grid(m, material, [row + row[:1] for row in loops], flip)


def _front(m, stations, s):
    def at(d, t, lift=0):
        return _lens(d, t, s, lift)

    def across(d, mm):
        """Convert a width across the lens into its transverse parameter."""
        a, za, b, zb = _lens_section(d)
        return min(0.499, mm / max(1, hypot(b - a, zb - za)))

    def floor(d):
        return -3 - 25 * _ramp(d / 130) * _ramp((609 - d) / 110)

    _grid(m, "lens", [[at(d, v) for v in _steps(5)] for d in stations], s > 0)
    _grid(m, "optic", [[at(d, v, floor(d)) for v in _steps(2)] for d in stations], s > 0)
    # Black print on the cover, then the wall of the housing behind it.
    inside = [d for d in stations if 4 < d < 603]
    for edge, print_width in ((0, 5.5), (1, 6.5)):
        rows = []
        for d in inside:
            w = across(d, print_width)
            rows.append(
                [
                    at(d, edge + (1 - 2 * edge) * t, h)
                    for t, h in ((0, -0.6), (w, -0.9), (w, min(-1.6, floor(d))))
                ]
            )
        _grid(m, "bezel", [r[:2] for r in rows], (s > 0) != bool(edge))
        _grid(m, "optic", [r[1:] for r in rows], (s > 0) != bool(edge))
        _line(m, "trim", [at(d, edge, 0.2) for d in stations], 0.0018)

    def light(d, v, lift):
        t, half = _curve(_GUIDE, d)
        return at(d, t + (v - 0.5) * 2 * across(d, half), lift)

    # Hood over both modules, so that the cover reads as smoked glass.
    _grid(
        m,
        "bezel",
        [
            [at(d, across(d, w), h) for w, h in ((5.5, -4), (15, -9), (16, -20))]
            for d in _between(120, 560, 14)
        ],
        s > 0,
    )
    # Matrix module: a wedge of stacked reflectors in a deep dish.
    dish = [(120, 0.20), (374, 0.15), (340, 0.52), (208, 0.44)]
    wedge = [(158, 0.285), (358, 0.235), (334, 0.47), (212, 0.395)]
    _nested(m, dish, [("bezel", 0, -8), ("bezel", 0.06, -7), ("", 0.24, -21)], at, s > 0, 6)

    def within(u, v):
        a, b, c, d = wedge
        return _lerp(_lerp(a, b, u), _lerp(d, c, u), v)

    for i in range(3):
        lip, foot = i / 3, (i + 0.86) / 3
        _grid(
            m,
            ("reflector", "projector", "reflector")[i],
            [
                [at(*within(u, _mix(lip, foot, v)), h) for v, h in ((0, -12), (0.5, -15), (1, -19))]
                for u in _steps(8)
            ],
            s > 0,
        )
        _line(m, "brushed", [at(*within(u, lip), -11.5) for u in _steps(6)], 0.0006)
    _line(m, "chrome", [at(*within(1, v), -11) for v in _steps(4)], 0.0011)
    # Rounded square projector in the outer chamber.
    chamber = [(442, 0.13), (546, 0.27), (494, 0.62), (402, 0.655)]
    _nested(m, chamber, [("bezel", 0, -7), ("optic", 0.07, -8), ("", 0.4, -24)], at, s > 0, 5)
    ring = []
    for t in _steps(20)[:-1]:
        # Superellipse, set square to the raked divider.
        u, v = (copysign(abs(f(2 * pi * t)) ** 0.5, f(2 * pi * t)) for f in (cos, sin))
        d = 474 + 27 * u - 9 * v
        ring.append((d, 0.40 + v * across(d, 19)))
    _nested(
        m,
        ring,
        [
            ("bezel", 0, -23),
            ("brushed", 0.02, -12),
            ("projector", 0.08, -12.5),
            ("projector", 0.4, -8.2),
            ("projector", 0.72, -6.4),
            ("", 1, -6),
        ],
        at,
        s > 0,
        1,
    )
    _line(m, "brushed", [at(_mix(408, 470, t), 0.60 - 0.03 * t, -7) for t in _steps(4)], 0.0008)
    trim = _between(_TRIM[0][0], _TRIM[-1][0], 30)
    _line(m, "brushed", [at(d, _curve(_TRIM, d)[0], -5.5) for d in trim], 0.0009)
    # Facet from the chrome edge to the guide, and the raked divider beside it.
    run = [d for d in _between(80, 334, 18)]
    _grid(m, "bezel", [[at(d, _curve(_TRIM, d)[0], -6), light(d, -0.1, -7.5)] for d in run], s > 0)
    _grid(
        m,
        "bezel",
        [
            [at(_mix(a, b, u), t, h) for u, h in ((0, -6), (0.5, -5), (1, -20))]
            for a, b, t in ((408, 440, 0.10), (380, 424, 0.29), (352, 402, 0.46), (330, 380, 0.62))
        ],
        s > 0,
    )

    guide = _between(_GUIDE[0][0], _GUIDE[-1][0], 56)
    _grid(
        m,
        "headlight",
        [[light(d, v, h) for v, h in ((0, -5.5), (0.5, -3.6), (1, -5.5))] for d in guide],
        s > 0,
    )
    for v in (0, 1):
        _grid(
            m, "optic", [[light(d, v, h) for h in (-5.5, -16)] for d in guide], (s > 0) != bool(v)
        )
    # Two dark facets step down from the guide to the lower edge.
    shelf = [d for d in guide if 70 < d < 540]
    _grid(
        m,
        "bezel",
        [
            [
                light(d, 1.15, -9),
                at(d, _mix(_curve(_GUIDE, d)[0], 1, 0.55), -8),
                at(d, 1 - across(d, 6), -15),
            ]
            for d in shelf
        ],
        s > 0,
    )
    _line(
        m,
        "reflector",
        [at(d, _mix(_curve(_GUIDE, d)[0], 1, 0.55), -7.8) for d in shelf if d < 330],
        0.0006,
    )
    # Shut between the bumper and the wing, from the tip of the lamp to the tyre.
    path = sections(
        [
            (0, 1.747, 0.7475),
            (1, 1.7096, 0.7495),
            (2, 1.6841, 0.7458),
            (3, 1.6603, 0.7353),
            (4, 1.6371, 0.7188),
            (5, 1.6155, 0.7008),
        ]
    )
    seam = [_lens(_CORNER, 0, s)]
    for x, z in map(path, (5 * t for t in _steps(20)[1:])):
        top = _side(x, _section(x)[4], s)
        if z > top[2]:
            d = _wing_d(x)
            seam.append(_apron(d, (z - top[2]) / max(0.001, _upper(d, s, True)[2] - top[2]), s))
        else:
            seam.append(_side(x, z, s, 0.0002))
    _line(m, "gap", seam, 0.0009)

    if s == 1:
        _line(
            m,
            "gap",
            [
                _bumper(-17 + 31 * cos(2 * pi * t), 455 + 31 * sin(2 * pi * t), s, 0.0004)
                for t in _steps(36)
            ],
            0.00085,
        )


# Left-hand lamp access door, drawn from the CCS2 close-up. fsdviz samples
# the socket 80 mm aft of the panel node origin, including in replay.
_SOCKET = (-2.005, 0.795, 0.909)
_CUT = 1.04
_HINGE = (1.241, 1.294)
_TIP = 1.345
# fmt: off
_WING=[(1.016,.8245,.978),(1.034,.8232,.978),(1.0735,.8293,.978),
       (1.11,.837,.978),(1.147,.8457,.978),(1.185,.8595,.978),
       (1.22,.8745,.978),(1.255,.892,.978),(1.29,.914,.978),
       (1.33,.950,.977),(1.345,.9745,.975)]
# fmt: on


def _carrier(q, x, y, z):
    """Moulded carrier behind the charge door, blended into its perimeter."""
    low, top = _curve(_WING, q)
    reveal = (
        _ramp((q - _CUT) / 0.027)
        * _ramp((_TIP - 0.018 - q) / 0.032)
        * _ramp((z - low) / 0.012)
        * _ramp((top - z) / 0.009)
    )
    u, h, v = _SOCKET
    base = h - 0.010 + 0.277 * (x - u) - 0.067 * (z - v)
    return _mix(y, base, reveal)


def _fixed_quarter(m, stations, rows):
    # Cut through the paint at the actual triangular perimeter. Drawing
    # another dark surface over an uncut wing lets white slivers poke
    # through the housing as the charging door moves.
    first = stations.index(-_END + 1.5 * (_CUT - 1))
    last = stations.index(-_END + 1.5 * (_WING[-1][0] - 1))
    _grid(m, "paint", rows[: first + 1], True)
    _grid(m, "paint", rows[last:], True)
    below, above, pocket = [], [], []
    # Cut the hinge slot through the carrier using existing body stations.
    # Align two rows with the lip while retaining the panel's 22 intervals.
    bottom, top = 11, 18
    low, high = 0.936, 0.969
    start, end = (stations.index(-_END + 1.5 * (u - 1)) for u in _HINGE)
    for i in range(first, last + 1):
        x = stations[i]
        u = 1 + (x + _END) / 1.5
        a, b = _curve(_WING, u)
        z = _section(x)[4]
        below.append(
            [_side(x, h, 1) for h in _levels(x, _floor(x)) if h < 0.8]
            + [_side(x, _mix(0.798, a, t), 1) for t in _steps(6)[1:]]
        )
        above.append([_side(x, _mix(b, z, t), 1) for t in _steps(3)])
        rim = []
        if start <= i <= end:
            levels = (
                [_mix(a, low, t) for t in _steps(bottom)]
                + [_mix(low, high, t) for t in _steps(top - bottom)[1:]]
                + [_mix(high, b, t) for t in _steps(22 - top)[1:]]
            )
        else:
            levels = [_mix(a, b, t) for t in _steps(22)]
        for h in levels:
            px, y, pz = _side(x, h, 1)
            rim.append((px, _carrier(u, px, y, h), pz))
        pocket.append(rim)
    _grid(m, "paint", below, True)
    _grid(m, "paint", above, True)
    _grid(m, "carrier", pocket[: start - first + 1], True)
    _grid(m, "carrier", pocket[end - first :], True)
    slot = pocket[start - first : end - first + 1]
    _grid(m, "carrier", [row[: bottom + 1] for row in slot], True)
    _grid(m, "carrier", [row[top:] for row in slot], True)
    lip = (
        [row[bottom] for row in slot]
        + slot[-1][bottom + 1 : top + 1]
        + [row[top] for row in reversed(slot[:-1])]
        + list(reversed(slot[0][bottom:top]))
    )
    # Flare the recess behind the opening for the sweep of the arm.
    lining = []
    for px, py, pz in lip:
        t = (pz - low) / (high - low)
        lining.append(
            [(px, py, pz), (px, 0.741, _mix(0.914, 1.012, t)), (px, 0.702, _mix(0.904, 1.023, t))]
        )
    m.mesh("black", [row[-1] for row in lining[:-1]], [tuple(reversed(range(len(lining) - 1)))])
    _grid(m, "black", lining, True)
    _line(m, "trim", lip, 0.00105)
    # The rubber perimeter stays with the socket as the door pivots up.
    for i in (0, -1):
        _line(m, "rubber", [row[i] for row in pocket], 0.0023)
    _line(m, "rubber", pocket[0], 0.0023)


def _inlet(m, lamp):
    # The carrier and sockets remain fixed as the dark triangle swings up.
    x, y, z = _SOCKET

    def point(a, b, h):
        return x + a, y + 0.25 * a - 0.067 * b + h, z + b

    def opening(u, v, r, wide=False):
        # Type 2 is keyed flat across the top. The lower DC pair sits
        # behind the same bevel in a separate obround opening.
        def ring(h, scale):
            row = []
            for t in _steps(32):
                dx, dz = cos(t * 2 * pi), sin(t * 2 * pi)
                if not wide:
                    dz = min(dz, 0.83)
                off = 0.014 * (1 if dx > 0 else -1) if wide else 0
                row.append(point(u + r * scale * dx + off, v + r * scale * dz, h))
            return row

        _grid(
            m,
            "black",
            [
                ring(-0.017, 1.10),
                ring(0.0005, 1.10),
                ring(0.002, 1.03),
                ring(0.001, 0.92),
                ring(-0.006, 0.86),
            ],
        )
        _grid(m, "rotor", [ring(0.0011, 1.082), ring(0.0022, 1.05)])
        m.mesh("black", ring(-0.006, 0.86)[:-1], [tuple(reversed(range(32)))])
        shell = 0.72 if wide else 0.76
        _grid(m, "trim", [ring(-0.006, shell), ring(-0.0027, shell), ring(-0.002, shell - 0.04)])
        m.mesh("carrier", ring(-0.002, shell - 0.04)[:-1], [tuple(reversed(range(32)))])

    opening(0, 0.023, 0.0305)
    opening(0, -0.020, 0.0165, True)
    for a, b in [
        (-0.007, 0.033),
        (0.007, 0.033),
        (-0.014, 0.023),
        (0, 0.023),
        (0.014, 0.023),
        (-0.007, 0.011),
        (0.007, 0.011),
        (-0.014, -0.020),
        (0.014, -0.020),
    ]:
        r = 0.010 if b < 0 else (0.0047 if b > 0.03 else 0.0064)

        def bore(k, h, a=a, b=b, r=r):
            return [
                point(a + r * k * cos(2 * pi * t), b + r * k * sin(2 * pi * t), h)
                for t in _steps(12)
            ]

        _grid(
            m,
            "black",
            [bore(1, -0.002), bore(0.94, -0.0012), bore(0.88, -0.0009), bore(0.86, -0.0017)],
        )
        m.mesh("black", bore(0.86, -0.0017)[:-1], [tuple(reversed(range(12)))])
        pin = r * (0.39 if a == 0 else 0.19)
        _grid(
            m,
            "brushed",
            [bore(pin / r, -0.0017), bore(pin / r, 0.0008), bore(0.7 * pin / r, 0.001)],
        )
        m.mesh("silver", bore(0.7 * pin / r, 0.001)[:-1], [tuple(reversed(range(12)))])
    # Three small compatibility marks embossed on the European inlet.
    for u, v, paths in [
        (0.044, 0, [[(-1, 0.7), (0, 1), (0.8, 0.6), (1, 0), (0.8, -0.6), (0, -1), (-1, -0.7)]]),
        (0.035, 0.005, [[(1, 1), (1, -1)], [(-0.8, 1), (1, -0.2)], [(0.3, 0.25), (-1, -1)]]),
        (0.035, -0.005, [[(0.8, 1), (0.8, -1), (-0.8, -1)]]),
    ]:

        def emboss(a, b, u=u, v=v):
            return point(u + a, v + b, -0.007)

        _line(
            m,
            "plate",
            [emboss(0.0058 * cos(t * 2 * pi), 0.0058 * sin(t * 2 * pi)) for t in _steps(6)],
            0.00032,
        )
        for path in paths:
            _line(m, "plate", [emboss(0.00139 * a, 0.0018 * b) for a, b in path], 0.00037)

    def indicator(u, v, lift):
        return point(0.083 - 0.00018 * u, 0.025 - 0.00018 * v, -0.007 + lift)

    _emblem(m, indicator, "inlet_led", 0.00058)

    angle = 98 * pi / 180
    out, up = 0.903, 1.018
    m.flap("Charge_Cap_Spatial", (x + 0.08, y, z), (x + 0.08, out, up), angle)

    # Inverse of the pose above, to place the curved hinge in its closed rest.
    def hinge(q, r, offset):
        c, d = cos(angle), sin(angle)
        return x + 0.09 + offset, y + (q - out) * c + (r - up) * d, z - (q - out) * d + (r - up) * c

    arm = [
        (0.812, 0.949),
        (0.824, 0.949),
        (0.837, 0.952),
        (0.844, 0.961),
        (0.850, 0.976),
        (0.853, 0.995),
        (0.854, 1.016),
        (0.854, 1.036),
    ]
    wall = [
        (0.013, -0.004),
        (0.015, -0.002),
        (0.015, 0.002),
        (0.013, 0.004),
        (-0.013, 0.004),
        (-0.015, 0.002),
        (-0.015, -0.002),
        (-0.013, -0.004),
        (0.013, -0.004),
    ]
    rail = []
    for i, (q, r) in enumerate(arm):
        p, h = arm[max(0, i - 1)]
        u, v = arm[min(len(arm) - 1, i + 1)]
        d = hypot(u - p, v - h)
        rail.append([hinge(q + a * (v - h) / d, r - a * (u - p) / d, t) for t, a in wall])
    _grid(m, "trim", rail)

    # A tapered pad joins the moving arm to the sloping underside.
    # At rest this stays within the gap between carrier and cap.
    path = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    rows = []
    for u, v in path:
        dx, dz = 0.017 * u, 0.009 * v
        a = x + 0.09 + dx
        b = 0.955 + dz
        rows.append([(a, 0.814, b), (a, 0.832 + 0.20 * dx - 0.14 * dz, b)])
    _grid(m, "black", rows + rows[:1], True)
    m.mesh("black", [row[0] for row in rows], [(0, 1, 2, 3)])

    def panel(u, t, h):
        x, y, z = lamp(u, _mix(*_curve(_WING, u), t), 0.005)
        return x, y + h, z

    for mat, h in [("optic", 0.0028), ("black", -0.001)]:
        _grid(
            m,
            mat,
            [[panel(_mix(_CUT, _TIP, t), v, h) for v in _steps(6)] for t in _steps(24)],
            h > 0,
        )
    # The raised edge continues around the moulded inner face.
    for edge in (0, 1):
        for along in (True, False):
            path = [
                (_mix(_CUT, _TIP, t if along else edge), edge if along else t)
                for t in _steps(24 if along else 6)
            ]
            _grid(
                m, "black", [[panel(u, v, h) for h in (-0.001, 0.0028)] for u, v in path], edge == 0
            )
            _line(m, "trim", [panel(u, v, -0.00065) for u, v in path], 0.00145)
    for q, v in [(1.077, 0.80), (1.085, 0.24), (1.173, 0.66)]:
        m.ellipsoid("black", panel(q, v, -0.0019), (0.0032, 0.0013, 0.0032), 10, 5)


def _lamp(u, z, s, lift=0.003):
    """Follow the tail outboard from the centreline and on around the corner."""
    if u <= 1:
        x, y, z = _end(u, z)
    else:
        x = -_END + 1.5 * (u - 1)
        low, high = _section(x)[4], _section(x)[3]
        if z > low:
            x, y, z = _flank(x, (z - low) / (high - low), 1)
        else:
            x, y, z = _side(x, z, 1)
    angle = 1.44 * _ramp((u - 0.47) / 0.91)
    return x - lift * cos(angle), s * (y + lift * sin(angle)), z


def _tail_seams(m):
    """Open the joints around the boot lid, the bumper and the towing eye."""

    def trace(points, at, n=36):
        path = sections([(i, *p) for i, p in enumerate(points)])
        return [at(*path(t * (len(points) - 1))) for t in _steps(n)]

    # Lower edge of the lid, traced from below the left lamp to the right one.
    lid = [
        (0.757, 0.836),
        (0.7475, 0.770),
        (0.7335, 0.722),
        (0.711, 0.690),
        (0.677, 0.6695),
        (0.622, 0.6555),
        (0.530, 0.6490),
        (0.400, 0.6455),
        (0.200, 0.6430),
        (0, 0.6420),
    ]
    half = trace(lid, lambda u, z: _lamp(u, z, 1, 0), 46)
    cover = [
        _end(-0.590 + 0.037 * cos(2 * pi * t), 0.465 + 0.031 * sin(2 * pi * t)) for t in _steps(32)
    ]
    panels.recess(
        m,
        [half + [(x, -y, z) for x, y, z in reversed(half[:-1])], cover],
        ((0, 1, 0), (0, 0, 1)),
        lambda x, y, z: (x < -2.05) & (z < 0.85) & (z > 0.40),
        width=0.0034,
        roll=0.0022,
    )

    # The upper shut leaves the lamp, crosses the shoulder and runs to the
    # tip of the side glass. A short joint from there divides the roof rail.
    shut = [
        (-2.288, 0),
        (-2.256, 0.10),
        (-2.222, 0.24),
        (-2.158, 0.42),
        (-2.078, 0.64),
        (-1.990, 0.86),
        (-1.905, 1.08),
        (-1.800, 1.28),
        (-1.690, 1.36),
        (-1.590, 1.37),
    ]
    rail = [(-1.590, 1.37), (-1.595, 1.62), (-1.600, 1.83), (-1.606, 2)]
    # Bumper joint, from the foot of the lamp to the wheel arch.
    wing = [
        (1.036, 0.832),
        (1.050, 0.750),
        (1.069, 0.690),
        (1.086, 0.6570),
        (1.110, 0.6365),
        (1.152, 0.6252),
        (1.240, 0.6150),
        (1.349, 0.6046),
        (1.467, 0.5845),
    ]
    for s in (-1, 1):

        def upper(x, t, s=s):
            return _flank(x, t, s) if t < 1 else _pillar(x, t - 1, s)

        panels.recess(
            m,
            [trace(shut, upper), trace(rail, upper, 12)],
            ((1, 0, 0), (0, -0.7071 * s, 0.7071)),
            lambda x, y, z, s=s: (x < _PANE[0][0] - 0.0005) & (z > 0.975) & (s * y > 0.45),
            width=0.0034,
            roll=0.0022,
        )
        panels.recess(
            m,
            [trace(wing, lambda u, z, s=s: _lamp(u, z, s, 0))],
            ((1, 0, 0), (0, 0, 1)),
            lambda x, y, z, s=s: (x < -1.6) & (s * y > 0.6) & (z > 0.55) & (z < 0.85),
            width=0.003,
            roll=0.0018,
        )


def _rear(m, s):
    def lamp(u, z, lift=0.003):
        return _lamp(u, z, s, lift)

    upper = [
        (0.515, 0.928, 0.9285),
        (0.543, 0.9277, 0.947),
        (0.582, 0.927, 0.960),
        (0.640, 0.926, 0.9660),
        (0.735, 0.923, 0.9700),
        (0.805, 0.9187, 0.9727),
        (0.845, 0.9142, 0.9742),
        (0.877, 0.9080, 0.9754),
        (0.896, 0.9005, 0.9761),
        (0.906, 0.891, 0.9764),
        (0.911, 0.880, 0.9766),
        (0.914, 0.855, 0.9767),
        (0.9178, 0.8285, 0.9768),
        (0.9182, 0.827, 0.9768),
        (0.920, 0.8269, 0.9768),
        (0.98, 0.8262, 0.978),
        *_WING,
    ]
    lower = [
        (0.683, 0.8605, 0.8625),
        (0.700, 0.8465, 0.8637),
        (0.718, 0.8370, 0.8643),
        (0.745, 0.8302, 0.8649),
        (0.800, 0.8280, 0.8660),
        (0.918, 0.8270, 0.8675),
    ]
    end = _CUT - 0.006 if s == 1 else _TIP

    def housing(material, lift, end):
        us = sorted({r[0] for r in upper if r[0] < end} | {_mix(0.515, end, t) for t in _steps(32)})
        low = sorted({r[0] for r in lower} | {_mix(0.683, 0.918, t) for t in _steps(10)})
        for path, run in ((upper, us), (lower, low)):
            _grid(
                m,
                material,
                [
                    [lamp(u, _mix(*_curve(path, u), v), lift) for v in (0, 0.2, 0.45, 0.74, 0.9, 1)]
                    for u in run
                ],
                s > 0,
            )

    housing("optic", 0.0022, end)
    # The outer and inner edges of the light. It tapers to a point at either
    # end and turns the lower corner square.
    upright = [
        (0.567, 0.9505, 0.567, 0.9505),
        (0.630, 0.9572, 0.622, 0.9503),
        (0.730, 0.9630, 0.720, 0.9510),
        (0.825, 0.9662, 0.812, 0.9500),
        (0.900, 0.9668, 0.873, 0.9485),
        (0.953, 0.9645, 0.906, 0.9455),
        (0.986, 0.9572, 0.929, 0.9385),
        (1.006, 0.9430, 0.946, 0.9270),
        (1.018, 0.9220, 0.957, 0.9130),
        (1.026, 0.9000, 0.9635, 0.8980),
        (1.032, 0.8760, 0.968, 0.8800),
        (1.0355, 0.8550, 0.9705, 0.8660),
        (1.037, 0.8362, 0.9715, 0.8562),
    ]
    foot = [
        (1.037, 0.8362, 0.9715, 0.8562),
        (0.985, 0.8364, 0.945, 0.8562),
        (0.900, 0.8375, 0.880, 0.8562),
        (0.800, 0.8388, 0.790, 0.8561),
        (0.752, 0.8397, 0.734, 0.8559),
        (0.728, 0.8455, 0.716, 0.8557),
        (0.713, 0.8553, 0.713, 0.8555),
    ]

    def guide(path, v0, v1, lift, n=1):
        rows = [(i, *r) for i, r in enumerate(path)]
        span = len(path) - 1
        out = []
        for t in _steps(4 * span):
            u, z, a, b = _curve(rows, t * span)
            out.append(
                [
                    lamp(_mix(u, a, v), _mix(z, b, v), lift)
                    for v in (_mix(v0, v1, w) for w in _steps(n))
                ]
            )
        return out

    # The core of the light is offset towards the outer edge. Step the
    # emission finely across the guide so it reads as one soft gradient.
    glow = ("tail", "ember", "flame", "blaze", "core")
    edges = (0, 0.05, 0.11, 0.18, 0.27, 0.50, 0.62, 0.74, 0.86, 1)
    for path in (upright, foot):
        # Red-tinted cover around the outside.
        _grid(m, "tint", guide(path, -0.30, 0, 0.0042, 2), s < 0)
        for i, (v0, v1) in enumerate(itertools.pairwise(edges)):
            level = glow[min(i, 8 - i)]
            _grid(m, level, guide(path, v0, v1, 0.0062), s < 0)
    # Smoked diffuser inside the light, square where it meets the foot.
    inner = [
        (a, b, a - 0.62 * (u - a), b if i > 8 else b - 0.62 * (z - b))
        for i, (u, z, a, b) in enumerate(upright)
    ]
    _grid(m, "smoke", guide(inner, 0, 1, 0.0055, 2), s < 0)
    _line(m, "bezel", [r[0] for r in guide(inner, 1, 1, 0.0055)][:-5], 0.0014)
    # Clear outer cover, flush with the paint around it.
    housing("lens", 0.0085, 1.034)
    if s == 1:
        _inlet(m, lamp)
    marker = [
        (1.066, 0.8925, 0.9238),
        (1.221, 0.8925, 0.9246),
        (1.280, 0.9246, 0.9250),
    ]
    raised = 0.0085 if s == 1 else 0.0045
    _grid(
        m,
        "marker",
        [
            [
                lamp(u, _lerp(marker[k][1:], marker[k + 1][1:], t)[v], raised)
                for v in (0, 1)
                for u in [_mix(marker[k][0], marker[k + 1][0], t)]
            ]
            for k, n in ((0, 12), (1, 5))
            for t in _steps(n)[k:]
        ],
        s > 0,
    )
    m.node = "Body"

    # A satin frame rolls out of the bumper around the diffuser and runs
    # down to a blade at either end. Follow the outline in metres so that
    # the frame keeps its width where it turns from the top into the side.
    outline = sections(
        [
            (0, 0, 0.4240),
            (1, 0.30, 0.4232),
            (2, 0.54, 0.4185),
            (3, 0.66, 0.4120),
            (4, 0.735, 0.3980),
            (5, 0.790, 0.3650),
            (6, 0.830, 0.3180),
            (7, 0.866, 0.2600),
            (8, 0.895, 0.2080),
        ]
    )
    scale = 0.85
    frame = []
    for i in _steps(44):
        u, z = outline(8 * i)
        a, b = outline(8 * i - 0.01), outline(8 * i + 0.01)
        du, dz = scale * (b[0] - a[0]), b[1] - a[1]
        k = hypot(du, dz)
        width = 1 - 0.45 * _ramp((i - 0.72) / 0.28)
        frame.append(
            [
                lamp(max(0, u + d * width * dz / k / scale), z - d * width * du / k, lift)
                for d, lift in [
                    (0, -0.001),
                    (0.0012, 0.008),
                    (0.004, 0.014),
                    (0.009, 0.0165),
                    (0.015, 0.0155),
                    (0.019, 0.012),
                    (0.0205, 0.003),
                ]
            ]
        )
    _grid(m, "trim", frame, s < 0)

    # Matt centre panel and the shelf along its foot, raised in the middle.
    def shelf(u):
        return _curve(
            [
                (0, 0.4100, 0.2720, 0.2490),
                (0.27, 0.4095, 0.2712, 0.2478),
                (0.35, 0.4090, 0.2575, 0.2270),
                (0.42, 0.4080, 0.2480, 0.2150),
                (0.60, 0.4035, 0.2465, 0.2165),
                (0.70, 0.3930, 0.2440, 0.2220),
                (0.765, 0.3700, 0.2410, 0.2265),
                (0.810, 0.3300, 0.2380, 0.2270),
                (0.846, 0.2750, 0.2345, 0.2240),
                (0.872, 0.2400, 0.2320, 0.2200),
            ],
            u,
        )

    stations = [0.872 * t for t in _steps(40)]
    panel, step = [], []
    for u in stations:
        top, high, low = shelf(u)
        reach = 1 - 0.75 * _ramp((u - 0.70) / 0.172)
        panel.append([lamp(u, _mix(top, high + 0.004, v), 0.004) for v in _steps(4)])
        step.append(
            [
                lamp(u, z, lift)
                for z, lift in [
                    (high + 0.004, 0.004),
                    (high + 0.0008, 0.008),
                    (high, 0.012 + 0.012 * reach),
                    (high - 0.003, 0.014 + 0.018 * reach),
                    (_mix(high, low, 0.6), 0.014 + 0.020 * reach),
                    (low + 0.003, 0.012 + 0.019 * reach),
                    (low, 0.010 + 0.013 * reach),
                    (low + 0.004, -0.045),
                ]
            ]
        )
    _grid(m, "satin", panel, s < 0)
    _grid(m, "trim", step, s < 0)

    # The lower return is visible between the tyre and the vertical end
    # of the diffuser, with a rounded corner where the two panels join.
    def return_lip(q):
        x = -_END + 1.5 * (q - 1)
        z = _floor(min(x, -1.81))
        u = (q - 0.9) / 0.45
        low = z - (0.040 - 0.032 * _ramp((u - 0.24) / 0.76))
        tip = lamp(q, z, 0)
        return [
            (tip[0] + dx, tip[1] - s * dy, _mix(z, low, t))
            for dx, dy, t in [
                (0, 0, 0),
                (0.001, 0.001, 0.27),
                (0.003, 0.006, 0.82),
                (0.006, 0.014, 1),
                (0.012, 0.069, 1),
            ]
        ]

    _grid(m, "trim", [return_lip(0.90 + 0.45 * t) for t in _steps(33)], s < 0)
    # Reflex reflector in a glossy housing that tapers towards the plate.
    for mat, lift, rows in [
        (
            "bezel",
            0.0065,
            [
                (0.386, 0.391, 0.392),
                (0.462, 0.3525, 0.3925),
                (0.66, 0.3525, 0.389),
                (0.722, 0.357, 0.376),
            ],
        ),
        (
            "marker",
            0.0085,
            [
                (0.396, 0.389, 0.390),
                (0.446, 0.3715, 0.390),
                (0.66, 0.3700, 0.3865),
                (0.706, 0.3755, 0.3765),
            ],
        ),
    ]:
        _grid(
            m,
            mat,
            [
                [
                    lamp(
                        _mix(a[0], b[0], t), _mix(_mix(a[1], b[1], t), _mix(a[2], b[2], t), v), lift
                    )
                    for v in (0, 1)
                ]
                for a, b in itertools.pairwise(rows)
                for t in _steps(8)
            ],
            s > 0,
        )


def _inscription(m, material, point, width, height, pitch):
    # Clipped ends on the horizontal strokes, squared S, open A.
    def bar(i, x0, x1, z0, z1, clip=0):
        vs = [
            point(i * pitch + x * width, z * height)
            for x, z in [
                (x0 + max(0, clip), z0),
                (x1 - max(0, clip), z0),
                (x1 + min(0, clip), z1),
                (x0 - min(0, clip), z1),
            ]
        ]
        m.mesh(material, vs, [(0, 1, 2, 3)])

    for i in (-2, -1, 2):
        bar(i, -0.5, 0.5, 0.32, 0.5, 0.123)
    bar(-2, -0.082, 0.082, -0.5, 0.32)
    for z in (-0.5, -0.09):
        bar(-1, -0.5, 0.5, z, z + 0.18, 0.123)
    for z in (-0.5, -0.09, 0.32):
        bar(0, -0.5, 0.5, z, z + 0.18)
    bar(0, -0.5, -0.318, 0.09, 0.32)
    bar(0, 0.318, 0.5, -0.32, -0.09)
    bar(1, -0.5, -0.318, -0.32, 0.5)
    bar(1, -0.5, 0.5, -0.5, -0.32)
    bar(2, -0.48, 0.48, -0.09, 0.09)
    bar(2, -0.48, -0.308, -0.5, -0.09)
    bar(2, 0.308, 0.48, -0.5, -0.09)


def _dual_motor(m):
    """Chromed rear badge of the Long Range car, cut from broad flat strokes."""
    # Left edge and strokes in millimetres on an 11 mm cap height.
    bowl = [(8, 1.4), (12.4, 1.4), (14.6, 3.4), (14.6, 7.6), (12.4, 9.6), (3, 9.6)]
    ring = [(5, 1.4), (12, 1.4), (15.2, 3.6), (15.2, 7.4), (12, 9.6), (5, 9.6), (1.6, 7.4)]
    letters = {
        "D": [[(1.4, 9.6), (1.4, 1.4), *bowl]],
        "U": [[(1.4, 11), (1.4, 3.6), (4, 1.4), (11.6, 1.4), (14.2, 3.6), (14.2, 11)]],
        "A": [[(1.2, 0), (8.2, 10), (15.2, 0)], [(4.6, 2.9), (11.8, 2.9)]],
        "L": [[(1.4, 11), (1.4, 1.4), (12.6, 1.4)]],
        "M": [[(1.4, 0), (1.4, 9.2), (8.6, 2.6), (15.8, 9.2), (15.8, 0)]],
        "O": [[*ring, (1.6, 3.6), (5, 1.4), (12, 1.4)]],
        "T": [[(0, 9.6), (15, 9.6)], [(7.5, 9.6), (7.5, 0)]],
        "R": [
            [(1.4, 0), (1.4, 9.6), (11.6, 9.6), (13.8, 8.2), (13.8, 6), (11.6, 4.4), (2, 4.4)],
            [(8.4, 4.4), (14.6, 0)],
        ],
    }
    starts = (0, 18, 33.5, 55.5, 77, 97, 114, 129, 147.5)
    across = spline([(_tail(q, 0.718)[1], q) for q in _steps(40)[:33]])

    def at(x, y, lift):
        return _end(-across(0.356 + 0.001 * x * 1.05), 0.712 + 0.001 * y, lift)

    for start, letter in zip(starts, "DUALMOTOR"):
        for stroke in letters[letter]:
            _ribbon(m, "badge", [(start + x, y) for x, y in stroke], 1.35, at)


def _ribbon(m, material, path, half, at):
    """Raise a flat stroke of constant width from the surface, mitred at its corners."""
    left, right = [], []
    for i, (x, y) in enumerate(path):
        (a, b), (c, d) = path[max(0, i - 1)], path[min(len(path) - 1, i + 1)]
        u, v = (x - a, y - b), (c - x, d - y)
        k, n = hypot(*u) or 1, hypot(*v) or 1
        u, v = (u[0] / k, u[1] / k), (v[0] / n, v[1] / n)
        nx, ny = -(u[1] + v[1]), u[0] + v[0]
        size = nx * nx + ny * ny
        # One unit direction at the ends, the sum of two at a corner.
        ends = i in (0, len(path) - 1)
        reach = half if ends else min(2 * half / max(size, 1e-6), 2.2 * half / size**0.5)
        left.append((x + nx * reach, y + ny * reach))
        right.append((x - nx * reach, y - ny * reach))
    rows = [[at(*a, 0), at(*a, 0.0011), at(*b, 0.0011), at(*b, 0)] for a, b in zip(left, right)]
    for j in range(3):
        _grid(m, material, [row[j : j + 2] for row in rows], True)


def _plate(m, e):
    # Rounded blank rear plate and display plate. Mount to the slope of
    # the recess. The show plate does not contain a registration number.
    def pt(u, v, h=0):
        if e == 1:
            return 2.368 - 0.08 * v + h, u, 0.417 + v
        return -2.270 + 0.24 * v - h, -u, 0.764 + v

    def border(w, height, r, h):
        return [
            pt(su * (w * 0.5 - r) + r * cos(a), sv * (height * 0.5 - r) + r * sin(a), h)
            for i, (su, sv) in enumerate([(1, 1), (-1, 1), (-1, -1), (1, -1)])
            for t in _steps(6)
            for a in [(i + t) * pi * 0.5]
        ]

    for mat, w, height, r, h, d in [
        ("trim", 0.325, 0.160, 0.015, -0.004, 0.014 if e == 1 else 0.024),
        ("plate", 0.331, 0.166, 0.017, 0, 0.004),
    ]:
        rows = [
            border(w, height, r, h - d),
            border(w, height, r, h - 0.001),
            border(w - 0.002, height - 0.002, r - 0.001, h),
        ]
        _grid(m, mat, [row + row[:1] for row in rows], True)
        m.mesh(mat, rows[-1], [tuple(range(len(rows[-1])))])
    for s in (-1, 1):
        m.ellipsoid("badge", pt(s * 0.106, 0.056, 0.001), (0.003, 0.005, 0.005), 10, 5)
        m.ellipsoid("trim", pt(s * 0.106, 0.056, 0.0035), (0.001, 0.002, 0.002), 8, 4)
    if e == 1:
        # The display plate stands off the scooped centre of the bumper.
        m.box("trim", (2.313, 0, 0.403), (0.074, 0.263, 0.119))
        _inscription(m, "black", lambda u, v: pt(u, v, 0.0007), 0.037, 0.032, 0.054)
    else:
        m.box("trim", (-2.262, 0.048, 0.871), (0.024, 0.027, 0.014))
        m.ellipsoid("black", (-2.270, 0.048, 0.865), (0.008, 0.011, 0.007), 12, 6)
        for s in (-1, 1):
            m.box("trim", (-2.264, s * 0.114, 0.873), (0.021, 0.034, 0.008))
            m.box("plate_led", (-2.266, s * 0.114, 0.8685), (0.011, 0.028, 0.002))


def _emblem(m, crest, material, depth):
    # Both marks share the two arcs and split wings. The control
    # points describe the 86 mm hood crest in millimetres.
    for s in (-1, 1):
        for table in [
            [(0, 0, 5), (11, 0.25, 5.4), (24, 1.4, 6.5), (36, 3.7, 8.5), (43, 5.7, 10.4)],
            [
                (0, 16, 80),
                (1.1, 15, 74),
                (4.3, 11.5, 52),
                (7.3, 8.1, 31),
                (9.4, 8.2, 19),
                (13, 8.4, 16.7),
                (20, 9, 17.5),
                (27, 10.1, 18.8),
                (31, 10.6, 22),
                (36, 11.8, 19),
                (41.6, 13.2, 14.6),
            ],
        ]:
            points = [
                _mix(a[0], b[0], t) for a, b in itertools.pairwise(table) for t in (0, 0.333, 0.667)
            ] + [table[-1][0]]
            _grid(
                m,
                material,
                [
                    [crest(s * u, _mix(*_curve(table, u), t), depth) for t in (0, 0.5, 1)]
                    for u in points
                ],
                s > 0,
            )
            for edge in (0, 1):
                _grid(
                    m,
                    "black",
                    [
                        [crest(s * u, _curve(table, u)[edge], lift) for lift in (0, depth * 0.98)]
                        for u in points
                    ],
                    s > 0,
                )


def _badges(m):
    def crest(u, v, lift=0.004):
        d = 104 - 0.9 * v
        return _hood(d, abs(u) / _hood_section(d)[1], 1 if u >= 0 else -1, lift)

    _emblem(m, crest, "badge", 0.004)

    def letter(u, v):
        z = 0.941 + v
        return _end(-u / _tail(0.42, z)[1] * 0.42, z, 0.002)

    _inscription(m, "badge", letter, 0.0215, 0.0155, 0.1185)
    m.node = "Steering_Wheel_Spatial"
    _inscription(
        m,
        "silver",
        lambda u, v: (0.469 + 0.318 * v - 0.052, 0.375 - u, 0.890 + v),
        0.0075,
        0.0057,
        0.0128,
    )
    m.node = "Body"
    _plate(m, 1)
    _plate(m, -1)
    _dual_motor(m)


def build(m):
    """Build the Highland once for both exterior finishes."""
    hood = _body(m)
    m.join_normals("paint")
    panels.recess(
        m,
        hood,
        ((0.921, 0, -0.39), (0, 1, 0)),
        lambda x, y, z: (x > 1.03) & (z > 0.54),
        width=0.0033,
        roll=0.0015,
    )
    for s in (-1, 1):
        _doors(m, s)
        _rear(m, s)
    _tail_seams(m)
    cabin.build(m)
    _badges(m)
