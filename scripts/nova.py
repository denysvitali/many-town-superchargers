"""19-inch Nova and 235/40 R19 tyre, in millimetres in the outboard view."""

from functools import lru_cache
from io import BytesIO
from math import cos, hypot, radians, sin, tau
from random import Random


def _markings():
    """Mould patterns for half the circumference, hand drawn at tyre scale."""
    from PIL import Image, ImageDraw

    mask = Image.new("L", (2048, 144), 145)
    draw = ImageDraw.Draw(mask)

    def mark(x, y, path, width=2, relief=206):
        points = [(round(2 * (x + u + 0.20 * v)), round(2 * (y - v))) for u, v in path]
        draw.line(points, fill=relief, width=round(2 * width), joint="curve")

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
        mark(359, 43, stroke)
    # Smaller mould lettering, characteristic swept lozenge and shoulder ribs.
    for start in (6, 525, 773):
        for j in range(15):
            for i in range(5):
                x = start + j * 7 - i * 2
                mark(x, 13 + i * 3, [(0, 0), (1 + j * 0.32, 0)], 1.5, 175 + j * 2)
    for j in range(4):
        mark(119 + j * 5, 23, [(0, -4), (3, -2), (7, 7)], 3, 209)
    for start in (177, 686, 882):
        for j in range(36):
            x = start + j * 3
            mark(x, 42, [(0, 0), (0, 3 + j % 3)], 1.1, 178)
            mark(x, 49, [(0, 0), (0, 4 - j % 2)], 1.1, 178)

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
            mark(157 + offset, 22, path, 4.85, 211)
    mark(372, 13, [(0, -15), (7, 1), (104, 1)], 1.25, 183)
    mark(384, 22, [(1, 0), (15, 0), (14, 4), (11, 6), (4, 6), (0, 3), (0, -4), (4, -6), (14, -6)])
    mark(405, 22, [(0, 6), (5, -6), (9, -6), (16, 6)])
    mark(427, 22, oval)
    # Orientation and load/speed marks beside the tyre size.
    glyphs = {
        "O": oval,
        "U": [(0, 6), (0, -4), (3, -6), (12, -6), (15, -4), (15, 6)],
        "T": [(0, 6), (15, 6), (7, 6), (7, -6)],
        "S": [
            (15, 6),
            (3, 6),
            (0, 4),
            (0, 2),
            (3, 0),
            (12, 0),
            (15, -2),
            (15, -4),
            (12, -6),
            (0, -6),
        ],
        "I": [(7, -6), (7, 6)],
        "D": [(0, -6), (0, 6), (10, 6), (15, 3), (15, -3), (10, -6), (0, -6)],
        "E": [(15, 6), (0, 6), (0, 0), (12, 0), (0, 0), (0, -6), (15, -6)],
        "9": [
            (14, 0),
            (4, 0),
            (0, 1),
            (0, 4),
            (3, 6),
            (12, 6),
            (15, 4),
            (15, -3),
            (11, -6),
            (0, -6),
        ],
        "6": [
            (14, 6),
            (4, 6),
            (0, 2),
            (0, -4),
            (3, -6),
            (12, -6),
            (15, -4),
            (15, -1),
            (12, 1),
            (0, 1),
        ],
        "W": [(0, 6), (3, -6), (7, 0), (11, -6), (15, 6)],
    }
    for word, left in [("OUTSIDE", 46), ("96W", 464)]:
        for j, c in enumerate(word):
            mark(left + 14 * j, 44, [(u * 0.69, v * 0.84) for u, v in glyphs[c]], 1.6, 191)
    return mask.resize((1024, 72), Image.Resampling.LANCZOS)


@lru_cache(maxsize=1)
def compound():
    """One 512² atlas for tread, sidewalls and the machined brake track."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    # U wraps every quarter turn. The plain shoulder serves covered wheels.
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
        draw.line((x, 232, x + 21, 232), 170, width=1)
    for y, v in [
        (228, 152),
        (236, 187),
        (238, 111),
        (240, 170),
        (267, 116),
    ]:
        draw.line((0, y, 511, y), v)

    marks = _markings()
    for x, y in ((0, 280), (512, 368)):
        height.paste(marks.crop((x, 0, x + 512, 72)), (0, y))
        # Shoulder seams and the raised flange protector.
        for row, v in [
            (5, 76),
            (7, 169),
            (8, 181),
            (34, 155),
            (57, 188),
            (58, 102),
            (62, 194),
            (65, 61),
        ]:
            draw.line((0, y + row, 511, y + row), v)
        for u in range(0, 512, 32):
            draw.line((u + 10, y, u + 17, y + 4), 72, width=1)
            draw.ellipse((u + 13, y + 34, u + 14, y + 35), fill=186)
    # Repeat small-scale rubber grain to keep the three PNGs compact.
    rng = Random(19)
    tile = Image.new("L", (32, 16))
    tile.putdata([rng.randrange(121, 136) for _ in range(32 * 16)])
    grain = Image.new("L", size)
    for u in range(0, 512, 32):
        for v in range(0, 512, 16):
            grain.paste(tile, (u, v))
    bump = height.filter(ImageFilter.GaussianBlur(0.67))
    bump = ImageChops.add(bump, grain, offset=-128)

    def slope(dx, dy):
        return ImageChops.subtract(
            ImageChops.offset(bump, dx, dy),
            ImageChops.offset(bump, -dx, -dy),
            scale=1.10,
            offset=128,
        )

    shade = height.point(lambda v: min(224, 75 + v) if v < 190 else 154)
    shade = ImageChops.add(shade, grain, offset=-128)
    ao = height.point(lambda v: min(255, 62 + int(1.36 * v)))
    rough = bump.point(lambda v: min(252, max(136, 263 - (v // 2))))
    # The outer mould is smoother than the tread blocks.
    for row in (280, 368):
        box = (0, row, 512, row + 72)
        rough.paste(rough.crop(box).point(lambda v: v - 23), box)
    metal = Image.new("L", size)
    nx, ny = slope(1, 0), slope(0, 1)
    # Concentric machining and pad wear follow the disc's radius. Reserve
    # a gutter around the last 48 rows for bilinear filtering and mipmaps.
    track = [ImageDraw.Draw(i) for i in (shade, ao, rough, metal, nx, ny)]
    for row in range(450, 512):
        groove = rng.randrange(-12, 12)
        wear = 14 if row < 459 or row > 505 else 0
        for pen, value in zip(
            track, (179 + groove - wear, 255, 180 + groove, 249, 128, 128 + groove // 2)
        ):
            pen.line((0, row, 511, row), value)
    orm = Image.merge("RGB", (ao, rough, metal))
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


def _balance_mark(m, circle):
    # Red balance mark on the shoulder, outside the raised lettering.
    points = []
    for r in (4.2, 6):
        for j in range(12):
            u, v = _polar(r, 30 * j)
            points.append(
                circle(296 + v, 117.65 - (0.04 if v < 0 else 0.17) * v, radians(45) + u / 296)
            )
    m.mesh("red", points, _quads(12, 2, True))


def _blades():
    # A single swept casting, from the broad paddle through its hairpin at
    # the bolt cover and out to the narrow paddle. The crests are offset
    # toward one edge. In particular, neither blade is a mirrored copy.
    # Each station gives both sides of the face, depth, twist and crest.
    for r, lo, hi, d, bank, crest in (
        (254, -35.0, -19.8, 109, 0, 0.42),
        (248, -34.0, -20.4, 109, 0, 0.42),
        (212, -33.5, -20.0, 110, 1, 0.44),
        (176, -31.8, -19.3, 111, 3, 0.51),
        (146, -30.0, -17.9, 112, 7, 0.63),
        (124, -28.9, -16.1, 110, 10, 0.67),
        (109, -27.1, -14.2, 105, 11, 0.69),
        (98, -24.8, -11.8, 98, 9, 0.66),
    ):
        yield _polar(r, lo), _polar(r, hi), d, bank, crest

    yield from (
        ((79, -30), (90, -15), 86, 5, 0.57),
        ((57, -19), (83, -11), 76, 2, 0.47),
        ((48, -15), (81, -9), 73, 1, 0.45),
        ((43, -11), (80, -7), 72, 0, 0.45),
        ((42, -7), (79.5, -6), 72, 0, 0.45),
        ((44, -2), (80, -4), 72, 0, 0.45),
        ((52, 9), (82, -3), 73, 0, 0.45),
        ((63, 24), (85, -2), 75, 1, 0.46),
        ((71, 32), (90, 0), 79, 2, 0.48),
        ((77, 35.5), (95, 1), 85, 3, 0.49),
        ((85, 35.5), (100, 1), 91, 4, 0.50),
        ((94, 34), (106, 1), 98, 5, 0.52),
        ((104, 30), (113, 0), 105, 7, 0.57),
    )
    for r, lo, hi, d, bank, crest in (
        (122, 12.9, -0.6, 110, 8, 0.64),
        (139, 13.0, -1, 112, 9, 0.66),
        (158, 13.7, 0.5, 112, 7, 0.62),
        (188, 14.3, 2.4, 111, 3, 0.53),
        (226, 15.7, 5.2, 110, 1, 0.48),
        (248, 16.8, 6, 109, 0, 0.45),
        (254, 17.4, 5.1, 109, 0, 0.45),
    ):
        yield _polar(r, lo), _polar(r, hi), d, bank, crest


def _casting(m, face):
    """Bisect adjoining unit tangents across the narrow rolled edges.

    Area weighted normals let the flat paddle dominate both sides of the
    bevel, erasing the slender highlights around the return into the hub.
    """

    def direction(a, b):
        delta = tuple(y - x for x, y in zip(a, b))
        size = hypot(*delta)
        return [v / size for v in delta]

    def derivative(i, j, delta, total):
        f = face[i]
        if j == 0:
            return direction(f, face[i + delta])
        if j == total - 1:
            return direction(face[i - delta], f)
        return [x + y for x, y in zip(direction(face[i - delta], f), direction(f, face[i + delta]))]

    normals = {}
    for i, v in enumerate(face):
        x, y, z = derivative(i, i // 10, 10, len(face) // 10)
        a, b, c = derivative(i, i % 10, 1, 10)
        normals[v] = (y * c - z * b, z * a - x * c, x * b - y * a)
    m.mesh("alloy", face, _quads(10, len(face) // 10), normal_at=normals.__getitem__)
    # Back of the casting is visible through the neighbouring openings.
    back = [p for i, p in enumerate(face) if i % 10 in (0, 9)]
    m.mesh("bezel", back, [f[::-1] for f in _quads(2, len(back) // 2)])


def _mapped(m, circle, side, material, patches):
    """Smooth across duplicated UV boundaries of each annular patch."""
    vs, uv, tangents, faces = [], [], [], []
    for profile, quarter, count in patches:
        start = len(vs)
        # The full tread wraps four times, the brake track only once.
        wraps = 4 if quarter is None and material == "compound" else 1
        for r, d, t in profile:
            for j in range(count + 1):
                a = tau * ((quarter + j / count) / 4 if quarter is not None else j / count)
                vs.append(circle(r, d, a))
                uv.append((wraps * j / count, (t + 0.5) / 512))
                tangents.append((0.0, -cos(a), -side * sin(a), -1.0))
        faces.extend(tuple(start + k for k in f) for f in _quads(count + 1, len(profile)))
    m.mesh(material, vs, faces)
    m.join_normals(material)
    # glTF tangents must be orthogonal to the smoothed normal.
    _, normals, _ = m.nodes[m.node][1][material]
    for index, tangent in enumerate(tangents):
        v = normals[index]
        along = sum(a * b for a, b in zip(v, tangent))
        nrm = tuple(a - along * b for a, b in zip(v, tangent))
        length = sum(x * x for x in nrm) ** 0.5
        normals[index] = tuple(x / length for x in nrm)
    m.mapping[m.node, material] = uv, tangents


def tyre(m, circle, side, covered=False):
    """Shared 235/40 section, scaled to each rolling radius."""
    tread = [(302, -116), (327, -104), (335, -86)]
    for h in (-62, -21, 21, 62):
        tread.extend([(335, h - 5), (328, h), (335, h + 5)])
    tread.extend([(335, 90), (333, 98), (328, 105)])
    band = [(r, d, min(219, 116 + d)) for r, d in tread]
    band.append((323, 110, 224))
    wall = [
        (317, 113),
        (307, 115.5),
        (296, 117),
        (283, 117.5),
        (270, 116.5),
        (264, 115.8),
        (261, 116),
        (258, 111),
        (251, 104),
    ]
    n = 72
    segments = [(band, None, n)]
    if covered:
        band.extend((r, d, 224 + 323 - r) for r, d in wall[:4])
    else:
        # Each half-circumference inscription spans two UV islands.
        for quarter in range(4):
            row = 280 + 88 * ((quarter + 1) % 2)
            points = [(323, 110, row)] + [(r, d, row + 323 - r) for r, d in wall]
            segments.append((points, quarter, n // 4))
    _mapped(m, circle, side, "compound", segments)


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

    lathe("rubber", [(0, -100), (266, -100), (302, -116)], 72)
    tyre(m, circle, side)
    _balance_mark(m, circle)
    lathe("bezel", [(254, 105), (251, 107), (210, 93), (205, 90), (204, 55), (219, 34), (220, -99)])
    lathe("alloy", [(258, 106), (257, 110), (254, 110), (252, 107)])
    lathe("brushed", [(206, 90), (205, 91), (204, 89)])
    # The brake assembly sits well behind the dished spoke roots.
    rotor = 160 if x > 0 else 167
    lathe("rotor", [(rotor, -5), (rotor, 21), (rotor - 3, 22.5)], 48)
    _mapped(m, circle, side, "friction", [([(rotor - 3, 22.5, 456), (99, 22.5, 505)], None, 48)])
    lathe("rotor", [(99, 22.5), (94, 22)], 48)
    lathe("trim", [(98, 22), (91, 32), (86, 35), (81, 35), (75, 62), (0, 62)], 40)
    # Fixed caliper, out of the wheel's rolling transform. Trailing edge
    # on the front axle and leading edge at the back.
    wheel = m.node
    if x > 0:
        m.mount("Brakes_LF" if side > 0 else "Brakes_RF", center)
    else:
        m.node = "Body"
    bearing = 0 if x * side > 0 else tau / 2
    # A carrier wraps around the disc. The raised cast face clears the
    # spinning disc on the inboard side and the spokes on the other.
    arch = [
        circle(rotor + dr, d, bearing + radians(angle))
        for angle in range(-36, 37, 6)
        for dr, d in [(1, -9), (18, -9), (18, 30), (13, 34), (-13, 34), (-13, 25), (1, 25), (1, -9)]
    ]
    m.mesh("rotor", arch, [f[::-1] for f in _quads(8, len(arch) // 8)])
    profile = [
        (-96, 112, 128, 31),
        (-92, 110, 133, 40),
        (-72, 109, 141, 46),
        (-58, 112, 146, 47),
        (-39, 118, 152, 47),
        (-23, 124, 156, 48),
        (0, 128, 157, 49),
        (23, 124, 156, 48),
        (39, 118, 152, 47),
        (58, 112, 146, 47),
        (72, 109, 141, 46),
        (92, 110, 133, 40),
        (96, 112, 128, 31),
    ]
    caliper = [
        point(u, v, h, bearing)
        for v, lo, hi, d in profile
        for u, h in [(lo, 24), (lo, d - 4), (lo + 2, d), (hi - 3, d), (hi, d - 5), (hi, 24)]
    ]
    m.mesh("silver", caliper, _quads(6, len(profile)))
    for radial in (135, 138, 141):
        for v in (-22, 22):
            m.box("black", point(radial, v, 48.1, bearing), (0.0012, 0.0009, 0.006))
    m.node = wheel

    # The flat dish, chamfer, ridge and undercut of each U form a single
    # surface. Rotate complete castings to keep all five junctions identical.
    shield = []
    for i in range(5):
        a = tau * i / 5
        face = []
        for (u, v), (p, q), d, bank, k in _blades():
            # A narrow ridge around the root flares into a flat end.
            f = min(1, max(0, (hypot(u, v) - 88) / 106))
            left = k * (0.58 - 0.44 * f)
            right = 1 - (1 - k) * (0.62 - 0.48 * f)
            for t, offset in [
                (0, -20),
                (0, -9 + 5 * f),
                (0.05 - 0.033 * f, -4 + 3 * f),
                (0.88 * left, -0.86 + 0.69 * f),
                (left, 0),
                (right, 0),
                (1 - 0.88 * (1 - right), -0.90 + 0.74 * f),
                (0.95 + 0.033 * f, -3.8 + 2.8 * f),
                (1, -8 + 4 * f),
                (1, -20),
            ]:
                h = d + offset + (t - k) * bank * 0.60
                face.append(point(u + (p - u) * t, v + (q - v) * t, h, a))
        _casting(m, face)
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
    lathe("brushed", [(28, 67), (27, 71), (25, 71), (24, 70)], 32)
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
            m.mesh("brushed", vs, [f[::-1] if sign > 0 else f for f in faces])
    stem = [(-7.9, 3), (-5.8, 2.5), (18.6, 0.15)]
    vs = [
        point(u * t, v, d, radians(49))
        for v, u in stem
        for t, d in [(-1, 71), (-0.74, 71.9), (0.74, 71.9), (1, 71)]
    ]
    m.mesh("brushed", vs, _quads(4, len(stem)))

    # Flush valve socket, ferrule and cap.
    valve = [
        point(220 + rad * cos(i * tau / 12), rad * sin(i * tau / 12), d, radians(172))
        for rad, d in [
            (12, 94),
            (11, 98),
            (10, 99),
            (7, 98),
            (5, 99),
            (4.5, 106),
            (3.5, 107),
            (0, 107),
        ]
        for i in range(12)
    ]
    m.mesh("black", valve, _quads(12, 8, True))
