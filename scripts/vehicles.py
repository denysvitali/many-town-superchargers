"""Build standalone metre-scale GLBs with fsdviz wheel mounts. No external assets."""

import json
import struct
from math import cos, sin, sqrt, tau
from pathlib import Path

# sRGB, metallic, roughness. The native viewer restyles materials named
# paint/glass, so retain explicit finishes under neutral material names.
FINISH = {
    "glass": ("16242e", 0.36, 0.115),
    "trim": ("222327", 0.32, 0.33),
    "rubber": ("27272a", 0, 0.75),
    "chrome": ("e4e6e9", 0.9, 0.18),
    "silver": ("b9bec5", 0.72, 0.28),
    "black": ("111115", 0.12, 0.32),
    "interior": ("222429", 0, 0.72),
    "plate": ("e6ebee", 0, 0.4),
    "headlight": ("f1faff", 0.12, 0.16),
    "red": ("a50914", 0.34, 0.21),
    "tail": ("ff2420", 0.14, 0.2),
    "amber": ("ff9516", 0.22, 0.22),
    "model3": ("565b62", 0.53, 0.265),
    "cybercab": ("efc078", 0.59, 0.29),
}


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def cross(a, b):
    x, y, z = a
    i, j, k = b
    return y * k - z * j, z * i - x * k, x * j - y * i


def unit(v):
    length = sqrt(sum(t * t for t in v))
    return tuple(t / length for t in v) if length else (0, 0, 1)


def scene(p):
    x, y, z = p
    return -y, z, -x


def strips(n, rows):
    for i in range(rows - 1):
        for j in range(n):
            a = i * n + j
            b = i * n + (j + 1) % n
            yield a, b, b + n, a + n


class Model:
    def __init__(self, style):
        self.style = style
        self.nodes = {"Body": ((0, 0, 0), {})}
        self.node = "Body"

    def mesh(self, material, vertices, faces):
        center, parts = self.nodes[self.node]
        pos, norm, idx = parts.setdefault(material, ([], [], []))
        vertices = list(vertices)
        base = len(pos)
        normals = [[0.0, 0.0, 0.0] for p in vertices]
        for f in faces:
            for k in range(2, len(f)):
                a, b, c = f[0], f[k - 1], f[k]
                n = cross(sub(vertices[b], vertices[a]), sub(vertices[c], vertices[a]))
                if sum(v * v for v in n) < 1e-24:
                    continue
                for j in (a, b, c):
                    idx.append(base + j)
                    for axis in range(3):
                        normals[j][axis] += n[axis]
        pos.extend(scene(sub(p, center)) for p in vertices)
        norm.extend(scene(unit(n)) for n in normals)

    def tube(self, material, points, radius, sides=8):
        points = list(points)
        vs = []
        ref = None
        for i, p in enumerate(points):
            d = unit(sub(points[min(i + 1, len(points) - 1)], points[max(0, i - 1)]))
            if ref is None:
                ref = (0, 0, 1) if abs(d[2]) < 0.9 else (0, 1, 0)
            u = unit(cross(ref, d))
            ref = cross(d, u)
            for j in range(sides):
                a = tau * j / sides
                vs.append(
                    tuple(
                        x + radius * (cos(a) * y + sin(a) * z)
                        for x, y, z in zip(p, u, ref)
                    )
                )
        self.mesh(material, vs, strips(sides, len(points)))

    def box(self, material, center, size):
        corners = [
            tuple(
                c + w * (0.5 if i & (1 << j) else -0.5)
                for j, (c, w) in enumerate(zip(center, size))
            )
            for i in range(8)
        ]
        for f in [
            (0, 2, 3, 1),
            (4, 5, 7, 6),
            (0, 1, 5, 4),
            (2, 6, 7, 3),
            (0, 4, 6, 2),
            (1, 3, 7, 5),
        ]:
            self.mesh(material, [corners[i] for i in f], [(0, 1, 2, 3)])

    def ellipsoid(self, material, center, radii, segments=24, rings=12):
        vs = []
        for i in range(rings + 1):
            lat = tau * (i / rings - 0.5) / 2
            for j in range(segments):
                a = tau * j / segments
                axis = (cos(lat) * cos(a), cos(lat) * sin(a), sin(lat))
                vs.append(tuple(c + r * v for c, r, v in zip(center, radii, axis)))
        self.mesh(material, vs, strips(segments, rings + 1))

    def wheel(self, center, radius, width, style):
        x, y, z = center
        side = 1 if y > 0 else -1
        name = "Wheel_" + ("L" if side > 0 else "R") + ("F" if x > 0 else "R")
        if name in self.nodes:
            raise ValueError(name)
        self.node = name
        self.nodes[name] = (center, {})

        def point(a, r, h):
            return (
                x + radius * r * cos(a),
                y + side * width * 0.5 * h,
                z - side * radius * r * sin(a),
            )

        def lathe(mat, profile, n=64):
            self.mesh(
                mat,
                [point(tau * j / n, r, h) for r, h in profile for j in range(n)],
                strips(n, len(profile)),
            )

        # Profile runs inside to outside across the tread, inward on face.
        tire = [(0.0, -0.89), (0.8, -0.89), (0.94, -0.92), (0.99, -0.81), (1, -0.72)]
        for h in (-0.51, -0.17, 0.17, 0.51):
            tire.extend(
                [(1, h - 0.03), (0.981, h - 0.02), (0.981, h + 0.02), (1, h + 0.03)]
            )
        tire.extend(
            [
                (1, 0.72),
                (0.99, 0.81),
                (0.95, 0.94),
                (0.87, 1),
                (0.78, 1),
                (0.73, 0.96),
                (0.71, 0.89),
                (0.69, 0.81),
            ]
        )
        lathe("rubber", tire)
        if style == "cybercab":
            lathe("black", [(0.92, 0.96), (0.92, 1.024), (0.0, 1.024)])
            lathe(
                "paint",
                [
                    (0.894, 1.024),
                    (0.891, 1.057),
                    (0.87, 1.074),
                    (0.73, 1.08),
                    (0.54, 1.126),
                    (0.18, 1.151),
                    (0, 1.155),
                ],
            )
        else:
            lathe(
                "trim",
                [
                    (0.72, 0.81),
                    (0.71, 0.96),
                    (0.68, 0.98),
                    (0.66, 0.92),
                    (0.64, 0.51),
                    (0, 0.51),
                ],
            )
            lathe("silver", [(0.71, 0.958), (0.7, 0.983), (0.685, 0.983)])
            lathe("black", [(0.63, 0.54), (0.61, 0.59), (0, 0.59)])
            for i in range(10):
                a = i * tau / 10
                for mat, offset, depth in [
                    ("trim", 0, 0.945),
                    ("silver", 0.045, 0.988),
                ]:
                    sections = [
                        (0.14, -0.19, 0.2, 0.96),
                        (0.32, -0.125, 0.08, 1.013),
                        (0.6, -0.01, 0.18, 1),
                        (0.69, 0.0, 0.2, 0.973),
                    ]
                    vs = []
                    for r, lo, hi, h in sections:
                        for t in [lo - offset, (lo + hi) * 0.5, hi + offset]:
                            vs.append(
                                point(
                                    a + t,
                                    r,
                                    h * depth - (0.04 if t == hi + offset else 0),
                                )
                            )
                    self.mesh(
                        mat, vs, [(j, j + 3, j + 4, j + 1) for j in (0, 1, 3, 4, 6, 7)]
                    )
            lathe("trim", [(0.17, 0.92), (0.151, 1.006), (0.115, 1.017), (0, 1.02)], 32)
            lathe("silver", [(0.089, 1.02), (0.085, 1.029), (0.076, 1.029)], 32)
        self.node = "Body"

    def glb(self):
        data = bytearray()
        views = []
        access = []
        nodes = []
        meshes = []
        materials = []
        names = []

        def stream(values, indices=False):
            n = len(values)
            if not n:
                raise ValueError("empty primitive")
            length = len(data)
            if indices:
                data.extend(struct.pack(f"<{n}I", *values))
            else:
                data.extend(b"".join(struct.pack("<3f", *p) for p in values))
            acc = {
                "bufferView": len(views),
                "componentType": 5125 if indices else 5126,
                "count": n,
                "type": "SCALAR" if indices else "VEC3",
            }
            if not indices:
                acc.update(
                    min=list(map(min, zip(*values))), max=list(map(max, zip(*values)))
                )
            views.append(
                {"buffer": 0, "byteOffset": length, "byteLength": len(data) - length}
            )
            access.append(acc)
            return len(access) - 1

        for node, (center, parts) in self.nodes.items():
            nodes.append(
                {"name": node, "mesh": len(meshes), "translation": scene(center)}
            )
            primitives = []
            for mat, (pos, norm, idx) in parts.items():
                if not idx:
                    continue
                if mat not in names:
                    names.append(mat)
                    color, metal, rough = FINISH[self.style if mat == "paint" else mat]
                    rgb = [(c / 255) ** 2.2 for c in bytes.fromhex(color)]
                    pbr = {
                        "baseColorFactor": rgb + [1],
                        "roughnessFactor": rough,
                        "metallicFactor": metal,
                    }
                    name = {
                        "glass": "Canopy",
                        "paint": self.style,
                        "headlight": "DRL strip",
                    }.get(mat, mat)
                    materials.append(
                        {"name": name, "doubleSided": True, "pbrMetallicRoughness": pbr}
                    )
                primitives.append(
                    {
                        "attributes": {"POSITION": stream(pos), "NORMAL": stream(norm)},
                        "indices": stream(idx, True),
                        "material": names.index(mat),
                    }
                )
            meshes.append({"primitives": primitives})
        doc = {
            "asset": {"version": "2.0"},
            "scene": 0,
            "scenes": [{"nodes": list(range(len(nodes)))}],
            "nodes": nodes,
            "meshes": meshes,
            "materials": materials,
            "buffers": [{"byteLength": len(data)}],
            "bufferViews": views,
            "accessors": access,
        }
        raw = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode()
        raw += b" " * (-len(raw) % 4)
        return (
            struct.pack(
                "<4sIII4s", b"glTF", 2, 28 + len(raw) + len(data), len(raw), b"JSON"
            )
            + raw
            + struct.pack("<I4s", len(data), b"BIN\0")
            + data
        )


if __name__ == "__main__":
    import cybercab
    import model3

    dest = Path("out/vehicles")
    dest.mkdir(parents=True, exist_ok=True)
    for module in (model3, cybercab):
        model = Model(module.__name__)
        module.build(model)
        (dest / (model.style + ".glb")).write_bytes(model.glb())
