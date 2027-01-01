"""Select regional orthophoto services from attributed boundary snapshots."""

import argparse
import hashlib
import json
import math
import re
import subprocess
from collections import Counter
from pathlib import Path

from shapely import Point, STRtree, make_valid
from shapely.geometry import shape

CACHE = Path("out/surveys/coverage")


def region_code(data, country):
    if country == "Italy":
        code = data["reg_iso_3166_2"]
        if not re.fullmatch("IT-[0-9]{2}", code):
            raise ValueError("unexpected ISTAT region")
        # Bolzano and Trento each operate their own imagery services.
        if code == "IT-32":
            code = data["prov_iso_3166_2"]
            if code not in ("IT-BZ", "IT-TN"):
                raise ValueError("unexpected autonomous province")
        return code
    # VG250 also contains marine areas and overlapping special features.
    if data["gf"] != 4:
        return None
    code = data["lkz"]
    if data["ade"] != 2 or not re.fullmatch("[A-Z]{2}", code):
        raise ValueError("unexpected VG250 state feature")
    return "DE-" + code


def assign(sites, boundaries, country="Germany"):
    codes, polygons = [], []
    for item in boundaries["features"]:
        code = region_code(item["properties"], country)
        if code is None:
            continue
        geom = shape(item["geometry"])
        if geom.is_empty or geom.geom_type not in ("Polygon", "MultiPolygon"):
            raise ValueError("invalid state boundary")
        codes.append(code)
        polygons.append(make_valid(geom))
    tree = STRtree(polygons)
    states = {}
    for site in sites:
        if site["region"] != country:
            continue
        point = Point(*reversed(site["at"]))
        matches = tree.query(point, predicate="within")
        # An ambiguous site may not fall back to a neighbouring provider.
        states[site["id"]] = codes[matches[0]] if len(matches) == 1 else ""
    return states


def inventory_locations(feed, country):
    """Only locate the regional imagery provider, without creating map objects."""
    if not isinstance(feed, list):
        raise ValueError("expected allSites array")
    seen = set()
    for record in feed:
        if record["status"] not in ("OPEN", "EXPANDING") or record["address"]["country"] != country:
            continue
        key = record["id"]
        gps = record["gps"]
        point = [gps["latitude"], gps["longitude"]]
        if (type(key) is not int or key <= 0 or key in seen
                or any(type(x) not in (int, float) or not math.isfinite(x) or abs(x) > limit
                       for x, limit in zip(point, (85, 180)))):
            raise ValueError("invalid inventory ID or GPS")
        seen.add(key)
        yield dict(id=str(key), region=country, at=point)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("map", type=Path)
    parser.add_argument("--inventory", action="store_true", help="index a private allSites feed by inventory ID")
    parser.add_argument("--country", choices=("Germany", "Italy"), default="Germany")
    parser.add_argument("--fetch", action="store_true", help="refresh the public state boundaries")
    args = parser.parse_args()
    country = args.country
    source, = [s for s in json.loads(Path("sources.json").read_bytes())
               if s.get("regions") and s["coverage"] == country]
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / ("de.geojson" if country == "Germany" else "it.geojson")
    geo = (subprocess.check_output(["curl", "-fsS", "--max-time", "60",
                                    "--max-filesize", "65000000", source["url"]])
           if args.fetch else path.read_bytes())
    data = json.loads(geo)
    raw = args.map.read_bytes()
    doc = json.loads(raw)
    if not args.inventory and (not isinstance(doc, dict) or doc.get("license") != "ODbL-1.0"):
        raise ValueError("expected OSM map")
    features = [f["properties"] for f in data["features"]]
    if country == "Germany":
        if (data["crs"]["properties"]["name"] != "urn:ogc:def:crs:EPSG::4326"
                or len(features) != data["totalFeatures"]
                or len({f["lkz"] for f in features if f["gf"] == 4}) != 16):
            raise ValueError("expected complete WGS84 state layer")
    elif (len(features) != 110 or len({f["prov_uts_code"] for f in features}) != 110
          or len({f["reg_iso_3166_2"] for f in features}) != 20):
        raise ValueError("expected complete 2026 Italian province layer")
    states = assign(inventory_locations(doc, country) if args.inventory else doc["sites"], data, country)
    if not any(states.values()):
        raise ValueError("no matching state boundaries")
    if args.fetch:
        path.write_bytes(geo)
    digest = hashlib.sha256(raw).hexdigest()
    result = dict(distribution="local only", states=states, source=source,
                  geometrySha256=hashlib.sha256(geo).hexdigest())
    result["feedSha256" if args.inventory else "mapSha256"] = digest
    suffix = "" if country == "Germany" else "-it"
    (CACHE / (digest + suffix + ".json")).write_text(json.dumps(result, indent=2) + "\n")
    print(country, len(states), "inventory records" if args.inventory else "OSM sites", dict(Counter(states.values())))


if __name__ == "__main__":
    main()
