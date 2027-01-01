import unittest
from atlas import join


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
