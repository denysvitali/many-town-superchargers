import hashlib
import json
import unittest
from atlas import join, link_previews


class Atlas(unittest.TestCase):
    def setUp(self):
        self.pin = dict(id="site/9", status="Open", at=[0, 0], stalls=2)
        self.site = dict(
            id="way/1",
            at=[1, 1],
            posts=[[1, 2, 0], [1, 3, 0]],
            scenery="scenery/way-1.json",
        )
        self.row = dict(
            id="way/1", result="confirmed", candidates=[9], hardware={"v4": 2}
        )

    def build(self):
        return join(
            dict(distribution="local only", sites=[self.pin]),
            dict(license="ODbL-1.0", sites=[self.site]),
            dict(distribution="local only", sites=[self.row]),
        )["sites"][0]

    def test_render_only_matching_inventory_and_mapped_posts(self):
        item = self.build()
        self.assertEqual(item["at"], [0, 0])
        self.assertEqual(item["posts"], self.site["posts"])
        self.assertTrue(item["v4"])
        self.assertNotIn("v4", self.site)

    def test_no_substitution_for_ambiguous_hardware(self):
        for result in ("ambiguous", "review", "unmatched", "mixed", "inventoryOnly"):
            self.row["result"] = result
            self.assertNotIn("posts", self.build())
        self.row.update(result="confirmed", hardware={"urban": 2})
        self.assertNotIn("posts", self.build())

    def test_changed_count(self):
        self.pin["stalls"] = 3
        with self.assertRaises(ValueError):
            self.build()

    def test_field_dispute_keeps_private_pin_without_model_or_preview(self):
        audit = json.dumps(dict(sites=[self.row])).encode()
        preview = b"offline preview"
        review = dict(status="count conflict", reported=3, note="Revisit.")
        queue = dict(distribution="local only", sites=[dict(id=9, match="confirmed",
                     candidates=["way/1"], stalls=2, layout="count-matched OSM",
                     inventoryReview=review)], auditSha256=hashlib.sha256(audit).hexdigest(),
                     previewSha256=hashlib.sha256(preview).hexdigest())
        link_previews(dict(sites=[self.pin]), queue, audit, preview)
        pin = self.build()
        self.assertEqual(pin["inventoryReview"], review)
        self.assertEqual(pin["stalls"], 2)
        self.assertEqual(pin["at"], [0, 0])
        self.assertFalse({"posts", "scenery", "preview", "v4"} & pin.keys())

    def test_unresolved_candidates_show_only_their_own_observations(self):
        self.row.update(result="review", issues=["capacity disagreement"])
        audit = json.dumps(dict(sites=[self.row])).encode()
        preview = b"offline"
        candidate = dict(osm="way/1", status="current", issues=self.row["issues"], note="Recheck")
        item = dict(id=9, match="review", candidates=["way/1"], candidateReviews=[candidate])
        queue = dict(distribution="local only", sites=[item],
                     auditSha256=hashlib.sha256(audit).hexdigest(),
                     previewSha256=hashlib.sha256(preview).hexdigest())
        atlas = dict(sites=[self.pin])
        link_previews(atlas, queue, audit, preview)
        pin = self.build()
        self.assertEqual(pin["candidateReviews"], [candidate])
        self.assertFalse({"posts", "preview", "v4", "surveyReview"} & pin.keys())
        for changed in [dict(candidate, osm="way/2"), dict(candidate, issues=[])]:
            item["candidateReviews"] = [changed]
            with self.assertRaises(ValueError):
                link_previews(atlas, queue, audit, preview)

    def test_replacement_preserves_the_link_and_hides_disputed_posts_in_the_atlas(self):
        self.row["posts"] = 2
        audit = json.dumps(dict(sites=[self.row])).encode()
        record = dict(id=9, layout="approximate aerial trace", match="confirmed",
                      candidates=["way/1"], stalls=2)
        queue = dict(distribution="local only", sites=[record],
                     auditSha256=hashlib.sha256(audit).hexdigest(),
                     previewSha256=hashlib.sha256(b"page").hexdigest())
        link_previews(dict(sites=[self.pin]), queue, audit, b"page")
        pin = self.build()
        self.assertIn("preview", pin)
        self.assertIn("disputed", pin["status"])
        self.assertFalse({"posts", "scenery", "v4"} & pin.keys())
        self.assertEqual(len(self.site["posts"]), 2)

    def test_private_preview_is_a_snapshot_bound_link_only(self):
        atlas = dict(sites=[self.pin])
        audit = json.dumps(dict(sites=[self.row])).encode()
        preview = b"offline preview"
        record = dict(id=9, layout="approximate aerial trace", match="confirmed",
                      candidates=["way/1"], stalls=2)
        queue = dict(distribution="local only", sites=[record],
                     auditSha256=hashlib.sha256(audit).hexdigest(),
                     previewSha256=hashlib.sha256(preview).hexdigest())
        link_previews(atlas, queue, audit, preview)
        self.assertEqual(self.pin.pop("preview"), hashlib.sha256(b"way/1").hexdigest())
        self.assertNotIn("posts", self.pin)
        for raw, page in [(audit + b" ", preview), (audit, preview + b" ")]:
            with self.assertRaises(ValueError):
                link_previews(atlas, queue, raw, page)
        record["match"] = "mixed"
        link_previews(atlas, queue, audit, preview)
        self.assertNotIn("preview", self.pin)
        record.update(match="confirmed", candidates=["way/2"])
        with self.assertRaises(ValueError):
            link_previews(atlas, queue, audit, preview)
