import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from regional import extract, is_post, reconcile, rows


def point(node, x, y, **tags):
    return {"node": node, "lat_lon": [y / 111132, x / 111320], "tags": tags}


SITE = {
    "id": "sci:1",
    "locationId": "foo",
    "status": "OPEN",
    "lat_lon_e7": [0, 0],
    "capacity": 1,
}


class RegionalTest(unittest.TestCase):
    def test_extract_keeps_hardware_even_on_nearby_points(self):
        tags = {"manufacturer": "Tesla", "manufacturer:model": "Supercharger V4",
                "generation": "4", "surface": "paving_stones"}
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "sample.osm"
            dest = Path(tmp) / "sample.json"
            nodes = []
            for node, extra in enumerate([
                {"amenity": "charging_station", "brand": "Tesla Supercharger"},
                {"man_made": "charge_point", "brand": "Tesla Supercharger"},
                {"man_made": "charge_point"},
            ], 1):
                fields = "".join(f'<tag k="{k}" v="{v}"/>' for k, v in (tags | extra).items())
                nodes.append(f'<node id="{node}" lat="0" lon="0.0000{node}">{fields}</node>')
            source.write_text('<osm version="0.6">' + "".join(nodes) + "</osm>")
            extract(source, dest)
            doc = json.loads(dest.read_text())
        for group in [doc["stations"], doc["posts"], doc["nearby"]["points"]]:
            self.assertTrue(tags.items() <= group[0]["tags"].items())

    def test_extract_keeps_station_description_without_widening_post_tags(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "sample.osm"
            dest = Path(tmp) / "sample.json"
            source.write_text(
                '<osm version="0.6">'
                '<node id="1" lat="0" lon="0">'
                '<tag k="amenity" v="charging_station"/>'
                '<tag k="brand" v="Tesla Supercharger"/>'
                '<tag k="description" v="Spittal an der Drau Supercharger"/>'
                '</node>'
                '<node id="2" lat="0" lon="0.0001">'
                '<tag k="man_made" v="charge_point"/>'
                '<tag k="brand" v="Tesla Supercharger"/>'
                '<tag k="description" v="Post description"/>'
                '</node>'
                '</osm>'
            )
            extract(source, dest)
            doc = json.loads(dest.read_text())
        self.assertEqual(doc["stations"][0]["tags"]["description"],
                         "Spittal an der Drau Supercharger")
        self.assertNotIn("description", doc["posts"][0]["tags"])

    def test_no_station_centroids_or_ac(self):
        self.assertFalse(
            is_post({"amenity": "charging_station", "name": "Tesla Supercharger"})
        )
        self.assertFalse(
            is_post(
                {"man_made": "charge_point", "operator": "Tesla", "socket:type2": "1"}
            )
        )
        self.assertTrue(
            is_post({"man_made": "charge_point", "brand": "Tesla Supercharger"})
        )

    def test_references_and_status(self):
        post = point(
            5, 75, 0, website="https://www.tesla.com/findus/location/supercharger/foo"
        )
        joined, rejected = reconcile([SITE], {5: post})
        self.assertEqual(joined["sci:1"]["review"], [])
        self.assertFalse(rejected)
        for site in [
            SITE | {"status": "PLAN"},
            SITE | {"locationId": "bar"},
            SITE | {"lat_lon_e7": [20000, 0]},
        ]:
            self.assertFalse(reconcile([site], {5: post})[0])

    def test_conflicting_ids(self):
        post = point(
            1,
            1,
            0,
            website="https://www.tesla.com/findus/location/supercharger/foo",
            **{"ref:tesla": "bar"},
        )
        self.assertFalse(reconcile([SITE], {1: post})[0])

    def test_contact_conflict_blocks_proximity_fallback(self):
        url = "https://www.tesla.com/findus/location/supercharger/"
        post = point(1, 0, 0, website=url + "foo", **{"contact:website": url + "other"})
        joined, rejected = reconcile([SITE], {1: post})
        self.assertFalse(joined)
        self.assertIn("conflicting Tesla references", str(rejected))

    def test_no_proximity_guess_between_sites(self):
        other = SITE | {"id": "sci:2", "locationId": "bar", "lat_lon_e7": [1000, 0]}
        posts = {1: point(1, 0, 2)}
        self.assertFalse(reconcile([SITE, other], posts)[0])
        self.assertIn("proximity match", reconcile([SITE], posts)[0]["sci:1"]["review"])

    def test_duplicate_or_multi_stall_points(self):
        self.assertFalse(reconcile([SITE], {1: point(1, 0, 1), 2: point(2, 0, 1.5)})[0])
        self.assertFalse(reconcile([SITE], {1: point(1, 0, 1, capacity="10")})[0])

    def test_rows_are_separate_across_gaps_and_decks(self):
        posts = [
            point(i + 10 * j, 3 * i, y, level=l)
            for j, (y, l) in enumerate([(0, "0"), (7, "0"), (0, "1")])
            for i in [0, 1, 2, 5, 6, 7]
        ]
        self.assertEqual(len(rows(posts)), 6)
        self.assertEqual(rows(posts), rows(posts[::-1]))
        self.assertEqual(rows(posts[:2]), [])

    def test_large_rows(self):
        for size in (4, 12, 32, 64, 128):
            self.assertEqual(
                len(rows([point(i, 3 * i, 0) for i in range(size)])[0]["nodes"]), size
            )
