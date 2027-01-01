"""Per-site OSM scenery worldwide. Fetch in small groups, keep raw data outside Pages."""

import gzip
import hashlib
import json
import re
import time
from pathlib import Path

from world import API, download


def batches(sites):
    """Stable shards keep an insertion or deletion from invalidating every batch."""
    groups = [[] for _ in range(32)]
    for site in sites:
        if not re.fullmatch(r"(way|node|relation)/[0-9]+", site["id"]):
            raise ValueError("invalid OSM feature id")
        groups[hashlib.sha256(site["id"].encode()).digest()[0] % len(groups)].append(
            site
        )
    for group in groups:
        group.sort(key=lambda s: s["id"])
        for offset in range(0, len(group), 260):
            yield group[offset : offset + 260]


def query(sites):
    groups = []
    for kind in ("node", "way", "relation"):
        ids = [
            s["id"].split("/")[1]
            for s in sites
            if re.fullmatch(kind + r"/[0-9]+", s["id"])
        ]
        if ids:
            groups.append(kind + "(id:" + ",".join(ids) + ");")
    return (
        "[out:json][timeout:100];("
        + "".join(groups)
        + """)->.s;
(
 way.s["amenity"="charging_station"];
 rel.s["amenity"="charging_station"];
 way(around.s:95)["building"];
 way(around.s:95)["amenity"="charging_station"];
 way(around.s:60)["man_made"="street_cabinet"]["street_cabinet"="power"];
 way(around.s:100)["natural"="wood"];
 way(around.s:100)["landuse"="forest"];
 way(around.s:85)["amenity"~"^(parking_space|parking)$"];
 way(around.s:80)["highway"];
 way(around.s:75)["barrier"~"^(fence|hedge|wall)$"];
 node(around.s:80)["natural"="tree"];
 node(around.s:80)["highway"="street_lamp"];
 node(around.s:90)["man_made"="charge_point"];
);
out geom;"""
    )


def metres(value, default):
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*m?", str(value))
    return float(match[1]) if match and 0 < float(match[1]) < 400 else default


def architecture(tags, poly, ring, height, base):
    """Keep mapped finishes. A single ridge is safe only on a rectangular outline."""
    result = {}
    for key, target in [
        ("building:colour", "wallColour"),
        ("roof:colour", "roofColour"),
    ]:
        value = tags.get(key, "").strip().lower()
        if re.fullmatch(r"#[0-9a-f]{6}|[a-z]{3,20}", value):
            result[target] = value
    shape = tags.get("roof:shape")
    if (
        shape not in ("gabled", "hipped", "pyramidal")
        or tags.get("roof:direction")
        or tags.get("building") == "roof"
    ):
        return result
    if len(ring) != 4 or poly.area < 0.97 * poly.minimum_rotated_rectangle.area:
        return result
    pts = list(poly.exterior.coords)
    from math import dist

    spans = [dist(pts[i], pts[i + 1]) for i in range(2)]
    start = int(spans[1] > spans[0])
    if tags.get("roof:orientation") == "across":
        start = 1 - start
    width = spans[1 - start]
    rise = metres(tags.get("roof:height"), min(4, width * 0.25))
    if "height" not in tags:
        height += rise
    if rise <= 0.1 or height - rise < base + 2.6:
        return result
    inset = {
        "gabled": 0,
        "pyramidal": 0.5,
        "hipped": min(0.5, width / (2 * spans[start])),
    }[shape]
    result.update(
        height=round(height, 2), ridge=[start, round(rise, 2), round(inset, 4)]
    )
    return result


def station_ring(site, element):
    """Resolve the station's own outline, never a neighbour or a bounding box."""
    from shapely import LineString, Polygon
    from shapely.ops import linemerge
    from regional import xy

    if element.get("tags", {}).get("amenity") != "charging_station":
        return None
    if site["id"] != f"{element['type']}/{element.get('id')}":
        return None
    if element["type"] == "relation":
        if element["tags"].get("type") != "multipolygon":
            return None
        lines = []
        for member in element.get("members", []):
            if member.get("type") != "way":
                continue
            geom = member.get("geometry", [])
            if (
                member.get("role", "") not in ("outer", "")
                or len(geom) < 2
                or not all(geom)
            ):
                return None
            lines.append([(p["lat"], p["lon"]) for p in geom])
        merged = linemerge(lines)
        if not isinstance(merged, LineString):
            return None
        line = list(map(list, merged.coords))
    else:
        geom = element.get("geometry", [])
        if not all(geom):
            return None
        line = [[p["lat"], p["lon"]] for p in geom]
    if len(line) < 4 or line[0] != line[-1]:
        return None
    poly = Polygon([xy(site["at"], p) for p in line])
    if poly.is_valid and 3 < poly.area < 30000:
        return line
    return None


def completed_bays(existing, spaces, count, area):
    """Retain existing corners and order. Only append missing mapped spaces."""
    from shapely import Polygon

    if len(spaces) != count:
        return None
    # Ring direction and starting corner can differ between OSM extracts.
    known = {frozenset(map(tuple, bay)) for bay in existing}
    incoming = {frozenset(map(tuple, bay)): bay for bay in spaces}
    if (
        len(known) != len(existing)
        or len(incoming) != count
        or not known < incoming.keys()
    ):
        return None
    if not all(area.contains(Polygon(bay).centroid) for bay in spaces):
        return None
    return existing + [bay for key, bay in incoming.items() if key not in known]


def charging_layout(site, nodes, bays, station_tags):
    """Improve only with physical evidence, keeping regional matches and reviews."""
    from shapely import Point, Polygon
    from explorer import appearance, distance, genuine, layout, perimeter_headings
    from regional import is_tesla, tesla_id, xy
    from hardware import apply_hardware, explicit_v4

    area = Polygon(site["outline"]) if site.get("outline") else None
    ref = tesla_id({"website": site.get("web", "")})
    candidates = []
    evidence = {}
    for node in nodes:
        t = node["tags"]
        p = [node["lat"], node["lon"]]
        evidence.setdefault(tuple(p), []).append(t)
        if (
            t.get("level", "0") != "0"
            or t.get("capacity", "1") != "1"
            or site["id"] == f"node/{node['id']}"
        ):
            continue
        if area is not None and not area.covers(Point(p)):
            continue
        if ref and tesla_id(t) and ref != tesla_id(t):
            continue
        branded = genuine(t) and (is_tesla(t) or area is not None)
        anonymous = not any(
            k in t
            for k in (
                "name",
                "brand",
                "network",
                "operator",
                "brand:wikidata",
                "network:wikidata",
                "operator:wikidata",
                "ref:tesla",
            )
        )
        if branded or (anonymous and area is not None):
            candidates.append(p)

    current = site.get("posts", [])
    points = [p[:2] for p in current]
    old = set(map(tuple, points))
    new = set(map(tuple, candidates))
    complete = len(candidates) == site.get("stalls") and len(candidates) >= 2
    if (
        old < new
        and len(new) == len(candidates)
        and complete
        and all(
            distance(p, q) > 0.5
            for i, p in enumerate(candidates)
            for q in candidates[:i]
        )
    ):
        points = candidates

    if not points and area is None:
        return
    # Never transfer a model tag from the nearest charger. Only exact, unique
    # coordinates can supply evidence for posts in the selected layout.
    tags = []
    for p in points:
        hit = evidence.get(tuple(p), [])
        tags.append(hit[0] if len(hit) == 1 else {})
    existing = site.get("bays", [])
    # Revisit partial layouts only if this extract has the same post set.
    # Paired orientations come from a separate appearance review.
    same_layout = (
        not site.get("pairs")
        and area is not None
        and area.is_valid
        and complete
        and old == new
        and len(old) == len(current) == len(candidates)
        and all(len(evidence[tuple(p)]) == 1 for p in points)
    )
    extend = same_layout and 0 < len(existing) < len(current)
    if not existing or len(points) > len(current) or extend:
        levels = {t.get("level", "0") for t in tags}
        headings, spaces = layout(
            site["at"],
            points,
            bays,
            area,
            allow_pairs=len(levels) == 1
            and len(points) == site.get("stalls", len(points)),
            require_complete=extend,
        )
        if extend:
            spaces = completed_bays(existing, spaces, len(points), area)
        if spaces and (not existing or extend):
            site["bays"] = spaces
        if points and (
            len(points) > len(current) or (spaces and not site.get("pairs"))
        ):
            site["posts"] = [p + [angle] for p, angle in zip(points, headings)]
        elif same_layout and not existing and not spaces:
            # The neighbourhood may supply an outline missing from the first pass.
            turns = perimeter_headings(site["at"], [xy(site["at"], p) for p in points], area)
            if turns:
                site["posts"] = [p + [angle] for p, angle in zip(points, turns)]
    if points:
        # A 250 kW socket on its own cannot overturn a reviewed or explicitly
        # tagged V4 station in the upstream regional data.
        previous = site.get("v4")
        apply_hardware(site, station_tags, tags)
        if previous and all(explicit_v4(t) is None for t in station_tags + tags):
            site["v4"] = True
        if ref:
            appearance(site, ref)


def assemble(site, items):
    """Pick a real mapped feature for the area camera. Never use a marker as geometry."""
    from shapely import LineString, Point, Polygon
    from explorer import xy
    from regional import bay_corners

    origin = site["at"]
    center = Point(0, 0)
    ctx = dict(
        woods=[],
        buildings=[],
        roads=[],
        lights=[],
        trees=[],
        edges=[],
        parking=[],
        parkingSpaces=[],
    )
    choices, bays, posts, station_tags = [], [], [], []
    for e in items:
        tags = e.get("tags", {})
        if (
            tags.get("location") in ("underground", "indoor")
            or tags.get("tunnel") == "yes"
        ):
            continue
        if tags.get("amenity") == "charging_station":
            if site["id"] == f"{e['type']}/{e.get('id')}":
                station_tags.append(tags)
            if not site.get("outline"):
                outline = station_ring(site, e)
                if outline:
                    site["outline"] = outline
            continue
        if e["type"] == "node":
            p = [e["lat"], e["lon"]]
            if tags.get("natural") == "tree":
                ctx["trees"].append(p)
            elif tags.get("highway") == "street_lamp":
                ctx["lights"].append(p)
            elif tags.get("man_made") == "charge_point":
                posts.append(e)
            continue
        if not e.get("geometry") or not all(e["geometry"]):
            continue
        line = [[p["lat"], p["lon"]] for p in e["geometry"]]
        if len(line) < 2:
            continue
        local = [xy(origin, p) for p in line]
        if tags.get("highway") and tags.get("area") != "yes":
            kind = tags["highway"]
            if kind in ("construction", "proposed", "steps"):
                continue
            if kind in ("footway", "pedestrian", "cycleway"):
                kind = "path"
            # Clip long roads at segment boundaries, keeping their mapped vertices.
            for i, (a, b) in enumerate(zip(local, local[1:])):
                gap = LineString([a, b]).distance(center)
                if gap < 330:  # Continue known approaches to the rendered horizon.
                    segment = line[i : i + 2]
                    ctx["roads"].append(dict(kind=kind, line=segment))
                    if max(map(lambda v: Point(v).distance(center), (a, b))) < 130:
                        choices.append((gap + 55, segment))
        elif tags.get("barrier") in ("wall", "fence", "hedge"):
            for i, (a, b) in enumerate(zip(local, local[1:])):
                if LineString([a, b]).distance(center) < 80:
                    ctx["edges"].append(
                        dict(line=line[i : i + 2], kind=tags["barrier"])
                    )
        elif len(line) >= 4 and line[0] == line[-1]:
            poly = Polygon(local)
            if not poly.is_valid:
                continue
            ring = line[:-1]
            gap = poly.distance(center)
            if tags.get("natural") == "wood" or tags.get("landuse") == "forest":
                ctx["woods"].append(ring)
            elif tags.get("amenity") == "fuel":
                choices.append((gap + 15, ring))
            elif (
                tags.get("man_made") == "street_cabinet"
                and tags.get("street_cabinet") == "power"
            ):
                ctx["buildings"].append(
                    dict(
                        ring=ring,
                        kind="power_cabinet",
                        height=metres(tags.get("height"), 2.2),
                        base=0,
                    )
                )
            elif tags.get("building") not in (None, "no"):
                kind = tags["building"]
                default = {
                    "hotel": 10,
                    "office": 10,
                    "garage": 3,
                    "shed": 3,
                    "service": 3,
                }.get(kind, 5)
                height = metres(
                    tags.get("height"),
                    metres(tags.get("building:levels"), default / 3.3) * 3.3,
                )
                ctx["buildings"].append(
                    dict(
                        ring=ring,
                        kind=kind,
                        height=round(height, 2),
                        base=metres(
                            tags.get("min_height"),
                            max(0, height - 0.4) if kind == "roof" else 0,
                        ),
                    )
                )
                building = ctx["buildings"][-1]
                building.update(
                    architecture(tags, poly, ring, height, building["base"])
                )
                if poly.area < 10000:
                    choices.append((gap + 42, ring))
            elif (
                tags.get("amenity") == "parking"
                and tags.get("parking", "surface") == "surface"
            ):
                ctx["parking"].append(ring)
                if poly.area < 30000:
                    choices.append((gap + 10, ring))
            elif (
                tags.get("amenity") == "parking_space" and tags.get("level", "0") == "0"
            ):
                corners = bay_corners(ring)
                if not corners or tags.get("capacity", "1") != "1":
                    continue
                if (
                    tags.get("parking_space") == "charging"
                    or "capacity:charging" in tags
                ):
                    bays.append(corners)
                elif tags.get("parking_space", "normal") in (
                    "normal",
                    "parent",
                    "disabled",
                ):
                    ctx["parkingSpaces"].append(corners)
                choices.append((gap + 5, corners))
    charging_layout(site, posts, bays, station_tags)
    if not site.get("posts"):
        outline = site.get("outline")
        if not choices and not outline:
            return None
        ctx["frame"] = outline or min(choices, key=lambda item: item[0])[1]
    return ctx


def process(sites, data, dest, all_sites=None):
    from shapely import STRtree, Point, LineString, Polygon
    from explorer import distance, xy

    check_response(data)
    index = STRtree([Point(s["at"]) for s in sites])
    all_sites = all_sites or sites
    stations = STRtree([Point(s["at"]) for s in all_sites])
    groups = [[] for _ in sites]
    by_id = {s["id"]: i for i, s in enumerate(sites)}
    for e in data["elements"]:
        tags = e.get("tags", {})
        if tags.get("amenity") == "charging_station":
            idx = by_id.get(f"{e['type']}/{e['id']}")
            if idx is not None:
                groups[idx].append(e)
            continue
        geom = e.get("geometry", [e])
        if not geom or not all(geom):
            continue
        vertices = [[p["lat"], p["lon"]] for p in geom if "lat" in p]
        if not vertices:
            continue
        if len(vertices) == 1:
            at = vertices[0]
            if tags.get("man_made") == "charge_point":
                # Reject ambiguous assignments even across batch boundaries.
                nearby = stations.query(Point(at), predicate="dwithin", distance=0.01)
                matches = [
                    all_sites[i]["id"]
                    for i in nearby
                    if distance(all_sites[i]["at"], at) <= 90
                ]
                if len(matches) == 1 and matches[0] in by_id:
                    groups[by_id[matches[0]]].append(e)
                continue
            for i in index.query(Point(at), predicate="dwithin", distance=0.01):
                if distance(sites[i]["at"], at) <= 155:
                    groups[i].append(e)
            continue
        # Long aisle segments and large lots may have no vertex near the site.
        closed = len(vertices) >= 4 and vertices[0] == vertices[-1]
        shape = Polygon if closed else LineString
        for i in index.query(shape(vertices), predicate="dwithin", distance=0.01):
            origin = sites[i]["at"]
            if (
                any(distance(origin, p) <= 155 for p in vertices)
                or shape([xy(origin, p) for p in vertices]).distance(Point(0, 0)) <= 155
            ):
                groups[i].append(e)
    for site, group in zip(sites, groups):
        ctx = assemble(site, group)
        if not ctx or not group:
            continue
        name = site["id"].replace("/", "-") + ".json"
        if not re.fullmatch(r"(way|relation|node)-\d+\.json", name):
            raise ValueError("bad site id")
        site["scenery"] = "scenery/" + name
        (dest / name).write_text(json.dumps(ctx, separators=(",", ":")))


class Snapshots:
    """Cache exact OSM requests outside the published directory. Replay without network."""

    def __init__(self, directory, offline=False):
        self.directory = directory
        self.offline = offline
        self.requested = False

    def read(self, q):
        path = self.directory / (hashlib.sha256(q.encode()).hexdigest() + ".json.gz")
        if self.offline or (
            path.exists() and time.time() - path.stat().st_mtime < 7 * 86400
        ):
            return json.loads(gzip.decompress(path.read_bytes()))
        if self.requested:
            time.sleep(6)
        self.requested = True
        data = download(API, "--http1.1", "-G", "--data-urlencode", "data=" + q)
        check_response(data)
        self.directory.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(
            gzip.compress(
                json.dumps(data, separators=(",", ":")).encode(), compresslevel=2
            )
        )
        tmp.replace(path)
        return data


def check_response(data):
    if (
        data.get("remark")
        or "openstreetmap.org" not in data["osm3s"]["copyright"]
        or not isinstance(data.get("elements"), list)
    ):
        raise ValueError("incomplete neighbourhood response")


def main():
    import argparse
    from regional import write

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, default=Path("out/site/sites.json"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--offline", type=Path, help="Replay exact compressed Overpass responses"
    )
    mode.add_argument("--cache", type=Path, default=Path("out/cache/neighbourhoods"))
    args = parser.parse_args()
    doc = json.loads(args.index.read_text())
    if doc["license"] != "ODbL-1.0" or "OpenStreetMap" not in doc["attribution"]:
        raise ValueError("expected public OSM index")
    snapshots = Snapshots(args.offline or args.cache, args.offline is not None)
    if snapshots.directory.resolve().is_relative_to(args.index.parent.resolve()):
        raise ValueError("keep raw OSM batches outside the public directory")
    sites = sorted(doc["sites"], key=lambda s: s["id"])
    dest = args.index.parent / "scenery"
    dest.mkdir(exist_ok=True)
    for site in sites:
        site.pop("scenery", None)
    for i, batch in enumerate(batches(sites)):
        data = snapshots.read(query(batch))
        process(batch, data, dest, sites)
        print(i, len(batch), len(data["elements"]), flush=True)
    # A stale regional OSM id may no longer resolve in the newer world snapshot.
    missing = [s for s in sites if not s.get("scenery")]
    for i in range(0, len(missing), 20):
        batch = missing[i : i + 20]
        areas = "".join(
            f'way(around:160,{s["at"][0]},{s["at"][1]})[~"^(building|highway|amenity)$"~"."];'
            for s in batch
        )
        data = snapshots.read(f"[out:json][timeout:50];({areas});out geom;")
        process(batch, data, dest, sites)
    write(args.index, doc)
    print(
        len(sites),
        "sites",
        sum("scenery" in s for s in sites),
        "areas",
        sum(bool(s.get("outline")) for s in sites),
        "outlines",
        sum(bool(s.get("bays")) for s in sites),
        "bay layouts",
        sum(bool(s.get("posts")) for s in sites),
        "post layouts",
    )


if __name__ == "__main__":
    main()
