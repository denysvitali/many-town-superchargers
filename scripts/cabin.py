"""Vehicle interiors visible through the glazing, in body coordinates (+X forward)."""

from math import copysign, cos, sin, tau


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


def _seat(m, x, y, bottom, scale, finish):
    # Sections along the inclined backrest. Roll in at the shoulders, then
    # narrow to the integrated headrest. The seat faces +X.
    def ring(z, half_depth, half_width, recline, bolster=0):
        def contour(t):
            u, v = cos(t), sin(t)
            dx = half_depth * _power(u, 0.56)
            dx += bolster * v * v * max(0, u)
            return (
                x + scale * (dx - recline),
                y + scale * half_width * _power(v, 0.63),
                bottom + z * scale,
            )

        return [contour(i * tau / 24) for i in range(24)]

    back = [
        ring(0.012, 0.067, 0.21, 0),
        ring(0.125, 0.087, 0.22, 0.019, 0.095),
        ring(0.27, 0.076, 0.227, 0.061, 0.122),
        ring(0.392, 0.069, 0.217, 0.106, 0.062),
        ring(0.478, 0.066, 0.208, 0.128, 0.022),
        ring(0.519, 0.061, 0.19, 0.14),
        ring(0.549, 0.056, 0.163, 0.149),
        ring(0.559, 0.046, 0.107, 0.153),
    ]
    head = [
        ring(0.525, 0.052, 0.086, 0.121),
        ring(0.553, 0.071, 0.113, 0.13),
        ring(0.603, 0.07, 0.122, 0.145),
        ring(0.718, 0.061, 0.104, 0.165),
        ring(0.758, 0.055, 0.09, 0.17),
        ring(0.782, 0.033, 0.07, 0.171),
        ring(0.789, 0.008, 0.04, 0.17),
    ]
    for rows in (back, head):
        _loft(m, finish, rows)
        # Seams run up both sides of the central upholstery insert.
        for j in (-3, 3):
            m.tube("trim", [row[j] for row in rows[1:-1]], 0.0014, 5)
    m.tube("trim", back[2][-3:] + back[2][:4], 0.0016, 5)
    for s in (-1, 1):
        m.ellipsoid(
            finish,
            (x + 0.203, y + s * 0.179 * scale, bottom + 0.035),
            (0.251, 0.056, 0.069),
            12,
            5,
        )
    m.box("interior", (x + 0.198, y, bottom - 0.088), (0.421, 0.407 * scale, 0.14))
    m.ellipsoid(finish, (x + 0.232, y, bottom), (0.279, 0.24 * scale, 0.084), 16, 6)


def _cybercab(m):
    # The two-seater has a full-width bulkhead and no driver controls.
    for s in (-1, 1):
        _seat(m, -0.118, s * 0.351, 0.435, 0.964, "fabric")
        m.box("interior", (0.065, s * 0.718, 0.599), (1.73, 0.072, 0.532))
        m.tube(
            "fabric",
            [(0.065 + 1.73 * t, s * 0.68, 0.835) for t in [-0.5, 0, 0.5]],
            0.029,
        )
        m.tube(
            "silver",
            [(0.065 + 1.73 * t, s * 0.66, 0.824) for t in [-0.5, 0, 0.5]],
            0.003,
        )
    m.box("interior", (-0.558, 0, 0.759), (0.066, 1.26, 1.014))
    x = 0.814
    m.box("interior", (x, 0, 0.742), (0.338, 1.429, 0.209))
    m.ellipsoid("fabric", (x, 0, 0.838), (0.17, 0.714, 0.038), 28, 8)
    m.box("linen", (x - 0.18, 0, 0.786), (0.05, 1.417, 0.054))
    m.box("black", (x - 0.204, 0, 0.809), (0.024, 1.42, 0.015))
    m.box("trim", (x - 0.263, 0, 0.816), (0.021, 0.424, 0.216))
    m.box("display", (x - 0.275, 0, 0.816), (0.004, 0.41, 0.20))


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


def _headliner(m):
    # The thin headlining dips towards each cant rail and wraps over the
    # leading edge of the panoramic roof, behind the camera mount.
    _loft(
        m,
        "fabric",
        [
            [
                (x, 0.59 * t, z - 0.034 * t * t)
                for x, z in (
                    (0.051, 1.327),
                    (0.089, 1.359),
                    (0.205, 1.327),
                    (0.241, 1.298),
                    (0.203, 1.279),
                    (0.089, 1.298),
                )
            ]
            for t in [j / 7 for j in range(-7, 8)]
        ],
    )
    m.box("trim", (0.159, 0, 1.298), (0.124, 0.175, 0.057))
    for s in (-1, 1):
        m.ellipsoid("linen", (0.133, s * 0.325, 1.283), (0.09, 0.212, 0.015), 16, 6)
        m.ellipsoid("display", (0.171, s * 0.052, 1.271), (0.013, 0.014, 0.004), 10, 4)


def _mirror(m):
    # Staggered section depths keep the camera pod under the raked screen.
    _loft(
        m,
        "black",
        [
            [(x, -w * 0.85, z - 0.031), (x, w * 0.85, z - 0.031), (x, w, z), (x, -w, z)]
            for x, w, z in (
                (0.188, 0.106, 1.326),
                (0.288, 0.094, 1.306),
                (0.384, 0.076, 1.271),
                (0.433, 0.061, 1.254),
            )
        ],
    )
    m.tube("trim", [(0.382, 0, 1.25), (0.346, 0, 1.244)], 0.013)
    _panel(m, "trim", (0.333, 0, 1.247), (0.199, 0.064, 0.021), 0.014, taper=0.11, yaw=0.12)
    _panel(
        m,
        "chrome",
        (0.331, 0, 1.247),
        (0.191, 0.056, 0.003),
        0.011,
        taper=0.11,
        yaw=0.12,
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
    for s in (-1, 1):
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
            (0.697, 0.932),
            (0.734, 0.946),
            (0.881, 0.946),
            (1.098, 0.906),
            (1.098, 0.642),
        ],
    )
    fascia("linen", [(0.642, 0.874), (0.668, 0.924), (0.755, 0.927), (0.755, 0.874)])
    fascia("black", [(0.637, 0.845), (0.644, 0.877), (0.696, 0.877), (0.696, 0.845)])
    fascia("fabric", [(0.639, 0.813), (0.637, 0.844), (0.695, 0.851), (0.695, 0.784)])
    m.tube(
        "silver",
        [
            (0.666 - 0.055 * (i / 8) ** 2, 0.729 * i / 8, 0.925 - 0.022 * (i / 8) ** 2)
            for i in range(-8, 9)
        ],
        0.0025,
        6,
    )
    m.box("interior", (0.871, 0, 0.472), (0.087, 1.409, 0.422))
    # Screen is mounted proud of the vent, with the top edge visible
    # above the dashboard in the head-on view.
    m.box("trim", (0.614, 0, 0.891), (0.082, 0.091, 0.055))
    _panel(m, "fabric", (0.570, 0, 0.901), (0.347, 0.220, 0.023), 0.012, tilt=0.108)
    _panel(m, "display", (0.568, 0, 0.901), (0.340, 0.213, 0.003), 0.009, tilt=0.108)
    m.box("trim", (0.09, 0, 0.46), (0.751, 0.235, 0.244))
    m.box("leather", (-0.063, 0, 0.59), (0.319, 0.235, 0.055))
    m.box("fabric", (0.278, 0, 0.585), (0.35, 0.224, 0.016))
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

    # The pale inner trim is inset from a dark outer windscreen seal.
    post = [
        (0.945, 0.637, 0.889, 0.092, 0.036),
        (0.674, 0.597, 1.034, 0.083, 0.032),
        (0.395, 0.567, 1.158, 0.076, 0.027),
        (0.207, 0.545, 1.227, 0.083, 0.025),
        (0.046, 0.525, 1.286, 0.103, 0.024),
    ]
    pillar("linen", post)
    pillar("interior", [(x, y + 1.55 * ry, z, rx, 1.22 * ry) for x, y, z, rx, ry in post])
    pillar(
        "fabric",
        [
            (-0.202, 0.729, 0.887, 0.084, 0.036),
            (-0.218, 0.718, 0.966, 0.073, 0.036),
            (-0.271, 0.668, 1.146, 0.061, 0.034),
            (-0.311, 0.591, 1.33, 0.063, 0.033),
        ],
    )
    m.tube(
        "fabric",
        [
            (x, s * y, z)
            for x, y, z in (
                (0.143, 0.558, 1.277),
                (-0.05, 0.561, 1.322),
                (-0.38, 0.557, 1.343),
                (-0.63, 0.554, 1.338),
                (-0.94, 0.549, 1.307),
                (-1.22, 0.538, 1.248),
                (-1.347, 0.535, 1.201),
            )
        ],
        0.035,
        10,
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
            (-1.394, 0.638, 1.006, 0.072, 0.05),
            (-1.418, 0.594, 1.138, 0.084, 0.039),
            (-1.312, 0.549, 1.219, 0.073, 0.036),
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
    # Broad rear seat, parcel shelf and lower centre restraint.
    m.ellipsoid("seats", (-0.906, 0, 0.497), (0.298, 0.605, 0.091), 20, 6)
    _panel(m, "seats", (-1.249, 0, 0.825), (1.21, 0.604, 0.129), 0.109, tilt=-0.269)
    m.box("interior", (-1.439, 0, 1.098), (0.376, 1.149, 0.058))
    for y in (-0.391, 0, 0.391):
        z = 1.14 if y else 1.126
        w = 0.235 if y else 0.189
        _panel(
            m,
            "seats",
            (-1.313, y, z),
            (w, 0.176, 0.112),
            0.059,
            tilt=-0.168,
            taper=-0.111,
        )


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
