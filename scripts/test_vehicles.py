"""Checks on exported buffers, vehicle dimensions and fsdviz pivots."""

import json
import unittest
from hashlib import sha256
from io import BytesIO
from itertools import pairwise
from math import atan2, cos, dist, isfinite, radians, sin, tan
from pathlib import Path
from struct import iter_unpack, unpack_from
from tempfile import TemporaryDirectory

import cybercab
import model3
import vehicle_fit
import vehicle_study
from generated_glb import Glb
from PIL import Image
from shapely import MultiLineString, box, prepare
from shapely.affinity import rotate
from vehicles import Model, cross, sub, unit


def cross_section(glb, node, z, material=None):
    """Intersect a mesh with a plane perpendicular to the charge-door hinge."""
    tx, ty, tz = node["translation"]
    plane = z - tz
    segments = []
    for part in glb.data["meshes"][node["mesh"]]["primitives"]:
        if material and glb.data["materials"][part["material"]]["name"] != material:
            continue
        mesh = list(glb.read(part["attributes"]["POSITION"]))
        indices = (i for (i,) in glb.read(part["indices"]))
        for i, j, k in zip(indices, indices, indices, strict=True):
            a, b, c = mesh[i], mesh[j], mesh[k]
            if (a[2] < plane) == (b[2] < plane) == (c[2] < plane):
                continue
            ends = []
            for u, v in ((a, b), (b, c), (c, a)):
                if (u[2] < plane) != (v[2] < plane):
                    t = (plane - u[2]) / (v[2] - u[2])
                    ends.append((tx + u[0] + t * (v[0] - u[0]), ty + u[1] + t * (v[1] - u[1])))
            if ends[0] != ends[1]:
                segments.append(ends)
    return MultiLineString(segments)


class Vehicles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exports = {}
        for module in (model3, cybercab):
            model = Model(module.__name__)
            module.build(model)
            for finish in ("model3", "pearl") if module is model3 else ("cybercab",):
                glb = model.glb(finish)
                n = unpack_from("<I", glb, 12)[0]
                doc = json.loads(glb[20 : 20 + n])
                cls.exports[finish] = glb, doc, glb[28 + n :]

    def test_packed_meshes(self):
        for finish in ("model3", "cybercab"):
            with self.subTest(vehicle=finish):
                raw, doc, data = self.exports[finish]
                magic, version, size, n, kind = unpack_from("<4sIII4s", raw)
                self.assertEqual((magic, version, size, kind), (b"glTF", 2, len(raw), b"JSON"))
                self.assertEqual(unpack_from("<I4s", raw, 20 + n), (len(data), b"BIN\0"))
                self.assertEqual(len(data), doc["buffers"][0]["byteLength"])
                self.assertEqual(len(raw) % 4, 0)
                for image in doc.get("images", []):
                    self.assertNotIn("uri", image)
                    view = doc["bufferViews"][image["bufferView"]]
                    start = view["byteOffset"]
                    with Image.open(BytesIO(data[start : start + view["byteLength"]])) as decoded:
                        self.assertEqual(decoded.format, "PNG")
                        self.assertEqual(decoded.size, (512, 512))
                        decoded.verify()

                def read(i, doc=doc, data=data):
                    acc = doc["accessors"][i]
                    view = doc["bufferViews"][acc["bufferView"]]
                    start = view["byteOffset"]
                    end = start + view["byteLength"]
                    self.assertEqual(start % 4, 0)
                    self.assertLessEqual(end, len(data))
                    if acc["componentType"] == 5126:
                        self.assertEqual(view["target"], 34962)
                        fmt = {"VEC2": "<2f", "VEC3": "<3f", "VEC4": "<4f"}[acc["type"]]
                    else:
                        self.assertEqual(view["target"], 34963)
                        self.assertEqual(acc["type"], "SCALAR")
                        fmt = {5123: "<H", 5125: "<I"}[acc["componentType"]]
                    items = list(iter_unpack(fmt, data[start:end]))
                    self.assertEqual(len(items), acc["count"])
                    return items

                triangles = 0
                for mesh in doc["meshes"]:
                    for prim in mesh["primitives"]:
                        vs = read(prim["attributes"]["POSITION"])
                        normals = read(prim["attributes"]["NORMAL"])
                        self.assertEqual(len(normals), len(vs))
                        self.assertTrue(all(all(map(isfinite, v)) for v in vs))
                        self.assertTrue(all(abs(dist(v, (0, 0, 0)) - 1) < 1e-6 for v in normals))
                        mat = doc["materials"][prim["material"]]
                        if "normalTexture" in mat:
                            uv = read(prim["attributes"]["TEXCOORD_0"])
                            tangents = read(prim["attributes"]["TANGENT"])
                            self.assertEqual(len(uv), len(vs))
                            self.assertEqual(len(tangents), len(vs))
                            for (u, v), n, t in zip(uv, normals, tangents, strict=True):
                                self.assertTrue(isfinite(u) and 0 <= v <= 1)
                                self.assertIn(t[3], (-1.0, 1.0))
                                self.assertAlmostEqual(dist(t[:3], (0, 0, 0)), 1, delta=1e-6)
                                self.assertAlmostEqual(
                                    sum(x * y for x, y in zip(n, t)), 0, delta=1e-6
                                )
                        indices = [v for (v,) in read(prim["indices"])]
                        triangles += len(indices) // 3
                        self.assertGreater(len(indices), 0)
                        self.assertEqual(len(indices) % 3, 0)
                        self.assertLess(max(indices), len(vs))
                        # Check the actual float32 geometry after rounding.
                        for i in range(0, len(indices), 3):
                            a, b, c = indices[i : i + 3]
                            face = cross(sub(vs[b], vs[a]), sub(vs[c], vs[a]))
                            area = dist(face, (0, 0, 0))
                            if (
                                area <= 1e-12
                                or sum(
                                    sum(p * q for p, q in zip(face, normals[j])) for j in (a, b, c)
                                )
                                < -0.36 * area
                            ):
                                self.fail(
                                    f"Collapsed or reversed face in {doc['materials'][prim['material']]['name']} at {vs[a]}"
                                )

                # Catch accidental subdivision or a duplicated shell.
                self.assertLess(triangles, 175_000 if finish == "model3" else 110_000)
                self.assertLess(len(raw), 4 * 1024 * 1024)

    def test_curved_glass(self):
        # A silhouette cannot detect a crease across the middle of a pane.
        # Check exported vertex normals including both ends of each diagonal.
        for model, name in (
            ("model3", "windscreen"),
            ("model3", "rear_screen"),
            ("cybercab", "windscreen"),
        ):
            with self.subTest(model=model, pane=name):
                glb = Glb(self.exports[model][0])
                mesh = glb.data["meshes"][0]
                (pane,) = [
                    part
                    for part in mesh["primitives"]
                    if glb.data["materials"][part["material"]]["name"] == name
                ]
                positions = glb.read(pane["attributes"]["POSITION"])
                normals = list(glb.read(pane["attributes"]["NORMAL"]))
                # glTF +Y is up and -Z points towards the hood. A convex
                # screen should turn continuously along the centreline.
                middle = sorted(
                    (-z, atan2(-nz, ny))
                    for (x, _, z), (_, ny, nz) in zip(positions, normals, strict=True)
                    if abs(x) < 1e-6
                )
                self.assertGreaterEqual(len(middle), 12)
                self.assertGreater(middle[-1][1] - middle[0][1], radians(4))
                for (_, a), (_, b) in pairwise(middle):
                    self.assertGreaterEqual(b - a, -1e-4)
                indices = (i for (i,) in glb.read(pane["indices"]))
                limit = 2 * sin(radians(2) / 2)
                for a, b, c in zip(indices, indices, indices, strict=True):
                    for i, j in ((a, b), (b, c), (c, a)):
                        self.assertLess(dist(normals[i], normals[j]), limit)

    def test_study_only_embeds_reviewed_photos(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "photo.jpg"
            Image.new("RGB", (60, 36)).save(path)
            ref = {
                "size": [1200, 720],
                "sha256": sha256(path.read_bytes()).hexdigest(),
                "license": "CC0-1.0",
            }
            photo = vehicle_study.picture(path, ref, original=True)
            self.assertTrue(photo.startswith("data:image/jpeg;base64,"))
            for changes in ({"license": "unknown"}, {"sha256": ""}, {"size": [1200, 675]}):
                with self.assertRaises(ValueError):
                    vehicle_study.picture(path, ref | changes, original=True)

    def test_photo_projections(self):
        references = json.loads(vehicle_fit.REFERENCES.read_text())
        registry = json.loads((vehicle_fit.REFERENCES.parents[1] / "sources.json").read_text())
        credits = {
            url: (entry["license"], entry["attribution"])
            for entry in registry
            for url in (entry["url"], *entry.get("related_urls", []))
        }
        for reference in references:
            self.assertEqual(
                credits[reference["source"]], (reference["license"], reference["author"])
            )
        self.assertEqual(
            {v["view"] for v in references},
            {
                "highland-front",
                "highland-side",
                "highland-rear",
                "highland-nose",
                "highland-tail",
                "cybercab-front",
                "cybercab-rear",
            },
        )
        for model in ("model3", "cybercab"):
            raw = self.exports[model][0]
            mesh = vehicle_fit.geometry(raw)
            for reference in references:
                if reference["model"] != model:
                    continue
                with self.subTest(photo=reference["view"]):
                    self.assertEqual(reference["license"], "CC0-1.0")
                    self.assertRegex(reference["sha256"], "^[0-9a-f]{64}$")
                    self.assertTrue(reference["author"])
                    self.assertTrue(
                        reference["source"].startswith("https://commons.wikimedia.org/wiki/File:")
                    )
                    self.assertGreater(
                        vehicle_fit.score(reference, mesh), 0.96 if model == "model3" else 0.965
                    )
                    for material, pixel, miss in vehicle_fit.feature_miss(reference, raw):
                        self.assertLess(miss, 8.0, f"{material} misses {pixel}")
                    self.check_camera(reference)

    def check_camera(self, reference):
        # Independent pinhole check of the native viewer transform. Use
        # off-centre points at different depths so aiming and shifting differ.
        eye, target, fov, (roll, dx, dy) = vehicle_fit.native(reference)
        self.assertAlmostEqual(dist(eye, target), 1)
        self.assertTrue(10 < fov < 65)
        w, h = reference["size"]
        f = h / (2 * tan(radians(fov) / 2))
        forward = unit(sub(target, eye))
        right = unit(cross(forward, (0, 1, 0)))
        up = cross(right, forward)
        axle = 1.383 if reference["model"] == "model3" else 1.277
        samples = [(2.1, 0.7, 0.53), (0.3, 0, 1.29), (-1.9, -0.8, 0.35)]
        actual = []
        for x, y, z in samples:
            v = sub((-y, z + 0.012, -x - axle), eye)
            a, b, depth = (sum(d * k for d, k in zip(axis, v)) for axis in (right, up, forward))
            u = (1 + dx) * w / 2 + f * (a * cos(roll) + b * sin(roll)) / depth
            v = (1 - dy) * h / 2 + f * (a * sin(roll) - b * cos(roll)) / depth
            actual.append((round(u), round(v)))
        self.assertEqual(actual, vehicle_fit.project(reference, samples))

    def test_pbr(self):
        for name, (_, doc, _) in self.exports.items():
            mats = {mat["name"]: mat for mat in doc["materials"]}
            self.assertGreater(
                mats[name]["extensions"]["KHR_materials_clearcoat"]["clearcoatFactor"], 0
            )
            for panel in ("windscreen", "side_screen"):
                self.assertEqual(mats[panel]["alphaMode"], "BLEND")
                self.assertLess(mats[panel]["pbrMetallicRoughness"]["baseColorFactor"][3], 0.6)
            self.assertGreater(mats["DRL strip"]["emissiveFactor"][0], 0)
            tread = mats["compound"]
            self.assertEqual(len(doc["textures"]), 3)
            self.assertEqual(tread["normalTexture"]["index"], 2)
            self.assertEqual(
                tread["occlusionTexture"]["index"],
                tread["pbrMetallicRoughness"]["metallicRoughnessTexture"]["index"],
            )
        # A change of finish cannot move a single vertex or rig joint.
        self.assertEqual(self.exports["model3"][2], self.exports["pearl"][2])
        self.assertEqual(self.exports["model3"][1]["nodes"], self.exports["pearl"][1]["nodes"])

    def test_vehicle_mounts(self):
        for car in ("model3", "cybercab"):
            _, doc, _ = self.exports[car]
            nodes = {node["name"]: node for node in doc["nodes"]}
            expected = {"Body", "Wheel_LF", "Wheel_RF", "Wheel_LR", "Wheel_RR"}
            if car == "model3":
                expected.update(
                    {"Brakes_LF", "Brakes_RF", "Steering_Wheel_Spatial", "Charge_Cap_Spatial"}
                )
            self.assertEqual(set(nodes), expected)
            for end in ("F", "R"):
                x, y, z = nodes["Wheel_L" + end]["translation"]
                self.assertLess(x, 0)
                self.assertEqual(nodes["Wheel_R" + end]["translation"], [-x, y, z])
                self.assertGreater(z if end == "R" else -z, 1)
                parts = doc["meshes"][nodes["Wheel_L" + end]["mesh"]]["primitives"]
                low = min(doc["accessors"][p["attributes"]["POSITION"]]["min"][1] for p in parts)
                self.assertAlmostEqual(low + y, 0, delta=0.0004)
                if car == "model3":
                    self.assertAlmostEqual(-2 * x, 1.584)
                    self.assertAlmostEqual(z, 1.383 if end == "R" else -1.492)

    def test_hinge_clearance(self):
        # Recover the rotation centre from the two exported transforms.
        # The scene pivot also locates the port, so it cannot move to
        # compensate for an arm clipping through the quarter panel.
        glb = Glb(self.exports["model3"][0])
        nodes = {node["name"]: node for node in glb.data["nodes"]}
        lid = nodes["Charge_Cap_Spatial"]
        x, y, z = lid["translation"]
        end = lid["extras"]["open"]["matrix"]
        angle = atan2(end[1], end[0])
        dx, dy = end[12] - x, end[13] - y
        cot = 1 / tan(angle / 2)
        pivot = (x + (dx - cot * dy) / 2, y + (dy + cot * dx) / 2)
        # The fixed liner can clear the arm and still protrude through
        # the painted shoulder above the lamp. Check both surfaces.
        body = nodes["Body"]
        opening = box(-0.86, 0.91, -0.68, 1.09)
        skin = cross_section(glb, body, z - 0.010, "model3").intersection(opening)
        recess = cross_section(glb, body, z - 0.010, "black").intersection(opening)
        self.assertFalse(skin.is_empty or recess.is_empty)
        self.assertFalse(skin.intersects(recess))
        # Through both sides of the support, its centre and the CCS2 inlet.
        for offset in (-0.021, -0.010, 0.001, 0.080):
            fixed = cross_section(glb, body, z + offset)
            moving = cross_section(glb, lid, z + offset)
            self.assertFalse(fixed.is_empty or moving.is_empty)
            prepare(fixed)
            for step in range(21):
                pose = rotate(moving, angle * step / 20, origin=pivot, use_radians=True)
                self.assertFalse(fixed.intersects(pose), f"Cap contact at {offset} m, step {step}")

    def test_highland(self):
        _, doc, _ = self.exports["model3"]
        nodes = {node["name"]: node for node in doc["nodes"]}
        for side in "LR":
            self.assertEqual(
                nodes[f"Brakes_{side}F"]["translation"], nodes[f"Wheel_{side}F"]["translation"]
            )
        panel = nodes["Charge_Cap_Spatial"]
        x, y, z = panel["translation"]
        # The stock viewer samples 80 mm behind the closed lid pivot.
        self.assertAlmostEqual(x, -0.795)
        self.assertAlmostEqual(y, 0.909)
        self.assertAlmostEqual(z + 0.08, 2.005)
        opened = panel["extras"]["open"]["matrix"]
        self.assertEqual(len(opened), 16)
        self.assertLess(opened[12], x)
        self.assertGreater(opened[13], y)
        self.assertAlmostEqual(opened[14], z)
        self.assertAlmostEqual(dist(opened[:3], (0, 0, 0)), 1.0)
        wheel = nodes["Steering_Wheel_Spatial"]["matrix"]
        self.assertLess(wheel[12], 0)
        self.assertAlmostEqual(wheel[14], -0.469)
        self.assertAlmostEqual(dist(wheel[:3], (0, 0, 0)), 1.0)

        body = doc["meshes"][nodes["Body"]["mesh"]]["primitives"]
        boxes = {
            doc["materials"][part["material"]]["name"]: doc["accessors"][
                part["attributes"]["POSITION"]
            ]
            for part in body
        }
        paint = boxes["model3"]
        self.assertAlmostEqual(paint["max"][2] - paint["min"][2], 4.720, delta=0.005)
        self.assertAlmostEqual(paint["max"][0] - paint["min"][0], 2.089, delta=0.003)
        self.assertAlmostEqual(boxes["sunroof"]["max"][1], 1.440, delta=0.001)
        self.assertAlmostEqual(boxes["black"]["min"][1], 0.138, delta=0.001)

    def test_official_dimensions(self):
        # Model 3 Owner's Manual 2024+, Dimensions, rear-wheel drive / long range:
        # length 4720, width 2089 with and 1850 without mirrors, height 1440,
        # wheelbase 2875, overhangs 868 and 977, clearance 138, tracks 1584 mm.
        # https://www.tesla.com/ownersmanual/model3/en_us/GUID-56562137-FC31-4110-A13C-9A9FC6657BF0.html
        raw, doc, _ = self.exports["model3"]
        nodes = {node["name"]: node for node in doc["nodes"]}
        left, _, front = nodes["Wheel_LF"]["translation"]
        right = nodes["Wheel_RF"]["translation"][0]
        rear = nodes["Wheel_LR"]["translation"][2]
        self.assertAlmostEqual(rear - front, 2.875, delta=0.002)
        self.assertAlmostEqual(right - left, 1.584, delta=0.002)
        # Paint only for the length, since the registration plate does not count.
        glb = Glb(raw)
        parts = {
            doc["materials"][part["material"]]["name"]: [
                (-z, -x, y) for x, y, z in glb.read(part["attributes"]["POSITION"])
            ]
            for part in doc["meshes"][nodes["Body"]["mesh"]]["primitives"]
        }
        paint = parts["model3"]
        self.assertAlmostEqual(max(x for x, _, _ in paint) + front, 0.868, delta=0.008)
        self.assertAlmostEqual(-min(x for x, _, _ in paint) - rear, 0.977, delta=0.008)
        # Everything outboard of the door skin above the sill is the mirrors.
        flank = [y for x, y, z in paint if not 0.5 < x < 0.85 or z < 0.9]
        self.assertAlmostEqual(max(flank) - min(flank), 1.850, delta=0.008)
        wide = [y for points in parts.values() for _, y, _ in points]
        self.assertAlmostEqual(max(wide) - min(wide), 2.089, delta=0.005)
        height = [z for points in parts.values() for _, _, z in points]
        self.assertAlmostEqual(max(height), 1.440, delta=0.003)
        self.assertAlmostEqual(min(height), 0.138, delta=0.002)
        # The battery is level and spans the floor between the axles.
        floor = [(x, y) for points in parts.values() for x, y, z in points if 0.136 < z < 0.143]
        self.assertGreater(max(x for x, _ in floor) - min(x for x, _ in floor), 2.0)
        self.assertGreater(max(y for _, y in floor) - min(y for _, y in floor), 1.4)

    def test_display_cab(self):
        # Overall width, height and clearance come from Tesla's rider guide.
        # Length, wheelbase and rolling radii are estimates.
        _, doc, _ = self.exports["cybercab"]
        nodes = {node["name"]: node for node in doc["nodes"]}
        _, front, forward = nodes["Wheel_LF"]["translation"]
        _, rear, aft = nodes["Wheel_LR"]["translation"]
        self.assertAlmostEqual(aft - forward, 2.683)
        self.assertAlmostEqual(front, 0.352)
        self.assertAlmostEqual(rear, 0.394)
        shell = doc["meshes"][nodes["Body"]["mesh"]]["primitives"]
        boxes = {
            doc["materials"][part["material"]]["name"]: doc["accessors"][
                part["attributes"]["POSITION"]
            ]
            for part in shell
        }
        self.assertNotIn("sunroof", boxes)
        for axis, size in ((0, 1.754), (1, 1.408 - 0.144)):
            low = min(box["min"][axis] for box in boxes.values())
            high = max(box["max"][axis] for box in boxes.values())
            self.assertAlmostEqual(high - low, size, delta=0.002)
        self.assertAlmostEqual(low, 0.144, delta=0.001)
        wheels = [n for n in doc["nodes"] if n["name"].startswith("Wheel")]
        for wheel in wheels:
            for part in doc["meshes"][wheel["mesh"]]["primitives"]:
                bounds = doc["accessors"][part["attributes"]["POSITION"]]
                self.assertLess(
                    max(abs(wheel["translation"][0] + bounds[k][0]) for k in ("min", "max")), 0.877
                )
        self.assertAlmostEqual(
            max(box["max"][2] for box in boxes.values())
            - min(box["min"][2] for box in boxes.values()),
            4.521,
            delta=0.004,
        )
