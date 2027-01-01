"""Compile one reviewed installation from a local OSM extract."""

import hashlib
import itertools
import json
import math
import sys
from pathlib import Path

import osmium
from shapely import LineString, Point, Polygon


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def assignment(candidates, *, allow_partial=False):
    """Find a one-to-one assignment, independent of OSM insertion order."""
    owner = {}

    def assign(node, seen):
        for _, bay in candidates[node]:
            if bay in seen:
                continue
            seen.add(bay)
            if bay not in owner or assign(owner[bay], seen):
                owner[bay] = node
                return True
        return False

    for node in sorted(candidates, key=lambda k: (len(candidates[k]), k)):
        require(assign(node, set()) or allow_partial, "no supported bay assignment")
    return {node: bay for bay, node in owner.items()}


def bay_ends(poly):
    """Midpoints of the short edges. Posts often stand beside a corner."""
    corners = list(poly.minimum_rotated_rectangle.exterior.coords)
    edges = sorted(
        (math.dist(a, b), ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
        for a, b in itertools.pairwise(corners)
    )
    return [e[1] for e in edges[:2]]


def reviewed_row(posts, bearing):
    """Validate the assumptions of the single-strip paving asset only."""
    require(len(posts) >= 2, "missing row")
    lat, lon = posts[0]["lat_lon"]
    theta = math.radians(bearing)

    def local(post):
        a, b = post["lat_lon"]
        east = (b - lon) * 111320 * math.cos(math.radians(lat))
        north = (a - lat) * 111132
        return (
            east * math.cos(theta) - north * math.sin(theta),
            east * math.sin(theta) + north * math.cos(theta),
        )

    ordered = sorted(posts, key=lambda p: local(p)[0])
    for post in ordered:
        require(
            0 <= post["heading"] < 360
            and abs((post["heading"] - bearing + 180) % 360 - 180) < 5,
            "review bay heading",
        )
    dist, off = zip(*(local(p) for p in ordered))
    require(max(off) - min(off) < 0.6, "review row alignment")
    require(
        all(2.5 < b - a < 3.8 for a, b in itertools.pairwise(dist)),
        "review row spacing",
    )
    return ordered


def compile_site(source, config):
    posts, bays, roads, buildings = {}, {}, {}, {}
    boundary = None
    review = []
    for obj in osmium.FileProcessor(source).with_locations():
        tags = obj.tags
        if obj.is_node():
            if tags.get("man_made") == "charge_point" and tags.get(
                "website", ""
            ).rstrip("/").endswith("/supercharger/" + config["tesla"]):
                require(tags.get("capacity") == "1", "ambiguous post")
                posts[obj.id] = (obj.location.lat, obj.location.lon)
            continue
        if not obj.is_way():
            continue
        if obj.id == config["station"]:
            require(
                tags.get("ref:tesla") == config["tesla"]
                and tags.get("amenity") == "charging_station",
                "site changed",
            )
            require(
                tags.get("capacity") == str(config["capacity"]), "OSM capacity changed"
            )
            if tags.get("socket:type2_combo") not in (None, tags["capacity"]):
                review.append("CCS socket count differs from site capacity")
            boundary = [(n.lat, n.lon) for n in obj.nodes]
        elif tags.get("parking_space") == "charging" and obj.is_closed():
            bays[obj.id] = [(n.lat, n.lon) for n in obj.nodes]
        elif tags.get("building") and obj.is_closed():
            buildings[obj.id] = [(n.lat, n.lon) for n in obj.nodes]
        elif tags.get("highway") in ("primary", "service", "secondary", "residential"):
            roads[obj.id] = [(n.lat, n.lon) for n in obj.nodes]
    require(boundary and len(posts) == config["capacity"], "missing station or posts")
    lat, lon = boundary[0]

    def xy(p):
        return (
            (p[1] - lon) * 111320 * math.cos(math.radians(lat)),
            (p[0] - lat) * 111132,
        )

    site = Polygon(list(map(xy, boundary)))
    require(site.is_valid, "invalid station")
    spaces = {}
    for key, ring in bays.items():
        poly = Polygon(list(map(xy, ring)))
        if site.contains(poly.centroid):
            require(poly.is_valid and 7 < poly.area < 28, "invalid bay")
            require(
                all(poly.intersection(p).area < 0.05 for p in spaces.values()),
                "overlapping bays",
            )
            spaces[key] = poly
    require(len(spaces) == len(posts), "parking count changed")
    ends = {key: bay_ends(poly) for key, poly in spaces.items()}
    points = {k: Point(xy(p)) for k, p in posts.items()}
    candidates = {}
    for key, pt in points.items():
        possible = [
            (min(pt.distance(Point(p)) for p in pair), k) for k, pair in ends.items()
        ]
        candidates[key] = sorted(
            (distance, bay) for distance, bay in possible if distance < 2.2
        )
    assignments = assignment(candidates)
    if "building" in config:
        require(config["building"] in buildings, "review building identity")
    layout = []
    for key, pt in sorted(points.items()):
        require(site.covers(pt), "post outside station")
        require(
            all(pt.distance(q) > 0.7 for k, q in points.items() if k != key),
            "duplicate post",
        )
        require(
            all(
                Polygon(list(map(xy, r))).distance(pt) > 0.4 for r in buildings.values()
            ),
            "inside building",
        )
        require(
            all(
                LineString(list(map(xy, r))).distance(pt) > 1.6 for r in roads.values()
            ),
            "road conflict",
        )
        bay = assignments[key]
        choices = candidates[key]
        if choices[0][1] != bay or (
            len(choices) > 1 and choices[1][0] - choices[0][0] < 0.5
        ):
            review.append(f"ambiguous bay for node {key}")
        a, b = sorted(ends[bay], key=lambda p: pt.distance(Point(p)))
        yaw = round(math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 360, 3)
        layout.append(
            {
                "node": key,
                "lat_lon": posts[key],
                "bay": bay,
                "polygon": bays[bay],
                "heading": yaw,
            }
        )
    if "reviewed_bearing" in config:
        layout = reviewed_row(layout, config["reviewed_bearing"])
    return dict(
        config,
        version=1,
        source="OpenStreetMap",
        license="ODbL-1.0",
        attribution="© OpenStreetMap contributors",
        boundary=boundary,
        posts=layout,
        review=review,
        confidence={
            "pedestals": "observed",
            "parking": "observed",
            "assignment": "estimated",
            "orientation": "derived",
            "generation": "observed",
            "surface": "observed",
            "dimensions": "estimated",
            "buildings": "observed",
            "equipment": "unknown",
        },
    )


if __name__ == "__main__":
    source, override, output = map(Path, sys.argv[1:])
    result = compile_site(source, json.loads(override.read_text()))
    with source.open("rb") as f:
        result["input_sha256"] = hashlib.file_digest(f, "sha256").hexdigest()
    output.write_text(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
