import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from europe import active, copy_evidence, inventory_queue


class Europe(unittest.TestCase):
    def test_scope_includes_expansions_and_keeps_disputes(self):
        def record(key, country, status="OPEN"):
            return dict(id=key, name="Example", status=status, stallCount=2,
                        address=dict(region="Europe", country=country))

        records = active([record(1, "Turkey"), record(2, "France", "EXPANDING"),
                          record(3, "Morocco"), record(4, "Italy", "CLOSED"),
                          record(5, "Spain"), record(6, "Belgium")])
        self.assertEqual(list(records), [1, 2, 5, 6])
        rows = [dict(id="way/10", candidates=[1], result="confirmed"),
                dict(id="way/20", candidates=[2], result="review", issues=["not open"]),
                dict(id="way/30", candidates=[5], result="ambiguous"),
                dict(id="way/40", candidates=[5], result="ambiguous")]
        site = dict(flags=[], image=None, scene="example", evidence=dict(inventory={"type": "v3"}))
        def queue():
            return inventory_queue(records, dict(sites=rows), {"way/10": site})

        items = queue()
        self.assertEqual(items[0]["layout"], "count-matched OSM")
        self.assertEqual(items[1]["issues"], ["not open"])
        self.assertEqual(items[2]["candidates"], ["way/30", "way/40"])
        self.assertEqual(items[3]["match"], "missing identifier")
        site["trace"] = {"rows": []}
        self.assertEqual(queue()[0]["layout"], "approximate aerial trace")
        del site["scene"]
        self.assertNotIn("layout", queue()[0])

    def test_never_overwrite_conflicting_notes_or_copy_generated_scenes(self):
        with tempfile.TemporaryDirectory() as tmp, patch("europe.ROOT", Path(tmp)):
            source, dest = Path(tmp) / "one", Path(tmp) / "two"
            dest.mkdir()
            (source / "reviews").mkdir(parents=True)
            key = "node/123"
            slug = hashlib.sha256(key.encode()).hexdigest()
            (source / "index.json").write_text(json.dumps({
                "source": "OSM survey", "distribution": "local only",
                "sites": [dict(id=key, slug=slug, scene="example")],
            }))
            note = source / "reviews" / (slug + ".json")
            note.write_text("{}")
            (source / "frames").mkdir()
            (source / "frames" / note.name).write_text('{"id":"node/123"}')
            (source / "example").touch()
            copy_evidence("one", dest, {key})
            self.assertFalse((dest / "example").exists())
            self.assertEqual((dest / "frames" / note.name).read_text(), '{"id":"node/123"}')
            note.write_text('{"reported": 3}')
            with self.assertRaises(ValueError):
                copy_evidence("one", dest, {key})
            self.assertEqual((dest / "reviews" / note.name).read_text(), "{}")
