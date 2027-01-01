"""Select state orthophoto services from an attributed BKG boundary snapshot."""

import argparse
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

from shapely import Point, STRtree, make_valid
from shapely.geometry import shape

CACHE = Path("out/surveys/coverage")


def assign(sites, boundaries):
    codes, polygons = [], []
    for item in boundaries["features"]:
        data = item["properties"]
        # VG250 also contains marine areas and overlapping special features.
        if data["gf"] != 4:
            continue
        code = data["lkz"]
        if data["ade"] != 2 or not re.fullmatch("[A-Z]{2}", code):
            raise ValueError("unexpected VG250 state feature")
        geom = shape(item["geometry"])
        if geom.is_empty or geom.geom_type not in ("Polygon", "MultiPolygon"):
            raise ValueError("invalid state boundary")
        codes.append("DE-" + code)
        polygons.append(make_valid(geom))
    tree = STRtree(polygons)
    states = {}
    for site in sites:
        if site["region"] != "Germany":
            continue
        point = Point(*reversed(site["at"]))
        matches = tree.query(point, predicate="within")
        # An ambiguous site may not fall back to a neighbouring provider.
        states[site["id"]] = codes[matches[0]] if len(matches) == 1 else ""
    return states


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("map", type=Path)
    parser.add_argument("--fetch", action="store_true", help="refresh the public state boundaries")
    args = parser.parse_args()
    source, = [s for s in json.loads(Path("sources.json").read_bytes())
               if s.get("regions") == "VG250_LAN"]
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / "de.geojson"
    geo = (subprocess.check_output(["curl", "-fsS", "--max-time", "60",
                                    "--max-filesize", "65000000", source["url"]])
           if args.fetch else path.read_bytes())
    data = json.loads(geo)
    osm = args.map.read_bytes()
    doc = json.loads(osm)
    if (doc.get("license") != "ODbL-1.0"
            or data["crs"]["properties"]["name"] != "urn:ogc:def:crs:EPSG::4326"
            or len(data["features"]) != data["totalFeatures"]
            or len({f["properties"]["lkz"] for f in data["features"]
                    if f["properties"]["gf"] == 4}) != 16):
        raise ValueError("expected OSM map and complete WGS84 state layer")
    states = assign(doc["sites"], data)
    if not any(states.values()):
        raise ValueError("no matching state boundaries")
    if args.fetch:
        path.write_bytes(geo)
    digest = hashlib.sha256(osm).hexdigest()
    result = dict(distribution="local only", mapSha256=digest, states=states, source=source,
                  geometrySha256=hashlib.sha256(geo).hexdigest())
    (CACHE / (digest + ".json")).write_text(json.dumps(result, indent=2) + "\n")
    print(len(states), "German OSM sites", dict(Counter(states.values())))


if __name__ == "__main__":
    main()
