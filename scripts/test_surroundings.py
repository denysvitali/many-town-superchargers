import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from surroundings import backgrounds, exterior, projection


def survey():
    row = dict(id="way/1", slug=hashlib.sha256(b"way/1").hexdigest(), scene="scenes/test.gltf",
               fingerprint="abc", at=[0, .0002], size=960, metres=120, frame=dict(centre=[0, 0]),
               trace=dict(posts=[dict(point=[480, 480], bearing=90)]))
    sketch = dict(id="way/1", fingerprint="abc", lot=[[400, 400], [560, 400], [560, 560], [400, 560]],
                  lights=[[320, 480]], trees=[[340, 480]])
    return row, sketch


def ring(x):
    return [[0, x], [.00004, x], [.00004, x+.00005], [0, x+.00005]]


class SurroundingsTest(unittest.TestCase):
    def test_centre_and_axes_use_reviewed_aerial_frame(self):
        row, _ = survey()
        project = projection(row)
        self.assertEqual(project([0, 0]), [480, 480])
        self.assertEqual(project([.0001, -.0001]), [390.94, 390.94])
        self.assertNotEqual(project(row["at"]), [480, 480])

    def test_only_exterior_scenery_survives_and_approaches_meet_the_lot(self):
        row, sketch = survey()
        scene = {"buildings": [dict(ring=ring(.0001), height=8, base=0, kind="office", ref="private"),
                               dict(ring=ring(0), height=9, base=0, kind="hotel")],
                 "roads": [dict(kind="service", line=[[0, -.0003], [0, .0003]])],
                 "parkingSpaces": [ring(.0004), ring(-.00002)],
                 "lights": [[0, -.00018], [0, .00013]], "trees": [[0, 0]],
                 "posts": [[0, 1]], "bays": [ring(0)], "web": "https://example.org/"}
        original = copy.deepcopy((row, sketch, scene))
        result = exterior(row, sketch, scene)
        self.assertEqual(set(result), {"buildings", "roads", "parkingSpaces", "lights"})
        building, = result["buildings"]
        self.assertEqual(building["kind"], "office")
        self.assertNotIn("ref", building)
        self.assertEqual(len(result["parkingSpaces"]), 1)
        self.assertEqual(len(result["lights"]), 1)
        west, east = result["roads"]
        self.assertEqual(west["line"][-1], (400, 480))
        self.assertEqual(east["line"][0], (560, 480))
        self.assertEqual(original, (row, sketch, scene))

    def test_bay_ends_protected_when_a_row_has_no_sketch(self):
        row, _ = survey()
        row["trace"] = dict(rows=[dict(posts=[[480, 480]],
                                     edges=[[[464, 480], [464, 520]], [[496, 480], [496, 520]]])])
        scene = dict(lights=[[-.00004, 0], [.00014, 0]])
        self.assertEqual(len(exterior(row, {}, scene)["lights"]), 1)
        row["trace"] = {}
        with self.assertRaises(ValueError):
            exterior(row, {}, scene)

    def test_never_load_unrelated_or_stale_scenery(self):
        row, sketch = survey()
        with tempfile.TemporaryDirectory() as tmp, patch("surroundings.PUBLIC", Path(tmp)):
            root = Path(tmp)
            (root / "scenery").mkdir()
            (root / "context").mkdir()
            (root / "scenery/way-1.json").write_text(json.dumps({"lights": [[0, .00015]]}))
            data = json.dumps(dict(sites=[dict(id="way/1", scenery="scenery/way-1.json")])).encode()
            index = dict(source="OSM survey", distribution="local only", sites=[row],
                         mapSha256=hashlib.sha256(data).hexdigest())
            self.assertIn(row["slug"], backgrounds(root, index, data))
            row["surroundings"] = {"roads": []}
            self.assertFalse(backgrounds(root, index, data))
            del row["surroundings"]
            with self.assertRaises(ValueError):
                backgrounds(root, index, data + b" ")
            for key in ("scene", "trace"):
                self.assertFalse(backgrounds(root, dict(index, sites=[row | {key: None}]), data))
            (root / "context" / (row["slug"] + ".json")).write_text(json.dumps(dict(sketch, fingerprint="old")))
            with self.assertRaises(ValueError):
                backgrounds(root, index, data)
