"""Build standalone metre-scale GLBs with fsdviz wheel mounts. No external assets."""

import argparse
import hashlib
import json
import struct
from math import cos, sin, sqrt, tau
from pathlib import Path
from tempfile import TemporaryDirectory

import nova

# sRGB, metallic, roughness. The native viewer restyles materials named
# paint/glass, so retain explicit finishes under neutral material names.
FINISH = {
    "glass": ("16242e", 0.36, 0.115),
    "duct": ("0c0e11", 0.02, 0.66),
    "trim": ("222327", 0.32, 0.33),
    "cladding": ("222428", 0, 0.5),
    "rubber": ("27272a", 0, 0.75),
    "compound": ("27282a", 0, 0.69),
    "chrome": ("cbd0d3", 0.95, 0.155),
    "badge": ("3a3d42", 0.90, 0.265),
    "bezel": ("15181c", 0.44, 0.215),
    "marker": ("8e0812", 0.23, 0.18),
    "silver": ("b9bec5", 0.85, 0.235),
    "alloy": ("d3d4d5", 0.9, 0.27),
    "lens": ("1b2d34", 0.07, 0.06),
    "prism": ("c62620", 0.32, 0.19),
    "lightpipe": ("ff760a", 0.12, 0.18),
    "ember": ("ff1f08", 0.12, 0.18),
    "flame": ("ff5008", 0.12, 0.18),
    "blaze": ("ff8014", 0.12, 0.18),
    "core": ("ffac30", 0.12, 0.18),
    "tint": ("2b070b", 0.1, 0.14),
    "smoke": ("7d6163", 0.3, 0.3),
    "brushed": ("8e9194", 0.89, 0.30),
    "projector": ("16202a", 0.53, 0.085),
    "black": ("111115", 0.12, 0.32),
    "interior": ("222429", 0, 0.72),
    "plate": ("e6ebee", 0, 0.4),
    "plate_led": ("c8eaff", 0, 0.28),
    "inlet_led": ("a5eaff", 0.03, 0.21),
    "headlight": ("e5faff", 0.12, 0.18),
    "red": ("a50914", 0.34, 0.21),
    "tail": ("ff1408", 0.0, 0.22),
    "amber": ("8f400e", 0.10, 0.20),
    "model3": ("43474c", 0.72, 0.30),
    "pearl": ("f1f2f2", 0.0, 0.34),
    "cybercab": ("ab905c", 0.86, 0.34),
    "gold_ring": ("ab915f", 0.62, 0.42),
    "windscreen": ("263a41", 0.13, 0.105),
    "side_screen": ("203138", 0.15, 0.105),
    "rear_screen": ("202831", 0.14, 0.135),
    "sunroof": ("131921", 0.21, 0.11),
    "friction": ("92918f", 0.81, 0.70),
    "rotor": ("67676a", 0.72, 0.47),
    "enamel": ("f0f1f1", 0, 0.30),
    "wordmark": ("b20d18", 0, 0.35),
    "gap": ("1d1e20", 0.0, 0.6),
    # The walls of a shut line are painted, so it reads grey on a white car.
    "pearl_gap": ("58595b", 0.0, 0.6),
    "handle": ("2a2b2e", 0.25, 0.38),
    "satin": ("17181a", 0.0, 0.50),
    "carrier": ("48494c", 0.0, 0.48),
    "mirror": ("a9b5bf", 0.98, 0.038),
    "optic": ("10121a", 0.24, 0.135),
    "reflector": ("414552", 0.67, 0.165),
    "fabric": ("444549", 0.035, 0.73),
    "leather": ("222224", 0, 0.52),
    "seats": ("1c1c1e", 0, 0.5),
    "linen": ("b4b5b3", 0.035, 0.59),
    "display": ("0e141b", 0.24, 0.095),
}

TRANSPARENCY = {
    "lens": 0.105,
    "windscreen": 0.29,
    "side_screen": 0.35,
    "rear_screen": 0.48,
    "sunroof": 0.83,
}

# Emissive strength.
GLOW = {
    "headlight": 2.5,
    "tail": 1.0,
    "ember": 1.9,
    "flame": 2.2,
    "blaze": 2.6,
    "core": 3.0,
    "lightpipe": 5.25,
    "plate_led": 12.0,
    "inlet_led": 3.6,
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
        self.frames = {}
        self.open = {}
        self.mapping = {}

    def mount(self, name, center, axes=None):
        """Start a rigid part authored in vehicle coordinates about its pivot."""
        if name in self.nodes:
            raise ValueError(name)
        self.node = name
        self.nodes[name] = (center, {})
        if axes:
            self.frames[name] = axes

    def flap(self, name, pivot, opened, angle):
        """fsdviz reads the open pose from a column-major glTF matrix."""
        self.mount(name, pivot)
        c, s = cos(angle), sin(angle)
        # Model +X points down glTF -Z.
        self.open[name] = [c, -s, 0, 0, s, c, 0, 0, 0, 0, 1, 0, *scene(opened), 1]

    def steering(self, center, tilt):
        # The viewer turns this part about local +X along the steering column.
        self.mount(
            "Steering_Wheel_Spatial", center, (unit((0, -tilt, -1)), unit((0, 1, -tilt)), (1, 0, 0))
        )

    def mesh(self, material, vertices, faces, *, normal_at=None):
        center, parts = self.nodes[self.node]
        pos, norm, idx = parts.setdefault(material, ([], [], []))
        vertices = list(vertices)
        base = len(pos)
        normals = (
            [normal_at(p) for p in vertices]
            if normal_at is not None
            else [[0.0, 0.0, 0.0] for _ in vertices]
        )
        # Estimate both partial derivatives at every quad corner before
        # triangulation. Area-weighted triangles alone bias the normal
        # toward the diagonal where narrow crease loops meet broad panels.
        smooth = material in {
            "paint",
            "side_screen",
            "windscreen",
            "sunroof",
            "lens",
        }
        for f in faces:
            if smooth and normal_at is None:
                for i, at in enumerate(f):
                    u = sub(vertices[f[(i + 1) % len(f)]], vertices[at])
                    v = sub(vertices[f[i - 1]], vertices[at])
                    k = sum(t * t for t in u) * sum(t * t for t in v)
                    if k > 1e-19:
                        for axis, t in enumerate(cross(u, v)):
                            normals[at][axis] += t / k
            for k in range(2, len(f)):
                a, b, c = f[0], f[k - 1], f[k]
                n = cross(sub(vertices[b], vertices[a]), sub(vertices[c], vertices[a]))
                if sum(v * v for v in n) < 1e-24:
                    continue
                for j in (a, b, c):
                    idx.append(base + j)
                    if not smooth and normal_at is None:
                        for axis in range(3):
                            normals[j][axis] += n[axis]
        pos.extend(scene(sub(p, center)) for p in vertices)
        norm.extend(scene(unit(n)) for n in normals)

    def join_normals(self, material, threshold=0.5):
        """Blend normals only across coincident, similarly oriented patch edges."""
        pos, norm, _ = self.nodes[self.node][1][material]
        by_position = {}
        for i, pt in enumerate(pos):
            by_position.setdefault(tuple(round(v, 6) for v in pt), []).append(i)
        for ids in by_position.values():
            if len(ids) < 2:
                continue
            directions = [norm[j] for j in ids]
            for i, normal in zip(ids, directions):
                group = [
                    d for d in directions if sum(x * y for x, y in zip(d, normal)) >= threshold
                ]
                norm[i] = unit(tuple(map(sum, zip(*group))))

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
                    tuple(x + radius * (cos(a) * y + sin(a) * z) for x, y, z in zip(p, u, ref))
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
        self.mount(name, center)

        if style == "model3":
            nova.build(self, center, radius, width)
            self.node = "Body"
            return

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

        def circle(r, d, a):
            return (
                x - side * radius * r / 335 * cos(a),
                y + side * width * d / 235,
                z - radius * r / 335 * sin(a),
            )

        lathe("rubber", [(0, -0.86), (0.8, -0.86), (302 / 335, -116 / 117.5)])
        nova.tyre(self, circle, side, covered=True)
        # One satin cover. The disc is a shallow cone, a fine bevel proud of
        # the sloping rim, with a crisp conical dimple.
        disc, edge = (0.645, 0.841) if x > 0 else (0.667, 0.835)
        lathe("rubber", [(283 / 335, 1.0), (edge - 0.01, 0.96)])
        for profile in (
            [
                (edge - 0.003, 0.965),
                (edge, 0.980),
                (edge - 0.003, 0.990),
                (edge - 0.012, 0.996),
                (disc + 0.004, 1.024),
            ],
            [(disc + 0.004, 1.024), (disc, 1.036), (disc - 0.006, 1.040)],
            [(disc - 0.006, 1.040), (0.40, 1.052), (0.104, 1.066)],
            [(0.104, 1.066), (0.098, 1.062), (0.012, 0.978), (0, 0.976)],
        ):
            lathe("gold_ring", profile, 96)
        self.node = "Body"

    def glb(self, finish=None):
        finish = finish or self.style
        data = bytearray()
        views = []
        access = []
        nodes = []
        meshes = []
        materials = []
        names = []
        images = []
        wheel_maps = None

        def texture(png):
            data.extend(b"\0" * (-len(data) % 4))
            images.append({"bufferView": len(views), "mimeType": "image/png"})
            views.append({"buffer": 0, "byteOffset": len(data), "byteLength": len(png)})
            data.extend(png)
            return {"index": len(images) - 1}

        shared = {}

        def stream(values, indices=False):
            n = len(values)
            if not n:
                raise ValueError("empty primitive")
            # Align the next attribute even after an odd number of u16 triangles.
            data.extend(b"\0" * (-len(data) % 4))
            length = len(data)
            if indices:
                small = max(values) < 65536
                data.extend(struct.pack(f"<{n}" + ("H" if small else "I"), *values))
            else:
                size = len(values[0])
                pack = struct.Struct(f"<{size}f").pack
                data.extend(b"".join(pack(*p) for p in values))
            # Reuse identical streams on matching wheel assemblies. Each node
            # still has its own pivot for independent animation.
            key = (0 if indices else size, n, bytes(data[length:]))
            if key in shared:
                del data[length:]
                return shared[key]
            shared[key] = len(access)
            acc = {
                "bufferView": len(views),
                "componentType": (5123 if small else 5125) if indices else 5126,
                "count": n,
                "type": "SCALAR" if indices else f"VEC{size}",
            }
            if not indices:
                acc.update(min=list(map(min, zip(*values))), max=list(map(max, zip(*values))))
            views.append(
                {
                    "buffer": 0,
                    "byteOffset": length,
                    "byteLength": len(data) - length,
                    "target": 34963 if indices else 34962,
                }
            )
            access.append(acc)
            return len(access) - 1

        for node, (center, parts) in self.nodes.items():
            item = {"name": node, "mesh": len(meshes)}
            axes = self.frames.get(node)
            if axes:
                item["matrix"] = [v for axis in axes for v in (*axis, 0)] + [*scene(center), 1]
            else:
                item["translation"] = scene(center)
            if node in self.open:
                item["extras"] = {"open": {"matrix": self.open[node]}}
            nodes.append(item)
            primitives = []
            for mat, (pos, norm, idx) in parts.items():
                if not idx:
                    continue
                if mat not in names:
                    names.append(mat)
                    own = finish if mat == "paint" else f"{finish}_{mat}"
                    color, metal, rough = FINISH[own if own in FINISH else mat]
                    rgb = [(c / 255) ** 2.2 for c in bytes.fromhex(color)]
                    pbr = {
                        "baseColorFactor": rgb + [1],
                        "roughnessFactor": rough,
                        "metallicFactor": metal,
                    }
                    name = {
                        "glass": "Canopy",
                        "paint": finish,
                        "headlight": "DRL strip",
                    }.get(mat, mat)
                    material = {"name": name, "doubleSided": True, "pbrMetallicRoughness": pbr}
                    if mat in TRANSPARENCY:
                        material["alphaMode"] = "BLEND"
                        pbr["baseColorFactor"][3] = TRANSPARENCY[mat]
                        material["doubleSided"] = False
                    if mat in ("paint", "lens", "alloy", "marker"):
                        strength, spread = {
                            "paint": (1.0, 0.03),
                            "lens": (0.55, 0.054),
                            "alloy": (0.41, 0.18),
                            "marker": (0.68, 0.075),
                        }[mat]
                        material["extensions"] = {
                            "KHR_materials_clearcoat": {
                                "clearcoatFactor": strength,
                                "clearcoatRoughnessFactor": spread,
                            }
                        }
                    if mat in ("compound", "friction"):
                        if wheel_maps is None:
                            wheel_maps = tuple(map(texture, nova.compound()))
                        colour, orm, normal = wheel_maps
                        pbr["baseColorTexture"] = colour
                        pbr["metallicRoughnessTexture"] = orm
                        material["occlusionTexture"] = {**orm, "strength": 0.53}
                        material["normalTexture"] = {**normal, "scale": 0.78}
                    if mat in GLOW:
                        material["emissiveFactor"] = rgb
                        if mat in ("tail", "ember", "flame", "blaze", "core"):
                            # An unlit lamp is dark. Bright plastic would wash out the red.
                            pbr["baseColorFactor"] = [0.12 * c for c in rgb] + [1]
                        material["extensions"] = {
                            "KHR_materials_emissive_strength": {"emissiveStrength": GLOW[mat]}
                        }
                    materials.append(material)
                if axes:
                    # The mesh is authored in world axes. Undo only the
                    # node rotation here so the rest pose remains unchanged.
                    def local(points, axes=axes):
                        return [
                            tuple(sum(a * b for a, b in zip(v, basis)) for basis in axes)
                            for v in points
                        ]

                    pos, norm = local(pos), local(norm)
                attributes = {"POSITION": stream(pos), "NORMAL": stream(norm)}
                if (node, mat) in self.mapping:
                    uv, tangents = self.mapping[node, mat]
                    if not len(uv) == len(tangents) == len(pos):
                        raise ValueError(f"UV count for {node}/{mat}")
                    attributes.update(TEXCOORD_0=stream(uv), TANGENT=stream(tangents))
                primitives.append(
                    {
                        "attributes": attributes,
                        "indices": stream(idx, True),
                        "material": names.index(mat),
                    }
                )
            meshes.append({"primitives": primitives})
        data.extend(b"\0" * (-len(data) % 4))
        doc = {
            "asset": {"version": "2.0", "generator": "many-town-superchargers / vehicles 2"},
            "extensionsUsed": ["KHR_materials_clearcoat", "KHR_materials_emissive_strength"],
            "scene": 0,
            "scenes": [{"nodes": list(range(len(nodes)))}],
            "nodes": nodes,
            "meshes": meshes,
            "materials": materials,
            "buffers": [{"byteLength": len(data)}],
            "bufferViews": views,
            "accessors": access,
        }
        if images:
            doc["images"] = images
            doc["samplers"] = [
                {"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 33071}
            ]
            doc["textures"] = [{"sampler": 0, "source": i} for i in range(len(images))]
        raw = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode()
        raw += b" " * (-len(raw) % 4)
        return (
            struct.pack("<4sIII4s", b"glTF", 2, 28 + len(raw) + len(data), len(raw), b"JSON")
            + raw
            + struct.pack("<I4s", len(data), b"BIN\0")
            + data
        )


def export(dest: Path):
    """Publish a complete set after building both cars and their finishes."""
    import cybercab
    import model3

    dest.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest) as tmp:
        stage = Path(tmp)
        for module in (model3, cybercab):
            model = Model(module.__name__)
            module.build(model)
            (stage / (model.style + ".glb")).write_bytes(model.glb())
            if module is model3:
                (stage / "highland-white.glb").write_bytes(model.glb("pearl"))

        files = sorted(stage.glob("*.glb"))
        manifest = stage / "SHA256SUMS"
        manifest.write_text(
            "".join(
                f"{hashlib.sha256(file.read_bytes()).hexdigest()}  {file.name}\n" for file in files
            )
        )
        for file in [*files, manifest]:
            file.replace(dest / file.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("out/vehicles"))
    export(parser.parse_args().output)
