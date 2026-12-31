"""Closed Cybercab. Photo-fitted sections in metres, +X toward the nose."""

from bisect import bisect_right
from itertools import pairwise
from math import ceil, cos, dist, hypot, pi, sin, sqrt

import cabin
from loft import camber, spline


def _span(a, b, n):
    return [a + (b - a) * i / n for i in range(n + 1)]


def _mix(a, b, t):
    return a + (b - a) * t


def _clamp(t):
    return min(1, max(0, t))


def _ease(t):
    u = _clamp(t)
    return u * u * (3 - 2 * u)


def _lettering(m, side, sign):
    """Tapered strokes on the closed show car. X, height and radius in mm."""
    # Right-door observations projected back onto the skin. The opposite
    # door reads left to right as well.
    # fmt: off
    strokes = [
        [(337,470,2),(326,473,8),(276,468,6),(209,469,6),(212,476,6),(278,515,8),
         (310,533,10),(320,532,6),(347,500,3),(372,469,3)],
        [(408,530,2),(401,518,7),(371,474,5),(334,415,5),(311,378,4),(311,374,1)],
        [(472,582,1),(463,566,10),(422,500,6),(394,461,6),(392,449,5),(449,472,7),
         (490,489,8),(459,499,8),(413,506,8)],
        [(536,543,1),(527,521,10),(503,490,6),(488,463,7),(527,466,8),(576,473,9),
         (584,478,4)],
        [(521,531,6),(552,515,6),(589,500,5),(504,483,7)],
        [(578,447,1),(585,473,6),(605,537,11),(618,531,7),(695,521,6),(681,511,5),
         (594,495,6),(637,459,5),(712,375,3),(723,363,1)],
        [(651,459,6),(708,522,7),(717,526,4),(727,504,1)],
        [(642,454,8),(686,469,7),(779,482,6),(859,496,8),(909,502,3),(863,468,6),
         (820,435,10),(827,464,6),(850,518,4),(875,571,5),(893,604,1)],
        [(730,447,3),(761,506,5),(774,530,8),(781,508,5),(806,397,1)],
    ]
    # fmt: on
    def point(x, z):
        return side((559 - sign * (x - 559)) * 0.001, z * 0.001, 0.0012)

    for stroke in strokes:
        for (x, z, w), (a, b, r) in pairwise(stroke):
            length = hypot(a - x, b - z)
            count = ceil(length / 20)
            vertices = []
            for t in _span(0, 1, count):
                u, v = _mix(x, a, t), _mix(z, b, t)
                width = _mix(w, r, t) / length
                for f in (-width, width):
                    vertices.append(point(u - f * (b - z), v + f * (a - x)))
            m.mesh("handle", vertices, [(i, i + 2, i + 3, i + 1) for i in range(0, 2 * count, 2)])
        for x, z, r in stroke:
            m.mesh(
                "handle",
                [point(x + r * cos(t), z + r * sin(t)) for t in _span(0, 2 * pi, 8)[:-1]],
                [tuple(range(8))],
            )


def build(m):
    rear, front = -2.050, 1.824
    sail, corner = -1.092, 0.918
    header, cowl = 0.277, 1.063
    split = -0.832
    # Axle, loaded radius, opening radius, tyre width, outer sidewall.
    # 225/60 R21 rear, 215/60 R18 front. Covers stand slightly proud.
    wheels = [(-1.277, 0.394, 0.461, 0.225, 0.797), (1.406, 0.352, 0.410, 0.215, 0.832)]

    # Longitudinal station, shoulder (y,z), belt (y,z), side window top
    # (y,z), roof rail (y,z) and crown z. The bow of each end is added in plan.
    # fmt: off
    sections = [
        (  rear, 0.6620, 0.9080, 0.6600, 0.9081, 0.6580, 0.9082, 0.6560, 0.9083, 0.9170),
        (-1.790,  0.766,  0.934,  0.681,  0.963,  0.613,  0.990,  0.578,  1.015,  1.062),
        (-1.450,  0.815,  0.954,  0.684,  1.051,  0.603,  1.099,  0.568,  1.127,  1.172),
        (  sail,  0.819,  0.952,  0.687,  1.104,  0.591,  1.196,  0.566,  1.220,  1.269),
        ( split,  0.816,  0.935,  0.699,  1.078,  0.602,  1.259,  0.559,  1.287,  1.329),
        (-0.480,  0.813,  0.908,  0.724,  1.036,  0.611,  1.307,  0.556,  1.349,  1.382),
        (-0.092,  0.814,  0.872,  0.745,  0.993,  0.610,  1.332,  0.553,  1.377,  1.408),
        ( 0.104,  0.816,  0.854,  0.753,  0.975,  0.610,  1.325,  0.553,  1.371,  1.399),
        (header,  0.820,  0.838,  0.761,  0.958,  0.622,  1.290,  0.565,  1.338,  1.355),
        ( 0.505,  0.827,  0.817,  0.770,  0.936,  0.664,  1.200,  0.603,  1.229,  1.228),
        ( 0.726,  0.833,  0.799,  0.775,  0.915,  0.722,  1.050,  0.655,  1.073,  1.066),
        (corner,  0.839,  0.786,  0.781,  0.894,  0.781,  0.894,  0.705,  0.944,  0.937),
        (  cowl,  0.844,  0.780,  0.790,  0.883,  0.777,  0.887,  0.763,  0.881,  0.886),
        ( 1.333,  0.847,  0.760,  0.780,  0.852,  0.758,  0.876,  0.732,  0.879,  0.859),
        ( 1.548,  0.836,  0.732,  0.768,  0.797,  0.720,  0.835,  0.645,  0.839,  0.779),
        ( 1.700,  0.812,  0.693,  0.752,  0.730,  0.686,  0.752,  0.580,  0.740,  0.686),
        ( front,  0.770,  0.650,  0.725,  0.643,  0.654,  0.629,  0.508,  0.600,  0.564),
    ]
    # fmt: on
    beam, shoulder, low_y, low_z, rail_y = [
        spline([(row[0], row[k]) for row in sections]) for k in (1, 2, 3, 4, 7)
    ]

    def break_at_cowl(k):
        # One curve through the screen and bonnet leaves a hollow at the cowl.
        aft = spline([(r[0], r[k]) for r in sections if r[0] <= cowl])
        fore = spline([(r[0], r[k]) for r in sections if r[0] >= cowl])
        return lambda x: aft(x) if x < cowl else fore(x)

    rail_z, crown = break_at_cowl(8), break_at_cowl(9)
    # The window apex is an intentional cusp. Splitting the two curves
    # here keeps the lower A-pillar from folding back into the fender.
    glass_y, glass_z = [spline([(r[0], r[k]) for r in sections if r[0] <= corner]) for k in (5, 6)]
    post_y, post_z = [spline([(r[0], r[k]) for r in sections if r[0] >= corner]) for k in (5, 6)]
    rake = spline(
        [
            (rear, 0),
            (-1.09, 0),
            (split, 0.006),
            (-0.2, 0.019),
            (0.1, 0.044),
            (header, 0.066),
            (0.726, 0.122),
            (cowl, 0.148),
            (1.333, 0.107),
            (front, 0),
        ]
    )
    rocker = spline(
        [
            (rear, 0.517),
            (-1.738, 0.495),
            (-0.816, 0.362),
            (-0.258, 0.337),
            (0.996, 0.290),
            (1.697, 0.291),
            (front, 0.277),
        ]
    )
    # The sill runs level at 0.17 m. Short deflectors at the wheel arches
    # come down to the published ground clearance.
    keel = spline(
        [
            (rear, 0.272),
            (-1.86, 0.226),
            (-1.704, 0.212),
            (-1.27, 0.178),
            (-0.842, 0.1445),
            (-0.72, 0.164),
            (-0.4, 0.170),
            (0.6, 0.170),
            (0.996, 0.170),
            (1.4, 0.156),
            (1.76, 0.1445),
            (front, 0.156),
        ]
    )

    def floor(x):
        return max(0.144, keel(x))

    # End curvature measured at the upper edge of the front light blade.
    bow = spline(
        [
            (0, 2.183),
            (0.14, 2.18),
            (0.32, 2.167),
            (0.477, 2.131),
            (0.555, 2.092),
            (0.637, 2.019),
            (0.722, 1.927),
            (0.828, front),
        ]
    )

    # Continuous paint and glazing share normals across strips and across
    # the centre. Keep the deliberately sharp belt crease in a separate group.
    panels = {}

    def grid(mat, rows, reverse=False, group=None):
        # Stitch strips even where a row collapses to a point (the sail, arch
        # and sill intersections), or splits into more facets at the bumper.
        rows = [row[:1] if row[0] == row[-1] else row for row in rows]
        faces = []
        offset = 0
        for row, following in pairwise(rows):
            j = k = 0
            a, b = len(row) - 1, len(following) - 1
            while j < a or k < b:
                step = (j + 1) * b - (k + 1) * a
                face = [offset + j, offset + a + 1 + k]
                if step >= 0:
                    k += 1
                    face.append(offset + a + 1 + k)
                if step <= 0:
                    j += 1
                    face.append(offset + j)
                faces.append(face[::-1] if reverse else face)
            offset += len(row)
        vs = [p for row in rows for p in row]
        if group is None:
            m.mesh(mat, vs, faces)
            return
        vertices, joined = panels.setdefault((mat, group), ({}, []))
        ids = [vertices.setdefault(tuple(round(c, 12) for c in p), len(vertices)) for p in vs]
        joined.extend(tuple(ids[i] for i in face) for face in faces)

    def line(mat, points, radius):
        # Arch and silhouette samples can fall very close to one another.
        # Skip sub-millimetre tube segments to keep their rings from folding.
        path = [points[0]]
        for point in points[1:-1]:
            if dist(point, path[-1]) > 0.001 and dist(point, points[-1]) > 0.001:
                path.append(point)
        m.tube(mat, path + [points[-1]], radius, sides=6)

    def cut(x):
        for axle, radius, opening, _, _ in wheels:
            d = abs(x - axle)
            if d < opening - 1e-9:
                # Steep return into the sill below the hub.
                return _mix(floor(x), radius, min(1, (opening - d) / 0.009)) + sqrt(
                    max(0, (opening - 0.009) ** 2 - d * d)
                )
        return floor(x)

    # All adjoining panels share stations, including where the sill crosses
    # an arch. A buried wheelhouse closes each opening behind the tyre.
    xs = _span(rear, front, 86) + [row[0] for row in sections]
    undertray = [rear]
    for axle, _, opening, _, _ in wheels:
        xs.extend(axle + (opening - 0.009) * cos(t) for t in _span(0, pi, 40))
        undertray.extend([round(axle - opening, 8), round(axle + opening, 8)])
    undertray.append(front)
    sill_start, sill_end = undertray[2:4]
    xs.extend(undertray)
    glass_start, glass_end = header + 0.049, cowl - 0.065
    pane_start, pane_end = header + 0.088, cowl - 0.095
    xs.extend([-0.391, 0.756, glass_start, glass_end, pane_start, pane_end])
    wing_joint = 1.645
    xs.extend([wing_joint, 1.817, 1.819, 1.821, 1.823])
    xs.extend([sail + d for d in [0.008, 0.021, 0.038, 0.059, 0.182]])
    xs = sorted({round(x, 8) for x in xs})
    sills = []
    start = rear
    for a, b in pairwise(xs):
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

    def run(a, b):
        return [a] + [x for x in xs if a < x < b] + [b]

    def side(x, z, offset=0):
        t = _clamp((shoulder(x) - z) / (shoulder(x) - rocker(x)))
        r = _clamp((rocker(x) - z) / (rocker(x) - floor(x)))
        tail = _clamp((-1.697 - x) / (-1.697 - rear)) ** 2
        nose = _clamp((x - 1.815) / (front - 1.815))
        k = _clamp((0.650 - z) / 0.067)
        y = beam(x) + 0.031 * t - 0.058 * t * t - 0.037 * r
        y += tail * (0.067 * t + 0.020 * r) + 0.060 * _clamp((x - 1.49) / 0.31) ** 2 * t * t
        # The rear skirt fairs out to meet the wider rear tyre. The
        # rocker between the arches rolls under along its lower half.
        skirt = _ease((x - rear) / 0.35) * _ease((-1.27 - x) / 0.39)
        sill = _ease((x - sill_start) / 0.28) * _ease((sill_end - x) / 0.27)
        y += skirt * (0.037 * t * t + 0.024 * r)
        y += 0.012 * sill * sin(pi * r)
        # The rear shelf runs out into a slight flare at the corner.
        y += 0.022 * _ease((-1.86 - x) / 0.2) * sin(pi * min(1, 1.7 * r)) if x < 0 else 0
        y -= nose**1.5 * (0.026 * k + 0.003 * t)
        x += tail * (0.056 * t - 0.018 * r) + nose * (0.049 * k - 0.012 * r)
        return x, s * (y + offset), z

    def plan(x, y):
        u = y / beam(x)
        return (
            x
            + _clamp((x - cowl) / (front - cowl)) ** 2 * (bow(0.828 * u) - front)
            - 0.165 * _clamp((-1.5 - x) / (-1.5 - rear)) ** 2 * (1 - u * u)
        )

    def roof_section(x, t):
        q = t * (2 - t)
        return x + q * rake(x), rail_y(x) * (1 - t), _mix(rail_z(x), crown(x), q)

    def roof_height(x, t):
        # Interpolating the roof and bonnet stations through the glass
        # introduces a reverse bend in the reflected horizon. Give the
        # pane its own arc, accounting for the curved header and cowl.
        if glass_start < x < glass_end:
            at = x + t * (2 - t) * rake(x)
            return camber(at, roof_section(glass_start, t), roof_section(glass_end, t), 0.027)
        return _mix(rail_z(x), crown(x), t * (2 - t))

    # Half-width stations, tight either side of the bonnet and roof creases.
    fold, ridge = 7 / 22, 14 / 22
    across = sorted(
        {t for t in _span(0, 1, 22)} | {c + d for c in (fold, ridge) for d in (-0.008, 0.008)}
    )

    def bonnet(x, t):
        # The crease stays about 0.46 m off the centreline as the shut line
        # closes in on it, so the stations have to follow it forward.
        at = fold - 0.10 * _ease((x - cowl) / 0.7)
        t = _mix(0, at, t / fold) if t < fold else _mix(at, 1, (t - fold) / (1 - fold))
        inside = max(0, t - at) * rail_y(x)
        fade = _ease((x - cowl) / 0.35) * _ease((front + 0.02 - x) / 0.34)
        drop = 1 - (1 - min(1, inside / 0.15)) ** 2
        return t, 0.029 * fade * drop * (1 - 0.45 * t * t)

    def roof(x, t):
        # A raised centre panel, falling crisply to two shallow outer channels.
        fade = _ease((header - x) * 3.5) * _ease((x + 1.78) * 1.2)
        start = ridge - 0.15
        side = _ease(t / start) if t < start else 1 - _clamp((t - start) / 0.15) ** 2
        return 0.010 * fade * side

    def upper(x, band, t):
        # Interpolate across the shoulder, window and radiused roof rail.
        high_y, high_z = (glass_y, glass_z) if x <= corner else (post_y, post_z)
        if band == 0:
            # Crisp and slightly hollow over the haunch. The fold relaxes into
            # a tangent roll along the door and leaves the wing fully round.
            crisp = _ease((0.75 - x) / 1.1)
            roll = (t * t if t < 0.5 else t - 0.25) / 0.75
            y = _mix(beam(x), low_y(x), _mix(roll, t, crisp))
            z = _mix(shoulder(x), low_z(x), t)
            y -= 0.007 * sin(pi * t) * _ease((-0.75 - x) / 0.5) * _ease((x - rear) * 3)
        elif band == 1:
            y = _mix(low_y(x), high_y(x), t)
            z = _mix(low_z(x), high_z(x), t)
            y += 0.035 * sin(pi * t) * max(0, high_z(x) - low_z(x))
        elif band == 2:
            y = _mix(high_y(x), rail_y(x), t)
            z = _mix(high_z(x), roof_height(x, 0), t)
            z += 0.012 * sin(pi * t) * _ease((x - rear) * 1.34) * _ease((1.074 - x) * 4)
        else:
            drop = 0
            if x > cowl:
                t, drop = bonnet(x, t)
            elif x < header:
                drop = roof(x, t)
            y = rail_y(x) * (1 - t)
            z = roof_height(x, t) - drop
        a = plan(x, y)
        if band == 3:
            a += t * (2 - t) * rake(x)
        return a, s * y, z

    def bands(nose, u=1):
        if nose:
            # The light guide fills the middle of the blade, then climbs to
            # the top edge of the lamp. Only its core is lit.
            v = u**5
            return [
                ("duct", 0),
                ("optic", 0.09),
                ("reflector", _mix(0.26, 0.13, v)),
                ("headlight", _mix(0.465, 0.225, v)),
                ("reflector", _mix(0.545, 0.27, v)),
                ("optic", _mix(0.76, 0.40, v)),
                ("black", 0.94),
            ]
        return [("duct", 0), ("optic", 0.05)]

    def bumper_profile(nose, base, low):
        # Height and depth of each fold.
        if nose:
            return [
                (base, -0.008),
                (base + 0.006, 0),
                (_mix(base, low, 0.2), 0.005),
                (_mix(base, low, 0.6), 0.013),
                (low - 0.026, 0.017),
                (low - 0.022, 0.017),
                (low - 0.019, 0.015),
            ]
        # The boot face ends in a painted ledge. It runs back into the
        # recess below the gloss bar and catches the glow of the lamp.
        crease = low - 0.053
        return [
            (base, 0.004),
            (base + 0.003, 0.011),
            (base + 0.012, 0.012),
            *((_mix(base, crease, t), 0.011 + 0.005 * sin(pi * t)) for t in (0.2, 0.4, 0.6, 0.8)),
            (crease - 0.004, 0.010),
            (crease, 0.008),
        ]

    def valance_profile(nose, base, h, u=1):
        if nose:
            # The splitter climbs in one broad ramp to the slatted recess.
            # It stands clear of the ground in the middle and drops at the corners.
            h += 0.032 * (1 - u**6)
            deep = 0.045 * _ease((0.47 - u) / 0.05)
            return [
                (h, 0.030),
                (h + 0.005, 0.046),
                (h + 0.012, 0.050),
                (h + 0.019, 0.044),
                (h + 0.034, -0.008),
                (h + 0.046, -0.031),
                (h + 0.058, -0.034 - deep),
                (base - 0.010, -0.040 - deep),
                (base, -0.008),
            ]
        h += 0.030 * (1 - u**4) - 0.022 * (1 - u**16)
        # Rolled lower lip, a hollow panel, then the overhanging shelf.
        return [
            (h, 0.010),
            (h + 0.005, 0.027),
            (h + 0.012, 0.033),
            (h + 0.019, 0.030),
            (h + 0.029, 0.012),
            (h + 0.042, -0.003),
            (h + 0.060, -0.009),
            (base - 0.100, -0.006),
            (base - 0.086, 0.004),
            (base - 0.078, 0.022),
            (base - 0.052, 0.066),
            (base - 0.044, 0.073),
            (base - 0.034, 0.070),
            (base - 0.027, 0.040),
            (base - 0.026, -0.022),
            (base - 0.003, -0.024),
            (base, -0.006),
        ]

    def side_row(x, trim=False):
        bottom, top = (
            (max(floor(x), cut(x)), rocker(x)) if trim else (max(rocker(x), cut(x)), shoulder(x))
        )
        if x in (rear, front) or (x >= 1.79 and not trim):
            nose = x > 0
            if trim:
                zs = [z for z, _ in valance_profile(nose, top, bottom)]
            else:
                thickness = min(0.068, (top - bottom) * 0.35) if nose else 0.068
                zs = [z for z, _ in bumper_profile(nose, bottom, top - thickness)]
                zs += [top - thickness] + [top - thickness * t for _, t in reversed(bands(nose))]
        else:
            zs = [bottom] if top - bottom < 1e-7 else _span(bottom, top, 4 if trim else 7)
        return [side(x, z) for z in zs]

    for s in (-1, 1):
        for i, (axle, radius, opening, width, flank) in enumerate(wheels):
            m.wheel((axle, s * (flank - width / 2), radius), radius, width, "cybercab")
            path = [x for x in xs if abs(x - axle) <= opening + 1e-7]
            edge = [side(x, cut(x)) for x in path]
            first, last = path.index(sills[i][1]), path.index(sills[i + 1][0])
            line("cladding", edge[: first + 1], 0.004)
            line("paint", edge[first : last + 1], 0.004)
            line("cladding", edge[last:], 0.004)
            grid("rubber", [[p, (x, s * 0.556, p[2])] for x, p in zip(path, edge)], s < 0)
            grid(
                "black",
                [
                    [
                        (x, s * 0.556, z)
                        for z in ([floor(x)] if cut(x) - floor(x) < 1e-7 else [floor(x), cut(x)])
                    ]
                    for x in path
                ],
                s > 0,
            )
        grid("paint", [side_row(x) for x in xs], s > 0, "flank")
        for a, b in sills:
            path = run(a, b)
            grid("cladding", [side_row(x, True) for x in path], s > 0)
            line("black", [side(x, rocker(x), 0.001) for x in path], 0.004)
        for a, b in zip(undertray[::2], undertray[1::2]):
            grid(
                "black",
                [[side(x, floor(x)), (x, s * 0.556, floor(x))] for x in run(a, b)],
                s < 0,
            )
        grid("black", [[(x, 0, floor(x)), (x, s * 0.556, floor(x))] for x in xs], s > 0)

        def wing(x):
            u = _clamp(1 - (x - sail) / 0.182) ** 3.4
            return 0 if u < 1e-6 else u

        def pillar(x, t):
            x -= 0.094 * t * _clamp(1 - abs(x + 0.391) / 0.358)
            x -= 0.086 * t * t * _clamp(1 - abs(x - 0.756) / 0.162)
            return x

        def side_light(x, t):
            # The fixed quarter lights taper into the sail and A-pillar.
            if sail <= x <= corner:
                t = _mix(wing(x), 1, t)
                x = pillar(x, t)
            return upper(x, 1, t)

        for band, steps in [(0, 6), (2, 5)]:
            grid(
                "paint",
                [
                    [
                        upper(pillar(x, 1 - t) if band == 2 else x, band, t)
                        for t in _span(0, 1, steps)
                    ]
                    for x in xs
                ],
                s > 0,
                "shoulder",
            )
        for a, b, mat in [
            (rear, sail, "paint"),
            (sail, -0.391, "glass"),
            (-0.391, 0.756, "side_screen"),
            (0.756, corner, "glass"),
            (corner, front, "paint"),
        ]:
            grid(
                mat,
                [
                    [side_light(x, t) if mat != "paint" else upper(x, 1, t) for t in _span(0, 1, 8)]
                    for x in run(a, b)
                ],
                s > 0,
                "shoulder",
            )
        grid(
            "paint",
            [[upper(x, 1, t * wing(x)) for t in _span(0, 1, 8)] for x in run(sail, sail + 0.182)],
            s > 0,
            "shoulder",
        )
        # The windscreen is a real opening, including the narrow ceramic
        # border and cowl. The rear deck of this show car is solid metal.
        for a, b, mat in [
            (rear, header, "paint"),
            (header, pane_start, "optic"),
            (pane_start, pane_end, "windscreen"),
            (pane_end, cowl, "optic"),
            (cowl, front, "paint"),
        ]:
            border = across[4]
            for mtl, l, r in (
                [("optic", 0, border), (mat, border, 1)] if mat == "windscreen" else [(mat, 0, 1)]
            ):
                grid(
                    mtl,
                    [[upper(x, 3, t) for t in across if l <= t <= r] for x in run(a, b)],
                    s > 0,
                    "roof",
                )
        for t in (0, 1):
            line("black", [side_light(x, t) for x in _span(sail, corner, 78)], 0.0065)
        for x in (-0.391, 0.756):
            radius = 0.006
            line(
                "duct",
                [
                    (a, y - s * (radius - 0.002), z)
                    for t in _span(0, 1, 18)
                    for a, y, z in [side_light(x, t)]
                ],
                radius,
            )
        # The front quarter light has a broad black surround behind the door glass.
        grid(
            "black",
            [
                [(a, y + s * 0.002, z) for a, y, z in [side_light(x, t) for t in _span(0, 1, 18)]]
                for x in (0.756, 0.778, 0.802)
            ],
            s > 0,
        )
        # Triangular optical port in the black quarter glass.
        port = [side_light(x, t) for x, t in [(-0.505, 0.80), (-0.590, 0.78), (-0.525, 0.60)]]
        centre = [sum(axis) / 3 for axis in zip(*port)]
        inset = [
            (a, y + 0.0025 * s, z)
            for p in port
            for a, y, z in [tuple(_mix(v, c, 0.16) for v, c in zip(p, centre))]
        ]
        grid("black", [[port[i], inset[i]] for i in [0, 1, 2, 0]], s > 0)
        m.mesh("optic", inset, [(0, 1, 2) if s < 0 else (2, 1, 0)])

        for x in (split, header, cowl):
            line("duct", [upper(x, 3, t) for t in _span(0, 1, 24)], 0.003)
        line("duct", [upper(split, 2, t) for t in _span(0, 1, 9)], 0.003)
        line("duct", [upper(x, 2, 1) for x in _span(rear, cowl, 76)], 0.0026)
        line("duct", [upper(x, 2, 1) for x in _span(cowl, front, 28)], 0.0028)
        line("trim", [upper(cowl - 0.025, 3, t) for t in _span(0.093, 0.995, 20)], 0.005)
        # Forward-facing sensor pack and interior pillar lining.
        grid(
            "black",
            [
                [(a, y, z - 0.008) for t in _span(1 - width, 1, 6) for a, y, z in [upper(x, 3, t)]]
                for x, width in [
                    (header, 0.23),
                    (0.352, 0.215),
                    (0.457, 0.125),
                    (0.467, 0.106),
                ]
            ],
            s > 0,
        )
        line(
            "interior",
            [
                (a, y - s * 0.022, z - 0.034)
                for x in _span(0.216, cowl, 24)
                for a, y, z in [upper(x, 2, 0.66)]
            ],
            0.022,
        )

        _lettering(m, side, s)
        # Butterfly-door shut lines wrap over the ridge into the side glass.
        for btm, mid, top, z0, radius in [
            (-0.257, -0.462, -0.479, rocker(-0.257), 0.0032),
            (1.105, 0.985, corner, cut(1.105), 0.0045),
        ]:
            line(
                "duct",
                [
                    side(_mix(btm, mid, t), _mix(z0, shoulder(mid), t), -0.001)
                    for t in _span(0, 1, 27)
                ]
                + [upper(_mix(mid, top, t), 0, t) for t in _span(0, 1, 11)[1:]],
                radius,
            )
        # The bumper-to-wing joint runs from the lamp tip to the arch.
        line(
            "duct",
            [
                side(
                    _mix(wing_joint, front, t),
                    _mix(cut(wing_joint), shoulder(front), t),
                    0.0007,
                )
                for t in _span(0, 1, 12)
            ],
            0.0021,
        )

        # Body-colour camera pod. A raised corner carries two facets forward
        # and frames the dark aperture behind it.
        aft, tip, low, peak = [
            side(x, z, d)
            for x, z, d in [
                (1.104, 0.765, -0.001),
                (1.216, 0.742, -0.001),
                (1.152, 0.700, -0.001),
                (1.150, 0.751, 0.030),
            ]
        ]
        for mat, facet in [
            ("paint", (aft, peak, tip)),
            ("paint", (peak, low, tip)),
            ("optic", (aft, low, peak)),
        ]:
            m.mesh(mat, facet, [(0, 1, 2)[::s]])

        for x, sign in [(front, 1), (rear, -1)]:
            nose = sign == 1
            # Share the hood and tail perimeter with the blade lights. The
            # lower edges of the lenses sweep in toward the centre of the car.
            edge = [upper(x, 3, 1)]
            for band, ts in [
                (3, across),
                *((b, _span(0, 1, n)) for b, n in [(2, 5), (1, 8), (0, 6)]),
            ]:
                edge.extend(upper(x, band, t) for t in ts[-2::-1])
            us = marks = [abs(p[1]) / beam(x) for p in edge]

            def rim(u, marks=marks, edge=edge):
                i = max(0, min(len(marks) - 2, bisect_right(marks, u) - 1))
                k = (u - marks[i]) / (marks[i + 1] - marks[i])
                return [_mix(a, b, k) for a, b in zip(edge[i], edge[i + 1])]

            if not nose:
                # The recess and shelf end abruptly at the quarter panels.
                us = sorted({*us, 0.93, 0.96, 0.975})

            def base(u, x=x, nose=nose):
                return rocker(x) + (
                    0.037 * _clamp((0.767 - u) / 0.047) if nose else 0.016 * (1 - u**4)
                )

            def fascia(u, z, depth=0, x=x, s=s, sign=sign, nose=nose):
                a, y, h = rim(u)
                level = _mix(shoulder(x), rocker(x), _clamp((h - z) / (h - base(u)))) - max(
                    0, base(u) - z
                )
                b, c, _ = side(x, level)
                weight = u**5
                # At the tail, proud edges run out towards the corner. Recesses
                # stop short against the quarter panel.
                falloff = 1 - u ** (
                    (2.5 if depth > 0.02 else 5) if nose else 14 if depth > 0 else 60
                )
                return (
                    a + (b - x) * weight + sign * depth * falloff,
                    _mix(y, c * u, weight),
                    z,
                )

            def lens(u, t, nose=nose):
                z = rim(u)[2]
                thickness = 0.034 + 0.034 * u**4 if nose else 0.068
                if nose:
                    depth = 0.003 * t
                else:
                    # Leaning gloss face, upright camera band and a thin lip.
                    depth = 0.008 * min(1, t / 0.42) + 0.007 * _clamp((t - 0.82) / 0.1)
                return fascia(u, z - thickness * t, depth)

            def ribbon(mat, row, group="fascia", us=us, reverse=s != sign):
                grid(mat, [row(u) for u in us], reverse, group)

            for k, (mat, lo) in enumerate(bands(nose)):

                def strip(u, k=k, nose=nose):
                    at = [t for _, t in bands(nose, u)] + [1]
                    steps = [] if nose or not k else [0.92, 0.82, 0.44, 0.42]
                    return [lens(u, t) for t in (at[k + 1], *steps, at[k])]

                ribbon(mat, strip)

            def bumper(u, nose=nose):
                p = lens(u, 1)
                profile = [fascia(u, z, d) for z, d in bumper_profile(nose, base(u), p[2])]
                return [*profile, p] if nose else profile

            def valance(u, nose=nose, x=x):
                return [fascia(u, z, d) for z, d in valance_profile(nose, base(u), floor(x), u)]

            ribbon("paint", bumper, "flank" if nose else "fascia")
            ribbon("cladding", valance)
            if not nose:
                # The lamp sits above the ledge, behind the lip of the bar. The
                # reference car is parked with it off, so it carries no emission.
                def recess(u):
                    low = lens(u, 1)[2]
                    return [
                        fascia(u, low + dz * (1 - u**60), d)
                        for dz, d in [(-0.004, -0.036), (0.004, -0.039), (0.010, -0.034)]
                    ]

                def ledge(u):
                    return [bumper(u)[-1], recess(u)[0]]

                def underside(u):
                    low = lens(u, 1)[2]
                    return [fascia(u, low + 0.010 * (1 - u**60), -0.014), lens(u, 1)]

                ribbon("paint", ledge, "ledge")
                ribbon("optic", recess)
                ribbon("optic", lambda u: [recess(u)[-1], underside(u)[0]])
                ribbon("optic", underside)
            # Two triangles meet the floor on the axle side, a fan covers
            # the overhang out to the rolled lip.
            bottom = [(x, s * 0.556, floor(x)), (x, 0, floor(x))] + [valance(u)[0] for u in us]
            m.mesh(
                "black",
                bottom,
                [(0, j + 1, j) if s == sign else (0, j, j + 1) for j in range(1, len(bottom) - 1)],
            )
            if nose:
                # Six small prisms below the turned-up ends of the light guide.
                for k in range(6):
                    q = 0.800 + 0.028 * k
                    m.mesh(
                        "reflector",
                        [
                            (a + 0.002, y + s * 0.002, z)
                            for u, t in (
                                (q, 0.90),
                                (q + 0.012, 0.90),
                                (q + 0.022, 0.58),
                                (q + 0.014, 0.58),
                            )
                            for a, y, z in [
                                lens(u, _mix(bands(True, u)[5][1], 0.94, (t - 0.4) / 0.54))
                            ]
                        ],
                        [(0, 1, 2, 3)[::s]],
                    )

                # Slats and ribs of the lower intake, running out into the pockets.
                def slat(u, t, d, x=x):
                    h = floor(x) + 0.078
                    return fascia(u, _mix(h, base(u), t), d)

                for t in (0.22, 0.52, 0.82):
                    line("cladding", [slat(u, t, -0.036) for u in _span(0, 0.60, 24)], 0.0032)
                for u in (0.138, 0.276, 0.412):
                    line("cladding", [slat(u, t, -0.042) for t in (-0.05, 0.4, 0.98)], 0.004)
            else:
                # High-level lamps on the leaning face and, on the left only,
                # the outline of the access panel in the bumper.
                grid(
                    "reflector",
                    [
                        [
                            (a - 0.0015, y, z + 0.0005)
                            for t in (0.34, 0.14)
                            for a, y, z in [lens(u, t)]
                        ]
                        for u in _span(0.10, 0.355, 6)
                    ],
                    s != sign,
                )
                if s > 0:
                    top, foot = base(1) - 0.10, floor(x) + 0.055
                    outline = [
                        (0.985, top),
                        (0.875, top),
                        (0.875, foot),
                        (0.985, foot),
                        (0.985, top),
                    ]
                    line("duct", [fascia(u, z, -0.006) for u, z in outline], 0.0022)
                line(
                    "duct",
                    [side(x, z) for z in _span(rocker(x), shoulder(x), 31)],
                    0.0032,
                )
                # Reflector wraps around from the flank to the reverse light.
                for mat, left, right, (hi, lo), lift in [
                    ("black", 0.395, 1, (0.003, 0.037), 0),
                    ("linen", 0.415, 0.85, (0.008, 0.032), 0.002),
                    ("marker", 0.85, 1, (0.008, 0.032), 0.002),
                ]:
                    grid(
                        mat,
                        [
                            [
                                (a - lift, y + s * lift, z)
                                for t in (lo, hi)
                                for a, y, z in [fascia(u, base(u) - t, -0.020)]
                            ]
                            for u in _span(left, right, 17)
                        ],
                        s != sign,
                    )
                for mat, end, (hi, lo), out in [
                    ("black", -1.806, (0.003, 0.037), 0.001),
                    ("marker", -1.816, (0.008, 0.032), 0.002),
                ]:
                    grid(
                        mat,
                        [
                            [side(a, rocker(a) - t, out) for t in (lo, hi)]
                            for a in _span(rear, end, 16)
                        ],
                        s > 0,
                    )

        # Amber marker follows the leading edge of the front wheel opening.
        def marker(z):
            axle, radius, opening, _, _ = wheels[1]
            lead = (
                axle
                + sqrt((opening - 0.009) ** 2 - max(0, z - radius) ** 2)
                + 0.009 * _clamp((radius - z) / (radius - floor(axle + opening)))
            )

            def sample(dx):
                a = lead + dx
                # Undo the nose sweep before applying the lateral offset.
                a -= max(0, a - 1.815) * 0.049 / 0.058
                return side(a, z, 0.003)

            return [sample(d) for d in (0.001, 0.019)]

        grid("amber", [marker(z) for z in _span(0.278, 0.476, 16)], s < 0)

    for (mat, _), (vertices, faces) in panels.items():
        m.mesh(mat, list(vertices), faces)

    # Two parked wipers, the longer one across the middle of the screen.
    def screen(x, y, lift):
        a, _, z = upper(x, 3, 1 - abs(y) / rail_y(x))
        return a, y, z + lift

    for tip, end, pivot in ((-0.715, -0.50, -0.50), (-0.33, 0.33, 0.02)):
        blade = [screen(cowl - 0.052, y, 0.012) for y in _span(tip, end, 16)]
        line("duct", blade, 0.006)
        line("duct", [screen(cowl - 0.018, pivot, 0.010), blade[8]], 0.008)
        m.ellipsoid("duct", screen(cowl - 0.018, pivot, 0.008), (0.020, 0.028, 0.012), 12, 6)

    # Blank show plate on its dark mount.
    nose = bow(0)
    for finish, half, depth in (
        ("black", (0.153, 0.081), (0.037, -0.025)),
        ("plate", (0.149, 0.076), (0.0415, 0.0365)),
    ):
        corners = [
            (y * (half[0] - 0.012), z * (half[1] - 0.012), pi / 2 * (i + j / 4))
            for i, (y, z) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)))
            for j in range(5)
        ]
        cabin._loft(
            m,
            finish,
            [
                [(nose + x, y + 0.012 * cos(a), 0.426 + z + 0.012 * sin(a)) for y, z, a in corners]
                for x in reversed(depth)
            ],
        )
    for y in (-0.118, 0.118):
        for z in (0.374, 0.478):
            m.ellipsoid("black", (nose + 0.042, y, z), (0.002, 0.005, 0.005), 10, 4)
    # Camera pod hanging into the intake, and the reversing camera.
    m.ellipsoid("cladding", (nose - 0.022, 0, 0.306), (0.024, 0.028, 0.022), 16, 8)
    m.ellipsoid("optic", (nose + 0.001, 0, 0.302), (0.004, 0.010, 0.010), 12, 6)
    tail = plan(rear, 0)
    m.ellipsoid("black", (tail - 0.008, 0, 0.873), (0.006, 0.010, 0.010), 16, 8)
    m.ellipsoid("glass", (tail - 0.013, 0, 0.873), (0.003, 0.006, 0.006), 16, 8)
    cabin.build(m, cab=True)
