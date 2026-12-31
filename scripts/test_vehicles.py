"""Check the actual packed GLBs and fsdviz mount convention."""

import json
import struct
import unittest

import cybercab
import model3
from vehicles import Model


class Vehicles(unittest.TestCase):
    def test_export(self):
        for module in (model3, cybercab):
            with self.subTest(vehicle=module.__name__):
                m = Model(module.__name__)
                module.build(m)
                raw = m.glb()
                magic, version, size, n, kind = struct.unpack_from("<4sIII4s", raw)
                self.assertEqual(
                    (magic, version, size, kind), (b"glTF", 2, len(raw), b"JSON")
                )
                doc = json.loads(raw[20 : 20 + n])
                self.assertEqual(len(raw) - 28 - n, doc["buffers"][0]["byteLength"])
                nodes = {v["name"]: v for v in doc["nodes"]}
                self.assertEqual(
                    set(nodes), {"Body", "Wheel_LF", "Wheel_RF", "Wheel_LR", "Wheel_RR"}
                )
                for end in ("F", "R"):
                    x, y, z = nodes["Wheel_L" + end]["translation"]
                    self.assertLess(x, 0)
                    self.assertEqual(nodes["Wheel_R" + end]["translation"], [-x, y, z])
                    self.assertGreater(z if end == "R" else -z, 1)
                    parts = doc["meshes"][nodes["Wheel_L" + end]["mesh"]]["primitives"]
                    low = min(
                        doc["accessors"][p["attributes"]["POSITION"]]["min"][1]
                        for p in parts
                    )
                    self.assertAlmostEqual(low + y, 0, places=3)
                for _, parts in m.nodes.values():
                    for positions, normals, indices in parts.values():
                        if not indices:
                            continue
                        self.assertEqual(len(normals), len(positions))
                        self.assertLess(max(indices), len(positions))
                        self.assertGreaterEqual(min(indices), 0)
                        self.assertEqual(len(indices) % 3, 0)
