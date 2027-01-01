import gzip
import json
import unittest

from europe import register_counts
from registers import bundesnetzagentur, compare, fintraffic, ndw

HEADER = ("Ladeeinrichtungs-ID;Betreiber;Status;Anzahl Ladepunkte;"
          "Nennleistung Ladeeinrichtung [kW];Inbetriebnahmedatum;Breitengrad;Längengrad")


class Registers(unittest.TestCase):
    def test_german_rows_count_public_fast_chargers_only(self):
        rows = ["Letzte Aktualisierung vom: 08.12.2026;;", HEADER,
                "1;Tesla Germany GmbH;In Betrieb;1;250;20.04.2023;48,5;9,7",
                "2;Tesla Germany GmbH;In Betrieb;1;250;01.07.2026;48,5;9,7",
                "3;Tesla Germany GmbH;In Wartung;1;250;01.07.2026;48,5;9,7",
                "4;Tesla Germany GmbH;In Betrieb;1;22;01.07.2026;48,5;9,7",
                "5;Tesla Manufacturing Brandenburg SE;In Betrieb;1;250;01.07.2026;48,5;9,7"]
        encode = lambda lines: "\n".join(lines).encode("utf-8-sig")
        snapshot, (site,) = bundesnetzagentur(encode(rows))
        self.assertEqual((snapshot, site["at"], site["count"]), ("2026-12-08", [48.5, 9.7], 2))
        self.assertEqual(site["commissioned"], {"2023-04-20": 1, "2026-07-01": 1})
        with self.assertRaisesRegex(ValueError, "duplicate"):
            bundesnetzagentur(encode(rows + [rows[2]]))

    def test_dutch_stalls_with_two_cables_count_once(self):
        cable = dict(power_type="DC", max_electric_power=150000)
        evse = lambda n, **k: dict(evse_id=f"NL*TSL*{n}", status="AVAILABLE", last_updated="2026-12-28T16:00:00Z",
                                   connectors=[cable, cable], **k)
        place = dict(coordinates=dict(latitude="52.1", longitude="5.2"), last_updated="2026-12-01T00:00:00Z",
                     evses=[evse(1), evse(2), evse(3) | dict(status="REMOVED")])
        other = place | dict(evses=[evse(1) | dict(evse_id="NL*VLN*1")])
        snapshot, (site,) = ndw(gzip.compress(json.dumps([place, other]).encode()))
        self.assertEqual((snapshot, site["count"], site["kilowatts"]), ("2026-12-28", 2, [150.0]))

    def test_finnish_places_count_each_tesla_unit_once(self):
        unit = lambda n, power="DC": dict(id=f"FI*TSL*{n}", connectors=[dict(powerType=power, maxElectricPower=250000)] * 2)
        place = lambda operator, *units: dict(geometry=dict(coordinates=[25.7, 62.5]), properties=dict(
            operator=dict(id=operator), evses=list(units)))
        encode = lambda *places: json.dumps(dict(modifiedAt="2027-01-01T21:26:27Z", features=places)).encode()
        snapshot, (site,) = fintraffic(encode(place("FI*TSL", unit(1), unit(2), unit(3, "AC_3_PHASE")), place("FI*VLN", unit(4))))
        self.assertEqual((snapshot, site["at"], site["count"], site["kilowatts"]), ("2027-01-01", [62.5, 25.7], 2, [250.0]))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            fintraffic(encode(place("FI*TSL", unit(1)), place("FI*TSL", unit(1))))

    def test_only_unmistakable_addresses_support_a_count(self):
        station = lambda lat, n, opened="2024-01-01": dict(at=(lat, 9.), stalls=n, opened=opened)
        records = {1: station(48., 8), 2: station(48.1, 12), 3: station(48.2, 8), 4: station(48.3, 8),
                   5: station(48.4, 8), 6: station(48.4006, 8), 7: station(48.5, 8, "2027-01-01")}
        site = lambda lat, n: dict(at=[lat, 9.], count=n)
        rows, loose = compare(records, [site(48.0001, 8), site(48.1, 8), site(48.2, 10), site(48.3, 8),
                                        site(48.3005, 8), site(48.4003, 8), site(48.45, 8), site(48.5, 4)],
                              {1: 6, 2: 8, 3: 8, 4: 8}, "2026-12-08")
        self.assertEqual([r["verdict"] for r in rows],
                         ["supports inventory", "supports map", "differs", "several addresses",
                          "absent", "absent", "differs"])
        self.assertEqual([s["at"][0] for s in loose], [48.4003, 48.45])
        self.assertTrue(rows[-1]["predatesOpening"])

    def test_queue_rejects_counts_from_other_snapshots(self):
        report = dict(feedSha256="a", mapSha256="b")
        source = dict(snapshot="2026-12-08", attribution="Register",
                      sites=[dict(id=1, verdict="differs", register=4), dict(id=2, verdict="absent")])
        counts = register_counts(dict(report, registers=[source]), report)
        self.assertEqual(counts, {1: dict(verdict="differs", count=4, snapshot="2026-12-08", attribution="Register")})
        with self.assertRaises(ValueError):
            register_counts(dict(report, feedSha256="c", registers=[source]), report)


if __name__ == "__main__":
    unittest.main()
