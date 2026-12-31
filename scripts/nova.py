"""19-inch Nova and 235/40 R19 tyre, in millimetres in the outboard view."""

from functools import lru_cache, partial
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
                mark(x, 13 + i * 3, [(0, 0), (1 + j * 0.32, 0)], 1.5, 151 + j)
    for j in range(4):
        mark(119 + j * 5, 23, [(0, -4), (3, -2), (7, 7)], 3, 209)
    for start in (177, 686, 882):
        for j in range(36):
            x = start + j * 3
            mark(x, 42, [(0, 0), (0, 3 + j % 3)], 1.1, 158)
            mark(x, 49, [(0, 0), (0, 4 - j % 2)], 1.1, 158)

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

    # U wraps five times around the tread. The plain shoulder serves covered wheels.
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
        draw.line([(x + 1, 170), (x + 4, 186), (x + 5, 234)], 0, width=5)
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

    shade = height.point(lambda v: min(224, 40 + int(1.25 * v)) if v < 190 else 154)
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


# One U-shaped casting, from the broad paddle through the hairpin at the bolt
# cover and out along the kinked paddle. Each station gives the hub-side edge,
# the diamond-cut crest and the edge facing the V, then the crest height and
# the drop to either edge. The crest starts beside the V and changes sides
# around the hub, so both paddles pitch the same way.
_STATIONS = (
    ((211, -144.5), (239.2, -91.2), (240, -89), 109, 0.4, 0.5),
    ((184, -123.5), (212.4, -80), (213.3, -77.8), 110, 0.8, 0.6),
    ((156, -100), (180.7, -67.4), (181.8, -65), 111, 2.2, 0.8),
    ((133, -79), (152.5, -55.6), (154, -52.7), 112, 5, 1.2),
    ((116, -60), (128, -45), (130, -40.5), 110.5, 9, 2.5),
    ((101, -45), (110, -36.5), (113, -29), 106.6, 12, 6),
    ((86, -34), (93, -27), (98, -18), 100.5, 12, 11),
    ((69, -24.5), (76, -16), (88, -12), 92.8, 8, 13),
    ((55, -17), (63, -8), (83, -9), 85.8, 4, 11),
    ((46.5, -11), (57, -3), (81.5, -7.3), 82.8, 1.6, 9),
    ((46.5, -5), (58, 1), (81, -5.8), 82, 1.2, 9),
    ((54, 7), (63, 7), (81, -4.4), 82, 1.2, 9),
    ((62, 19), (69, 15.5), (82.5, -3), 83.2, 1.5, 10),
    ((69.5, 29), (76, 21), (86, -1.6), 85.8, 2.5, 12),
    ((78, 34), (84, 22.3), (91.5, -1), 90.1, 5, 13),
    ((90, 33.5), (94, 20.5), (99, -1), 96.2, 8, 13),
    ((102, 29.5), (104, 16.5), (109, -2), 102.4, 9, 11),
    ((114, 26.5), (115, 15.5), (119, -4.4), 107.4, 7, 8),
    ((128, 28), (128, 20.5), (133, -7.6), 110.5, 4.5, 5.5),
    ((146, 34), (146, 29), (151, -5.8), 112, 2.5, 4),
    ((174, 43.5), (174.5, 40), (178, 2), 111.3, 1.2, 2.2),
    ((209, 56.5), (209.7, 54), (212, 13.2), 110, 0.7, 0.9),
    ((246, 71), (246.8, 68.8), (254.3, 26.6), 109, 0.5, 0.4),
)


def _blades():
    """Catmull-Rom through the traced stations, finer where the arms bend."""
    rows = [(*lo, *crest, *hi, *heights) for lo, crest, hi, *heights in _STATIONS]
    ends = [rows[0], *rows, rows[-1]]
    for p, a, b, q in zip(ends, ends[1:], ends[2:], ends[3:]):
        steps = 1 if hypot(a[2] - b[2], a[3] - b[3]) > 25 else 2
        for i in range(steps):
            t = i / steps
            yield [
                y + t * (z - x + t * (2 * x - 5 * y + 4 * z - w + t * (3 * (y - z) + w - x))) / 2
                if t
                else y
                for x, y, z, w in zip(p, a, b, q)
            ]
    yield rows[-1]


def _section(row):
    """Walls, rolled edges, crest chamfer and two flat faces of one station."""
    a, crest, b = row[0:2], row[2:4], row[4:6]
    d, left, right = row[6:]
    # The outer flank splays where the casting drops towards the hub. The V is
    # too tight for that.
    splay = min(1, max(0, (112 - d) / 22))

    def side(edge, drop, flare):
        width = hypot(*(p - q for p, q in zip(edge, crest)))

        def at(mm, h):
            t = mm / width
            return *(q + (p - q) * t for p, q in zip(edge, crest)), h

        roll = min(1.1, width * 0.3)
        return [
            at(width + 1 + flare * splay, d - drop - 23 - 19 * splay),
            at(width, d - drop - roll),
            at(width - roll, d - drop),
            at(min(1.4, width * 0.45), d - 1.3 * min(1, 3 / width)),
        ]

    return side(a, left, 8) + side(b, right, 0)[::-1]


def _casting(m, point):
    """Take each normal from the wider neighbouring face, so that the flats
    stay flat and the narrow chamfers carry the whole change of angle."""
    rows = [_section(row) for row in _blades()]
    n = len(rows[0])

    def sub(p, q):
        return [x - y for x, y in zip(p, q)]

    normals = {}
    for j, row in enumerate(rows):
        for i, p in enumerate(row):
            spans = [sub(row[k + 1], row[k]) for k in (i - 1, i) if 0 <= k < n - 1]
            x, y, z = max(spans, key=lambda v: hypot(*v))
            a, b, c = sub(rows[min(j + 1, len(rows) - 1)][i], rows[max(j - 1, 0)][i])
            normal = (y * c - z * b, z * a - x * c, x * b - y * a)
            tip = point(*(u + v / hypot(*normal) for u, v in zip(p, normal)))
            normals[point(*p)] = sub(tip, point(*p))
    face = [point(*p) for row in rows for p in row]
    # The diamond-cut crest is polished, the flats are lacquered silver.
    quads = list(_quads(n, len(rows)))
    for material, crest in (("alloy", False), ("chrome", True)):
        faces = [f for f in quads if (min(f) % n == n // 2 - 1) == crest]
        used = {v: i for i, v in enumerate(sorted({v for f in faces for v in f}))}
        m.mesh(
            material,
            [face[v] for v in used],
            [tuple(used[v] for v in f) for f in faces],
            normal_at=normals.__getitem__,
        )
    # Back of the casting is visible through the neighbouring openings.
    back = [point(*row[i]) for row in rows for i in (0, -1)]
    m.mesh("bezel", back, [f[::-1] for f in _quads(2, len(rows))])


def _mapped(m, circle, side, material, patches):
    """Smooth across duplicated UV boundaries of each annular patch."""
    vs, uv, tangents, faces = [], [], [], []
    for profile, quarter, count in patches:
        start = len(vs)
        # The full tread wraps five times, the brake track only once.
        wraps = 5 if quarter is None and material == "compound" else 1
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
    tread.extend([(335, 93), (333, 101), (328, 106.5)])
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
    lathe("chrome", [(258, 106), (257.2, 109.6), (253.8, 110.2), (252.5, 107)], 72)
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

    # Rotate complete castings to keep all five junctions identical.
    shield = []
    for i in range(5):
        a = tau * i / 5
        _casting(m, partial(point, angle=a))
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
        for k, d in [(1, 51), (1, 70), (0.96, 73), (0.88, 74)]
        for r, a in shield
    ]
    cover.extend(circle(23, 77, a) for r, a in shield)
    m.mesh("bezel", cover, _quads(n, 5, True))
    lathe("bezel", [(29, 73), (27.5, 80), (25, 80), (24, 79)], 48)
    lathe("black", [(25, 79), (21, 80), (0, 80)], 32)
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
                for t, h in [(0, 80), (0.17, 80.9), (0.83, 80.9), (1, 80)]
            ]
            faces = list(_quads(4, len(strip)))
            m.mesh("trim", vs, [f[::-1] if sign > 0 else f for f in faces])
    stem = [(-7.9, 3), (-5.8, 2.5), (18.6, 0.15)]
    vs = [
        point(u * t, v, d, radians(49))
        for v, u in stem
        for t, d in [(-1, 80), (-0.74, 80.9), (0.74, 80.9), (1, 80)]
    ]
    m.mesh("trim", vs, _quads(4, len(stem)))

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
