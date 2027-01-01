"""Per-site OSM scenery for Europe. Fetch in small groups, keep raw data outside Pages."""

import json
import re
from pathlib import Path

from world import API, download

EUROPE = set(
    json.loads(
        (Path(__file__).resolve().parents[1] / "countries.json").read_text()
    ).values()
) | {
    "Ireland & Northern Ireland",
    "Serbia",
    "Monaco",
    "Montenegro",
    "North Macedonia",
    "Andorra",
    "Bosnia and Herzegovina",
    "Kosovo",
    "Albania",
    "Ukraine",
    "Moldova",
    "San Marino",
    "United Kingdom",
    "Belarus",
    "Gibraltar",
    "Faroe Islands",
}


def european(site):
    return site["region"] in EUROPE or (
        site["region"] in ("Russian Federation", "Turkey")
        and site["at"][1] < (60 if site["region"] == "Russian Federation" else 29.2)
    )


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
 way(around.s:95)["building"];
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


def assemble(site, items):
    """Pick a real mapped feature for the area camera. Never use a marker as geometry."""
    from shapely import LineString, Point, Polygon
    from explorer import layout, xy
    from regional import bay_corners, is_tesla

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
    choices, bays, posts = [], [], []
    for e in items:
        tags = e.get("tags", {})
        if (
            tags.get("location") in ("underground", "indoor")
            or tags.get("tunnel") == "yes"
        ):
            continue
        if e["type"] == "node":
            p = [e["lat"], e["lon"]]
            if tags.get("natural") == "tree":
                ctx["trees"].append(p)
            elif tags.get("highway") == "street_lamp":
                ctx["lights"].append(p)
            elif (
                tags.get("man_made") == "charge_point"
                and is_tesla(tags)
                and tags.get("capacity", "1") == "1"
                and site["id"] != f"node/{e['id']}"
            ):
                posts.append(p)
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
    # Only add a complete, distinct set of individually branded points.
    if (
        not site.get("posts")
        and len(posts) == site.get("stalls")
        and len(posts) >= 2
        and len(set(map(tuple, posts))) == len(posts)
    ):
        headings, spaces = layout(origin, posts, bays, None)
        site["posts"] = [p + [angle] for p, angle in zip(posts, headings)]
        if spaces:
            site["bays"] = spaces
    if not site.get("posts"):
        outline = site.get("outline")
        if not choices and not outline:
            return None
        ctx["frame"] = outline or min(choices, key=lambda item: item[0])[1]
    return ctx


def process(sites, data, dest, all_sites=None):
    from shapely import STRtree, Point, points
    from explorer import distance

    if data.get("remark") or "openstreetmap.org" not in data["osm3s"]["copyright"]:
        raise ValueError("incomplete neighbourhood response")
    index = STRtree([Point(s["at"]) for s in sites])
    groups = [[] for _ in sites]
    for e in data["elements"]:
        geom = e.get("geometry", [e])
        vertices = [[p["lat"], p["lon"]] for p in geom if p and "lat" in p]
        if not vertices:
            continue
        ids = set()
        hits = index.query(points(vertices), predicate="dwithin", distance=0.005)
        for j, i in zip(*hits):
            if i in ids or distance(sites[i]["at"], vertices[j]) > 155:
                continue
            if e.get("tags", {}).get("man_made") == "charge_point":
                # Reject ambiguous assignments even across batch boundaries.
                if distance(sites[i]["at"], vertices[j]) > 90 or any(
                    other["id"] != sites[i]["id"]
                    and distance(other["at"], vertices[j]) <= 90
                    for other in (all_sites or sites)
                ):
                    continue
            groups[i].append(e)
            ids.add(i)
    for site, group in zip(sites, groups):
        ctx = assemble(site, group)
        if not ctx or not group:
            continue
        name = site["id"].replace("/", "-") + ".json"
        if not re.fullmatch(r"(way|relation|node)-\d+\.json", name):
            raise ValueError("bad site id")
        site["scenery"] = "scenery/" + name
        (dest / name).write_text(json.dumps(ctx, separators=(",", ":")))


def main():
    import argparse
    import time
    from regional import write

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, default=Path("out/site/sites.json"))
    parser.add_argument(
        "--offline", type=Path, help="Directory containing numbered Overpass responses"
    )
    args = parser.parse_args()
    doc = json.loads(args.index.read_text())
    if doc["license"] != "ODbL-1.0" or "OpenStreetMap" not in doc["attribution"]:
        raise ValueError("expected public OSM index")
    sites = sorted(filter(european, doc["sites"]), key=lambda s: s["id"])
    dest = args.index.parent / "scenery"
    dest.mkdir(exist_ok=True)
    for site in sites:
        site.pop("scenery", None)
    for i in range(0, len(sites), 260):
        batch = sites[i : i + 260]
        if args.offline:
            data = json.loads((args.offline / f"eu-ctx{i}.json").read_text())
        else:
            if i:
                time.sleep(3)
            data = download(API, "-G", "--data-urlencode", "data=" + query(batch))
        process(batch, data, dest, sites)
        print(i, len(batch), len(data["elements"]), flush=True)
    # A stale regional OSM id may no longer resolve in the newer world snapshot.
    missing = [s for s in sites if not s.get("scenery")]
    for i in range(0, len(missing), 20):
        batch = missing[i : i + 20]
        if args.offline:
            data = json.loads((args.offline / f"eu-missing{i}.json").read_text())
        else:
            time.sleep(3)
            areas = "".join(
                f'way(around:160,{s["at"][0]},{s["at"][1]})[~"^(building|highway|amenity)$"~"."];'
                for s in batch
            )
            data = download(
                API,
                "-G",
                "--data-urlencode",
                f"data=[out:json][timeout:50];({areas});out geom;",
            )
        process(batch, data, dest, sites)
    write(args.index, doc)
    print(
        len(sites),
        "sites",
        sum("scenery" in s for s in sites),
        "areas",
        sum(bool(s.get("posts")) for s in sites),
        "post layouts",
    )


if __name__ == "__main__":
    main()
