import unittest

from shapely.geometry import box, mapping

from aerial_regions import assign


def area(code, west, east, kind=4):
    return dict(properties=dict(lkz=code, gf=kind, ade=2),
                geometry=mapping(box(west, 50, east, 51)))


class AerialRegions(unittest.TestCase):
    def test_only_unambiguous_land_interior_selects_a_provider(self):
        data = dict(features=[area("BW", 8, 10), area("HE", 9, 11), area("BB", 7, 12, 6)])
        sites = [dict(id=str(i), region="Germany", at=[50.5, x])
                 for i, x in enumerate([8, 8.5, 9.5, 10.5, 11.5])]
        sites.append(dict(id="other", region="France", at=[50.5, 8.5]))
        self.assertEqual(assign(sites, data),
                         {"0": "", "1": "DE-BW", "2": "", "3": "DE-HE", "4": ""})

    def test_rejects_wrong_administrative_level_or_missing_geometry(self):
        feature = area("BW", 8, 10)
        feature["properties"]["ade"] = 3
        with self.assertRaises(ValueError):
            assign([], dict(features=[feature]))
        feature["properties"]["ade"] = 2
        feature["geometry"] = dict(type="Point", coordinates=[9, 50])
        with self.assertRaises(ValueError):
            assign([], dict(features=[feature]))
