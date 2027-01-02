import subprocess
import unittest
from unittest.mock import call, patch

from world import INDEX, add_parking, extract, merge, parking_query, region_index, rejoin_posts


def snapshot(*elements):
    return {"osm3s": {"copyright": "www.openstreetmap.org", "timestamp_osm_base": "2027-01-01"},
            "elements": list(elements)}


def station(key, x, **extra):
    return {"id": key, "type": "node", "lat": -1, "lon": x, "tags": {
        "amenity": "charging_station", "brand": "Tesla Supercharger", **extra}}


class WorldTest(unittest.TestCase):
    @patch("world.time.sleep")
    @patch("world.download")
    def test_region_index_only_retries_connection_failures(self, download, sleep):
        offline = subprocess.CalledProcessError(7, "curl")
        unavailable = subprocess.CalledProcessError(22, "curl")
        download.side_effect = [offline, offline, {"features": []}]
        self.assertEqual(region_index(), {"features": []})
        self.assertEqual(download.call_args_list, [call(INDEX)] * 3)
        self.assertEqual(sleep.call_args_list, [call(5), call(20)])
        for error, count in [(offline, 3), (unavailable, 1)]:
            download.reset_mock()
            download.side_effect = error
            with self.assertRaises(subprocess.CalledProcessError):
                region_index()
            self.assertEqual(download.call_count, count)

    def test_tethered_type2_pair_requires_evidence_beyond_the_name(self):
        pair = {"capacity": "2", "socket:type2_cable": "2"}
        self.assertFalse(extract(snapshot(station(1, 0, **pair)))[0])
        for change in ({"socket:type2_combo": "2"}, {"socket:type2_cable:output": "150 kW"},
                       {"capacity": "6"}, {"ref:tesla": "fastcharger"}, {"ref:supercharge_info": "78"},
                       {"socket:tesla_supercharger": "2"}, {"model": "V2"}):
            self.assertEqual(len(extract(snapshot(station(1, 0, **(pair | change))))[0]), 1)
        pins = [dict(id="node/1", at=[-1, 1], region="A"),
                dict(id="node/2", at=[-1, 2], region="A", posts=[[-1, 2, 90]])]
        doc = dict(license="ODbL-1.0", attribution="OpenStreetMap contributors",
                   updated="2026-12-31", sites=pins)
        data = snapshot(station(1, 1, **pair), station(2, 2, **pair))
        self.assertEqual(merge(doc, data, {"features": []})["sites"], [pins[1]])

    def test_compact_regional_site_recovers_station_name_from_description(self):
        pin = dict(id="node/1", at=[-1, 0], region="A", stalls=12)
        doc = dict(license="ODbL-1.0", attribution="OpenStreetMap contributors",
                   updated="2026-12-31", sites=[pin])
        data = snapshot(station(1, 0, description="Spittal an der Drau Supercharger"))
        self.assertEqual(merge(doc, data, {"features": []})["sites"],
                         [dict(pin, name="Spittal an der Drau Supercharger")])
        data = snapshot(station(1, 0, description="Tesla Supercharger"))
        self.assertEqual(merge(doc, data, {"features": []})["sites"], [pin])

    def test_retain_omitted_contact_on_the_same_regional_station_only(self):
        url = "https://www.tesla.com/findus/location/supercharger/town"
        pin = dict(id="node/1", at=[-1, 0], region="A", stalls=8)
        doc = dict(license="ODbL-1.0", attribution="OpenStreetMap contributors",
                   updated="2026-12-31", sites=[pin])

        def result(key=1, **other):
            raw = {"capacity": "8", "contact:website": url, **other}
            return merge(doc, snapshot(station(key, 0, **raw)), {"features": []})["sites"]

        self.assertEqual(result(), [dict(pin, web=url)])
        self.assertEqual(result(key=2), [pin])
        self.assertEqual(result(capacity="12"), [pin])
        self.assertEqual(result(**{"ref:tesla": "rival"}), [pin])

    def test_renamed_station_needs_all_old_posts_inside_one_area(self):
        base = "https://www.tesla.com/findus/location/supercharger/"
        old, new = base + "townsupercharger", base + "Town-SelfServeDemoDrive"
        points = [[0, 0, 0], [0, .00003, 0]]
        area = [[-.0001, -.00003], [-.0001, .00007], [.0001, .00007],
                [.0001, -.00003], [-.0001, -.00003]]
        group = dict(id="node/1", at=[0, .000015], region="A", stalls=2, posts=points, web=old)
        target = dict(id="way/7", at=[0, .00002], region="A", stalls=2, axis=90, outline=area, web=new)
        elements = [{"id": i+1, "type": "node", "lat": y, "lon": x,
                     "tags": {"man_made": "charge_point", "brand": "Tesla", "website": old}}
                    for i, (y, x, _) in enumerate(points)]
        elements.append(dict(id=7, type="way", tags={"amenity": "charging_station",
                             "brand": "Tesla", "capacity": "2", "website": new}))

        def run(*extra):
            rows = {s["id"]: s for s in (group, target, *extra)}
            rejoin_posts(rows, elements)
            return rows

        joined = run()
        self.assertEqual(set(joined), {"way/7"})
        self.assertNotIn("axis", joined["way/7"])
        self.assertEqual([p[:2] for p in joined["way/7"]["posts"]], [p[:2] for p in points])
        enriched = dict(joined["way/7"], scenery="scenery/way-7.json")
        self.assertEqual(run(enriched), {"way/7": enriched})
        self.assertEqual(len(run(dict(enriched, posts=points[:1]))), 2)
        self.assertEqual(len(run(dict(enriched, posts=[points[0], points[0]]))), 2)
        for obj, key, value in [
            (elements[0]["tags"], "website", base + "suburbsupercharger"),
            (elements[1]["tags"], "man_made", "utility_pole"),
            (target, "stalls", 3), (group, "posts", points[:1]), (target, "web", base + "other"),
            (target, "outline", [[y, x + .00007] for y, x in area]),
        ]:
            before = obj[key]
            obj[key] = value
            self.assertEqual(set(run()), {"node/1", "way/7"})
            obj[key] = before
        self.assertEqual(len(run(dict(group, id="node/99"))), 3)
        elements.insert(0, dict(elements[0], id=99, lon=.001))
        self.assertEqual(len(run()), 2)
        elements.pop(0)
        elements.append(dict(elements[-1], id=8))
        self.assertEqual(len(run(dict(target, id="way/8"))), 3)

    def test_destination_only_sockets_require_complete_ac_evidence(self):
        ac = {"description": "Tesla Destination Charger", "socket:type2": "2"}
        dc = {"capacity": "2", "socket:tesla_destination": "2",
              "socket:tesla_destination:output": "22 kW"}
        pure = [station(1, 0, **ac), station(2, 1, **dc)]
        mixed = [station(3, 2, **dict(dc, capacity="20")),
                 station(4, 3, **dc, **{"socket:type2_combo": "2"}),
                 station(5, 4, **ac, **{"socket:tesla_supercharger:output": "150 kW"}),
                 station(6, 5, **dict(ac, capacity="10"))]
        rows, _ = extract(snapshot(*pure, *mixed))
        self.assertEqual({s["id"] for s in rows}, {f"node/{i}" for i in range(3, 7)})

    def test_world_detail_on_identical_compact_station_pins_only(self):
        pins = [dict(id=f"node/{i}", at=[-1, i], region="A") for i in range(1, 6)]
        pins[1]["posts"] = [[-1, 2, 90]]
        pins[3]["stalls"] = 4
        doc = dict(license="ODbL-1.0", attribution="OpenStreetMap contributors",
                   updated="2026-12-31", sites=pins)
        ac = {"capacity": "2", "socket:tesla_destination": "2"}
        data = snapshot(station(1, 1, **ac), station(2, 2, **ac),
                        station(3, 3, **{"capacity:motorcar": "12"}),
                        station(4, 4, **{"capacity:motorcar": "6"}),
                        station(6, 5, **ac))
        result = merge(doc, data, {"features": []})
        rows = {s["id"]: s for s in result["sites"]}
        self.assertEqual(set(rows), {"node/2", "node/3", "node/4", "node/5"})
        self.assertEqual(rows["node/2"], pins[1])
        self.assertEqual(rows["node/3"]["stalls"], 12)
        self.assertEqual(rows["node/4"]["stalls"], 4)
        self.assertNotIn("stalls", rows["node/5"])
        self.assertNotIn("stalls", pins[2])

    def test_capacity_precedes_motorcars_and_socket_counts(self):
        tags = {"capacity:motorcar": "8", "socket:type2_combo": "5"}
        rows, _ = extract(snapshot(station(1, 0, **tags), station(2, 1, capacity="10", **tags)))
        self.assertEqual({s["id"]: s["stalls"] for s in rows}, {"node/1": 8, "node/2": 10})

    def test_public_merge_preserves_geometry_and_separate_sites(self):
        original = {"id": "way/1", "at": [-1, 1], "posts": [[-1, 1, 90]], "region": "A"}
        doc = {"license": "ODbL-1.0", "attribution": "OpenStreetMap contributors",
               "updated": "2026-12-31", "sites": [original]}
        data = snapshot(station(2, 1.00001), station(3, 1.5, branch="Downtown"))
        index = {"features": [{"properties": {"name": "Test", "iso3166-1:alpha2": ["XX"]},
                              "geometry": {"type": "Polygon",
                                           "coordinates": [[[1, -2], [2, -2], [2, 0], [1, 0], [1, -2]]]}}]}
        other, same = merge(doc, data, index)["sites"]
        self.assertEqual(same, original)
        self.assertEqual((other["region"], other["countryCode"]), ("Test", "XX"))
        self.assertIn("Downtown", other["name"])
        self.assertNotIn("posts", other)
        with self.assertRaises(ValueError):
            merge(doc | {"license": "private"}, data, index)

    def test_world_hardware_and_surface_outline(self):
        area = {"id": 1, "type": "way",
                "tags": station(1, 0, surface="paving_stones", generation="4")["tags"],
                "geometry": [{"lat": y, "lon": x} for x, y in
                             [(0, -1), (.001, -1), (.001, -.999), (0, -.999), (0, -1)]]}
        post = {"id": 2, "type": "node", "lat": -1, "lon": .0001,
                "tags": {"man_made": "charge_point", "brand": "Tesla Supercharger",
                         "manufacturer:model": "Supercharger V4"}}
        (site,), _ = extract(snapshot(area, post))
        self.assertTrue(site["v4"] and site["blockPaving"])
        self.assertEqual(site["posts"], [[-1, .0001, 0]])
        self.assertEqual(len(site["outline"]), 5)
        post["tags"].update(model="V3", surface="concrete")
        (site,), _ = extract(snapshot(area, post))
        self.assertNotIn("v4", site)
        self.assertNotIn("blockPaving", site)
        (site,), _ = extract(snapshot(area))
        self.assertNotIn("posts", site)
        self.assertNotIn("blockPaving", site)

    def test_reject_partial_response(self):
        with self.assertRaises(ValueError):
            extract(snapshot() | {"remark": "runtime error"})

    def test_global_tags_and_missing_center(self):
        found, _ = extract(snapshot(
            station(1, 0, name="特斯拉超级充电站", brand="特斯拉"),
            station(2, 1, name="特斯拉目的地充电站"),
            station(3, 2, brand="Other", **{"socket:tesla_supercharger": "2"}),
            {"type": "relation", "id": 4, "tags": station(4, 0)["tags"]},
            {"type": "way", "id": 5, "tags": station(5, 3)["tags"], "center": {"lat": -1, "lon": 3}},
        ))
        self.assertEqual({s["id"] for s in found}, {"node/1", "way/5"})

    def test_neighbouring_spaces_do_not_become_chargers(self):
        site = {"id": "way/2", "at": [0, 0], "posts": [[0, 0, 90]], "stalls": 1}
        self.assertIn("way(id:2)", parking_query([site]))
        ring = [{"lat": y, "lon": x} for x, y in
                [(0, 0), (0, .000045), (.000022, .000045), (.000022, 0), (0, 0)]]
        way = {"geometry": ring, "tags": {"amenity": "parking_space"}}
        add_parking([site], snapshot(way, way | {"tags": way["tags"] | {"parking_space": "charging"}}))
        self.assertEqual(len(site["parkingSpaces"]), 1)
        self.assertEqual(site["stalls"], 1)
        self.assertNotIn("bays", site)
        add_parking([site], snapshot(way | {"tags": {"amenity": "parking"}}))
        self.assertEqual(len(site["parkingLots"]), 1)

    def test_legacy_destination_name_requires_independent_station_evidence(self):
        tags = {"name": "Tesla Destination Charger", "operator": "Tesla",
                "brand:wikidata": "Q17089620", "ref:tesla": "abc",
                "website": "https://www.tesla.com/findus/location/supercharger/abc",
                "capacity": "10", "socket:type2_combo": "10",
                "socket:type2_combo:output": "150 kW"}
        (item,), _ = extract(snapshot(station(1, 0, **tags)))
        self.assertEqual(item["stalls"], 10)
        self.assertNotIn("posts", item)
        for key in tags.keys() - {"name"}:
            with self.subTest(key=key):
                rejected = tags.copy()
                del rejected[key]
                self.assertFalse(extract(snapshot(station(1, 0, **rejected)))[0])
        tags["socket:type2_combo:output"] = "22 kW"
        self.assertFalse(extract(snapshot(station(1, 0, **tags)))[0])

    def test_ccs_hubs_need_tesla_evidence_even_at_high_power(self):
        tags = {"brand": "EV On The Move", "operator": "Tesla", "capacity": "6",
                "socket:type2_combo": "6", "socket:type2_combo:output": "250 kW"}
        for brand in ("Tesla", "EV Point", "EV On the Move"):
            (site,), _ = extract(snapshot(station(1, 0, **(tags | {"brand": brand}))))
            self.assertEqual(site["name"], brand + " Supercharger")
            self.assertNotIn("posts", site)
        for change in ({"brand": "Elsewhere"}, {"operator": "Other"}, {"capacity": "7"},
                       {"socket:type2_combo:output": "22 kW"}, {"socket:type2_combo": "no"},
                       {"name": "Tesla Destination Charger"}):
            self.assertFalse(extract(snapshot(station(1, 0, **(tags | change))))[0])
        del tags["socket:type2_combo:output"]
        self.assertFalse(extract(snapshot(station(1, 0, **tags)))[0])
        tags["brand"] = "Tesla"
        self.assertEqual(len(extract(snapshot(station(1, 0, **tags)))[0]), 1)

    def test_unbranded_operator_requires_a_specific_dc_bank(self):
        direct = {"operator": "Tesla, Inc.", "capacity": "6", "socket:type2_combo:output": "250 kW"}
        evse = {"operator": "Tesla", "network": "Tesla", "ref:EU:EVSE": "FR*TSL*P12345",
                "socket:type2_combo": "13"}

        def rows(tags):
            item = station(4, 3)
            item["tags"] = {"amenity": "charging_station", **tags}
            return extract(snapshot(item))[0]

        for tags, count in ((direct, 6), (evse, 13)):
            (site,) = rows(tags)
            self.assertEqual(site["stalls"], count)
            self.assertNotIn("posts", site)
            self.assertNotIn("bays", site)
            for key in tags:
                self.assertFalse(rows({k: v for k, v in tags.items() if k != key}), key)
            for change in ({"brand": "Other"}, {"network": "Other"}, {"socket:type2": "2"},
                           {"socket:tesla_destination": "2"}, {"socket:type2_combo:output": "50 kW"},
                           {"name": "Destination Charger"}, {"capacity:motorcar": "5"}):
                self.assertFalse(rows(tags | change), change)
        for ref in ("FR*TSL*E12345", "FR*OTR*P12345", "FR*TSL*P123xx"):
            self.assertFalse(rows(evse | {"ref:EU:EVSE": ref}))
        self.assertFalse(rows(direct | {"socket:type2_combo": "no"}))
        self.assertFalse(rows(direct | {"capacity": "1"}))
        self.assertFalse(rows(evse | {"socket:type2_combo": "1"}))
        self.assertFalse(rows(evse | {"capacity": "6"}))

    def test_stale_destination_label_with_original_findus_query(self):
        tags = {"name": "Tesla Destination Charger", "brand": "Tesla", "operator": "Tesla",
                "brand:wikidata": "Q478214", "operator:wikidata": "Q478214",
                "website": "https://www.tesla.com/en_eu/findus?location=1234",
                "capacity": "4", "socket:type2_combo": "4", "socket:type2_combo:output": "250 kW"}
        (site,), _ = extract(snapshot(station(1, 0, **tags)))
        self.assertEqual(site["web"], tags["website"])
        for change in ({"website": tags["website"] + "&location=5678"},
                       {"website": "https://www.tesla.com/findus"}, {"ref:tesla": "5678"},
                       {"operator:wikidata": "Q1"}, {"socket:type2_combo:output": "11 kW"}):
            self.assertFalse(extract(snapshot(station(1, 0, **(tags | change))))[0])

    def test_station_relations_must_partition_the_whole_loose_group(self):
        from world import replace_groups

        posts = [[0, i / 100000, 90] for i in range(4)]
        group = dict(id="node/1", posts=posts, region="A")
        node = dict(type="node", id=1, tags={"man_made": "charge_point"})

        def split(k, x):
            ring = [{"lat": y/100000, "lon": (x + delta)/100000}
                    for y, delta in [(-1, -.5), (1, -.5), (1, 1.5), (-1, 1.5), (-1, -.5)]]
            return dict(type="relation", id=k, tags={
                "amenity": "charging_station", "type": "multipolygon", "capacity": "2"},
                members=[dict(type="way", role="outer", geometry=ring[:3]),
                         dict(type="way", role="outer", geometry=ring[2:])])

        a, b = split(2, 0), split(3, 2)
        sites = [dict(id="relation/2", posts=posts[:2]), dict(id="relation/3", posts=posts[2:])]

        def apply():
            return replace_groups([group], sites, snapshot(node, a, b))

        self.assertEqual([r["id"] for r in apply()], ["relation/2", "relation/3"])
        self.assertTrue(all(r["region"] == "A" for r in apply()))
        group["web"] = "https://www.tesla.com/findus/location/supercharger/existing"
        self.assertEqual(apply(), [group])
        del group["web"]
        b["members"][0]["role"] = "inner"
        self.assertEqual(apply(), [group])
        b = split(3, 1)
        self.assertEqual(apply(), [group])
        b = split(3, 2)
        b["tags"]["capacity"] = "3"
        self.assertEqual(apply(), [group])
        self.assertEqual(replace_groups([group], sites[:1], snapshot(node, a)), [group])
