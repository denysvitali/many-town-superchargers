import copy
import hashlib
import unittest

from station_refs import DATASET, irve, station_refs


def release(extra="", point="[48,2]"):
    table = ("nom_operateur;nom_enseigne;id_station_itinerance;id_station_local;nom_station;"
             "coordonneesXY;date_maj;id_pdc_local;id_pdc_itinerance;nbre_pdc\r\n")
    prefix = "TESLA France SARL;TESLA SUPERCHARGER;FRTSLP66;8;Café;" + point + ";2026-01-01;"
    payload = (table + prefix + "1A;E1;1\r\n" + prefix + "1B;E2;1\r\n" + extra).encode("cp1252")
    stats = {"analysis:checksum": hashlib.sha1(payload, usedforsecurity=False).hexdigest(),
             "analysis:content-length": len(payload)}
    resource = dict(extras=stats, id="unit-test", url="https://static.data.gouv.fr/resources/sample.csv")
    return payload, dict(id=DATASET, resources=[resource])


class Irve(unittest.TestCase):
    def test_both_axis_orders_in_the_operator_file_give_one_position(self):
        for point in ("[48,2]", "[2,48]"):
            stations, _ = irve(*release(point=point))
            self.assertEqual([s["at"] for s in stations.values()], [[48, 2]])
        with self.assertRaises(ValueError):
            irve(*release(point="[14,-61]"))


class StationRefs(unittest.TestCase):
    def setUp(self):
        self.tags = dict(name="Supercharger Test", brand="Tesla", amenity="charging_station", capacity="2")
        self.site = dict(id="way/3", name=self.tags["name"], region="France", stalls=2,
                         at=[48, 2], outline=[[48, 2], [48, 2.0001], [48.0001, 2]])
        self.record = dict(id=1, address=dict(country="France", region="Europe"), status="OPEN",
                           gps=dict(latitude=48, longitude=2), locationId="8", osmId=2, stallCount=2)
        self.report = dict(sites=[dict(id="way/3", result="unmatched", region="France")])
        self.old = dict(id=2, tags=self.tags.copy(), version=1, lat=48, lon=2)
        self.deleted = dict(id=2, version=2, visible=False, uid=5, changeset=9, timestamp="2026-01-01T12:00:01Z")
        self.first = dict(id=3, version=1, uid=5, nodes=[4, 5, 6, 4], changeset=9, tags=self.tags.copy())
        self.current = dict(self.first, version=2, tags=dict(self.tags, **{"ref:EU:EVSE": "FR*TSL*P66"}),
                            timestamp="2026-02-01T00:00:00Z")
        self.data = {"node": {(2, 0): self.deleted, (2, 1): self.old},
                     "way": {(3, 1): self.first, (3, 0): self.current}}

    def match(self, rival=None):
        def load(kind, keys):
            return {k: self.data[kind][k] for k in keys}
        osm = dict(worldUpdated="2026-03-01T00:00:00Z", sites=[self.site])
        records = {1: self.record}
        if rival:
            records[rival["id"]] = rival
        return station_refs(self.report, osm, records, load, irve(*release())[0])

    def test_operator_release_requires_its_digest_and_distinct_stalls(self):
        payload, metadata = release()
        stations, source = irve(payload, metadata)
        self.assertEqual(stations["FRTSLP66"]["local"], "8")
        self.assertEqual(source["sha256"], hashlib.sha256(payload).hexdigest())
        with self.assertRaises(ValueError):
            irve(payload + b" ", metadata)
        for change in (b"1A;E2", b"1B;E1", b";E2"):
            altered = payload.replace(b"1B;E2", change)
            copy_meta = copy.deepcopy(metadata)
            copy_meta["resources"][0]["extras"] = {
                "analysis:checksum": hashlib.sha1(altered, usedforsecurity=False).hexdigest(),
                "analysis:content-length": len(altered)}
            with self.assertRaisesRegex(ValueError, "no consistent stations"):
                irve(altered, copy_meta)

    def test_local_id_and_same_edit_required_no_inferred_suffix(self):
        proof = self.match()["way/3"]
        self.assertEqual(proof["locationId"], "8")
        self.assertEqual(proof["conversion"]["changeset"], 9)
        self.assertFalse(self.match(dict(self.record, id=4, status="CLOSED")))
        self.record["locationId"] = "66"
        self.assertFalse(self.match())
        self.record["locationId"] = "8"
        self.deleted["changeset"] += 1
        self.assertFalse(self.match())

    def test_predecessor_and_replacement_must_be_continuous(self):
        for obj, field, value in [
            (self.old["tags"], "capacity", "7"), (self.old["tags"], "name", "Other Supercharger"),
            (self.old, "lat", 48.1), (self.first, "nodes", [7, 8, 9, 7]),
            (self.first["tags"], "ref:EU:EVSE", "FR*TSL*P9"),
            (self.deleted, "visible", True), (self.current, "timestamp", "2026-03-02T12:00:00Z"),
            (self.current["tags"], "ref:tesla", "9"), (self.record["gps"], "longitude", 2.1),
        ]:
            before = obj.copy()
            obj[field] = value
            self.assertFalse(self.match(), field)
            obj.clear()
            obj.update(before)

    def test_expansion_requires_shared_id_and_opening_date(self):
        self.old["tags"]["capacity"] = "1"
        for tags in (self.old["tags"], self.first["tags"]):
            tags["ref:EU:EVSE"] = "FR*TSL*P66"
        self.assertFalse(self.match())
        for tags in (self.old["tags"], self.first["tags"]):
            tags["start_date"] = "2024-02-02"
        self.assertIn("way/3", self.match())

    def test_direct_inventory_tag_does_not_excuse_stale_numbers(self):
        self.current["tags"] = dict(self.tags, **{"ref:supercharge_info": "1"})
        proof = self.match()["way/3"]
        self.assertEqual(proof["inventoryId"], 1)
        self.assertNotIn("conversion", proof)
        self.current["tags"]["ref:tesla"] = "other"
        self.assertFalse(self.match())


class Described(unittest.TestCase):
    def setUp(self):
        self.tags = dict(name="Supercharger Mélan-sur-Mer", brand="Tesla", amenity="charging_station", capacity="2")
        self.site = dict(id="node/3", region="Spain", stalls=2, at=[41, 2])
        self.record = dict(id=7, name="[Host] Melan-sur-Mer, Spain", address=dict(country="Spain", region="Europe"),
                           status="OPEN", gps=dict(latitude=41, longitude=2.0001), locationId="4500",
                           stallCount=2, dateOpened="2026-05-06")
        self.sites, self.records = [self.site], [self.record]

    def match(self):
        element = dict(id=3, version=4, timestamp="2026-06-01T00:00:00Z", tags=self.tags)
        report = dict(sites=[dict(id="node/3", result="unmatched", region="Spain")])
        osm = dict(worldUpdated="2026-07-01T00:00:00Z", sites=self.sites)
        return station_refs(report, osm, {r["id"]: r for r in self.records},
                            lambda kind, keys: {k: element for k in keys}, {}).get("node/3", {}).get("facts")

    def test_each_shared_detail_is_named_and_distance_alone_is_not_enough(self):
        self.assertEqual(self.match(), ["town"])
        for name in ("Tesla Supercharger", "Supercharger Melanie"):
            self.tags["name"] = name
            self.assertIsNone(self.match())
        for key, value, fact in [("start_date", "2026-05-06", "start_date"), ("ref", "4500", "ref"),
                                 ("addr:city", "Melan sur Mer", "town")]:
            self.tags[key] = value
            self.assertEqual(self.match(), [fact])
            del self.tags[key]
        self.tags["start_date"] = "2026-05"
        self.assertIsNone(self.match())

    def test_any_conflict_or_neighbour_blocks_the_link(self):
        for obj, key, value in [(self.record, "osmId", 9), (self.record, "status", "CLOSED"),
                                (self.record, "stallCount", 3), (self.site, "web", "https://example.com"),
                                (self.tags, "ref:tesla", "4600"), (self.tags, "brand", "Other"),
                                (self.record, "gps", dict(latitude=41.001, longitude=2))]:
            before = obj.copy()
            obj[key] = value
            self.assertIsNone(self.match(), key)
            obj.clear()
            obj.update(before)
        self.sites = [self.site, dict(self.site, id="way/9", at=[41.008, 2])]
        self.assertIsNone(self.match())
        self.sites = [self.site]
        self.records = [self.record, dict(self.record, id=8, status="PLAN", gps=dict(latitude=40.993, longitude=2))]
        self.assertIsNone(self.match())
