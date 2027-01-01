import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from swissimage import COLLECTION, file, frame, selection

SOURCE = {"survey": {"country": "Switzerland", "bounds": [6, 46, 10, 48]},
          "download": {"assets": "https://example.org/"}}


def item(year, tile):
    ident = f"swissimage-dop10_{year}_{tile}"
    name = f"{ident}_0.1_2056.tif"
    asset = {"href": f"https://example.org/{COLLECTION}/{ident}/{name}",
             "proj:epsg": 2056, "eo:gsd": .1, "checksum:multihash": "1220" + "F"*64}
    return dict(id=ident, collection=COLLECTION, properties=dict(datetime=f"{year}-01-01T00:00:00Z"),
                assets={name: asset})


class SwissImageTest(unittest.TestCase):
    def test_uses_latest_complete_year_not_mixed_tiles(self):
        a, b = "2600-1200", "2601-1200"
        data = dict(links=[], features=[item(2024, a), item(2025, a), item(2024, b)])
        year, records = selection(data, SOURCE, {a, b})
        self.assertEqual(year, "2024")
        self.assertEqual(records[a][2], "f"*64)
        self.assertEqual(selection(data, SOURCE, {a})[0], "2025")
        for invalid in (dict(features=data["features"][1:]), dict(links=[dict(rel="next")]),
                        dict(features=data["features"]+[item(2024, a)])):
            with self.assertRaises(ValueError):
                selection(data | invalid, SOURCE, {a, b})

    def test_requires_registered_asset_path_projection_and_hash(self):
        tile = "2600-1200"
        for key, value in (("href", "https://invalid.example/a.tif"), ("proj:epsg", 3857),
                           ("eo:gsd", 2), ("checksum:multihash", "ffff")):
            obj = item(2025, tile)
            next(iter(obj["assets"].values()))[key] = value
            with self.assertRaises(ValueError):
                selection(dict(links=[], features=[obj]), SOURCE, {tile})

    def test_crop_uses_the_reviewed_centre_and_ground_scale(self):
        row = dict(id="way/1", slug=hashlib.sha256(b"way/1").hexdigest(), at=[47, 8],
                   region="Switzerland", size=960, metres=120)
        centre, (w, s, e, n) = frame(row, SOURCE)
        self.assertEqual(centre, row["at"])
        self.assertAlmostEqual(e-w, n-s)
        self.assertAlmostEqual(e-w, 175.9535, places=3)
        centre, _ = frame(dict(row, frame=dict(centre=[47.001, 8])), SOURCE)
        self.assertEqual(centre, [47.001, 8])
        for change in (dict(slug="../"), dict(size=40), dict(at=[48.1, 8]), dict(metres=301)):
            with self.assertRaises(ValueError):
                frame(row | change, SOURCE)

    def test_corrupt_or_missing_offline_asset_never_downloads(self):
        with tempfile.TemporaryDirectory() as tmp, patch("swissimage.CACHE", Path(tmp)), \
                patch("swissimage.subprocess.run") as run:
            target = Path(tmp) / "tile.tif"
            with self.assertRaises(FileNotFoundError):
                file(target.name, "unused", False)
            target.write_bytes(b"bad")
            for fetch in (False, True):
                with self.assertRaises(ValueError):
                    file(target.name, "unused", fetch, "0"*64)
            run.assert_not_called()
