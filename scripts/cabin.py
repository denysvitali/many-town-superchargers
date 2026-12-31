"""Vehicle interiors visible through the glazing, in body coordinates (+X forward)."""

from math import copysign, cos, floor, sin, tau


def _loft(m, material, rows):
    """Join closed contours. Each row winds towards the next row."""
    n = len(rows[0])
    faces = []
    for j in range(len(rows) - 1):
        for i in range(n):
            a, b = n * j + i, n * j + (i + 1) % n
            faces.append((a, b, b + n, a + n))
    m.mesh(material, [v for row in rows for v in row], faces)
    # Separate vertices on each cap preserve the edge normals on steep surfaces.
    for row in (rows[0][::-1], rows[-1]):
        m.mesh(material, row, [tuple(range(n))])


def _power(u, p):
    return copysign(abs(u) ** p, u)


def _seam(m, rows, path, radius=0.0014):
    """Piping along (row, column) positions on a lofted surface."""
    n = len(rows[0])

    def at(row, column):
        i = min(int(row), len(rows) - 2)
        j = floor(column)
        u, v = row - i, column - j
        a, b, c, d = (rows[k][q % n] for k in (i, i + 1) for q in (j, j + 1))
        return [
            (1 - u) * ((1 - v) * p + v * q) + u * ((1 - v) * w + v * z)
            for p, q, w, z in zip(a, b, c, d)
        ]

    m.tube("trim", [at(*p) for p in path], radius, 3)


def _seat(m, x, y, bottom, scale, finish):
    # Sections along the inclined backrest, facing +X. The bolsters fade out
    # below the sloping shoulders. The slim headrest nearly touches them.
    def shell(sections):
        rows = []
        for z, half_depth, half_width, recline, bolster in sections:
            row = []
            for i in range(24):
                u, v = cos(i * tau / 24), sin(i * tau / 24)
                dx = half_depth * _power(u, 0.56) + bolster * v * v * max(0, u)
                row.append(
                    (
                        x + scale * (dx - recline),
                        y + scale * half_width * _power(v, 0.63),
                        bottom + z * scale,
                    )
                )
            rows.append(row)
        _loft(m, finish, rows)
        return rows

    back = shell(
        [
            (0.012, 0.067, 0.205, 0, 0),
            (0.11, 0.085, 0.222, 0.016, 0.085),
            (0.24, 0.076, 0.232, 0.052, 0.115),
            (0.37, 0.068, 0.232, 0.095, 0.085),
            (0.47, 0.061, 0.228, 0.122, 0.036),
            (0.534, 0.054, 0.205, 0.137, 0.012),
            (0.584, 0.044, 0.172, 0.147, 0),
            (0.606, 0.032, 0.136, 0.151, 0),
            (0.615, 0.018, 0.09, 0.153, 0),
        ]
    )
    # An arched insert over the lumbar panel, inside the shoulder yoke.
    arch = [(0.3, 1.35), (1.8, 1.35), (2.6, 2.05), (3.05, 1.7), (3.35, 0.9)]
    yoke = [(2.6, 2.05), (3.4, 3.2), (4.2, 3.2), (5, 2.2), (5.4, 1.2)]
    for half in (arch, yoke):
        _seam(m, back, [*half, *((row, -i) for row, i in half[::-1])])
    _seam(m, back, [(1.85, i) for i in (-1.35, 0, 1.35)])
    # Wide at the base, tapering to a rounded crown.
    head = shell(
        [
            (0.582, 0.036, 0.074, 0.13, 0),
            (0.594, 0.052, 0.095, 0.133, 0),
            (0.628, 0.059, 0.105, 0.14, 0),
            (0.685, 0.057, 0.1, 0.151, 0),
            (0.74, 0.05, 0.088, 0.162, 0),
            (0.778, 0.04, 0.073, 0.169, 0),
            (0.8, 0.026, 0.051, 0.172, 0),
            (0.809, 0.01, 0.025, 0.173, 0),
        ]
    )
    for s in (-1, 1):
        _seam(m, head, [(i, 2.3 * s) for i in range(1, 7)])
    # The cushion is one shell. Its side bolsters run into the front roll.
    rows = []
    for dx, width, top, bolster in [
        (-0.03, 0.205, 0.055, 0.02),
        (0.09, 0.232, 0.066, 0.045),
        (0.25, 0.247, 0.068, 0.043),
        (0.39, 0.25, 0.08, 0.026),
        (0.465, 0.238, 0.075, 0.008),
        (0.503, 0.21, 0.046, 0),
        (0.512, 0.185, 0.0, 0),
    ]:
        half = [(1, -0.055), (0.975, bolster * 0.6 - 0.018), (0.89, bolster)]
        half += [(0.75, bolster * 0.55), (0.62, 0)]
        profile = [*half, (0.25, -0.005), (-0.25, -0.005), *((-t, h) for t, h in half[::-1])]
        rows.append(
            [(x + dx, y + scale * width * t, bottom + top + h) for t, h in profile]
            + [(x + dx, y + scale * width * t, bottom - 0.158) for t in (-0.93, 0.93)]
        )
    _loft(m, finish, rows)
    for j in (4, 7):
        _seam(m, rows, [(i, j) for i in range(1, 5)])
    for i in (2, 3):
        _seam(m, rows, [(i, j) for j in range(4, 8)])


def _cybercab(m):
    # Two seats, a floating screen and no driver controls. The door cards
    # leave the 1.317 m of shoulder room given in the rider guide.
    inner = 0.6585

    def dash(material, section):
        # Sections run across the car and bow towards the seats at the middle.
        rows = [
            [(x - 0.030 * (1 - (j / 5) ** 2), inner * j / 5, z) for x, z in section]
            for j in range(-5, 6)
        ]
        n = len(section)
        m.mesh(
            material,
            [p for row in rows for p in row],
            [
                (n * k + i, n * k + i + 1, n * k + i + n + 1, n * k + i + n)
                for k in range(10)
                for i in range(n - 1)
            ],
        )

    dash("fabric", [(1.020, 0.862), (0.860, 0.872), (0.760, 0.868), (0.722, 0.856), (0.716, 0.846)])
    dash("duct", [(0.716, 0.846), (0.760, 0.840)])
    dash("duct", [(0.760, 0.840), (0.700, 0.826)])
    dash("silver", [(0.700, 0.826), (0.688, 0.822), (0.688, 0.817)])
    dash("leather", [(0.688, 0.817), (0.684, 0.792), (0.700, 0.768)])
    dash("duct", [(0.700, 0.768), (0.722, 0.766)])
    dash("duct", [(0.722, 0.766), (0.708, 0.756)])
    dash("interior", [(0.708, 0.756), (0.722, 0.690), (0.800, 0.630), (1.020, 0.610)])
    _panel(m, "display", (0.575, 0, 0.918), (0.440, 0.286, 0.020), 0.010, tilt=0.12)
    m.box("trim", (0.655, 0, 0.850), (0.130, 0.150, 0.080))

    for s in (-1, 1):
        _seat(m, -0.118, s * 0.337, 0.437, 0.985, "leather")
        m.box("interior", (0.065, s * (inner + 0.030), 0.600), (1.73, 0.060, 0.540))
        # Padded sill, scooped card and armrest.
        m.ellipsoid("fabric", (0.100, s * (inner + 0.020), 0.858), (0.88, 0.052, 0.030), 20, 6)
        m.ellipsoid("duct", (0.215, s * inner, 0.690), (0.340, 0.012, 0.105), 20, 6)
        m.ellipsoid("leather", (0.170, s * (inner - 0.018), 0.628), (0.330, 0.046, 0.040), 20, 6)
    # Cushion bridge and console between the seats.
    m.box("leather", (0.105, 0, 0.425), (0.440, 0.130, 0.130))
    m.ellipsoid("leather", (0.110, 0, 0.490), (0.235, 0.070, 0.032), 16, 6)
    m.box("interior", (-0.558, 0, 0.759), (0.066, 1.26, 1.014))
    # Dome lamps on either side of the stop button.
    m.ellipsoid("fabric", (0.150, 0, 1.318), (0.130, 0.130, 0.024), 16, 6)
    m.ellipsoid("linen", (0.120, 0, 1.300), (0.022, 0.078, 0.009), 16, 5)


def _panel(m, material, center, whd, r, *, tilt=0, taper=0, yaw=0):
    """A rounded panel facing the occupants, with a recessed rear bevel."""
    x, y, z = center
    w, h, d = whd

    def edge(dx, inset):
        vertices = []
        for i, (sy, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for j in range(4):
                t = tau * (i + j / 3) / 4
                v = sz * (h / 2 - r) + (r - inset) * sin(t)
                u = sy * (w / 2 - r) + (r - inset) * cos(t) + sy * taper * v
                vertices.append((x + dx + tilt * v + yaw * u, y + u, z + v))
        return vertices

    lip = min(0.002, d * 0.25)
    _loft(m, material, [edge(0, lip), edge(lip, 0), edge(d * 0.7, 0), edge(d, r * 0.52)])


def _pad(m, material, center, size, r):
    """A cushion or lid with rounded plan corners and a rolled top edge."""
    x, y, z = center
    length, width, height = size
    rows = []
    for level, inset in ((0, 0), (0.55, 0), (0.86, 0.13), (1, 0.5)):
        row = []
        for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for j in range(5):
                t = tau * (i + j / 4) / 4
                q = r * (1 - inset)
                row.append(
                    (
                        x + sx * (length / 2 - r) + q * cos(t),
                        y + sy * (width / 2 - r) + q * sin(t),
                        z + height * (level - 0.5),
                    )
                )
        rows.append(row)
    _loft(m, material, rows)


def _headliner(m):
    # The header and visors follow the crown of the glass. Recess the central
    # console between the visors and wrap the ends behind the A-pillar garnish.
    def header(section, width, finish):
        rows = []
        for j in range(-8, 9):
            t = j / 8
            rows.append([(x - 0.02 * t * t, width * t, z - 0.032 * t * t) for x, z in section])
        _loft(m, finish, rows)

    header(
        [
            (0.024, 1.342),
            (0.053, 1.369),
            (0.193, 1.345),
            (0.259, 1.315),
            (0.256, 1.291),
            (0.222, 1.286),
            (0.088, 1.319),
        ],
        0.598,
        "fabric",
    )
    header(
        [
            (0.167, 1.347),
            (0.263, 1.329),
            (0.315, 1.318),
            (0.301, 1.291),
            (0.246, 1.283),
            (0.171, 1.299),
        ],
        0.603,
        "duct",
    )
    # Rear crossbar sits just forward of the break between the roof panels.
    header(
        [
            (-0.811, 1.386),
            (-0.787, 1.407),
            (-0.721, 1.41),
            (-0.692, 1.393),
            (-0.727, 1.363),
            (-0.791, 1.362),
        ],
        0.561,
        "fabric",
    )
    m.ellipsoid("fabric", (0.139, 0, 1.309), (0.111, 0.112, 0.042), 16, 6)
    for side in (-1, 1):
        visor = []
        for t in (-1, -0.93, -0.63, 0.63, 0.93, 1):
            y = 0.327 + side * 0.212 * t
            a = 0.072 if abs(t) == 1 else 0.089
            z = 1.286 - 0.09 * y * y
            visor.append(
                [
                    (0.125 + dx, side * y, z + dz - 0.217 * dx)
                    for dx, dz in [
                        (-a, 0),
                        (-a + 0.01, 0.014),
                        (a, 0.015),
                        (a, 0),
                        (a - 0.012, -0.006),
                        (-a + 0.012, -0.006),
                    ]
                ]
            )
        _loft(m, "fabric", visor)
        m.ellipsoid("display", (0.155, side * 0.052, 1.271), (0.017, 0.018, 0.005), 10, 4)


def _mirror(m):
    # Section stations follow the underside of the curved windshield. The
    # camera cover is flush with it at the perimeter, hollow ahead of the optics.
    rows = []
    for x, w, z, depth in [
        (0.155, 0.071, 1.357, 0.056),
        (0.216, 0.099, 1.349, 0.082),
        (0.285, 0.105, 1.333, 0.082),
        (0.333, 0.099, 1.318, 0.073),
        (0.372, 0.088, 1.304, 0.059),
        (0.401, 0.071, 1.294, 0.043),
        (0.436, 0.059, 1.281, 0.025),
        (0.478, 0.051, 1.265, 0.008),
    ]:
        rows.append(
            [
                (x, w * t, z + depth * v)
                for t, v in [
                    (-0.99, -0.11),
                    (-0.91, -0.57),
                    (-0.77, -0.85),
                    (-0.52, -0.97),
                    (0, -1),
                    (0.52, -0.97),
                    (0.77, -0.85),
                    (0.91, -0.57),
                    (0.99, -0.11),
                    (0.94, 0),
                    (-0.94, 0),
                ]
            ]
        )
    # Recess the leading portion so the two optics have a clear view.
    for j in range(4, len(rows)):
        bottom = min(p[2] for p in rows[j])
        rows[j] = [(x, y, bottom + 0.41 * (z - bottom)) for x, y, z in rows[j]]
    _loft(m, "duct", rows)
    for side in (-1, 1):
        y = side * 0.027
        m.tube("trim", [(0.350, y, 1.288), (0.374, y, 1.288)], 0.009, 10)
        m.ellipsoid("optic", (0.374, y, 1.288), (0.003, 0.008, 0.008), 10, 4)
        m.ellipsoid("projector", (0.376, y, 1.288), (0.002, 0.005, 0.005), 10, 4)

    # Neck, friction joint and a frameless mirror with rolled housing.
    m.tube("trim", [(0.286, 0, 1.265), (0.277, 0, 1.247), (0.251, 0, 1.241)], 0.012, 10)
    m.ellipsoid("black", (0.247, 0, 1.240), (0.017, 0.016, 0.016), 10, 5)
    rows = []
    for dx, w, h in [
        (0, 0.103, 0.034),
        (0.004, 0.105, 0.035),
        (0.009, 0.105, 0.035),
        (0.017, 0.10, 0.033),
        (0.026, 0.083, 0.028),
        (0.035, 0.034, 0.017),
        (0.036, 0.019, 0.015),
    ]:
        row = []
        for j in range(24):
            t = tau * j / 24
            v = h * _power(sin(t), 0.43)
            u = (w + 0.104 * v) * _power(cos(t), 0.38)
            row.append((0.208 + dx + 0.123 * u + 0.061 * v, u, 1.244 + v))
        rows.append(row)
    _loft(m, "black", rows)
    _panel(
        m,
        "mirror",
        (0.206, 0, 1.244),
        (0.199, 0.063, 0.003),
        0.014,
        tilt=0.061,
        taper=0.104,
        yaw=0.123,
    )


def _wheel(m):
    # LHD Highland. Flatten the lower rim. Both side spokes meet switch
    # islands, with a split, satin-finished lower spoke below the airbag.
    def at(u, v, d=0):
        return (0.469 + 0.318 * v + d, 0.375 + u, 0.89 + v)

    def rim(t):
        u, v = cos(t), sin(t)
        return at(0.167 * u, 0.165 * max(-0.896, v))

    m.steering(at(0, 0), 0.318)
    m.tube("leather", [rim(tau * i / 48) for i in range(49)], 0.018, 10)
    # Thumb grips flow into the switches. The split lower spoke has a satin lip.
    m.tube(
        "brushed",
        [at(-0.033, -0.139, -0.003), at(0, -0.143, -0.003), at(0.033, -0.139, -0.003)],
        0.006,
        6,
    )
    for s in (-1, 1):
        m.tube(
            "leather", [at(s * 0.139, 0.015), at(s * 0.147, 0.046), at(s * 0.142, 0.071)], 0.018, 10
        )
        m.tube(
            "brushed",
            [
                at(s * 0.048, 0.032, -0.022),
                at(s * 0.119, 0.046, -0.021),
                at(s * 0.147, 0.047, -0.014),
            ],
            0.0022,
            6,
        )
        m.tube(
            "trim",
            [at(s * 0.06, 0.009), at(s * 0.12, 0.019), at(s * 0.163, 0.024)],
            0.025,
        )
        m.tube(
            "silver",
            [at(s * 0.048, -0.039), at(s * 0.036, -0.105), at(s * 0.019, -0.142)],
            0.009,
        )
        _panel(
            m,
            "black",
            at(s * 0.106, 0.018, -0.027),
            (0.065, 0.044, 0.019),
            0.012,
            tilt=0.318,
        )
        m.ellipsoid("fabric", at(s * 0.107, 0.018, -0.03), (0.0075, 0.008, 0.01), 10, 5)
        for u in (0.085, 0.129):
            m.tube("linen", [at(s * u, 0.019, -0.028), at(s * u, 0.021, -0.028)], 0.0015, 5)
    _panel(
        m,
        "leather",
        at(0, -0.005, -0.044),
        (0.136, 0.127, 0.071),
        0.033,
        taper=0.174,
        tilt=0.318,
    )
    _panel(
        m,
        "seats",
        at(0, 0, -0.047),
        (0.094, 0.087, 0.008),
        0.021,
        taper=0.135,
        tilt=0.318,
    )

    m.node = "Body"
    m.tube("interior", [at(0, 0, 0.01), (0.716, 0.375, 0.818)], 0.054, 12)


def _dash(m):
    # Bowed upper roll, woven trim and continuous slim air outlet.
    def fascia(material, section):
        rows = []
        for j in range(-8, 9):
            t = j / 8
            rows.append([(x - 0.055 * t * t, 0.729 * t, z - 0.022 * t * t) for x, z in section])
        _loft(m, material, rows)

    fascia(
        "interior",
        [
            (0.663, 0.642),
            (0.663, 0.878),
            (0.686, 0.929),
            (0.702, 0.940),
            (0.738, 0.948),
            (0.841, 0.948),
            (0.876, 0.943),
            (1.098, 0.906),
            (1.098, 0.642),
        ],
    )
    # The matte speaker grille spans the base of the screen. The demister
    # and cowl bend forward at the centre to meet the lower glass seal.
    cowl = []
    slot = []
    for i in range(-10, 11):
        t = i / 10
        y = 0.720 * t
        edge = 1.228 - 0.176 * t * t
        z = 0.921 - 0.004 * t * t
        start = 0.867 - 0.055 * t * t
        high = 0.949 - 0.022 * t * t
        cowl.append(
            [
                (start - 0.020, y, high - 0.005),
                (start, y, high),
                (edge - 0.048, y, z + 0.006),
                (edge, y, z),
                (edge, y, 0.88 - 0.008 * t * t),
            ]
        )
        slot.append(
            [
                (start + q * (edge - 0.048 - start), y, high + q * (z + 0.006 - high) + d)
                for q, d in ((0.55, 0.0008), (0.565, 0.002), (0.708, 0.002), (0.72, 0.0008))
            ]
        )
    for material, rows in [("interior", cowl), ("duct", slot)]:
        n = len(rows[0])
        m.mesh(
            material,
            [p for row in rows for p in row],
            [(a, a + 1, a + n + 1, a + n) for a in range(n * (len(rows) - 1)) if (a + 1) % n],
        )
    fascia("fabric", [(0.642, 0.874), (0.668, 0.924), (0.755, 0.927), (0.755, 0.874)])
    fascia("black", [(0.637, 0.845), (0.644, 0.877), (0.696, 0.877), (0.696, 0.845)])
    fascia("leather", [(0.639, 0.813), (0.637, 0.844), (0.695, 0.851), (0.695, 0.784)])
    m.tube(
        "carrier",
        [
            (0.79 - 0.055 * (i / 8) ** 2, 0.729 * i / 8, 0.9465 - 0.022 * (i / 8) ** 2)
            for i in range(-8, 9)
        ],
        0.003,
        6,
    )
    m.box("interior", (0.871, 0, 0.472), (0.087, 1.409, 0.422))
    # Screen is mounted proud of the vent, with the top edge visible
    # above the dashboard in the head-on view.
    m.box("trim", (0.614, 0, 0.891), (0.082, 0.091, 0.055))
    _panel(m, "carrier", (0.570, 0, 0.901), (0.347, 0.220, 0.018), 0.012, tilt=0.108)
    _panel(m, "interior", (0.583, 0, 0.901), (0.334, 0.204, 0.008), 0.011, tilt=0.108)
    _panel(m, "display", (0.568, 0, 0.901), (0.340, 0.213, 0.003), 0.009, tilt=0.108)
    # The cup holders sit in a gap between the armrest bin and the phone tray.
    for front, aft, top in ((0.4655, 0.24, 0.582), (0.24, 0.11, 0.5), (0.11, -0.2855, 0.582)):
        m.box("trim", ((front + aft) / 2, 0, (top + 0.338) / 2), (front - aft, 0.235, top - 0.338))
    for s in (-1, 1):
        m.box("trim", (0.175, s * 0.1165, 0.54), (0.13, 0.002, 0.084))
    _pad(m, "leather", (-0.063, 0, 0.605), (0.319, 0.229, 0.06), 0.03)
    _pad(m, "fabric", (0.351, 0, 0.588), (0.19, 0.216, 0.016), 0.012)
    m.box("brushed", (0.25, 0, 0.588), (0.012, 0.216, 0.014))
    for y in (-0.05875, 0.05875):
        angles = [i * tau / 24 for i in range(24)]
        ring = [(0.175 + 0.045 * cos(a), y + 0.045 * sin(a)) for a in angles]
        edge = []
        for a in angles:
            reach = min(0.065 / max(abs(cos(a)), 1e-9), 0.05875 / max(abs(sin(a)), 1e-9))
            edge.append((0.175 + reach * cos(a), y + reach * sin(a)))
        lid = [(*p, 0.582) for p in [*edge, *ring]]
        m.mesh("trim", lid, [(i, (i + 1) % 24, 24 + (i + 1) % 24, 24 + i) for i in range(24)])
        well = [(*p, z) for z in (0.582, 0.502) for p in ring]
        m.mesh("duct", well, [(i, (i + 1) % 24, 24 + (i + 1) % 24, 24 + i) for i in range(24)])
        m.mesh("duct", well[24:], [tuple(range(24))])
        m.tube("brushed", [(*p, 0.5825) for p in [*ring, ring[0]]], 0.0022, 4)
    _panel(m, "trim", (0.444, 0, 0.689), (0.242, 0.233, 0.057), 0.016, tilt=0.36)
    _panel(m, "rubber", (0.441, 0, 0.689), (0.211, 0.202, 0.012), 0.012, tilt=0.36)


def _sides(m, s):
    # The A pillar flares down towards the cowl. The B pillar tapers and
    # leans backwards with the door frame. Keep the trim inside the rails.
    def pillar(material, sections):
        rows = []
        for x, y, z, rx, ry in sections:
            rows.append(
                [
                    (
                        x + rx * _power(cos(tau * j / 12), 0.68),
                        s * y + ry * _power(sin(tau * j / 12), 0.68),
                        z,
                    )
                    for j in range(12)
                ]
            )
        _loft(m, material, rows)

    # Cant rail into A pillar. Each station gives X, inner Y, outer Y,
    # upper Z and section depth. Keep the lip just under the windshield
    # instead of leaving an open gap above the light-coloured trim.
    rail = [
        (-1.506, 0.472, 0.601, 1.225, 0.093),
        (-1.330, 0.485, 0.602, 1.274, 0.092),
        (-1.154, 0.494, 0.601, 1.327, 0.100),
        (-0.935, 0.508, 0.603, 1.363, 0.093),
        (-0.724, 0.509, 0.613, 1.387, 0.089),
        (-0.417, 0.514, 0.618, 1.398, 0.086),
        (-0.173, 0.522, 0.631, 1.388, 0.085),
        (0.041, 0.536, 0.644, 1.360, 0.083),
        (0.185, 0.539, 0.654, 1.323, 0.091),
        (0.342, 0.551, 0.672, 1.267, 0.096),
        (0.512, 0.571, 0.692, 1.200, 0.102),
        (0.686, 0.594, 0.726, 1.121, 0.109),
        (0.835, 0.614, 0.753, 1.047, 0.112),
        (0.931, 0.619, 0.757, 0.998, 0.113),
        (1.049, 0.642, 0.750, 0.937, 0.108),
    ]
    rows = []
    for x, low, high, z, depth in rail:
        rows.append(
            [
                (x, s * (low + (high - low) * u), z - depth * v)
                for u, v in [
                    (0.017, 0.336),
                    (0, 0.539),
                    (0.04, 0.776),
                    (0.215, 0.972),
                    (0.428, 1),
                    (0.822, 0.806),
                    (1, 0.588),
                    (0.954, 0.361),
                    (0.689, 0.117),
                    (0.386, 0.022),
                    (0.112, 0.082),
                ]
            ]
        )
    _loft(m, "interior", [row[::s] for row in rows])
    # Rounded inner face, leaving visible black seals on both sides.
    trim = []
    for x, low, high, z, depth in rail[7:]:
        trim.append(
            [
                (x, s * (low + (high - low) * u), z - depth * v)
                for u, v in [
                    (0.16, 0.055),
                    (0.035, 0.16),
                    (0.005, 0.302),
                    (-0.011, 0.541),
                    (0.028, 0.792),
                    (0.21, 0.994),
                    (0.348, 1.012),
                    (0.438, 0.978),
                ]
            ][::s]
        )
    _loft(m, "linen", trim)
    # Lower triangles close against the dashboard speaker housings.
    pillar(
        "trim",
        [
            (0.922, 0.702, 0.86, 0.098, 0.054),
            (0.922, 0.699, 0.917, 0.105, 0.053),
            (0.897, 0.694, 0.95, 0.084, 0.049),
            (0.870, 0.695, 0.975, 0.053, 0.036),
        ],
    )
    pillar(
        "linen",
        [
            (-0.218, 0.729, 0.887, 0.084, 0.036),
            (-0.234, 0.718, 0.966, 0.073, 0.036),
            (-0.287, 0.668, 1.146, 0.061, 0.034),
            (-0.327, 0.591, 1.33, 0.063, 0.033),
        ],
    )
    # Recessed upper anchors and webbing on the forward face of the pillar.
    m.ellipsoid("trim", (-0.289, s * 0.591, 1.247), (0.04, 0.023, 0.026), 10, 4)
    _loft(
        m,
        "interior",
        [
            [
                (x + u, s * y + v, z)
                for u, v in (
                    (-0.023, -0.002),
                    (0.023, -0.002),
                    (0.023, 0.002),
                    (-0.023, 0.002),
                )
            ]
            for x, y, z in (
                (-0.162, 0.64, 0.364),
                (-0.258, 0.63, 1.014),
                (-0.289, 0.573, 1.25),
            )
        ],
    )
    pillar(
        "fabric",
        [
            (-1.185, 0.65, 0.985, 0.088, 0.045),
            (-1.2, 0.605, 1.138, 0.084, 0.036),
            (-1.212, 0.553, 1.25, 0.08, 0.034),
        ],
    )
    # The upper edge follows the beltline. The rear door clears the wheel arch.
    edges = [
        (-1.24, 1.021),
        (-0.89, 0.989),
        (-0.298, 0.951),
        (0.134, 0.924),
        (0.681, 0.91),
        (0.918, 0.898),
    ]
    section = [
        (0.693, -0.581),
        (0.747, -0.581),
        (0.747, -0.019),
        (0.733, 0),
        (0.699, 0),
        (0.673, -0.024),
        (0.673, -0.063),
    ]
    _loft(
        m,
        "interior",
        [
            [(x, s * y, max(z + d, 0.761) if x < -1.0 else z + d) for y, d in section[::s]]
            for x, z in edges
        ],
    )
    m.tube("silver", [(x, s * 0.673, z - 0.025) for x, z in edges], 0.0025, 6)
    m.tube("fabric", [(x, s * 0.689, z - 0.058) for x, z in edges], 0.024)
    for x, z in (edges[2], edges[4]):
        m.tube(
            "leather",
            [
                (x - 0.654, s * 0.652, z - 0.205),
                (x - 0.317, s * 0.638, z - 0.205),
                (x - 0.242, s * 0.634, z - 0.174),
                (x - 0.138, s * 0.668, z - 0.072),
            ],
            0.022,
        )


def _bench(m):
    # Raked bench with padded shoulders, inset central armrest and a lower
    # central restraint. Follow the aft sweep of the glass along the shelf.
    m.ellipsoid("seats", (-0.906, 0, 0.497), (0.298, 0.605, 0.091), 20, 6)
    for side in (-1, 1):
        back = []
        for x, z, depth, width in [
            (-1.021, 0.516, 0.082, 0.216),
            (-1.079, 0.698, 0.088, 0.227),
            (-1.180, 0.919, 0.085, 0.213),
            (-1.229, 1.030, 0.071, 0.193),
            (-1.244, 1.066, 0.059, 0.173),
            (-1.250, 1.078, 0.026, 0.149),
        ]:
            back.append(
                [
                    (
                        x + depth * _power(cos(i * tau / 16), 0.53),
                        side * 0.389 + width * _power(sin(i * tau / 16), 0.56),
                        z,
                    )
                    for i in range(16)
                ]
            )
        _loft(m, "seats", back)
        # The same arched insert as the front seats.
        arch = [(0.2, 0.95), (1.1, 0.95), (1.6, 1.4), (2.0, 1.1), (2.3, 0.6)]
        _seam(m, back, [*arch, *((row, -i) for row, i in arch[::-1])])
        _seam(m, back, [(1.15, i) for i in (-0.95, 0, 0.95)])
        m.tube(
            "interior",
            [
                (-1.244, side * 0.532, 1.061),
                (-1.202, side * 0.520, 1.024),
                (-1.089, side * 0.506, 0.762),
            ],
            0.012,
            6,
        )
    _panel(m, "leather", (-1.217, 0, 0.812), (0.396, 0.532, 0.126), 0.045, tilt=-0.398)
    _panel(m, "seats", (-1.081, 0, 0.819), (0.283, 0.408, 0.027), 0.031, tilt=-0.398)
    shelf = []
    for j in range(-9, 10):
        t = j / 9
        aft = -1.943 + 0.420 * t**4
        shelf.append(
            [
                (x, t * 0.601, z)
                for x, z in [
                    (aft, 1.027),
                    (aft, 1.107),
                    (aft + 0.026, 1.119),
                    (-1.349, 1.071),
                    (-1.272, 1.057),
                    (-1.194, 1.004),
                    (-1.208, 0.928),
                    (aft + 0.105, 0.961),
                ]
            ]
        )
    _loft(m, "interior", shelf)
    for y in (-0.352, 0, 0.352):
        width = 0.111 if y else 0.1
        top = 1.262 if y else 1.2
        shape = [
            (1.039, 0.058, 0.77),
            (1.068, 0.070, 0.96),
            (1.093, 0.070, 1),
            (top - 0.07, 0.069, 0.96),
            (top - 0.032, 0.06, 0.86),
            (top - 0.01, 0.043, 0.66),
            (top, 0.018, 0.34),
        ]
        head = [
            [
                (
                    -1.237 - 0.185 * (z - 1.039) + depth * _power(cos(i * tau / 16), 0.52),
                    y + width * f * _power(sin(i * tau / 16), 0.55),
                    z,
                )
                for i in range(16)
            ]
            for z, depth, f in shape
        ]
        _loft(m, "seats", head)
    # Recess the unlit stop lamp into the lower backlight garnish. Sweep
    # both outer corners forward under the radiused lower edge of the glass.
    surround = []
    for i in range(-9, 10):
        t = i / 9
        x = -1.926 + 0.38 * t**4
        z = 1.141 + 0.101 * t**4 - 0.033 * t * t
        surround.append(
            [
                (x + dx, t * 0.532, z + dz)
                for dx, dz in [
                    (0.0, -0.04),
                    (0.0, 0),
                    (0.075, 0.024),
                    (0.104, 0.017),
                    (0.154, -0.052),
                ]
            ]
        )
    _loft(m, "duct", surround)
    _panel(m, "black", (-1.940, 0, 1.132), (0.363, 0.027, 0.104), 0.011, tilt=0.24)
    _panel(m, "marker", (-1.941, 0, 1.133), (0.294, 0.011, 0.006), 0.004, tilt=0.24)


def build(m, *, cab=False):
    if cab:
        m.box("interior", (0, 0, 0.268), (1.6, 1.4, 0.075))
        _cybercab(m)
        return
    m.box("interior", (0.05, 0, 0.268), (2.1, 1.4, 0.075))
    for s in (-1, 1):
        _seat(m, -0.121, s * 0.363, 0.458, 1, "seats")
        _sides(m, s)
    _bench(m)
    _headliner(m)
    _mirror(m)
    _wheel(m)
    _dash(m)
