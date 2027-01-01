import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from chargers import hoop, slab
from explorer import build, genuine, layout, sites
from regional import bay_corners
from vehicles import Model


def extract(name, stations=(), posts=(), points=(), bays=()):
    return {
        "source": f"{name}.osm.pbf",
        "timestamp": "2026-12-30T00:00:00Z",
        "license": "ODbL-1.0",
        "attribution": "© OpenStreetMap contributors",
        "stations": list(stations),
        "posts": list(posts),
        "nearby": {"points": list(points), "bays": list(bays)},
    }


def station(id, x, **tags):
    return {"id": id, "lat_lon": [0, x / 111320], "tags": {"brand": "Tesla"} | tags}


def post(node, x, **tags):
    tags = {"brand": "Tesla"} | tags
    return {"node": node, "version": 1, "lat_lon": [0, x / 111320], "tags": tags}


class ExplorerTest(unittest.TestCase):
    def test_merges_and_attaches(self):
        doc = extract(
            "austria",
            [
                station("way/1", 0, name="Foo Supercharger", capacity="8"),
                station("node/2", 10, **{"socket:type2_combo:output": "250 kW"}),
                station("node/3", 900, name="Bar", website="javascript:alert(1)"),
            ],
            [post(4, 0), post(5, 3), post(6, 6), post(7, 5000), post(8, 5003)],
        )
        foo, bar, loose = sorted(sites([doc]), key=lambda s: s["at"][1])
        self.assertEqual((foo["stalls"], foo["kw"], len(foo["posts"])), (8, 250, 3))
        self.assertNotIn("web", bar)
        self.assertNotIn("stalls", bar)
        self.assertEqual((loose["id"], loose["stalls"]), ("node/7", 2))
        self.assertNotIn("name", loose)

    def test_other_networks(self):
        self.assertFalse(genuine({"operator": "GOFAST", "socket:tesla_supercharger": "1"}))
        self.assertFalse(genuine({"name": "Tesla Destination Charger"}))
        self.assertFalse(genuine({"brand": "Tesla", "socket:type2_combo:output": "22 kW"}))
        self.assertTrue(genuine({"brand": "Tesla", "socket:type2_combo:output": "250 kW"}))
        self.assertTrue(genuine({"brand:wikidata": "Q17089620"}))

    def test_layout_evidence(self):
        def corner(x, y):
            return [y / 111132, x / 111320]

        # Two posts north of their bays, the second without any brand.
        bays = [[corner(x, 0), corner(x + 3, 0), corner(x + 3, -5), corner(x, -5)] for x in (0, 3)]
        doc = extract(
            "austria",
            [station("way/1", 3, capacity="2") | {"outline": [corner(0, 0), corner(6, 0)]}],
            [post(2, 1.5)],
            [{"node": 3, "lat_lon": corner(4.5, 0.4)}],
            bays,
        )
        (site,) = sites([doc])
        self.assertEqual([p[2] for p in site["posts"]], [180, 180])
        self.assertEqual(len(site["bays"]), 2)
        self.assertNotIn("axis", site)
        doc["posts"], doc["nearby"] = [], {"points": [], "bays": []}
        (site,) = sites([doc])
        self.assertEqual(site["axis"], 90)
        self.assertNotIn("posts", site)

    def test_paving_requires_matching_review_and_mapped_row(self):
        outline = [[-0.00001, -0.00001], [0.00005, -0.00001],
                   [0.00005, 0.00004], [-0.00001, 0.00004], [-0.00001, -0.00001]]
        area = station("way/1", 1, capacity="2", **{"ref:tesla": "test"}) | {"outline": outline}
        doc = extract("austria", [area], [post(2, 0), post(3, 3)])
        review = {"station": 1, "capacity": 2, "surface": "grass_paver"}
        self.assertNotIn("pavers", sites([doc])[0])
        with patch.dict("explorer.REVIEWS", {"test": review}):
            self.assertTrue(sites([doc])[0]["pavers"])
            area["id"] = "way/4"
            self.assertNotIn("pavers", sites([doc])[0])
            area["id"] = "way/1"
            doc["posts"].pop()
            self.assertNotIn("pavers", sites([doc])[0])

    def test_paired_v4_requires_complete_isolated_pairs(self):
        outline = [[-.0001,-.0001],[.0001,-.0001],[.0001,.0001],[-.0001,.0001],[-.0001,-.0001]]
        area = station("way/1", 0, capacity="4", **{"ref:tesla":"test","socket:type2_combo:output":"250 kW"}) | {"outline":outline}
        doc = extract("austria", [area], [post(i,x) for i,x in enumerate([0,6,1.5,7.5])])
        review = dict(station=1, capacity=4, generation="v4", mount="paired", surface="block_paving")
        self.assertNotIn("v4", sites([doc])[0])
        with patch.dict("explorer.REVIEWS", {"test":review}):
            item = sites([doc])[0]
            self.assertTrue(item["blockPaving"] and item["v4"])
            self.assertEqual(item["pairs"], [[0,2],[1,3]])
            self.assertEqual([p[2] for p in item["posts"]], [90,90,270,270])
            review["cable_face"] = "west"
            for idx, p in enumerate(doc["posts"]):
                p["lat_lon"] = [(idx % 2 - idx // 2) / 111132, p["lat_lon"][1]]
            reviewed = sites([doc])[0]
            for i,j in reviewed["pairs"]:
                self.assertEqual(reviewed["posts"][i][2],reviewed["posts"][j][2])
                self.assertGreater(reviewed["posts"][i][2],270)
            doc["posts"][3] = post(3,3)
            self.assertNotIn("pairs", sites([doc])[0])
            doc["posts"].pop()
            self.assertNotIn("blockPaving", sites([doc])[0])

    def test_nearby_chargers_need_evidence(self):
        stations = [
            station("node/1", 0, **{"ref:tesla": "a"}),
            station("node/2", 25, **{"ref:tesla": "b"}),
        ]
        posts = [post(4, 10, **{"ref:tesla": "b"})]
        points = [{"node": 5, "lat_lon": [0, 1 / 111320]}]
        a, b = sites([extract("austria", stations, posts, points)])
        self.assertNotIn("posts", a)
        self.assertNotIn("stalls", a)
        self.assertEqual(len(b["posts"]), 1)

    def test_bays_are_not_reused_between_posts(self):
        def corner(x, y):
            return [y / 111132, x / 111320]

        # Both posts are closest to the south bay. Only the second can reach north.
        posts = [corner(-1, 0), corner(1, 0)]
        bays = [
            [corner(0, 0), corner(2, 0), corner(2, -5), corner(0, -5)],
            [corner(1, 1), corner(3, 1), corner(3, 6), corner(1, 6)],
        ]
        headings, spaces = layout([0, 0], posts, bays, None)
        self.assertEqual(headings, [180, 0])
        self.assertEqual(spaces, bays)

    def test_split_bay_edge(self):
        def corner(x, y):
            return [y / 111132, x / 111320]

        bay = [corner(0, 0), corner(2, 0), corner(2, 5), corner(0, 5)]
        split = [*bay[:2], corner(2.01, 2), *bay[2:]]
        self.assertEqual(bay_corners(split), bay)
        split[2] = corner(3, 2)
        self.assertIsNone(bay_corners(split))

    def test_count_only_keeps_boundary_and_excludes_unrelated_bays(self):
        def box(x):
            return [[y / 111132, (x + dx) / 111320] for dx, y in [(0, 0), (2, 0), (2, 5), (0, 5)]]

        outline = box(0) + [box(0)[0]]
        station_area = station("way/1", 1, capacity="1") | {"outline": outline}
        (site,) = sites([extract("austria", [station_area], bays=[box(0), box(30)])])
        self.assertEqual(site["outline"], outline)
        self.assertEqual(len(site["bays"]), 1)
        self.assertNotIn("posts", site)
        (site,) = sites([extract("austria", [station("node/1", 1, capacity="16")], bays=[box(30)])])
        self.assertEqual(site["stalls"], 16)
        self.assertNotIn("posts", site)
        self.assertNotIn("bays", site)

    def test_posts_face_outward(self):
        # Inward panels shade themselves once the scene casts shadows.
        for post, parts in ((hoop, (("enamel", 2), ("brushed", 0))), (slab, (("enamel", 0),))):
            model = Model(post.__name__)
            post(model)
            for material, axis in parts:
                points, normals, _ = model.nodes["Body"][1][material]
                broad = [(p, n) for p, n in zip(points, normals) if abs(n[axis]) > 0.7]
                self.assertTrue(broad)
                for p, n in broad:
                    self.assertGreater(p[axis] * n[axis], 0, (post.__name__, material))

    def test_border_overlap(self):
        shared = station("node/1", 0, name="Border")
        big = extract("switzerland", [shared, station("node/2", 9000)])
        found = sites([big, extract("liechtenstein", [shared])])
        self.assertEqual([s["region"] for s in found], ["Liechtenstein", "Switzerland"])

    def test_refuses_other_sources(self):
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "inventory.json"
            file.write_text(json.dumps({"stations": []}))
            with self.assertRaises(ValueError):
                build([file])


if __name__ == "__main__":
    unittest.main()
