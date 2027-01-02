import unittest

from conversions import conversion, resolve, resolve_retired, retired


class Conversions(unittest.TestCase):
    def setUp(self):
        self.tags = {"amenity": "charging_station", "brand": "Tesla Supercharger",
                     "capacity": "4", "ref:tesla": "test"}
        self.site = {"id": "way/2", "at": [1, 2], "stalls": 4,
                     "web": "https://www.tesla.com/findus/location/supercharger/Test",
                     "outline": [[.9999, 1.9999], [1.0001, 1.9999], [1, 2.0001]]}
        self.old = dict(id=1, version=5, lat=1, lon=2, tags=dict(self.tags))
        self.node = dict(id=1, version=6, changeset=7, visible=False)
        self.way = dict(id=2, version=1, changeset=7, tags=self.tags, nodes=[3, 4, 5, 3])

    def proof(self):
        return conversion(self.site, self.old, self.node, self.way, self.way)

    def test_secondary_display_name_is_not_a_location_id(self):
        base = "https://www.tesla.com/findus/location/supercharger/"
        self.tags["contact:website"] = base + "Town%20-%20Self%20Serve"
        self.assertIsNotNone(self.proof())
        self.tags["contact:website"] = base + "other"
        self.assertIsNone(self.proof())

    def test_renames_require_an_unbroken_station_history_and_no_other_claim(self):
        self.site["web"] = self.site["web"].replace("Test", "Renamed")
        renamed = dict(self.way, version=2, changeset=8, tags=dict(self.tags, **{"ref:tesla": "renamed"}))
        current = dict(renamed, version=3, changeset=9)
        data = {"node": {0: self.node, 5: self.old}, "way": {0: current, 1: self.way, 2: renamed}}

        def run(*claimed):
            def load(kind, keys):
                return {(n, v): data[kind][v] for n, v in keys}
            return resolve({2: 1}, {"way/2": self.site}, load, claimed)

        self.assertIsNone(conversion(self.site, self.old, self.node, self.way, current))
        proof = run()["way/2"]
        self.assertEqual((proof["previousLocationId"], proof["renameVersion"]), ("test", 2))
        self.assertEqual(run("test"), {})
        for key, value in [("capacity", "6"), ("ref:tesla", "third"), ("amenity", "parking")]:
            data["way"][2] = dict(renamed, tags=renamed["tags"] | {key: value})
            self.assertEqual(run(), {})
        for nodes in ([3, 4, 5, 6], [3, 6, 7, 3]):
            data["way"][2] = dict(renamed, nodes=nodes)
            self.assertEqual(run(), {})

    def test_single_point_correction_follows_a_documented_reduction(self):
        self.site["posts"] = [[1, 2, 90]]
        self.way["uid"] = 5
        reduced = dict(self.old, version=6, changeset=7, uid=5,
                       tags=dict(self.tags, capacity="1"), timestamp="2026-05-01T11:45:00Z")
        final = dict(reduced, version=7, changeset=8, timestamp="2026-05-01T11:47:00Z",
                     tags={"man_made": "charge_point", "ref:tesla": "test", "capacity": "1"})
        data = {"node": {0: final, 6: reduced, 5: self.old}, "way": {0: self.way, 1: self.way}}

        def lookup(kind, keys):
            return {(n, v): data[kind][v] for n, v in keys}

        def run():
            return resolve({2: 1}, {"way/2": self.site}, lookup)

        proof = run()["way/2"]
        self.assertEqual((proof["link"], proof["changeset"], proof["postChangeset"]), ("post", 7, 8))
        for obj, key, value in [(final, "uid", 9), (final, "lat", 1.00001),
                                (final, "timestamp", "2026-05-02T11:47:00Z"),
                                (reduced["tags"], "capacity", "2"), (self.old["tags"], "capacity", "3"),
                                (self.old["tags"], "ref:tesla", "another"), (self.site, "posts", [])]:
            old = obj[key]
            obj[key] = value
            self.assertEqual(run(), {})
            obj[key] = old

    def test_deleted_requires_common_edit_no_contradictions_and_local_evidence(self):
        self.assertEqual(self.proof()["link"], "deleted")
        for key, value in [("changeset", 8), ("id", 2), ("version", 7)]:
            original = self.node[key]
            self.node[key] = value
            self.assertIsNone(self.proof())
            self.node[key] = original
        self.old["tags"]["ref:tesla"] = "rival"
        self.assertIsNone(self.proof())
        del self.old["tags"]["ref:tesla"]
        self.assertEqual(self.proof()["link"], "enclosed")
        self.old["lon"] += .0002
        self.assertIsNone(self.proof())
        self.old["lon"] = 2
        self.old["tags"]["capacity"] = "3"
        self.assertIsNone(self.proof())

    def test_retained_node_needs_direct_membership(self):
        self.node.update(visible=True, lat=1, lon=2)
        self.assertIsNone(self.proof())
        self.way["nodes"][1] = 1
        self.assertEqual(self.proof()["link"], "boundary")
        self.node["tags"] = self.tags
        self.assertIsNone(self.proof())

    def test_find_us_query_must_agree_across_every_revision(self):
        self.site["web"] = "https://tesla.com/en_GB/findus?bounds=1&location=Test"
        self.old["tags"].pop("ref:tesla")
        self.old["tags"]["website"] = "https://www.tesla.com/findus?location=test"
        self.assertEqual(self.proof()["link"], "deleted")
        self.old["tags"]["website"] += "&location=other"
        self.assertIsNone(self.proof())
        self.old["tags"]["website"] = "https://tesla.com/charging/guest/site/other"
        self.assertIsNone(self.proof())

    def test_destination_name_requires_matched_high_power_supercharger(self):
        self.old["tags"].update(name="Tesla Destination Charger", website=self.site["web"])
        self.assertIsNone(self.proof())
        self.old["tags"]["socket:type2_combo:output"] = "150 kW"
        self.assertEqual(self.proof()["link"], "deleted")
        self.old["tags"]["website"] = self.site["web"] + "other"
        self.assertIsNone(self.proof())

    def test_untagged_boundary_node_must_remain_a_member(self):
        self.way["nodes"][1] = 1
        self.node.update(visible=True, lat=1, lon=2)
        latest = dict(self.node, version=7, changeset=8)
        current = dict(self.way, version=2, changeset=8)
        data = {"node": {0: latest, 6: self.node, 5: self.old}, "way": {0: current, 1: self.way}}

        def lookup(kind, keys):
            return {(n, v): data[kind][v] for n, v in keys}

        def run():
            return resolve({2: 1}, {"way/2": self.site}, lookup)

        self.assertEqual(run()["way/2"]["link"], "boundary")
        current["nodes"] = [3, 4, 5, 3]
        self.assertEqual(run(), {})

    def test_follow_a_retagged_point_only_at_the_same_position(self):
        self.node.update(visible=True, lat=1, lon=2, tags={"man_made": "charge_point"})
        self.site["posts"] = [[1, 2, 90]]
        latest = dict(self.node, version=7, changeset=8)
        data = {"node": {0: latest, 6: self.node, 5: self.old}, "way": {0: self.way, 1: self.way}}

        def lookup(kind, keys):
            return {(n, v): data[kind][v] for n, v in keys}

        def run():
            return resolve({2: 1}, {"way/2": self.site}, lookup)

        self.assertEqual(run()["way/2"]["link"], "post")
        latest["lat"] = 1.00001
        self.assertEqual(run(), {})

    def test_retired_pin_needs_a_clean_history_at_the_same_station(self):
        first = dict(self.old, version=1, tags=dict(self.tags))
        gone = dict(id=1, version=2, changeset=8, visible=False)
        proof = retired(self.site, [first, gone])
        self.assertEqual((proof["link"], proof["nodeVersion"], proof["changeset"]), ("retired", 2, 8))
        self.assertIsNone(retired(self.site, [first]))
        self.assertIsNone(retired(self.site, [first, dict(gone, version=3)]))
        self.assertIsNone(retired(self.site, [dict(first, lat=1.001), gone]))
        other = [dict(first, tags=self.tags | {"ref:tesla": "other"}),
                 dict(first, version=2), dict(gone, version=3)]
        self.assertEqual(retired(self.site, other)["formerIds"], ["other"])
        self.assertIsNone(retired(self.site, other, claimed={"other"}))
        self.assertIsNone(retired(self.site, other, [{"id": "way/9", "at": [1.005, 2]}]))
        bare = dict(first, tags={k: v for k, v in self.tags.items() if k != "ref:tesla"})
        rival = {"id": "way/9", "at": [1.005, 2]}
        self.assertIsNotNone(retired(self.site, [bare, gone], [self.site]))
        self.assertIsNone(retired(self.site, [bare, gone], [self.site, rival]))
        self.assertIsNotNone(retired(self.site, [first, gone], [self.site, rival]))
        unnamed = dict(bare, tags={"amenity": "charging_station"})
        self.assertIsNone(retired(self.site, [unnamed, gone]))

        data = {0: gone, 1: first}
        found = resolve_retired({"way/2": 1}, {"way/2": self.site},
                                lambda kind, keys: {(n, v): data[v] for n, v in keys})
        self.assertEqual(found, {"way/2": proof})
