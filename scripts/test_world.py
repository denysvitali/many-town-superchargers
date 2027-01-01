import unittest

from world import add_parking, extract, merge, parking_query


def snapshot(*elements):
    return {"osm3s": {"copyright": "www.openstreetmap.org", "timestamp_osm_base": "2027-01-01"},
            "elements": list(elements)}


def station(key, x, **extra):
    return {"id": key, "type": "node", "lat": -1, "lon": x, "tags": {
        "amenity": "charging_station", "brand": "Tesla Supercharger", **extra}}


class WorldTest(unittest.TestCase):
    def test_public_merge_preserves_geometry_and_separate_sites(self):
        original = {"id": "way/1", "at": [-1, 1], "posts": [[-1, 1, 90]], "region": "A"}
        doc = {"license": "ODbL-1.0", "attribution": "OpenStreetMap contributors",
               "updated": "2026-12-31", "sites": [original]}
        data = snapshot(station(2, 1.00001), station(3, 1.5, branch="Downtown"))
        index = {"features": [{"properties": {"name": "Test", "iso3166-1:alpha2": ["XX"]},
                              "geometry": {"type": "Polygon",
                                           "coordinates": [[[1, -2], [2, -2], [2, 0], [1, 0], [1, -2]]]}}]}
        other, same = merge(doc, data, index)["sites"]
        self.assertEqual(same, original)
        self.assertEqual((other["region"], other["countryCode"]), ("Test", "XX"))
        self.assertIn("Downtown", other["name"])
        self.assertNotIn("posts", other)
        with self.assertRaises(ValueError):
            merge(doc | {"license": "private"}, data, index)

    def test_world_hardware_and_surface_outline(self):
        area = {"id": 1, "type": "way",
                "tags": station(1, 0, surface="paving_stones", generation="4")["tags"],
                "geometry": [{"lat": y, "lon": x} for x, y in
                             [(0, -1), (.001, -1), (.001, -.999), (0, -.999), (0, -1)]]}
        post = {"id": 2, "type": "node", "lat": -1, "lon": .0001,
                "tags": {"man_made": "charge_point", "brand": "Tesla Supercharger",
                         "manufacturer:model": "Supercharger V4"}}
        (site,), _ = extract(snapshot(area, post))
        self.assertTrue(site["v4"] and site["blockPaving"])
        self.assertEqual(site["posts"], [[-1, .0001, 0]])
        self.assertEqual(len(site["outline"]), 5)
        post["tags"].update(model="V3", surface="concrete")
        (site,), _ = extract(snapshot(area, post))
        self.assertNotIn("v4", site)
        self.assertNotIn("blockPaving", site)
        (site,), _ = extract(snapshot(area))
        self.assertNotIn("posts", site)
        self.assertNotIn("blockPaving", site)

    def test_reject_partial_response(self):
        with self.assertRaises(ValueError):
            extract(snapshot() | {"remark": "runtime error"})

    def test_global_tags_and_missing_center(self):
        found, _ = extract(snapshot(
            station(1, 0, name="特斯拉超级充电站", brand="特斯拉"),
            station(2, 1, name="特斯拉目的地充电站"),
            station(3, 2, brand="Other", **{"socket:tesla_supercharger": "2"}),
            {"type": "relation", "id": 4, "tags": station(4, 0)["tags"]},
            {"type": "way", "id": 5, "tags": station(5, 3)["tags"], "center": {"lat": -1, "lon": 3}},
        ))
        self.assertEqual({s["id"] for s in found}, {"node/1", "way/5"})

    def test_neighbouring_spaces_do_not_become_chargers(self):
        site = {"id": "way/2", "at": [0, 0], "posts": [[0, 0, 90]], "stalls": 1}
        self.assertIn("way(id:2)", parking_query([site]))
        ring = [{"lat": y, "lon": x} for x, y in
                [(0, 0), (0, .000045), (.000022, .000045), (.000022, 0), (0, 0)]]
        way = {"geometry": ring, "tags": {"amenity": "parking_space"}}
        add_parking([site], snapshot(way, way | {"tags": way["tags"] | {"parking_space": "charging"}}))
        self.assertEqual(len(site["parkingSpaces"]), 1)
        self.assertEqual(site["stalls"], 1)
        self.assertNotIn("bays", site)
        add_parking([site], snapshot(way | {"tags": {"amenity": "parking"}}))
        self.assertEqual(len(site["parkingLots"]), 1)
