import unittest

from shapely.geometry import box, mapping

from aerial_regions import assign


def area(code, west, east, kind=4):
    return dict(properties=dict(lkz=code, gf=kind, ade=2),
                geometry=mapping(box(west, 50, east, 51)))


class AerialRegions(unittest.TestCase):
    def test_italian_province_services_take_precedence_in_trentino_alto_adige(self):
        features = [
            dict(properties=dict(reg_iso_3166_2=region, prov_iso_3166_2=province),
                 geometry=mapping(box(i, 45, i + 1, 46)))
            for i, (region, province) in enumerate([
                ("IT-32", "IT-BZ"), ("IT-32", "IT-TN"), ("IT-45", "IT-BO")])
        ]
        sites = [dict(id=str(i), region="Italy", at=[45.5, x])
                 for i, x in enumerate([0.5, 1, 1.5, 2.5])]
        sites.append(dict(id="other", region="Germany", at=[45.5, 1.5]))
        self.assertEqual(assign(sites, dict(features=features), "Italy"),
                         {"0": "IT-BZ", "1": "", "2": "IT-TN", "3": "IT-45"})
        features[0]["properties"]["prov_iso_3166_2"] = "IT-XX"
        with self.assertRaises(ValueError):
            assign(sites, dict(features=features), "Italy")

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
