import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from explorer import build, sites


def extract(name, stations=(), posts=()):
    return {
        "source": f"{name}.osm.pbf",
        "timestamp": "2026-12-30T00:00:00Z",
        "license": "ODbL-1.0",
        "attribution": "© OpenStreetMap contributors",
        "stations": list(stations),
        "posts": list(posts),
    }


def station(id, x, **tags):
    return {"id": id, "lat_lon": [0, x / 111320], "tags": tags}


def post(node, x, **tags):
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
        self.assertEqual((foo["stalls"], foo["kw"], len(foo["posts"]), foo["rows"]), (8, 250, 3, 1))
        self.assertNotIn("web", bar)
        self.assertNotIn("stalls", bar)
        self.assertEqual((loose["id"], loose["stalls"]), ("node/7", 2))
        self.assertNotIn("name", loose)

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
