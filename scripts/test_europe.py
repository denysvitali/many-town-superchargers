import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from europe import active, copy_evidence, inventory_queue, inventory_review, probable_pairs


class Europe(unittest.TestCase):
    def test_only_isolated_equal_unclaimed_neighbours_become_leads(self):
        record = lambda key, lat, **k: dict(id=key, name="Example", status="OPEN", stallCount=8,
                                            gps=dict(latitude=lat, longitude=9.),
                                            address=dict(region="Europe", country="Italy")) | k
        site = dict(id="way/1", at=[45.0005, 9.], stalls=8, region="Italy")
        audit = dict(sites=[dict(id="way/1", result="unmatched")], unclaimedActive=[1])
        feed = [record(1, 45.)]
        self.assertEqual(probable_pairs(feed, [site], audit), {1: dict(osm="way/1", metres=56)})
        for sites, records in (
            ([site | dict(stalls=6)], feed), ([site | dict(stalls=None)], feed),
            ([site | dict(at=[45.001, 9.])], feed), ([site | dict(region="Austria")], feed),
            ([site, site | dict(id="way/2", at=[45.003, 9.])], feed),
            ([site], feed + [record(2, 45.003, status="CLOSED_PERM")]),
        ):
            self.assertEqual(probable_pairs(records, sites, audit), {})
        claimed = dict(audit, sites=[dict(id="way/1", result="review")])
        self.assertEqual(probable_pairs(feed, [site], claimed), {})

    def test_inventory_notes_keep_private_identity_without_inventing_a_match(self):
        record = dict(id=1, name="Example", status="OPEN", stallCount=2,
                      address=dict(region="Europe", country="Italy"))
        digest = "a" * 64
        raw = dict(id=1, name="Example", feedSha256=digest, note="Check the east bank.",
                   links=["https://example.org/review"], reported=3)
        with tempfile.TemporaryDirectory() as tmp, patch("europe.ROOT", Path(tmp)):
            src, dest = Path(tmp) / "one", Path(tmp) / "two"
            dest.mkdir()
            (src / "inventory").mkdir(parents=True)
            (src / "index.json").write_text(json.dumps({
                "source": "OSM survey", "distribution": "local only", "sites": [],
            }))
            name = "inventory/1.json"
            (src / name).write_text(json.dumps(raw))
            copy_evidence("one", dest, set(), {1: record})
            review = inventory_review(dest / name, record, digest)
            item, = inventory_queue({1: record}, dict(sites=[]), {}, {1: review})
            self.assertEqual(item["inventoryReview"]["status"], "count conflict")
            self.assertEqual(item["match"], "missing identifier")
            self.assertFalse(item["candidates"])
            self.assertNotIn("layout", item)
            for current, sha in ((record, "b" * 64), (dict(record, name="Moved"), digest)):
                self.assertEqual(inventory_review(dest / name, current, sha), {"status": "stale"})
            for bad in (dict(id=True), dict(reported=False), dict(reported=0), dict(note=" "),
                        dict(links=["javascript:alert(1)"]), dict(links=["https://name@host/"])):
                (src / name).write_text(json.dumps(raw | bad))
                with self.assertRaises(ValueError):
                    inventory_review(src / name, record, digest)
            with self.assertRaises(ValueError):
                copy_evidence("one", dest, set(), {1: record})

    def test_conflict_holds_preview_even_if_identifiers_agree(self):
        record = dict(id=1, name="Example", status="OPEN", stallCount=2,
                      address=dict(region="Europe", country="Italy"))
        audit = dict(sites=[dict(id="way/10", candidates=[1], result="confirmed")])
        site = dict(flags=[], image=None, note="Checked", reported=2, scene="example",
                    evidence=dict(inventory={"type": "v3"}))
        for status in ("count conflict", "stale", "current"):
            item, = inventory_queue({1: record}, audit, {"way/10": site}, {1: dict(status=status)})
            self.assertEqual(item["surveyReview"]["status"], "current")
            self.assertEqual("layout" in item, status == "current")
        site["reported"] = 3
        item, = inventory_queue({1: record}, audit, {"way/10": site})
        self.assertNotIn("layout", item)
        self.assertEqual(item["surveyReview"]["status"], "count conflict")
        site.update(reported=2, layoutHold="Installation was replaced")
        item, = inventory_queue({1: record}, audit, {"way/10": site})
        self.assertNotIn("layout", item)
        self.assertEqual(item["surveyReview"]["reason"], site["layoutHold"])
        del site["layoutHold"]
        site.update(pendingTrace={"rows": []}, note="")
        item, = inventory_queue({1: record}, audit, {"way/10": site})
        self.assertNotIn("layout", item)
        self.assertEqual(item["surveyReview"]["status"], "layout on hold")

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

    def test_ambiguous_reviews_remain_separate_from_the_inventory_pin(self):
        records = {3: dict(name="Test", status="OPEN", stallCount=2, address=dict(country="France"))}
        audit = dict(sites=[dict(id=k, candidates=[3], result="ambiguous")
                            for k in ("node/1", "way/2")])
        url = "https://example.org/photo"
        observed = dict(note="New row", reported=3, scene="not eligible", image=True,
                        evidence=dict(photoFacing=dict(source=url), photoHardware=dict(source=url)))
        stale = dict(flags=["stale review"], note="Discard this", reported=1)
        item, = inventory_queue(records, audit, {"node/1": observed, "way/2": stale})
        self.assertEqual(item["candidateReviews"], [
            dict(osm="node/1", issues=[], status="count conflict", reported=3, note="New row", links=[url]),
            dict(osm="way/2", issues=[], status="stale")])
        self.assertFalse({"surveyReview", "layout", "aerial"} & item.keys())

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
