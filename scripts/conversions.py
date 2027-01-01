"""Find documented station node to way conversions for the private hardware audit."""

import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path

from shapely import Point, Polygon

from explorer import distance, genuine
from regional import tesla_id

ROOT = Path("out/surveys/worldwide")
API = "https://api.openstreetmap.org/api/0.6"


def fetch(kind, keys, cache, online):
    """OSM multi-fetch accepts both current IDs and explicit idvVERSION pairs."""
    keys = sorted(set(keys))
    data = {}
    for i in range(0, len(keys), 60):
        batch = keys[i:i + 60]
        query = ",".join(str(n) + (f"v{v}" if v else "") for n, v in batch)
        url = f"{API}/{kind}s.json?{kind}s={query}"
        path = cache / (hashlib.sha256(url.encode()).hexdigest() + ".json")
        if path.exists():
            raw = path.read_bytes()
        elif online:
            time.sleep(1)
            raw = subprocess.check_output([
                "curl", "-fsS", "--max-time", "60", "--max-filesize", "8000000",
                "-A", "many-town-superchargers/1.0 (local station history review)", url,
            ])
        else:
            raise ValueError(f"missing cached OSM history {path}")
        doc = json.loads(raw)
        if "openstreetmap.org" not in doc["attribution"]:
            raise ValueError("missing OSM attribution")
        for obj in doc["elements"]:
            key = (obj["id"], obj["version"])
            if (obj["id"], 0) in batch:
                key = (obj["id"], 0)
            if obj["type"] != kind or key not in batch or key in data:
                raise ValueError("unexpected OSM history response")
            data[key] = obj
        if not path.exists():
            path.write_bytes(raw)
    if data.keys() != set(keys):
        raise ValueError("incomplete OSM history response")
    return data


def conversion(site, previous, node, edit, current):
    """Require a common edit, a nearby former Tesla station and an explicit link."""
    before = previous.get("tags", {})
    now = node.get("tags", {})
    ref = tesla_id({"website": site["web"]})
    if not ref:
        return None
    ref = ref.lower()
    if not (
        previous["id"] == node["id"]
        and previous["version"] + 1 == node["version"]
        and node["changeset"] == edit["changeset"]
        and site["id"] == f"way/{edit['id']}" == f"way/{current['id']}"
        and before.get("amenity") == "charging_station"
        and genuine(before)
        and now.get("amenity") != "charging_station"
        and distance(site["at"], [previous["lat"], previous["lon"]]) <= 50
    ):
        return None
    for tags in (before, now, edit.get("tags", {}), current.get("tags", {})):
        for key in ("ref:tesla", "website"):
            value = tesla_id({key: tags.get(key, "")})
            if value and value.lower() != ref:
                return None
    for way in (edit, current):
        tags = way.get("tags", {})
        if tags.get("amenity") != "charging_station" or not genuine(tags):
            return None
    if (tesla_id(current["tags"]) or "").lower() != ref:
        return None
    # Shared edits can cover several stations. Require a matching original ID
    # or a direct physical link to this way in the current OSM snapshot.
    if node.get("visible") is False:
        if (tesla_id(before) or "").lower() == ref:
            link = "deleted"
        else:
            # The station POI was replaced by an enclosing station polygon
            # in the very same edit, with its declared capacity preserved.
            outline = Polygon(site.get("outline", []))
            if not (
                edit["version"] == 1
                and outline.is_valid
                and outline.contains(Point(previous["lat"], previous["lon"]))
                and before.get("capacity") == edit["tags"].get("capacity")
                == str(site.get("stalls", 0))
                and site.get("stalls", 0) > 0
            ):
                return None
            link = "enclosed"
    elif node["id"] in edit["nodes"] and node["id"] in current["nodes"]:
        link = "boundary"
    elif now.get("man_made") == "charge_point" and [node["lat"], node["lon"]] in [
        p[:2] for p in site.get("posts", [])
    ]:
        link = "post"
    else:
        return None
    return dict(node=node["id"], nodeVersion=node["version"], wayVersion=edit["version"],
                changeset=edit["changeset"], locationId=ref, link=link)


def resolve(pairs, sites, load):
    nodes = load("node", [(n, 0) for n in pairs.values()])
    ways = load("way", [(w, 0) for w in pairs])
    previous = load("node", [(n["id"], n["version"] - 1)
                             for n in nodes.values() if n["version"] > 1])
    # A converted charge point can have been retagged since conversion.
    # Find the transition itself, retaining the latest post as a cross-check.
    transitions = {}
    for n, _ in nodes:
        node = nodes[n, 0]
        if node["version"] > 1:
            transitions[n] = (previous[n, node["version"] - 1], node)
    for _ in range(3):
        earlier = load("node", [
            (n, old["version"] - 1) for n, (old, _) in transitions.items()
            if old["version"] > 1 and old.get("tags", {}).get("man_made") == "charge_point"
            and nodes[n, 0].get("tags", {}).get("man_made") == "charge_point"
            and old["lat"] == nodes[n, 0]["lat"] and old["lon"] == nodes[n, 0]["lon"]
        ])
        if not earlier:
            break
        for (n, _), old in earlier.items():
            transitions[n] = (old, transitions[n][0])
    first = load("way", [(w, 1) for w in pairs])
    more = []
    for w, n in pairs.items():
        latest = ways[w, 0]
        if n not in transitions:
            continue
        change = transitions[n][1]["changeset"]
        if change not in (first[w, 1]["changeset"], latest["changeset"]):
            more.extend((w, v) for v in range(2, min(latest["version"], 21)))
    versions = load("way", more)
    result = {}
    for (w, _), edit in {**first, **versions, **ways}.items():
        n = pairs[w]
        if n not in transitions:
            continue
        old, node = transitions[n]
        if edit["changeset"] != node["changeset"]:
            continue
        key = f"way/{w}"
        proof = conversion(sites[key], old, node, edit, ways[w, 0])
        latest = tesla_id(nodes[n, 0].get("tags", {}))
        if proof and latest and latest.lower() != proof["locationId"]:
            continue
        if proof:
            result[key] = proof
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="fetch uncached OSM revisions")
    args = parser.parse_args()
    report = json.loads((ROOT / "hardware.json").read_bytes())
    if "conversionsSha256" in report:
        raise ValueError("start with a plain worldwide hardware audit")
    snapshots = []
    for name, key in [("site/sites.json", "mapSha256"), ("world-feed.json", "feedSha256")]:
        raw = (Path("out") / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != report[key]:
            raise ValueError("audit inputs changed")
        snapshots.append(json.loads(raw))
    osm, feed = snapshots
    sites = {s["id"]: s for s in osm["sites"]}
    records = {r["id"]: r for r in feed}
    pairs = {}
    for row in report["sites"]:
        if not row["id"].startswith("way/") or "different OSM number" not in row.get("issues", []):
            continue
        record = records[row["candidates"][0]]
        address = record["address"]
        if (address["region"] == "Europe" and address["country"] != "Morocco"
                and record["status"] in ("OPEN", "EXPANDING")):
            pairs[int(row["id"][4:])] = record["osmId"]
    cache = ROOT / "history" / report["mapSha256"]
    cache.mkdir(exist_ok=True, parents=True)
    matches = resolve(pairs, sites, lambda kind, keys: fetch(kind, keys, cache, args.fetch))
    doc = {k: report[k] for k in ("mapSha256", "feedSha256", "distribution", "attribution")}
    doc["ways"] = matches
    (ROOT / "conversions.json").write_text(json.dumps(doc, sort_keys=True, indent=2) + "\n")
    print(len(matches), "documented conversions of", len(pairs), "candidate ways")


if __name__ == "__main__":
    main()
