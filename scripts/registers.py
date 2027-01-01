"""Compare private inventory counts with official charge-point registers.

A register supplies a count and dates for an address. It never supplies a
post position, an OSM link or the identity of an unmatched map object.
"""

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

from europe import active
from station_refs import irve

ROOT = Path("out/registers")
DEST = Path("out/surveys/worldwide/registers.json")
REACH = 150  # metres between a register address and the inventory pin


def metres(a, b):
    return math.hypot(a[0] - b[0], (a[1] - b[1]) * math.cos(math.radians(a[0]))) * 111_320


def bundesnetzagentur(raw):
    """One row per charging unit, decimal commas, preamble before the header."""
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";"))
    start = next(i for i, r in enumerate(rows) if r and r[0] == "Ladeeinrichtungs-ID")
    snapshot = next(r[0].split(":")[1].strip() for r in rows[:start]
                    if r and r[0].startswith("Letzte Aktualisierung"))
    groups, seen = defaultdict(list), set()
    for values in rows[start + 1:]:
        row = dict(zip(rows[start], values))
        # The factory's staff chargers belong to another Tesla company.
        if row.get("Betreiber") != "Tesla Germany GmbH" or row["Status"] != "In Betrieb":
            continue
        kilowatts = float(row["Nennleistung Ladeeinrichtung [kW]"].replace(",", "."))
        if kilowatts < 50:
            continue
        if row["Ladeeinrichtungs-ID"] in seen:
            raise ValueError("duplicate charging unit in register")
        seen.add(row["Ladeeinrichtungs-ID"])
        at = tuple(float(row[k].replace(",", ".")) for k in ("Breitengrad", "Längengrad"))
        opened = datetime.strptime(row["Inbetriebnahmedatum"], "%d.%m.%Y").date().isoformat()
        groups[at].append((int(row["Anzahl Ladepunkte"]), opened, kilowatts))
    return datetime.strptime(snapshot, "%d.%m.%Y").date().isoformat(), [
        dict(at=list(at), count=sum(n for n, _, _ in units),
             commissioned=dict(sorted(Counter(d for n, d, _ in units for _ in range(n)).items())),
             kilowatts=sorted({k for _, _, k in units}))
        for at, units in groups.items()]


def ndw(raw):
    """Dutch OCPI locations. Each EVSE is one stall, whatever its cables."""
    sites, newest = [], ""
    for location in json.loads(gzip.decompress(raw)):
        evses = [e for e in location["evses"]
                 if (e.get("evse_id") or "").startswith("NL*TSL*") and e["status"] not in ("REMOVED", "PLANNED")]
        evses = [e for e in evses if any(c["power_type"] == "DC" for c in e["connectors"])]
        if not evses:
            continue
        if len({e["evse_id"] for e in evses}) != len(evses):
            raise ValueError("duplicate charging unit in register")
        newest = max(newest, location["last_updated"], *(e["last_updated"] for e in evses))
        at = [float(location["coordinates"][k]) for k in ("latitude", "longitude")]
        sites.append(dict(at=at, count=len(evses), kilowatts=sorted(
            {c["max_electric_power"] / 1000 for e in evses for c in e["connectors"] if c.get("max_electric_power")})))
    return newest[:10], sites


def fintraffic(raw):
    """Finnish AFIR locations as GeoJSON, in longitude, latitude order."""
    document, sites, seen = json.loads(raw), [], set()
    for place in document["features"]:
        row = place["properties"]
        if row["operator"]["id"] != "FI*TSL":
            continue
        evses = [e for e in row["evses"] if any(c["powerType"] == "DC" for c in e["connectors"])]
        if not evses:
            continue
        for evse in evses:
            if evse["id"] in seen:
                raise ValueError("duplicate charging unit in register")
            seen.add(evse["id"])
        sites.append(dict(at=place["geometry"]["coordinates"][::-1], count=len(evses), kilowatts=sorted(
            {c["maxElectricPower"] / 1000 for e in evses for c in e["connectors"] if c.get("maxElectricPower")})))
    return document["modifiedAt"][:10], sites


def france(raw):
    stations, _ = irve(raw, json.loads(Path("out/irve/metadata.json").read_bytes()))
    sites = [dict(at=s["at"], count=s["capacity"]) for s in stations.values()]
    return max(s["updated"] for s in stations.values()), sites


REGISTERS = {
    "Germany": (ROOT / "bnetza.csv", bundesnetzagentur, "Bundesnetzagentur.de, CC BY 4.0"),
    "Netherlands": (ROOT / "ndw.json.gz", ndw, "NDW Open Data"),
    "Finland": (ROOT / "fintraffic.json", fintraffic, "Fintraffic / digitraffic.fi, CC BY 4.0"),
    "France": (Path("out/irve/tesla.csv"), france, "Tesla via data.gouv.fr"),
}


def compare(records, sites, mapped, snapshot):
    """Attach each register address to its nearest station, if unmistakable."""
    found, loose = defaultdict(list), []
    for site in sites:
        near = sorted((metres(site["at"], r["at"]), key) for key, r in records.items())[:2]
        if (not near or near[0][0] > REACH
                or len(near) > 1 and near[1][0] < 2 * near[0][0] + 50):
            loose.append(site)
            continue
        found[near[0][1]].append(dict(site, metres=round(near[0][0])))
    rows = []
    for key, record in sorted(records.items()):
        addresses = sorted(found.get(key, []), key=lambda s: s["metres"])
        row = dict(id=key, inventory=record["stalls"], osm=mapped.get(key), addresses=addresses)
        if not addresses:
            row["verdict"] = "absent"
        else:
            row["register"] = total = sum(s["count"] for s in addresses)
            if total == record["stalls"]:
                row["verdict"] = "supports inventory"
            elif len(addresses) > 1:
                # Duplicated filings and a second nearby station look alike.
                row["verdict"] = "several addresses"
            elif total == row["osm"]:
                row["verdict"] = "supports map"
            else:
                row["verdict"] = "differs"
            if record["opened"] and record["opened"] > snapshot:
                row["predatesOpening"] = True
        rows.append(row)
    return rows, loose


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    feed = Path("out/world-feed.json").read_bytes()
    audit = json.loads(Path("out/surveys/worldwide/hardware.json").read_bytes())
    osm = Path("out/site/sites.json").read_bytes()
    if (audit["feedSha256"] != hashlib.sha256(feed).hexdigest()
            or audit["mapSha256"] != hashlib.sha256(osm).hexdigest()):
        raise ValueError("rebuild the worldwide hardware audit on these inputs")
    capacity = {s["id"]: s.get("stalls") for s in json.loads(osm)["sites"]}
    claims = defaultdict(list)
    for row in audit["sites"]:
        for key in row["candidates"]:
            claims[key].append(row)
    mapped = {k: capacity[v[0]["id"]] for k, v in claims.items() if len(v) == 1}
    document = dict(version=1, distribution="local only", feedSha256=audit["feedSha256"],
                    mapSha256=audit["mapSha256"], built=date.today().isoformat(), registers=[])
    records = active(json.loads(feed))
    for country, (path, parse, attribution) in REGISTERS.items():
        if not path.is_file():
            print(country, "register not downloaded")
            continue
        raw = path.read_bytes()
        snapshot, sites = parse(raw)
        if not sites:
            raise ValueError(f"no Tesla chargers in the {country} register")
        local = {k: dict(at=(r["gps"]["latitude"], r["gps"]["longitude"]), stalls=r.get("stallCount"),
                         opened=r.get("dateOpened"))
                 for k, r in records.items() if r["address"]["country"] == country}
        rows, loose = compare(local, sites, mapped, snapshot)
        for row in rows:
            owners = claims.get(row["id"], [])
            row["match"] = owners[0]["result"] if len(owners) == 1 else "ambiguous" if owners else "missing identifier"
        document["registers"].append(dict(
            country=country, snapshot=snapshot, sha256=hashlib.sha256(raw).hexdigest(),
            attribution=attribution, sites=rows, unassigned=loose))
        print(country, snapshot, len(rows), "stations", dict(Counter(r["verdict"] for r in rows)),
              len(loose), "unassigned addresses")
        for match, verdicts in sorted(Counter((r["match"], r["verdict"]) for r in rows).items()):
            print(" ", *match, verdicts)
    DEST.write_text(json.dumps(document, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
