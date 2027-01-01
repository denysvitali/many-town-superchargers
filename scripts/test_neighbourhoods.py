import tempfile
import unittest
from pathlib import Path

from neighbourhoods import assemble, process


def point(i):
    return dict(
        type="node",
        id=i + 10,
        lat=0,
        lon=i * 0.00003,
        tags={"man_made": "charge_point", "name": "Tesla Supercharger"},
    )


class Neighbourhoods(unittest.TestCase):
    def setUp(self):
        self.site = dict(id="way/1", at=[0, 0], stalls=2)

    def test_mapped_space_without_posts(self):
        ring = [(0, 0), (24, 0), (24, 46), (0, 46), (0, 0)]
        space = dict(
            type="way",
            tags={"amenity": "parking_space"},
            geometry=[dict(lat=x / 1e6, lon=y / 1e6) for x, y in ring],
        )
        ctx = assemble(self.site, [space])
        self.assertEqual(ctx["parkingSpaces"], [ctx["frame"]])
        self.assertNotIn("posts", self.site)
        cabinet = dict(
            space, tags={"man_made": "street_cabinet", "street_cabinet": "power"}
        )
        buildings = assemble(self.site, [space, cabinet])["buildings"]
        self.assertEqual(buildings[0]["kind"], "power_cabinet")
        self.assertEqual(buildings[0]["height"], 2.2)
        space["tags"]["location"] = "underground"
        self.assertIsNone(assemble(self.site, [space]))

    def test_roof_uses_total_height_and_long_axis(self):
        ring = [(0, 0), (100, 0), (100, 200), (0, 200), (0, 0)]
        tags = {
            "building": "house",
            "roof:shape": "gabled",
            "height": "9",
            "roof:height": "3",
            "roof:colour": "#AAbB00",
        }
        house = dict(
            type="way",
            tags=tags,
            geometry=[dict(lat=x / 1e6, lon=y / 1e6) for x, y in ring],
        )

        def building():
            return assemble(self.site, [house])["buildings"][0]

        self.assertEqual(building()["ridge"], [1, 3, 0])
        self.assertEqual(building()["height"], 9)
        self.assertEqual(building()["roofColour"], "#aabb00")
        tags["roof:orientation"] = "across"
        self.assertEqual(building()["ridge"][0], 0)
        del tags["height"]
        self.assertEqual(building()["height"], 8)
        tags["roof:height"] = "0"
        house["geometry"][2]["lat"] = 0.00004
        self.assertNotIn("ridge", building())

    def test_complete_branded_set(self):
        for items in (
            [point(1)],
            [point(1), point(1)],
            [point(1), dict(point(2), tags={})],
        ):
            self.assertIsNone(assemble(self.site, items))
        assemble(self.site, [point(1), point(2)])
        self.assertEqual(
            [p[:2] for p in self.site["posts"]], [[0, 0.00003], [0, 0.00006]]
        )

    def test_other_station_outside_batch(self):
        data = dict(
            osm3s=dict(copyright="openstreetmap.org"), elements=[point(1), point(2)]
        )
        other = dict(self.site, id="node/3")
        with tempfile.TemporaryDirectory() as tmp:
            process([self.site], data, Path(tmp), [self.site, other])
            self.assertNotIn("posts", self.site)
            with self.assertRaises(ValueError):
                process([self.site], dict(data, remark="timeout"), Path(tmp))
