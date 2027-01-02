"""Find documented station node to way conversions for the private hardware audit."""

import argparse
import hashlib
import json
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

from shapely import Point, Polygon

from explorer import distance, genuine, power
from regional import references
from station_refs import irve, station_refs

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
                "-A", "local-map-review/1.0", url,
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


def reduced_station(previous, node, edit):
    """A mapper can leave a one-stall marker briefly before retagging it."""
    before = previous.get("tags", {})
    after = node.get("tags", {})
    if not (
        edit["version"] == 1 and node.get("visible") is not False
        and previous["version"] > 1 and previous.get("changeset") == edit["changeset"]
        and edit.get("uid") and edit["uid"] == previous.get("uid") == node.get("uid")
        and before.get("amenity") == "charging_station" and after.get("man_made") == "charge_point"
        and before.get("capacity") == after.get("capacity") == "1"
        and (previous["lat"], previous["lon"]) == (node["lat"], node["lon"])
        and references(before) == references(after) == references(edit.get("tags", {})) != set()
    ):
        return False
    try:
        elapsed = datetime.fromisoformat(node["timestamp"]) - datetime.fromisoformat(previous["timestamp"])
        return 0 <= elapsed.total_seconds() <= 300
    except (KeyError, TypeError, ValueError):
        return False


def rename(site, before, first, current, versions, claimed):
    """Require a single, continuous change of ID on the same station way."""
    old, new = references(before), references(current.get("tags", {}))
    if (len(old) != 1 or len(new) != 1 or old == new or old.intersection(claimed)
            or not re.fullmatch(r"[a-z0-9_-]+", next(iter(old)))
            or first["version"] != 1 or not 2 <= current["version"] <= 20
            or references(first.get("tags", {})) != old
            or not site.get("stalls") or before.get("capacity") != str(site["stalls"])):
        return None
    changed = None
    vertices = set(first.get("nodes", []))
    for v in range(1, current["version"] + 1):
        record = versions.get((first["id"], v), {})
        tags = record.get("tags", {})
        nodes = record.get("nodes", [])
        if (record.get("id") != first["id"] or record.get("version") != v
                or len(nodes) < 4 or nodes[0] != nodes[-1] or len(vertices.intersection(nodes)) < 2
                or record.get("visible") is False or tags.get("amenity") != "charging_station"
                or not genuine(tags) or tags.get("capacity") != before["capacity"]):
            return None
        ids = references(tags)
        if ids == new and not changed:
            changed = v
        if ids != (new if changed else old):
            return None
    if changed:
        return dict(previousLocationId=next(iter(old)), renameVersion=changed)
    return None


def conversion(site, previous, node, edit, current, original=None, *, versions=None, claimed=()):
    """Require a common edit, a nearby former Tesla station and an explicit link."""
    before = previous.get("tags", {})
    now = node.get("tags", {})
    refs = references({"website": site.get("web", "")})
    if len(refs) != 1:
        return None
    ref, = refs
    if not re.fullmatch(r"[a-z0-9_-]+", ref):
        return None
    split = node["changeset"] != edit["changeset"]
    if split:
        if original is None or not reduced_station(previous, node, edit):
            return None
        tags = original.get("tags", {})
        if not (
            original["id"] == previous["id"] and original["version"] + 1 == previous["version"]
            and tags.get("amenity") == "charging_station" and genuine(tags)
            and references(tags) == refs
            and tags.get("capacity") == edit["tags"].get("capacity") == str(site.get("stalls"))
            and site.get("stalls", 0) > 1
            and distance(site["at"], [original["lat"], original["lon"]]) <= 50
            and [node["lat"], node["lon"]] in [p[:2] for p in site.get("posts", [])]
        ):
            return None
    # Some older DC posts carried a generic Destination Charger name. Only
    # consider them when the explicit Supercharger ID and output agree.
    legacy = (before.get("name") == "Tesla Destination Charger"
              and "/location/supercharger/" in before.get("website", "")
              and references({"website": before["website"]}) == refs
              and (power(before) or 0) >= 100)
    if not (
        previous["id"] == node["id"]
        and previous["version"] + 1 == node["version"]
        and site["id"] == f"way/{edit['id']}" == f"way/{current['id']}"
        and before.get("amenity") == "charging_station"
        and (genuine(before) or legacy)
        and now.get("amenity") != "charging_station"
        and distance(site["at"], [previous["lat"], previous["lon"]]) <= 50
    ):
        return None
    changed = rename(site, before, edit, current, versions or {}, claimed) if not split else None
    then = {changed["previousLocationId"]} if changed else refs
    for tags in (before, now, edit.get("tags", {})):
        if references(tags) - then:
            return None
    for way in (edit, current):
        tags = way.get("tags", {})
        if tags.get("amenity") != "charging_station" or not genuine(tags):
            return None
    if references(current["tags"]) != refs:
        return None
    # Shared edits can cover several stations. Require a matching original ID
    # or a direct physical link to this way in the current OSM snapshot.
    if node.get("visible") is False:
        if references(before) == then:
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
    proof = dict(node=node["id"], nodeVersion=node["version"], wayVersion=edit["version"],
                 changeset=edit["changeset"], locationId=ref, link=link)
    if split:
        proof.update(stationVersion=original["version"], reductionVersion=previous["version"],
                     postChangeset=node["changeset"])
    if changed:
        proof.update(changed)
    return proof


def retired(site, versions, rivals=(), claimed=()):
    """Accept an old station pin that no longer maps any charging station.

    The audit has already matched the Tesla ID. This only explains the stale
    second number, so the full history must never name another known station.
    """
    refs = references({"website": site.get("web", "")})
    now = versions[-1]
    tags = now.get("tags", {})
    stations = [v for v in versions if v.get("visible") is not False
                and v.get("tags", {}).get("amenity") == "charging_station"]
    if (len(refs) != 1 or not stations or [v["version"] for v in versions] != list(range(1, len(versions) + 1))
            or (now.get("visible") is not False and tags.get("amenity") == "charging_station")):
        return None
    last = stations[-1]
    former = set().union(*(references(v.get("tags", {})) for v in versions)) - refs
    if (former.intersection(claimed) or distance(site["at"], [last["lat"], last["lon"]]) > 50):
        return None
    # A missing or former Tesla ID could belong to a neighbour.
    if (former or references(last["tags"]) != refs) and (not genuine(last["tags"]) or any(
            r["id"] != site["id"] and distance(r["at"], [last["lat"], last["lon"]]) <= 1000
            for r in rivals)):
        return None
    after = versions[last["version"]]
    ref, = refs
    proof = dict(node=now["id"], nodeVersion=after["version"], changeset=after["changeset"],
                 locationId=ref, link="retired")
    if former:
        proof["formerIds"] = sorted(former)
    return proof


def resolve_retired(pairs, sites, load, claimed=()):
    """Check the complete history of each number that no shared edit explains."""
    nodes = load("node", [(n, 0) for n in pairs.values()])
    keys = [(n, v) for (n, _), o in nodes.items() if o["version"] <= 50 for v in range(1, o["version"])]
    earlier = load("node", keys)
    result = {}
    for key, n in pairs.items():
        latest = nodes[n, 0]
        if latest["version"] <= 50:
            versions = [earlier[n, v] for v in range(1, latest["version"])] + [latest]
            if proof := retired(sites[key], versions, sites.values(), claimed):
                result[key] = proof
    return result


def resolve(pairs, sites, load, claimed=()):
    nodes = load("node", [(n, 0) for n in pairs.values()])
    ways = load("way", [(w, 0) for w in pairs])
    previous = load("node", [(n["id"], n["version"] - 1)
                             for n in nodes.values() if n["version"] > 1])
    # Walk back across unchanged charge points and untagged boundary nodes
    # only. Do not skip a later station, a moved post or a conflicting ID.
    transitions = {}
    history = {}
    boundaries = {n for w, n in pairs.items() if n in ways[w, 0]["nodes"]}
    for n, _ in nodes:
        node = nodes[n, 0]
        if node["version"] > 1:
            transitions[n] = (previous[n, node["version"] - 1], node)
            history[n] = references(node.get("tags", {}))
    for _ in range(15):
        keys = []
        for n, (old, node) in transitions.items():
            a, b = old.get("tags", {}), node.get("tags", {})
            if (old["version"] <= 1 or old.get("visible") is False
                    or node.get("visible") is False or a.get("amenity") == "charging_station"):
                continue
            post = (a.get("man_made") == b.get("man_made") == "charge_point"
                    and old["lat"] == node["lat"] and old["lon"] == node["lon"])
            if post or (n in boundaries and not a and not b):
                keys.append((n, old["version"] - 1))
        earlier = load("node", keys)
        if not earlier:
            break
        for (n, _), old in earlier.items():
            history[n].update(references(transitions[n][0].get("tags", {})))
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
    # Fetch intervening revisions only for otherwise plausible ID changes.
    extra = []
    for w, n in pairs.items():
        if n not in transitions:
            continue
        initial, latest = first[w, 1], ways[w, 0]
        old, node = transitions[n]
        refs = references(initial.get("tags", {}))
        if (len(refs) == 1 and not refs.intersection(claimed)
                and refs == references(old.get("tags", {})) != references(latest.get("tags", {}))
                and initial["changeset"] == node["changeset"] and latest["version"] <= 20
                and old.get("tags", {}).get("capacity") == str(sites[f"way/{w}"].get("stalls"))):
            extra.extend((w, v) for v in range(2, latest["version"]) if (w, v) not in versions)
    if extra:
        versions.update(load("way", extra))
    timeline = {**first, **versions, **{(w, s["version"]): s for (w, _), s in ways.items()}}
    reduced = [(n, transitions[n][0]["version"] - 1) for w, n in pairs.items()
               if n in transitions and reduced_station(*transitions[n], first[w, 1])]
    originals = load("node", reduced) if reduced else {}
    result = {}
    for (w, _), edit in timeline.items():
        n = pairs[w]
        if n not in transitions:
            continue
        old, node = transitions[n]
        original = originals.get((n, old["version"] - 1))
        if edit["changeset"] != node["changeset"] and original is None:
            continue
        key = f"way/{w}"
        proof = conversion(sites[key], old, node, edit, ways[w, 0], original,
                           versions=timeline, claimed=claimed)
        if proof and not history[n] - {proof["locationId"], proof.get("previousLocationId")}:
            result[key] = proof
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="fetch uncached OSM revisions")
    parser.add_argument("--station-refs", action="store_true", help="check explicit OSM station tags")
    parser.add_argument("--irve", type=Path, help="private Tesla France operator CSV")
    parser.add_argument("--metadata", type=Path, help="corresponding data.gouv.fr dataset JSON")
    args = parser.parse_args()
    if bool(args.irve) != bool(args.metadata):
        parser.error("supply both --irve and --metadata")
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
        if "different OSM number" not in row.get("issues", []):
            continue
        record = records[row["candidates"][0]]
        address = record["address"]
        if (address["region"] == "Europe" and address["country"] != "Morocco"
                and record["status"] in ("OPEN", "EXPANDING")):
            pairs[row["id"]] = record["osmId"]
    cache = ROOT / "history" / report["mapSha256"]
    cache.mkdir(exist_ok=True, parents=True)
    claimed = {s["locationId"].lower() for s in feed if s.get("locationId")}
    for site in sites.values():
        claimed.update(references({"website": site.get("web", "")}))
    def load(kind, keys):
        return fetch(kind, keys, cache, args.fetch)

    ways = {int(k[4:]): n for k, n in pairs.items() if k.startswith("way/")}
    matches = resolve(ways, sites, load, claimed)
    matches.update(resolve_retired({k: n for k, n in pairs.items() if k not in matches},
                                   sites, load, claimed))
    doc = {k: report[k] for k in ("mapSha256", "feedSha256", "distribution", "attribution")}
    doc["stations"] = matches
    if args.station_refs or args.irve:
        register = {}
        if args.irve:
            register, doc["operator"] = irve(args.irve.read_bytes(), json.loads(args.metadata.read_bytes()))
        directory = cache / "references"
        directory.mkdir(exist_ok=True)
        doc["references"] = station_refs(report, osm, records,
            lambda kind, keys: fetch(kind, keys, directory, args.fetch), register)
        print(len(doc["references"]), "explicit station references")
    (ROOT / "conversions.json").write_text(json.dumps(doc, sort_keys=True, indent=2) + "\n")
    print(len(matches), "documented conversions of", len(pairs), "candidates")


if __name__ == "__main__":
    main()
