"""Extract public OSM point evidence, then join it to a private discovery index."""

import argparse
import hashlib
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

import osmium
from shapely import Polygon

from hardware import FIELDS as HARDWARE, outputs

FIELDS = HARDWARE + (
    "ref",
    "ref:tesla",
    "ref:supercharge_info",
    "ref:EU:EVSE",
    "website",
    "contact:website",
    "brand",
    "brand:wikidata",
    "operator",
    "network",
    "name",
    "capacity",
    "capacity:motorcar",
    "direction",
    "orientation",
    "level",
    "covered",
    "charge_point:output",
    "socket:tesla_supercharger:output",
    "socket:tesla_supercharger_ccs:output",
    "socket:tesla_supercharger",
    "socket:tesla_supercharger_ccs",
    "socket:type2_combo",
    "socket:type2_combo:output",
    "wheelchair",
)
PLACE = (
    "addr:street",
    "addr:housenumber",
    "addr:city",
    "addr:postcode",
    "addr:country",
    "description",
    "opening_hours",
)
ACTIVE = {"OPEN", "EXPANDING", "CLOSED_TEMP"}


def references(tags):
    """Check all Tesla location claims in an edit, including old Find Us queries."""
    ids = {tags["ref:tesla"].lower()} if tags.get("ref:tesla") else set()
    for key in ("website", "contact:website"):
        try:
            url = urlsplit(tags.get(key, ""))
        except ValueError:
            continue
        if url.hostname not in ("tesla.com", "www.tesla.com"):
            continue
        parts = url.path.rstrip("/").split("/")
        # Some secondary contact paths contain a URL-encoded display name.
        # Only a literal station identifier is a competing contact claim.
        if (len(parts) >= 4 and parts[-3:-1] in (["location", "supercharger"], ["guest", "site"])
                and (key == "website" or re.fullmatch(r"[a-zA-Z0-9_-]+", parts[-1]))):
            ids.add(parts[-1].lower())
        if "findus" in parts:
            ids.update(arg[9:].lower() for arg in url.query.split("&") if arg.startswith("location="))
    return ids


def tesla_contact(tags):
    """Contact URLs can belong to the host. Only use explicit station links."""
    contact = tags.get("contact:website", "")
    if not re.fullmatch(
        r"https://(?:www\.)?tesla\.com/(?:[a-zA-Z_]+/)?findus/location/supercharger/[a-zA-Z0-9_-]+/?",
        contact,
    ):
        return ""
    return contact


def tesla_website(tags):
    primary = tags.get("website", "")
    contact = tesla_contact(tags)
    if not contact:
        return primary
    if len(references(tags)) != 1:
        return ""
    return primary if primary.startswith(("https://www.tesla.com/", "https://tesla.com/")) else contact


def tesla_id(t):
    if t.get("contact:website") and len(references(t)) > 1:
        return None
    try:
        url = urlsplit(tesla_website(t))
    except ValueError:
        return t.get("ref:tesla")
    if url.hostname in {"www.tesla.com", "tesla.com"} and "/supercharger/" in url.path:
        return url.path.rstrip("/").split("/")[-1]
    return t.get("ref:tesla")


def destination_only(tags):
    """An explicit AC-only description or a full set of Destination sockets."""
    destination = tags.get("socket:tesla_destination", "")
    named = tags.get("description", "").strip().casefold() == "tesla destination charger"
    if not destination and not named:
        return False
    capacity = tags.get("capacity") or tags.get("capacity:motorcar")
    # A site may have both fast chargers and extra AC sockets.
    if (any(k.startswith("socket:") and k.count(":") == 1
            and k not in {"socket:tesla_destination", "socket:type2"}
            and v not in ("no", "0") for k, v in tags.items())
            or max(outputs(tags), default=0) >= 50):
        return False
    ac = tags.get("socket:type2", "")
    return ((destination.isdecimal() and int(destination) > 0 and destination == capacity)
            or (named and ac.isdecimal() and int(ac) > 0 and capacity in (None, ac)))


def is_tesla(tags):
    if destination_only(tags):
        return False
    text = " ".join(
        tags.get(k, "") for k in ("name", "brand", "operator", "network")
    ).lower()
    return bool(
        tesla_id(tags)
        or tags.get("brand:wikidata") == "Q17089620"
        or ("tesla" in text and "supercharger" in text)
        or any(
            tags.get(k, "0").isdecimal() and int(tags.get(k, "0")) > 0
            for k in ("socket:tesla_supercharger", "socket:tesla_supercharger_ccs")
        )
    )


def is_post(tags):
    return tags.get("man_made") == "charge_point" and is_tesla(tags)


def stations(source):
    """Supercharger sites as mapped, on a node or an outline. Relations are rare."""
    kinds = osmium.osm.NODE | osmium.osm.WAY
    proc = osmium.FileProcessor(source, kinds).with_filter(
        osmium.filter.TagFilter(("amenity", "charging_station"))
    )
    found, corners = [], {}
    for item in proc:
        t = dict(item.tags)
        if not is_tesla(t):
            continue
        site = {"tags": {k: t[k] for k in FIELDS + PLACE if k in t}}
        if item.is_way():
            site["id"] = f"way/{item.id}"
            corners[site["id"]] = [n.ref for n in item.nodes]
        else:
            site["id"] = f"node/{item.id}"
            site["lat_lon"] = [item.location.lat, item.location.lon]
        found.append(site)
    # A second pass over only the needed corners avoids a planet-sized location index.
    wanted = set().union(*corners.values())
    places = {}
    if wanted:
        nodes = osmium.FileProcessor(source, osmium.osm.NODE).with_filter(
            osmium.filter.IdFilter(wanted)
        )
        places = {n.id: (n.location.lat, n.location.lon) for n in nodes}
    for site in found:
        if site["id"] in corners:
            ring = [places[n] for n in corners[site["id"]] if n in places]
            if ring:
                site["lat_lon"] = [round((min(v) + max(v)) / 2, 7) for v in zip(*ring)]
                site["outline"] = ring
    return sorted((s for s in found if "lat_lon" in s), key=lambda s: s["id"])


def bay_corners(ring):
    """Drop redundant OSM nodes along straight edges, keeping the surveyed corners."""
    if len(ring) < 4:
        return None
    local = [xy(ring[0], p) for p in ring]
    poly = Polygon(local)
    if not poly.is_valid or not 7 < poly.area < 28:
        return None
    corners = list(poly.simplify(0.05).exterior.coords)[:-1]
    if len(corners) == 4:
        original = dict(zip(local, ring))
        return [original[c] for c in corners]
    return None


def surroundings(source, places):
    """Charging bays and unbranded posts within 100 m of a known site."""
    grid = defaultdict(list)
    for p in places:
        grid[math.floor(p[0] * 100), math.floor(p[1] * 50)].append(p)

    def near(p):
        a, b = math.floor(p[0] * 100), math.floor(p[1] * 50)
        return any(
            math.hypot(*xy(q, p)) < 100
            for i in (a - 1, a, a + 1)
            for j in (b - 1, b, b + 1)
            for q in grid.get((i, j), ())
        )

    points, rings = [], []
    kinds = osmium.osm.NODE | osmium.osm.WAY
    tags = osmium.filter.TagFilter(("man_made", "charge_point"), ("amenity", "parking_space"))
    for item in osmium.FileProcessor(source, kinds).with_filter(tags):
        t = item.tags
        if item.is_way():
            if item.is_closed() and (t.get("parking_space") == "charging" or "capacity:charging" in t):
                rings.append([n.ref for n in item.nodes][:-1])
        elif t.get("man_made") == "charge_point":
            p = [item.location.lat, item.location.lon]
            branded = any(k in t for k in ("brand", "operator", "network", "name"))
            if not branded and near(p):
                points.append({"node": item.id, "lat_lon": p,
                               "tags": {k: t[k] for k in HARDWARE + ("level",) if k in t}})
    wanted = {n for ring in rings for n in ring}
    corners = {}
    if wanted:
        nodes = osmium.FileProcessor(source, osmium.osm.NODE).with_filter(
            osmium.filter.IdFilter(wanted)
        )
        corners = {n.id: [n.location.lat, n.location.lon] for n in nodes}
    bays = [[corners[n] for n in ring] for ring in rings if all(n in corners for n in ring)]
    spaces = [bay_corners(b) for b in bays if b and near(b[0])]
    return {"points": points, "bays": [b for b in spaces if b]}


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n")
    tmp.replace(path)


def extract(source, dest):
    # Native filtering before crossing into Python. No location index or way geometry.
    with source.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    proc = osmium.FileProcessor(source, osmium.osm.NODE).with_filter(
        osmium.filter.TagFilter(("man_made", "charge_point"))
    )
    posts = []
    for n in proc:
        t = dict(n.tags)
        if is_post(t):
            posts.append(
                {
                    "node": n.id,
                    "version": n.version,
                    "lat_lon": [n.location.lat, n.location.lon],
                    "tags": {k: t[k] for k in FIELDS if k in t},
                }
            )
    sites = stations(source)
    write(
        dest,
        {
            "version": 1,
            "source": source.name,
            "sha256": digest,
            "timestamp": proc.header.get("osmosis_replication_timestamp"),
            "license": "ODbL-1.0",
            "attribution": "© OpenStreetMap contributors, https://www.openstreetmap.org/copyright",
            "posts": sorted(posts, key=lambda p: p["node"]),
            "stations": sites,
            "nearby": surroundings(source, [s["lat_lon"] for s in sites]),
        },
    )
    print(source, len(posts), flush=True)


def xy(origin, p):
    lat, lon = origin
    return ((p[1] - lon) * 111320 * math.cos(math.radians(lat)), (p[0] - lat) * 111132)


def rows(posts):
    """Maximal straight runs. Their unsigned axes never imply bay direction."""
    if len(posts) < 3:
        return []
    pts = {p["node"]: xy(posts[0]["lat_lon"], p["lat_lon"]) for p in posts}
    levels = {p["node"]: p["tags"].get("level") for p in posts}
    choices = set()
    for i, (x, y) in pts.items():
        for j, (u, v) in pts.items():
            d = math.hypot(u - x, v - y)
            if j <= i or levels[i] != levels[j] or not 1.8 <= d <= 4.6:
                continue
            c, s = (u - x) / d, (v - y) / d
            line = sorted(
                ((a - x) * c + (b - y) * s, k)
                for k, (a, b) in pts.items()
                if levels[k] == levels[i] and abs((a - x) * s - (b - y) * c) < 0.28
            )
            run = []
            last = None
            for along, k in line:
                if last is not None and not 1.8 <= along - last <= 4.6:
                    run = []
                run.append(k)
                last = along
                if len(run) >= 3:
                    choices.add(min(tuple(run), tuple(reversed(run))))
    result = []
    used = set()
    for run in sorted(choices, key=lambda a: (-len(a), a)):
        if used.intersection(run):
            continue
        used.update(run)
        x, y = pts[run[0]]
        u, v = pts[run[-1]]
        result.append(
            {
                "nodes": run,
                "axis_deg": round(math.degrees(math.atan2(u - x, v - y)) % 180, 2),
                "confidence": "derived",
            }
        )
    return result


def reconcile(stations, points):
    refs = defaultdict(set)
    grid = defaultdict(set)
    sites = {s["id"]: s for s in stations}
    origins = {}
    for key, s in sites.items():
        if not s.get("lat_lon_e7"):
            continue
        a, b = origins[key] = [v / 1e7 for v in s["lat_lon_e7"]]
        grid[math.floor(a * 100), math.floor(b * 100)].add(key)
        if s.get("locationId"):
            refs[s["locationId"]].add(key)
    groups = defaultdict(list)
    rejected = []
    for node, p in sorted(points.items()):
        tags = p["tags"]
        pos = p["lat_lon"]
        a, b = [math.floor(v * 100) for v in pos]
        ids = set()
        for i in range(a - 1, a + 2):
            for j in range(b - 1, b + 2):
                ids.update(grid.get((i, j), ()))
        near = sorted((math.hypot(*xy(origins[k], pos)), k) for k in ids)
        explicit = tesla_id(tags)
        sci = tags.get("ref:supercharge_info")
        reason = None
        if tags.get("ref:tesla", explicit) != explicit or len(references(tags)) > 1:
            reason = "conflicting Tesla references"
        elif tags.get("capacity", "1") != "1":
            reason = "capacity is not one"
        elif explicit or sci:
            keys = refs.get(explicit, set()) if explicit else {"sci:" + sci}
            if sci:
                keys = keys.intersection({"sci:" + sci})
            if len(keys) != 1 or not keys.issubset(origins):
                reason = "unknown or conflicting references"
            else:
                key = next(iter(keys))
                if math.hypot(*xy(origins[key], pos)) > 180:
                    reason = "reference too far"
        elif (
            not near
            or near[0][0] > 50
            or (len(near) > 1 and near[1][0] - near[0][0] < 35)
        ):
            reason = "ambiguous or distant"
        else:
            key = near[0][1]
        if not reason and sites[key]["status"] not in ACTIVE:
            reason = "inactive inventory record"
        if reason:
            rejected.append([node, reason])
            continue
        groups[key].append(
            dict(p, association="derived" if explicit or sci else "estimated")
        )
    joined = {}
    for key, posts in sorted(groups.items()):
        issues = []
        if len(posts) != sites[key].get("capacity"):
            issues.append("individual post count differs from capacity")
        if any(p["association"] == "estimated" for p in posts):
            issues.append("proximity match")
        if any(
            p["tags"].get("level") == q["tags"].get("level")
            and math.hypot(*xy(p["lat_lon"], q["lat_lon"])) < 0.7
            for i, p in enumerate(posts)
            for q in posts[:i]
        ):
            rejected.extend([p["node"], "coincident posts"] for p in posts)
            continue
        joined[key] = {"posts": posts, "rows": rows(posts), "review": issues}
    return joined, rejected


def join(folder, inputs):
    inventory = json.loads((folder / "inventory.json").read_text())
    points = {}
    sources = []
    for f in sorted(inputs):
        doc = json.loads(f.read_text())
        if (
            doc["version"] != 1
            or doc["license"] != "ODbL-1.0"
            or not doc["attribution"]
        ):
            raise ValueError(f"unrecognized extract {f}")
        for p in doc.pop("posts"):
            old = points.get(p["node"])
            if old and old["version"] == p["version"] and old != p:
                raise ValueError(f"conflicting OSM node {p['node']}")
            if not old or old["version"] < p["version"]:
                points[p["node"]] = p
        for key in ("stations", "nearby"):
            doc.pop(key, None)
        sources.append(doc)
    joined, rejected = reconcile(inventory["stations"], points)
    write(
        folder / "matches.json",
        {
            "version": 1,
            "inventory": inventory["sha256"],
            "sources": sources,
            "sites": joined,
            "rejected": rejected,
        },
    )
    clean = [site for site in joined.values() if not site["review"]]
    report = [
        "# Regional point audit",
        "",
        f"{len(sources)} regional extracts. Supercharge.info feed SHA-256 `{inventory['sha256']}`.",
        "",
        f"{len(clean)} sites with {sum(len(site['posts']) for site in clean)} points matched by both ID and capacity. One site can have several review reasons.",
        "",
        "Zero means no match in the listed extracts. An unprocessed region can also have zero.",
        "",
        "Country|Sites with points|ID match¹|Individual points|Derived rows|Review",
        ":--|--:|--:|--:|--:|--:",
    ]
    totals = [0] * 5
    for code in sorted(json.loads(Path("countries.json").read_text())):
        sites = [
            joined[s["id"]]
            for s in inventory["stations"]
            if s["country"] == code and s["id"] in joined
        ]
        counts = [
            len(sites),
            sum(all(p["association"] == "derived" for p in s["posts"]) for s in sites),
            sum(len(s["posts"]) for s in sites),
            sum(len(s["rows"]) for s in sites),
            sum(bool(s["review"]) for s in sites),
        ]
        totals = [x + y for x, y in zip(totals, counts)]
        report.append(code + "|" + "|".join(map(str, counts)))
    report += [
        "Total|" + "|".join(map(str, totals)),
        "",
        f"{len(rejected)} points withheld. ¹Every point at the site has a matching identifier. Others include proximity candidates. This audit counts observed points, not render-ready installations. Row axes have no facing direction.",
        "",
        "© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [Geofabrik](https://download.geofabrik.de/). Local reconciliation with Supercharge.info.",
        "",
    ]
    report.extend(
        f"* {d['source']} · {d['timestamp']} · `{d['sha256']}`" for d in sources
    )
    (folder / "regional.md").write_text("\n".join(report) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("inputs", nargs="+", type=Path)
    args = parser.parse_args()
    inputs = []
    for src in args.inputs:
        if src.name.endswith(".osm.pbf"):
            file = args.out / "points" / (src.name.removesuffix(".osm.pbf") + ".json")
            extract(src, file)
            inputs.append(file)
        else:
            inputs.append(src)
    if (args.out / "inventory.json").exists():
        join(args.out, inputs)
