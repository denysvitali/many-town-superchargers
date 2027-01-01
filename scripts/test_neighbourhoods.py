import tempfile
import unittest
from pathlib import Path

from neighbourhoods import assemble, charging_layout, process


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

    def test_late_outline_revisits_unpaired_perimeter_rows_only(self):
        outline = [[0, 0], [0, .00012], [.00014, .00012], [.00014, 0]]
        positions = [[lat, .00003 * i] for lat in (.000135, .000005) for i in (1, 2, 3)]
        nodes = [dict(point(i), lat=y, lon=x) for i, (y, x) in enumerate(positions)]
        original = [p + [0] for p in positions]
        site = dict(self.site, stalls=6, outline=outline, posts=original)
        updated = dict(site)
        charging_layout(updated, nodes, [], [])
        self.assertEqual([p[2] for p in updated["posts"]], [180] * 3 + [0] * 3)
        self.assertEqual([p[:2] for p in updated["posts"]], positions)
        for changes, evidence in [({"pairs": [[0, 1]]}, nodes), ({}, nodes[:-1])]:
            unchanged = site | changes
            charging_layout(unchanged, evidence, [], [])
            self.assertEqual(unchanged["posts"], original)

    def test_complete_only_exact_mapped_bay_supersets(self):
        def space(i):
            x = i * 30
            return [
                [y / 1e6, (x + dx) / 1e6]
                for y, dx in [(0, -12), (0, 12), (46, 12), (46, -12)]
            ]

        first, second = space(1), space(2)
        nodes = [point(1), point(2)]
        original = [[0, node["lon"], 90] for node in nodes]
        outline = [
            [-0.00001, 0],
            [-0.00001, 0.0002],
            [0.00006, 0.0002],
            [0.00006, 0],
        ]
        site = dict(self.site, posts=original, outline=outline, bays=[first])
        updated = dict(site)
        charging_layout(updated, nodes, [second, first[::-1]], [])
        self.assertEqual(updated["bays"], [first, second])
        self.assertEqual(updated["posts"], [[0, node["lon"], 0] for node in nodes])

        for changes, evidence, spaces in [
            ({}, nodes, [first, first[::-1]]),
            ({}, nodes, [space(1.01), second]),
            ({}, nodes, [first, second, space(3)]),
            ({}, nodes, [first, space(4)]),  # Inside outline, no matching post.
            ({}, nodes, [first, space(1.1)]),  # Both near just the first post.
            ({}, nodes[:1], [first, second]),
            ({}, nodes + [nodes[0]], [first, second]),
            ({"stalls": 3}, nodes, [first, second]),
            ({"pairs": [[0, 1]]}, nodes, [first, second]),
            ({"outline": None}, nodes, [first, second]),
            ({"outline": [[x / 4, y] for x, y in outline]}, nodes, [first, second]),
        ]:
            with self.subTest(changes=changes, evidence=evidence, spaces=spaces):
                unchanged = dict(site, **changes)
                charging_layout(unchanged, evidence, spaces, [])
                self.assertEqual(unchanged["bays"], [first])
                self.assertEqual(unchanged["posts"], original)

    def test_world_shards_and_replay(self):
        from unittest.mock import patch
        from neighbourhoods import Snapshots, batches, query

        sites = [dict(self.site, id=f"way/{i}") for i in range(340)]
        one = list(batches(sites))
        self.assertEqual(one, list(batches(sites[::-1])))
        self.assertCountEqual(
            [s["id"] for batch in one for s in batch], [s["id"] for s in sites]
        )
        data = dict(osm3s=dict(copyright="openstreetmap.org"), elements=[])
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("neighbourhoods.download", return_value=data) as request,
        ):
            body = query(one[0])
            self.assertEqual(Snapshots(Path(tmp)).read(body), data)
            self.assertEqual(Snapshots(Path(tmp), True).read(body), data)
            self.assertEqual(Snapshots(Path(tmp)).read(body), data)
            with self.assertRaises(FileNotFoundError):
                Snapshots(Path(tmp), True).read(query(one[1]))
            request.assert_called_once()
        with self.assertRaises(ValueError):
            list(batches([dict(self.site, id="way/1);")]))

    def test_physical_posts_only_in_own_outline(self):
        ring = [
            [-0.0001, 0],
            [-0.0001, 0.0001],
            [0.0001, 0.0001],
            [0.0001, 0],
            [-0.0001, 0],
        ]
        station = dict(
            type="way",
            id=1,
            tags={"amenity": "charging_station"},
            geometry=[dict(lat=x, lon=y) for x, y in ring],
        )
        posts = [dict(point(i), tags={"man_made": "charge_point"}) for i in (1, 2)]
        for wrong in [
            dict(station, id=2),
            dict(station, geometry=station["geometry"][:-1]),
        ]:
            self.assertIsNone(assemble(self.site, posts + [wrong]))
        for rejected in [
            dict(posts[1], lon=0.0002),
            dict(posts[1], tags={"man_made": "charge_point", "brand": "Other"}),
        ]:
            s = dict(self.site)
            assemble(s, [station, posts[0], rejected])
            self.assertNotIn("posts", s)
        assemble(self.site, posts + [station])
        self.assertEqual(self.site["outline"], ring)
        self.assertEqual(len(self.site["posts"]), 2)

    def test_relation_and_bay_without_posts(self):
        corners = [[0, 0], [0, 0.0001], [0.0001, 0.0001], [0.0001, 0], [0, 0]]

        def member(pts):
            return dict(
                type="way", role="outer", geometry=[dict(lat=x, lon=y) for x, y in pts]
            )

        site = dict(self.site, id="relation/1")
        outline = dict(
            type="relation",
            id=1,
            tags={"amenity": "charging_station", "type": "multipolygon"},
            members=[member(corners[:3]), member(corners[2:])],
        )
        bay = member(
            [[0, 0], [0, 0.000024], [0.000046, 0.000024], [0.000046, 0], [0, 0]]
        )
        bay["tags"] = dict(amenity="parking_space", parking_space="charging")
        ctx = assemble(site, [outline, bay])
        self.assertEqual(len(site["bays"]), 1)
        self.assertNotIn("posts", site)
        self.assertEqual(ctx["frame"], site["outline"])
        outline["members"][1]["role"] = "inner"
        self.assertIsNone(assemble(dict(self.site, id="relation/1"), [outline]))

    def test_lot_containing_station_but_no_nearby_vertices(self):
        ring = [
            [-0.002, -0.002],
            [-0.002, 0.002],
            [0.002, 0.002],
            [0.002, -0.002],
            [-0.002, -0.002],
        ]
        lot = dict(
            type="way",
            id=4,
            tags=dict(amenity="parking"),
            geometry=[dict(lat=x, lon=y) for x, y in ring],
        )
        data = dict(osm3s=dict(copyright="openstreetmap.org"), elements=[lot])
        with tempfile.TemporaryDirectory() as tmp:
            site = dict(self.site, outline=ring)
            process([site], data, Path(tmp))
            import json

            scene = json.loads((Path(tmp) / "way-1.json").read_text())
            self.assertEqual(scene["parking"], [ring[:-1]])

    def test_hardware_from_exact_post_tags(self):
        nodes = [point(1), point(2)]
        for node in nodes:
            node["tags"]["manufacturer:model"] = "Tesla Supercharger V4"
        assemble(self.site, nodes)
        self.assertTrue(self.site["v4"])
        nodes[1]["tags"]["manufacturer:model"] = "V3"
        assemble(self.site, nodes)
        self.assertNotIn("v4", self.site)

    def test_snapshot_fallback_uses_valid_query(self):
        import json
        from unittest.mock import patch
        from neighbourhoods import main

        data = dict(osm3s=dict(copyright="openstreetmap.org"), elements=[])
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder / "site" / "sites.json"
            path.parent.mkdir()
            path.write_text(
                json.dumps(
                    dict(
                        license="ODbL-1.0",
                        attribution="OpenStreetMap",
                        sites=[self.site],
                    )
                )
            )
            with (
                patch("neighbourhoods.download", return_value=data) as request,
                patch("neighbourhoods.time.sleep"),
                patch(
                    "sys.argv",
                    ["build", "--index", str(path), "--cache", str(folder / "raw")],
                ),
            ):
                main()
                self.assertEqual(request.call_count, 2)
                self.assertTrue(
                    request.call_args.args[-1].startswith("data=[out:json]")
                )
