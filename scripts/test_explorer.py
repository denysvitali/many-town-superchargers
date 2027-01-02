import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from shapely import Polygon

from chargers import hoop, slab
from explorer import build, genuine, layout, sites, station_name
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
    def test_single_row_faces_into_station_without_bays(self):
        def headings(ring, xs=(0, 3, 6), capacity="3"):
            area = station("way/1", 3, capacity=capacity)
            area["outline"] = [[y / 111132, x / 111320] for x, y in ring + ring[:1]]
            doc = extract("test", [area], [post(i, x) for i, x in enumerate(xs)])
            return [p[2] for p in sites([doc])[0]["posts"]]

        south = [(-1, .5), (7, .5), (7, -5), (-1, -5)]
        self.assertEqual(headings(south), [180] * 3)
        self.assertEqual(headings(south[::-1], (6, 0, 3)), [180] * 3)
        # Keep the existing undirected fallback for ambiguous and incomplete rows.
        self.assertEqual(headings(south, capacity="4"), [0] * 3)
        self.assertEqual(headings(south, (0, 1, 6)), [0] * 3)
        both = [(-1, 5), (7, 5), (7, -5), (-1, -5)]
        self.assertEqual(headings(both), [0] * 3)
        # The apparent south bay for the middle post crosses a notch.
        notch = south[:3] + [(4, -5), (4, -2), (2, -2), (2, -5)] + south[3:]
        self.assertEqual(headings(notch), [0] * 3)

    def test_rows_on_distinct_station_edges_face_the_aisle(self):
        def point(x, y):
            return [y / 111132, x / 111320]

        ring = [point(x, y) for x, y in [(0, 0), (10, 0), (10, 14), (0, 14)]]
        posts = [point(x, y) for x in (2, 5, 8) for y in (13.6, .4)]
        for order in (ring, ring[::-1]):
            turns, spaces = layout([0, 0], posts, [], Polygon(order))
            self.assertEqual(turns, [180, 0] * 3)
            self.assertFalse(spaces)
        # Reject an unsupported edge, a post on a corner and an incomplete inventory.
        for row in (posts[:-1], posts[1:] + [point(.4, 13.6)], posts[1:] + [point(2, 12)]):
            turns, _ = layout([0, 0], row, [], Polygon(ring))
            self.assertNotIn(180, turns)
        turns, _ = layout([0, 0], posts, [], Polygon(ring), allow_pairs=False)
        self.assertEqual(turns, [0] * 6)

    def test_inset_rows_need_an_unbroken_shared_aisle(self):
        def point(x, y):
            return [y / 111132, x / 111320]

        def heads(width=10, depth=20, shift=0, notch=False, **kwargs):
            ring = [(0, 0), (width, 0), (width, depth), (0, depth)]
            if notch:
                ring += [(0, 10), (4, 10), (4, 8), (0, 8)]
            posts = [point(x + shift, depth - 2) for x in (1.5, 4.5, 7.5)]
            posts += [point(x, 1.5) for x in (2, 5, 8)]
            area = Polygon([point(*p) for p in ring])
            turns, spaces = layout([0, 0], posts, [], area, **kwargs)
            self.assertFalse(spaces)
            return turns

        self.assertEqual(heads(), [180] * 3 + [0] * 3)
        for turns in (heads(width=18, shift=7), heads(depth=13), heads(depth=35),
                      heads(notch=True), heads(allow_pairs=False)):
            self.assertEqual(turns, [0] * 6)

    def test_station_contact_needs_an_uncontested_tesla_location(self):
        url = "https://tesla.com/de_DE/findus/location/supercharger/Town_X-1"

        def entry(contact, **other):
            tags = {"contact:website": contact, "name": "Tesla Supercharger", **other}
            return sites([extract("test", [station("way/1", 0, **tags)])])[0].get("web")

        self.assertEqual(entry(url, **{"ref:tesla": "town_x-1"}), url)
        self.assertEqual(entry(url, website="https://example.org/parking"), url)
        self.assertIsNone(entry(url, **{"ref:tesla": "other"}))
        self.assertIsNone(entry(url, website=url + "2"))
        for invalid in (url.replace("tesla.com", "tesla.com.example.org"),
                        url.replace("https:", "http:"), url + "?location=other",
                        url.replace("supercharger", "charger"), "https://tesla.com/"):
            self.assertIsNone(entry(invalid))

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

    def test_description_is_a_name_only_when_it_names_a_station(self):
        def name(**tags):
            (site,) = sites([extract("x", [station("node/1", 0, **tags)])])
            return site.get("name")

        self.assertEqual(name(name="Named", description="Other"), "Named")
        self.assertEqual(name(**{"addr:city": "Town", "description": "Place Supercharger"}), "Town")
        self.assertEqual(name(description="Spittal an der Drau Supercharger"),
                         "Spittal an der Drau Supercharger")
        self.assertEqual(name(description="Tesla Supercharger Kungälv"), "Tesla Supercharger Kungälv")
        self.assertIsNone(name(description="Tesla Supercharger"))
        self.assertIsNone(name(description="Supercharger"))
        self.assertIsNone(name(description="8 Charging stations. Installed but not active."))
        self.assertEqual(station_name({"description": "  Spittal\n Supercharger  "}),
                         "Spittal Supercharger")

    def test_power_entered_as_capacity_is_not_a_station_size(self):
        def stalls(**tags):
            return sites([extract("x", [station("way/1", 0, name="Supercharger", **tags)])])[0].get("stalls")

        self.assertIsNone(stalls(capacity="250"))
        self.assertEqual(stalls(capacity="250", **{"socket:type2_combo": "8"}), 8)
        self.assertEqual(stalls(capacity="164"), 164)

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
            area["tags"].update(surface="grass_paver", model="V3")
            item = sites([doc])[0]
            self.assertNotIn("pavers", item)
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

    def test_model_consensus_and_power_conflicts(self):
        output = "socket:type2_combo:output"
        area = station("way/1", 0, capacity="2", **{output: "250 kW"})
        model = {"manufacturer:model": "Tesla Supercharger V4"}
        doc = extract("a", [area], [post(1, 0, **model), post(2, 3, generation="4")])
        self.assertTrue(sites([doc])[0]["v4"])
        for tags in [{}, {"model": "V3"}, {"model": "V4;V3"}, {"model": "V40"},
                     {"model": "V4", "manufacturer": "Other"}]:
            doc["posts"][1] = post(2, 3, **tags)
            self.assertNotIn("v4", sites([doc])[0])
        area["tags"].update(model)
        doc["posts"][1] = post(2, 3)
        self.assertTrue(sites([doc])[0]["v4"])
        doc["stations"].append(station("node/3", 1, **{"manufacturer:model": "V2"}))
        self.assertNotIn("v4", sites([doc])[0])
        doc["stations"] = []
        self.assertNotIn("v4", sites([doc])[0])  # Loose first post is no station.
        doc["posts"] = [post(1, 0, **{output: "325 kW"}), post(2, 3, **{output: "150 kW"})]
        item = sites([doc])[0]
        self.assertEqual(item["kw"], 325)
        self.assertNotIn("v4", item)
        doc["posts"].pop()
        self.assertTrue(sites([doc])[0]["v4"])
        doc["posts"][0]["tags"][output] = "150 kW;325 kW"
        self.assertNotIn("v4", sites([doc])[0])
        doc["posts"][0]["tags"][output] = "325 kW"
        doc["posts"][0]["tags"]["model"] = "Supercharger V3"
        self.assertNotIn("v4", sites([doc])[0])

    def test_surface_and_unbranded_evidence(self):
        station_way = station("way/1", 0, surface="paving_stones")
        point = {"node": 2, "lat_lon": [0, 0], "tags": {"model": "V4"}}
        doc = extract("a", [station_way], points=[point])
        item = sites([doc])[0]
        for key in ("posts", "v4", "blockPaving"):
            self.assertNotIn(key, item)
        station_way["outline"] = [[-1,-1], [-1,1], [1,1], [1,-1], [-1,-1]]
        item = sites([doc])[0]
        self.assertTrue(item["blockPaving"] and item["v4"])
        point["tags"]["surface"] = "asphalt"
        self.assertNotIn("blockPaving", sites([doc])[0])
        del station_way["tags"]["surface"]
        point["tags"]["surface"] = "grass_paver"
        self.assertTrue(sites([doc])[0]["pavers"])
        station_way["tags"]["capacity"] = "2"
        self.assertNotIn("pavers", sites([doc])[0])
        self.assertNotIn("v4", sites([doc])[0])

    def test_missing_interior_bay_only_reverses_with_matching_support(self):
        def box(x1, x2, y1, y2):
            return [[y / 111132, x / 111320] for x, y in
                    ((x1, y1), (x1, y2), (x2, y2), (x2, y1))]

        row = [[0, x / 111320] for x in (0, 3, 6)]
        bays = [box(-1, 1, -5, 0), box(5, 7, -5, 0)]
        area = Polygon(box(-2, 8, -6, .5))
        self.assertEqual(layout([0, 0], row, bays, area), ([180] * 3, bays))
        self.assertEqual(layout([0, 0], row, bays, area, require_complete=True), ([], []))
        self.assertEqual(layout([0, 0], row, bays, area, allow_pairs=False)[0], [180, 0, 180])
        both = Polygon(box(-2, 8, -6, 6))
        self.assertEqual(layout([0, 0], row, bays, both)[0], [180, 0, 180])
        self.assertEqual(layout([0, 0], row, bays[:1], area)[0], [180, 0, 0])
        opposed = [bays[0], box(5, 7, 0, 5)]
        self.assertEqual(layout([0, 0], row, opposed, area)[0], [180, 0, 0])
        missing_end = [bays[0], box(2, 4, -5, 0)]
        self.assertEqual(layout([0, 0], row, missing_end, area)[0], [180, 180, 0])

    def test_repeated_back_to_back_pairs_only_change_unmatched_turns(self):
        points = [[y / 111132, x / 111320] for x in (0, 3) for y in (0, 1)]
        bay = [[y / 111132, x / 111320] for x, y in
               [(-1, 2.5), (1, 2.5), (1, 7.5), (-1, 7.5)]]
        self.assertEqual(layout([0, 0], points, [bay], None)[0], [180, 0, 180, 0])
        self.assertEqual(layout([0, 0], points[::-1], [], None)[0], [0, 180, 0, 180])
        self.assertEqual(layout([0, 0], points[:2], [], None)[0], [90, 90])
        side = [[0, x / 111320] for x in (0, 1, 4, 5)]
        self.assertEqual(layout([0, 0], side, [], None)[0], [0] * 4)
        posts = [post(i, 0) | {"lat_lon": p} for i, p in enumerate(points)]
        doc = extract("a", [station("way/1", 0, capacity="5")], posts)
        self.assertEqual([p[2] for p in sites([doc])[0]["posts"]], [90] * 4)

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
