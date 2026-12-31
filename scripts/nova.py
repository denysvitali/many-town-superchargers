"""19-inch Nova and 235/40 R19 tyre, in millimetres in the outboard view."""

from functools import lru_cache
from io import BytesIO
from itertools import pairwise
from math import cos, hypot, radians, sin, tau


@lru_cache(maxsize=1)
def compound():
    """One seamless quarter circumference. Shared by all four rolling nodes."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    # One texel per millimetre. Rows 223–299 wrap around the sidewall.
    # Pad the V axis to a power of two for mipmaps on embedded hardware.
    size = 512, 512
    height = Image.new("L", size, 145)
    draw = ImageDraw.Draw(height)
    for y in (54, 95, 137, 178):
        draw.rectangle((0, y - 3, 511, y + 3), fill=21)
    for x in range(-32, 544, 32):
        # Swept shoulder channels and asymmetric feather cuts.
        draw.line([(x + 14, 0), (x + 6, 18), (x + 4, 43), (x, 54)], 26, width=4)
        draw.line([(x, 54), (x + 20, 79), (x + 24, 86)], 64, width=2)
        draw.line([(x + 14, 95), (x + 7, 108), (x + 4, 130)], 80, width=1)
        draw.line([(x + 25, 137), (x + 14, 146), (x + 4, 171)], 60, width=2)
        draw.line(
            [(x + 1, 170), (x + 4, 184), (x + 5, 205), (x + 9, 223), (x + 18, 232)], 16, width=4
        )
        draw.line([(x + 18, 180), (x + 19, 212), (x + 22, 221)], 75, width=1)
        draw.line([(x + 10, 224), (x + 13, 225), (x + 17, 237)], 72, width=1)
        for y in (232, 283):
            draw.line((x, y, x + 21, y), 170, width=1)
    for y, v in [
        (228, 152),
        (236, 187),
        (238, 111),
        (240, 170),
        (267, 116),
        (270, 161),
        (276, 168),
        (282, 193),
        (286, 78),
        (289, 165),
        (291, 182),
        (293, 90),
    ]:
        draw.line((0, y, 511, y), v)
    # Cross-hatching in the texture fields between the raised side mouldings.
    for x in range(-12, 532, 3):
        if x % 256 < 92:
            draw.line((x, 243, x + 6, 258), 120)
            draw.line((x + 4, 243, x + 10, 258), 164)
    bump = height.filter(ImageFilter.GaussianBlur(0.67))

    def slope(dx, dy):
        return ImageChops.subtract(
            ImageChops.offset(bump, dx, dy),
            ImageChops.offset(bump, -dx, -dy),
            scale=1.2,
            offset=128,
        )

    shade = height.point(lambda v: min(255, 80 + int(v * 0.99)))
    ao = bump.point(lambda v: min(255, 62 + int(1.36 * v)))
    rough = bump.point(lambda v: min(255, 255 - max(0, v - 38) // 2))
    orm = Image.merge("RGB", (ao, rough, Image.new("L", size)))
    nx, ny = slope(1, 0), slope(0, 1)
    nz = Image.new("L", size)
    nz.putdata(
        [
            round(128 + max(0, 127**2 - (x - 128) ** 2 - (y - 128) ** 2) ** 0.5)
            for x, y in zip(nx.get_flattened_data(), ny.get_flattened_data())
        ]
    )
    normals = Image.merge("RGB", (nx, ny, nz))

    def png(image):
        dst = BytesIO()
        image.save(dst, format="PNG", compress_level=9)
        return dst.getvalue()

    return tuple(png(map_) for map_ in (shade, orm, normals))


def _polar(r, angle):
    a = radians(angle)
    return r * cos(a), r * sin(a)


def _quads(n, rows, closed=False):
    for i in range(rows - 1):
        for j in range(n if closed else n - 1):
            a, b = n * i + j, n * i + (j + 1) % n
            yield a, a + n, b + n, b


def _sidewall(m, circle):
    # Moulded tyre size follows the bulge of the sidewall. Strokes in mm,
    # using the same compound as the tyre so only the relief catches light.
    strokes = [
        [(0, 4), (2, 6), (6, 6), (8, 4), (8, 2), (0, -6), (8, -6)],
        [(11, 6), (19, 6), (14, 1), (18, 1), (19, -1), (19, -4), (17, -6), (11, -6)],
        [(30, 6), (22, 6), (22, 1), (28, 1), (30, -1), (30, -4), (28, -6), (22, -6)],
        [(39, 7), (33, -7)],
        [(48, -6), (48, 6), (42, -2), (51, -2)],
        [(55, 6), (59, 6), (61, 4), (61, -4), (59, -6), (55, -6), (53, -4), (53, 4), (55, 6)],
        [(67, -6), (67, 6), (73, 6), (75, 4), (75, 2), (73, 0), (67, 0)],
        [(71, 0), (75, -6)],
        [(78, 3), (81, 6), (81, -6)],
        [
            (93, 1),
            (87, 1),
            (85, 3),
            (85, 5),
            (87, 6),
            (91, 6),
            (93, 4),
            (93, -4),
            (91, -6),
            (85, -6),
        ],
    ]
    for stroke in strokes:
        for (x, y), (p, q) in pairwise(stroke):
            length = hypot(p - x, q - y)
            vs = []
            for u, v in [(x, y), (p, q)]:
                for k, h in [(-1, -0.3), (0, 1), (1, -0.3)]:
                    r = v + k * (p - x) / length
                    a = (u - 97 - k * (q - y) / length) / 283
                    vs.append(circle(283 + r, 117.5 - 0.1 * abs(r) + h, a))
            m.mesh("rubber", vs, _quads(3, 2))
    # Hand-drawn raised Hankook iON lettering on the shoulder. A small
    # italic offset follows the moulding, independent of the wheel's pose.
    oval = [
        (0, 0),
        (1, 4),
        (4, 6),
        (11, 6),
        (14, 4),
        (15, 0),
        (14, -4),
        (11, -6),
        (4, -6),
        (1, -4),
        (0, 0),
    ]
    fork = [[(0, -8), (0, 11)], [(1, -2), (13, 7)], [(6, 1), (14, -8)]]
    marks = [
        (0, [[(0, -8), (0, 11)], [(15, -8), (15, 11)], [(0, 1), (15, 1)]]),
        (22, [oval, [(15, -8), (15, 7)]]),
        (44, [[(0, -8), (0, 7)], [(0, 3), (5, 6), (11, 6), (15, 3), (15, -8)]]),
        (66, fork),
        (86, [oval]),
        (108, [oval]),
        (130, fork),
        (166, [[(0, -8), (0, 6)], [(0, 9), (0, 12)]]),
        (175, [[(u, v * 1.4) for u, v in oval]]),
        (198, [[(0, -9), (0, 9), (14, -9), (14, 9)]]),
    ]
    for offset, paths in marks:
        for path in paths:
            for (x, y), (p, q) in pairwise(path):
                length = hypot(p - x, q - y)
                vs = []
                for u, v in [(x, y), (p, q)]:
                    for k in (-2.75, 2.75):
                        r = v + k * (p - x) / length
                        a = (offset + u + 0.24 * r - k * (q - y) / length) / 305
                        d = 115.2 - 0.22 * r - 0.055 * max(0, r - 2)
                        vs.append((305 + r, d, a))
                for angle in (-62, 118):
                    vertices = [circle(r, d, radians(angle) + a) for r, d, a in vs]
                    m.mesh("black", vertices, [(0, 2, 3, 1)])
    # Red balance mark on the shoulder, outside the raised lettering.
    points = []
    for r in (4.2, 6):
        for j in range(12):
            u, v = _polar(r, 30 * j)
            points.append(
                circle(296 + v, 116.85 - (0.08 if v < 0 else 0.22) * v, radians(45) + u / 296)
            )
    m.mesh("red", points, _quads(12, 2, True))


def _blades():
    # A single swept casting, from the broad paddle through its hairpin at
    # the bolt cover and out to the narrow paddle. The crests are offset
    # toward one edge. In particular, neither blade is a mirrored copy.
    # Each station gives both sides of the face, depth, twist and crest.
    for r, lo, hi, d, bank, crest in (
        (254, -35.6, -19.6, 109, 0, 0.42),
        (248, -34.5, -20.1, 109, 0, 0.42),
        (212, -34, -19.7, 111, 1, 0.44),
        (176, -32, -19, 112, 3, 0.51),
        (146, -30.5, -17.6, 112, 7, 0.63),
        (124, -29.4, -15.9, 110, 10, 0.67),
        (109, -27.5, -14.1, 105, 11, 0.69),
        (98, -25.2, -12, 98, 9, 0.66),
    ):
        yield _polar(r, lo), _polar(r, hi), d, bank, crest

    yield from (
        ((78, -32), (90, -16), 86, 5, 0.57),
        ((56, -20), (84, -12), 76, 2, 0.47),
        ((47, -16), (81, -10), 73, 1, 0.45),
        ((41, -12), (78, -8), 72, 0, 0.45),
        ((40, -7), (77, -6), 72, 0, 0.45),
        ((42, -2), (78, -4), 72, 0, 0.45),
        ((51, 10), (81, -3), 73, 0, 0.45),
        ((63, 25), (85, -2), 75, 1, 0.46),
        ((70, 32), (89, 0), 79, 2, 0.48),
        ((77, 36), (95, 1), 85, 3, 0.49),
        ((85, 36), (100, 1), 91, 4, 0.50),
        ((94, 34), (106, 1), 98, 5, 0.52),
        ((104, 30), (113, 0), 105, 7, 0.57),
    )
    for r, lo, hi, d, bank, crest in (
        (122, 13.2, -0.6, 110, 8, 0.64),
        (139, 13.3, -1, 112, 9, 0.66),
        (158, 14, 0.5, 113, 7, 0.62),
        (188, 14.8, 2, 112, 3, 0.53),
        (226, 16, 5, 110, 1, 0.48),
        (248, 16.8, 6, 109, 0, 0.45),
        (254, 17.4, 5.1, 109, 0, 0.45),
    ):
        yield _polar(r, lo), _polar(r, hi), d, bank, crest


def tyre(m, circle, side, covered=False):
    """Shared tread in a radial section scaled to each rolling radius."""
    # Rounded tread shoulders and sidewall bulge, four water channels,
    # thin raised bead protector just proud of the polished flange.

    tread = [(302, -116), (327, -104), (335, -86)]
    for h in (-62, -21, 21, 62):
        tread.extend([(335, h - 5), (328, h), (335, h + 5)])
    tread.extend([(335, 88), (333, 96), (328, 103)])
    band = [(r, d, 116 + d) for r, d in tread]
    for r, d in [
        (323, 108),
        (317, 111),
        (307, 114),
        (296, 116.5),
        (283, 117.5),
        (270, 116),
        (264, 114.5),
        (261, 115),
        (258, 110),
        (251, 103),
    ]:
        band.append((r, d, 219 + 328 - r))
    if covered:
        band = band[: len(tread) + 5]
    n = 80
    vs, uv, tangents = [], [], []
    for r, d, t in band:
        for j in range(n + 1):
            a = tau * j / n
            vs.append(circle(r, d, a))
            uv.append((4 * j / n, (t + 0.5) / 512))
            tangents.append((0.0, -cos(a), -side * sin(a), -1.0))
    m.mesh("compound", vs, _quads(n + 1, len(band)))
    m.join_normals("compound")
    # glTF tangents must be orthogonal to the smoothed normal. The analytic
    # tangent and profile normal are exact even across the texture seam.
    _, normals, _ = m.nodes[m.node][1]["compound"]
    for index, tangent in enumerate(tangents):
        v = normals[index]
        along = sum(a * b for a, b in zip(v, tangent))
        nrm = tuple(a - along * b for a, b in zip(v, tangent))
        length = sum(x * x for x in nrm) ** 0.5
        normals[index] = tuple(x / length for x in nrm)
    m.mapping[m.node, "compound"] = uv, tangents


def build(m, center, radius, width):
    """Add one Nova to the active wheel node and a steering-only front caliper."""
    x, y, z = center
    side = 1 if y > 0 else -1
    scale = radius / 335
    depth = width / 235

    def point(u, v, d, angle=0):
        c, s = cos(angle), sin(angle)
        return (
            x - side * scale * (u * c - v * s),
            y + side * depth * d,
            z - scale * (u * s + v * c),
        )

    def circle(r, d, angle):
        return point(r, 0, d, angle)

    sectors = 64

    def lathe(mat, profile, n=sectors):
        vs = [circle(r, d, tau * i / n) for r, d in profile for i in range(n)]
        m.mesh(mat, vs, _quads(n, len(profile), True))

    lathe("rubber", [(0, -100), (266, -100), (302, -116)])
    tyre(m, circle, side)
    _sidewall(m, circle)
    lathe("bezel", [(254, 105), (251, 107), (210, 93), (205, 90), (204, 55), (219, 34), (220, -99)])
    lathe("alloy", [(258, 106), (257, 110), (254, 110), (252, 107)])
    lathe("badge", [(206, 90), (205, 91), (204, 89)])
    # The brake assembly sits well behind the dished spoke roots.
    rotor = 160 if x > 0 else 167
    lathe("rotor", [(rotor, -5), (rotor, 22), (rotor - 2, 23), (96, 23), (94, 22)], 48)
    lathe("trim", [(98, 22), (91, 32), (86, 35), (81, 35), (75, 62), (0, 62)], 40)
    # Fixed caliper, out of the wheel's rolling transform. Trailing edge
    # on the front axle and leading edge at the back.
    wheel = m.node
    if x > 0:
        m.mount("Brakes_LF" if side > 0 else "Brakes_RF", center)
    else:
        m.node = "Body"
    bearing = 0 if x * side > 0 else tau / 2
    shape = [
        (131, -91),
        (149, -96),
        (158, -87),
        (165, -58),
        (169, -29),
        (169, 29),
        (165, 58),
        (158, 87),
        (149, 96),
        (131, 91),
        (127, 82),
        (132, 52),
        (126, 27),
        (126, -27),
        (132, -52),
        (127, -82),
    ]
    caliper = [
        point(148 + (u - 148) * k, v * k, d, bearing)
        for k, d in [(1, 24), (1, 39), (0.90, 44)]
        for u, v in shape
    ]
    n = len(shape)
    m.mesh("rotor", caliper, _quads(n, 3, True))
    m.mesh(
        "silver", caliper[2 * n :], [(i, n - i - 1, n - i - 2, i + 1) for i in range(n // 2 - 1)]
    )
    for v in (-18, -14, -10):
        m.box("black", point(147, v, 44, bearing), (0.006, 0.0006, 0.0014))
    m.node = wheel

    # The flat dish, chamfer, ridge and undercut of each U form a single
    # surface. Rotate complete castings to keep all five junctions identical.
    shield = []
    for i in range(5):
        a = tau * i / 5
        face = []
        for (u, v), (p, q), d, bank, k in _blades():
            # A narrow ridge around the root flares into a flat end.
            f = min(1, max(0, (hypot(u, v) - 108) / 95))
            for t, offset in [
                (0, -20),
                (0, -13 + 8 * f),
                (0.12 - 0.078 * f, -6.2 + 5 * f),
                (k - 0.19 - 0.13 * f, -1.25 + 1.1 * f),
                (k - 0.13 - 0.12 * f, 0),
                (k + 0.13 + 0.13 * f, 0),
                (k + 0.18 + 0.13 * f, -1.25 + 1.1 * f),
                (0.92 + 0.048 * f, -5 + 4 * f),
                (1, -11 + 6 * f),
                (1, -20),
            ]:
                h = d + offset + (t - k) * bank * 0.8
                face.append(point(u + (p - u) * t, v + (q - v) * t, h, a))
        m.mesh("alloy", face, _quads(10, len(face) // 10))
        shield.extend(
            (r, a + radians(angle))
            for angle, r in [
                (-20, 42),
                (-16, 39),
                (-11, 39),
                (-2, 42),
                (19, 61),
                (24, 74),
                (28, 78),
                (42, 78),
                (47, 76),
                (49, 70),
                (51, 54),
            ]
        )
    n = len(shield)
    cover = [
        circle(r * k, d, a)
        for k, d in [(1, 51), (1, 65), (0.96, 68), (0.88, 69)]
        for r, a in shield
    ]
    cover.extend(circle(23, 70, a) for r, a in shield)
    m.mesh("black", cover, _quads(n, 5, True))
    lathe("badge", [(28, 67), (27, 71), (25, 71), (24, 70)], 32)
    lathe("black", [(25, 70), (21, 71), (0, 71)], 32)
    # Centre cap relief. Keep each side of the crown clear of the shoulder,
    # with a bevel turning the reflections along the strokes of the T.
    for sign in (-1, 1):
        for strip in [
            [(0, -15.5, -13.6), (7, -15, -13.1), (13, -13.7, -11.8), (18, -11.8, -10)],
            [
                (0, -8, -7.6),
                (2.8, -12.6, -7.8),
                (7, -12.2, -8.1),
                (11, -11.5, -7.2),
                (14, -10.5, -5.7),
                (17.2, -9.2, -8.9),
            ],
        ]:
            vs = [
                point(sign * u, v + (w - v) * t, h, radians(49))
                for u, v, w in strip
                for t, h in [(0, 71), (0.17, 71.9), (0.83, 71.9), (1, 71)]
            ]
            faces = list(_quads(4, len(strip)))
            m.mesh("badge", vs, [f[::-1] if sign > 0 else f for f in faces])
    stem = [(-7.9, 3), (-5.8, 2.5), (18.6, 0.15)]
    vs = [
        point(u * t, v, d, radians(49))
        for v, u in stem
        for t, d in [(-1, 71), (-0.74, 71.9), (0.74, 71.9), (1, 71)]
    ]
    m.mesh("badge", vs, _quads(4, len(stem)))
    m.ellipsoid("black", circle(219, 101, radians(172)), (0.009, 0.008, 0.009), 12, 5)
