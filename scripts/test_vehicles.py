"""Checks on exported buffers, vehicle dimensions and fsdviz pivots."""

import json
import unittest
from hashlib import sha256
from io import BytesIO
from math import cos, dist, isfinite, radians, sin, tan
from pathlib import Path
from struct import iter_unpack, unpack_from
from tempfile import TemporaryDirectory

import cybercab
import model3
import vehicle_fit
import vehicle_study
from PIL import Image
from vehicles import Model, cross, sub, unit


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
            {"highland-front", "highland-side", "highland-rear", "cybercab-front", "cybercab-rear"},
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

    def test_display_cab(self):
        # Regression bounds for the photographed gold show car. The wheelbase
        # and rolling radii are estimates, independent of production revisions.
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
        self.assertAlmostEqual(boxes["cybercab"]["max"][1], 1.408, delta=0.001)
        self.assertAlmostEqual(boxes["black"]["min"][1], 0.158, delta=0.001)
        self.assertAlmostEqual(
            max(box["max"][2] for box in boxes.values())
            - min(box["min"][2] for box in boxes.values()),
            4.474,
            delta=0.004,
        )
