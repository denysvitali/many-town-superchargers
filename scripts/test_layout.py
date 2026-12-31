import tempfile
import unittest
from pathlib import Path

from layout import assignment, compile_site, reviewed_row


class LayoutTest(unittest.TestCase):
    def compile(self, capacity=1, offset=0, road=False):
        # Two nested polygons and one post. About 2 by 5 metres at the equator.
        xml = '<osm version="0.6">'
        points = [
            (-10, -10),
            (60, -10),
            (60, 35),
            (-10, 35),
            (0, 0),
            (45, 0),
            (45, 20),
            (0, 20),
        ]
        for i, (x, y) in enumerate(points, 1):
            xml += f'<node id="{i}" lat="{y * 1e-6}" lon="{x * 1e-6}"/>'
        xml += f'''<node id="9" lat="0.00001" lon="{offset}">
          <tag k="man_made" v="charge_point"/><tag k="capacity" v="1"/>
          <tag k="website" v="https://www.tesla.com/findus/location/supercharger/123"/></node>'''
        for key, start, tags in [
            (
                10,
                1,
                dict(amenity="charging_station", capacity="1", **{"ref:tesla": "123"}),
            ),
            (11, 5, {"parking_space": "charging"}),
        ]:
            xml += f'<way id="{key}">'
            xml += "".join(f'<nd ref="{start + i}"/>' for i in (0, 1, 2, 3, 0))
            xml += (
                "".join(f'<tag k="{k}" v="{v}"/>' for k, v in tags.items()) + "</way>"
            )
        if road:
            xml += '<way id="12"><nd ref="5"/><nd ref="8"/><tag k="highway" v="service"/></way>'
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.osm"
            path.write_text(xml + "</osm>")
            return compile_site(
                path, {"tesla": "123", "capacity": capacity, "station": 10}
            )

    def test_assignment(self):
        choices = {10: [(1, 30), (1.5, 40)], 20: [(1.2, 30)]}
        self.assertEqual(assignment(choices), {10: 40, 20: 30})
        with self.assertRaises(ValueError):
            assignment({10: [(1, 30)], 20: [(1, 30)]})

    def test_orientation(self):
        result = self.compile()
        self.assertEqual(result["posts"][0]["heading"], 90)
        self.assertEqual(result["posts"][0]["bay"], 11)

    def test_reject(self):
        for kwargs in [{"capacity": 2}, {"offset": 0.001}, {"road": True}]:
            with self.assertRaises(ValueError):
                self.compile(**kwargs)

    def test_reviewed_strip(self):
        posts = [{"lat_lon": [0, i * 0.000027], "heading": 0} for i in (2, 0, 1)]
        self.assertEqual(reviewed_row(posts, 0), [posts[1], posts[2], posts[0]])
        for change in (
            {"heading": 180},
            {"lat_lon": [0.00008, 0.000054]},
            {"lat_lon": [0, 0.000092]},
        ):
            with self.assertRaises(ValueError):
                reviewed_row([posts[0] | change, *posts[1:]], 0)
