"""Build the public site list for the web explorer from OpenStreetMap extracts only."""

import argparse
import itertools
import json
import math
import re
from collections import Counter
from pathlib import Path

from shapely import LineString, MultiPoint, Point, Polygon

from hardware import apply_hardware, outputs
from layout import assignment, bay_ends
from regional import destination_only, tesla_id, tesla_website, write, xy

# Geofabrik extract names that differ from the lower case country name.
REGIONS = {"ireland-and-northern-ireland": "Ireland & Northern Ireland"}


# Appearance reviews never supply geometry to the explorer.
REVIEWS = {
    review["tesla"]: review
    for review in (
        json.loads(f.read_text()) for f in (Path(__file__).parents[1] / "overrides").glob("*.json")
    )
    if "tesla" in review
}


def region(doc):
    name = doc["source"].removesuffix(".osm.pbf")
    return REGIONS.get(name, name.replace("-", " ").title())


def number(text):
    return int(text) if text and text.isdecimal() else None


def count(text):
    """A station size. Mappers sometimes enter the charging power in kW instead."""
    n = number(text)
    return None if n in (150, 250, 325, 350, 500) else n


def power(tags):
    """Highest DC output in kW among the tagged sockets."""
    return max(outputs(tags), default=None)


def genuine(tags):
    """Other networks share the Tesla socket tags, and so do slow hotel chargers."""
    names = " ".join(tags.get(k, "") for k in ("name", "brand", "operator", "network")).lower()
    ours = "tesla" in names or tesla_id(tags) or tags.get("brand:wikidata") == "Q17089620"
    return (bool(ours) and "destination" not in names and not destination_only(tags)
            and (power(tags) or 50) >= 50)


def distance(p, q):
    return math.hypot(*xy(p, q))


def address(tags):
    street = " ".join(filter(None, (tags.get("addr:street"), tags.get("addr:housenumber"))))
    town = " ".join(filter(None, (tags.get("addr:postcode"), tags.get("addr:city"))))
    return ", ".join(filter(None, (street, town))) or None


def collect(docs):
    """Extracts overlap at borders. Prefer the newest version and the smaller country."""
    stations, posts = {}, {}
    for doc in sorted(docs, key=lambda d: len(d["stations"]) + len(d["posts"])):
        place = region(doc)
        for s in filter(lambda s: genuine(s["tags"]), doc["stations"]):
            stations.setdefault(s["id"], dict(s, region=place))
        for p in filter(lambda p: genuine(p["tags"]), doc["posts"]):
            old = posts.get(p["node"])
            if not old:
                posts[p["node"]] = dict(p, region=place)
            elif old["version"] < p["version"]:
                posts[p["node"]] = dict(p, region=old["region"])
    return stations, posts


def axis(outline):
    """Compass axis of the longest edge, for rows whose posts are not mapped."""
    edges = [xy(a, b) for a, b in itertools.pairwise(outline)]
    x, y = max(edges, key=lambda e: math.hypot(*e))
    return round(math.degrees(math.atan2(x, y)) % 180)


def pair_headings(posts):
    """Back-to-back pairs repeat across a row. Side-by-side pairs do not."""
    pairs = paired_mounts(posts)
    if len(pairs) < 2:
        return {}
    centres = [[(x + y) / 2 for x, y in zip(posts[i], posts[j])] for i, j in pairs]
    headings = {}
    for k, (i, j) in enumerate(pairs):
        centre = centres[k]
        neighbour = min((c for n, c in enumerate(centres) if n != k),
                        key=lambda c: distance(centre, c))
        along = xy(centre, neighbour)
        spine = xy(posts[i], posts[j])
        # Require a plausible adjacent bay pitch (single or double) and
        # agreement within 15 degrees of perpendicular throughout the site.
        pitch = math.hypot(*along)
        if not 2.3 <= pitch <= 7 or abs(along[0] * spine[0] + along[1] * spine[1]) > (
            math.sin(math.radians(15)) * pitch * math.hypot(*spine)
        ):
            return {}
        bearing = math.degrees(math.atan2(*spine))
        headings[i] = round((bearing + 180) % 360, 3)
        headings[j] = round(bearing % 360, 3)
    return headings


def inward_heading(origin, points, area):
    """Resolve the normal of one straight row along a station boundary."""
    if area is None or len(points) < 3:
        return None
    start, end = max(itertools.combinations(points, 2), key=lambda pair: math.dist(*pair))
    length = math.dist(start, end)
    if not length:
        return None
    dx, dy = ((b - a) / length for a, b in zip(start, end))
    along = sorted(x * dx + y * dy for x, y in points)
    if any(not 2.2 <= b - a <= 4.5 for a, b in itertools.pairwise(along)):
        return None
    offsets = [y * dx - x * dy for x, y in points]
    if max(offsets) - min(offsets) > .5:
        return None

    # Every post must have room for a bay on the same side and at most
    # a metre of station behind it. Reject islands and double-sided rows.
    outline = Polygon([xy(origin, p) for p in area.exterior.coords])
    for east, north in ((-dy, dx), (dy, -dx)):
        depths = [x * east + y * north for x, y in outline.exterior.coords]
        rear, front = min(depths), max(depths)
        for x, y in points:
            depth = x * east + y * north
            if depth - rear > 1 or front - depth > 7:
                break
            if not outline.covers(LineString([(x, y), (x + 3.5 * east, y + 3.5 * north)])):
                break
        else:
            return round(math.degrees(math.atan2(east, north)) % 360, 3) % 360
    return None


def opposing_rows(points, rows, outline):
    """For inset posts, require two overlapping banks across a clear aisle."""
    if len(rows) != 2 or not outline.covers(MultiPoint(points).convex_hull):
        return False
    (a, east, north), (b, other_east, other_north) = rows
    if east * other_east + north * other_north > -math.cos(math.radians(5)):
        return False
    spans = []
    for indices in (a, b):
        along = [points[i][0] * north - points[i][1] * east for i in indices]
        spans.append((min(along), max(along)))
    overlap = min(end for _, end in spans) - max(start for start, _ in spans)
    if overlap < .5 * max(end - start for start, end in spans):
        return False
    # Leave space for two car lengths and an aisle between the rows.
    depths = [x * east + y * north for x, y in points]
    return all(12 <= depths[j] - depths[i] <= 24 for i in a for j in b)


def edge_headings(points, outline, setback):
    """Assign every post to just one supported edge."""
    inset = setback > 1
    headings = [None] * len(points)
    rows = []
    for a, b in itertools.pairwise(outline.exterior.coords):
        edge = LineString([a, b])
        indices = [i for i, p in enumerate(points) if edge.distance(Point(p)) <= setback]
        if not indices or (inset and len(indices) < 3):
            continue
        length = math.dist(a, b)
        if len(indices) < 3 or length < 4.4:
            return None
        dx, dy = ((y - x) / length for x, y in zip(a, b))
        east, north = (-dy, dx) if outline.exterior.is_ccw else (dy, -dx)
        along = sorted((points[i][0] - a[0]) * dx + (points[i][1] - a[1]) * dy
                       for i in indices)
        if (along[0] < .5 or along[-1] > length - .5
                or any(not 2.2 <= v - u <= 4.5 for u, v in itertools.pairwise(along))):
            return None
        offsets = [points[i][0] * east + points[i][1] * north for i in indices]
        if max(offsets) - min(offsets) > .5:
            return None
        for i in indices:
            x, y = points[i]
            bay = LineString([(x, y), (x + 3.5 * east, y + 3.5 * north)])
            rear = Point(x - setback * east, y - setback * north)
            if headings[i] is not None or not outline.covers(bay) or outline.covers(rear):
                return None
            headings[i] = round(math.degrees(math.atan2(east, north)) % 360, 3) % 360
        rows.append((indices, east, north))
    if None in headings or len(rows) < 2:
        return None
    if inset and not opposing_rows(points, rows, outline):
        return None
    return headings


def perimeter_headings(origin, points, area):
    """Face complete rows on distinct station edges into the parking area."""
    if len(points) < 6 or area is None or not area.is_valid or area.interiors:
        return None
    outline = Polygon([xy(origin, p) for p in area.exterior.coords])
    return edge_headings(points, outline, 1) or edge_headings(points, outline, 2.25)


def reverse_gap(origin, points, area, headings, i):
    """Require two aligned, bay-supported neighbours and space on just one side."""
    x, y = points[i]
    nearby = [(math.dist(points[i], p), j) for j, p in enumerate(points)
              if j != i and math.dist(points[i], p) <= 4.5]
    if len(nearby) != 2:
        return False
    (left, a), (right, b) = nearby
    if min(left, right) < 2.2 or abs(left - right) > .5:
        return False
    # The unsupported post must lie between the neighbours on a nearly straight row.
    if math.dist(points[a], points[b]) < .99 * (left + right):
        return False
    face = (headings[i] + 180) % 360
    if any(abs(math.remainder(headings[j] - face, 360)) > 15 for j in (a, b)):
        return False
    dx, dy = math.sin(math.radians(face)), math.cos(math.radians(face))
    outline = Polygon([xy(origin, p) for p in area.exterior.coords])
    bay = LineString([(x, y), (x + 3.5 * dx, y + 3.5 * dy)])
    return outline.covers(bay) and not outline.covers(Point(x - dx, y - dy))


def layout(origin, posts, bays, area, *, allow_pairs=True, require_complete=False):
    """Match each mapped bay to at most one post, allowing incomplete rows."""
    points = [xy(origin, p) for p in posts]
    candidates = {i: [] for i in range(len(posts))}
    ends, spaces = [], []
    for bay in bays:
        poly = Polygon([xy(origin, p) for p in bay])
        if not poly.is_valid:
            continue
        pair = bay_ends(poly)
        close = False
        for i, point in enumerate(points):
            gap = min(math.dist(point, end) for end in pair)
            if gap < 2.2:
                candidates[i].append((gap, len(ends)))
                close = True
        if close or (area is not None and area.contains(Polygon(bay).centroid)):
            ends.append(pair)
            spaces.append(bay)

    for choices in candidates.values():
        choices.sort()
    matches = assignment(candidates, allow_partial=True)
    if require_complete and len(matches) != len(posts):
        return [], []
    if allow_pairs and not spaces:
        heading = inward_heading(origin, points, area)
        if heading is not None:
            return [heading] * len(posts), spaces
        headings = perimeter_headings(origin, points, area)
        if headings:
            return headings, spaces
    paired = pair_headings(posts) if allow_pairs and len(matches) < len(posts) else {}
    # A mapped bay across the inferred axis contradicts the row interpretation.
    if paired:
        for i, index in matches.items():
            a, b = ends[index]
            axis = math.degrees(math.atan2(b[0] - a[0], b[1] - a[1]))
            if abs(math.remainder(axis - paired[i], 180)) > 15:
                paired = {}
                break
    result = []
    for i, p in enumerate(posts):
        if i in matches:
            a, b = sorted(ends[matches[i]], key=lambda end: math.dist(points[i], end))
            result.append(round(math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 360, 3))
            continue
        if i in paired:
            result.append(paired[i])
            continue
        # Otherwise stand square to the line through the closest neighbour.
        others = [xy(p, q) for j, q in enumerate(posts) if j != i]
        if others:
            x, y = min(others, key=lambda o: math.hypot(*o))
            result.append(round((math.degrees(math.atan2(x, y)) + 90) % 180))
        else:
            result.append(0)
    if (
        allow_pairs and area is not None and not paired
        and len(matches) == len(spaces) == len(posts) - 1
        and all(len(choices) <= 1 for choices in candidates.values())
    ):
        missing = next(i for i in candidates if i not in matches)
        if not candidates[missing] and reverse_gap(origin, points, area, result, missing):
            result[missing] = (result[missing] + 180) % 360
    return result, spaces


def sites(docs):
    stations, posts = collect(docs)
    result = []
    # A site can be mapped both as a node and as an outline.
    for s in sorted(stations.values(), key=lambda s: (s["id"].startswith("node"), s["id"])):
        ref = tesla_id(s["tags"])
        for other in result:
            if abs(other["lat_lon"][0] - s["lat_lon"][0]) > 0.003:
                continue
            gap = distance(other["lat_lon"], s["lat_lon"])
            same = ref and ref == other["ref"]
            if ref and other["ref"] and not same:
                continue
            if gap < 40 or (same and gap < 300):
                other["ref"] = other["ref"] or ref
                other["station_tags"].append(s["tags"])
                other["tags"] = s["tags"] | other["tags"]
                break
        else:
            result.append(dict(s, ref=ref, posts=[], station_tags=[s["tags"]]))
    # Mappers often leave the brand off individual posts beside a branded site.
    for doc in docs:
        for p in doc["nearby"]["points"]:
            posts.setdefault(p["node"], dict(p, tags={}, evidence=p.get("tags", {}), region=region(doc)))
    loose = []
    for _, p in sorted(posts.items()):
        ref = tesla_id(p["tags"])
        near = [
            (distance(s["lat_lon"], p["lat_lon"]), s["id"], s)
            for s in result
            if abs(s["lat_lon"][0] - p["lat_lon"][0]) < 0.01
            and not (ref and s["ref"] and ref != s["ref"])
        ]
        identified = [n for n in near if ref and ref == n[2]["ref"] and n[0] < 300]
        near = identified or [n for n in near if n[0] < 120]
        if near:
            min(near)[2]["posts"].append(p)
        elif "version" in p:
            loose.append(p)
    # Posts without a mapped station still show where a site is.
    groups = []
    for p in loose:
        touching = [g for g in groups if any(distance(q["lat_lon"], p["lat_lon"]) < 60 for q in g)]
        groups = [g for g in groups if g not in touching]
        groups.append([p, *(q for g in touching for q in g)])
    for g in groups:
        g.sort(key=lambda p: p["node"])
        centre = [round(sum(v) / len(g), 7) for v in zip(*(p["lat_lon"] for p in g))]
        tags = {k: v for k, v in g[0]["tags"].items() if k not in ("name", "ref", "capacity")}
        result.append(
            {
                "id": f"node/{g[0]['node']}",
                "lat_lon": centre,
                "tags": tags,
                "region": g[0]["region"],
                "posts": g,
                "station_tags": [],
            }
        )
    bays = {json.dumps(b): b for doc in docs for b in doc["nearby"]["bays"]}
    for bay in bays.values():
        close = [
            (distance(s["lat_lon"], bay[0]), s["id"], s)
            for s in result
            if abs(s["lat_lon"][0] - bay[0][0]) < 0.001
        ]
        if close and min(close)[0] < 100:
            min(close)[2].setdefault("bays", []).append(bay)
    return [describe(s) for s in sorted(result, key=lambda s: s["id"])]


def paired_mounts(posts):
    """Only accept isolated mutual pairs. The V4 spine runs between their feet."""
    if len(posts) < 2 or len(posts) % 2:
        return []
    pairs = []
    for i, p in enumerate(posts):
        near = [j for j, q in enumerate(posts) if i != j and distance(p, q) < 2.2]
        if len(near) != 1 or distance(p, posts[near[0]]) < .8:
            return []
        if i < near[0]:
            pairs.append([i, near[0]])
    return pairs


def appearance(site, ref):
    review = REVIEWS.get(ref, {})
    posts = site.get("posts", [])
    if not posts or site["id"] != f"way/{review.get('station')}" or not site.get("outline"):
        return
    if review.get("capacity") != len(posts) or site.get("stalls") != len(posts):
        return
    if review.get("generation") == "v4":
        site["v4"] = True
    if review.get("surface") == "grass_paver":
        site.pop("blockPaving", None)
        site["pavers"] = True
    if review.get("mount") == "paired" and site.get("v4"):
        pairs = paired_mounts([p[:2] for p in posts])
        if not pairs:
            return
        site["pairs"] = pairs
        for i, j in pairs:
            east, north = xy(posts[i][:2], posts[j][:2])
            bearing = math.degrees(math.atan2(east, north))
            # The slab model carries its lead on the left of its local axis.
            # Resolve the 180° ambiguity only when the review identifies a face.
            face = review.get("cable_face")
            if face in ("east", "west"):
                if (north > 0) != (face == "west"):
                    bearing += 180
                posts[i][2] = posts[j][2] = round(bearing % 360, 3)
            else:
                posts[i][2] = round(bearing % 360, 3)
                posts[j][2] = round((bearing + 180) % 360, 3)
        if review.get("surface") == "block_paving":
            site.pop("pavers", None)
            site["blockPaving"] = True


def station_name(tags):
    if name := tags.get("name"):
        return name
    if city := tags.get("addr:city"):
        return city
    # Some mappers put the station name in description instead of name.
    # Ignore generic brand labels and free-text status notes there.
    description = " ".join((tags.get("description") or "").split())
    words = set(re.findall(r"[a-z]+", description.casefold()))
    if "supercharger" in words and words - {"tesla", "supercharger"}:
        return description
    return None


def describe(site):
    tags = site["tags"]
    sockets = [count(v) for k, v in tags.items() if re.fullmatch(r"socket:[a-z0-9_]+", k)]
    stalls = (count(tags.get("capacity")) or count(tags.get("capacity:motorcar"))
              or max(filter(None, sockets), default=None))
    outline = site.get("outline")
    area = Polygon(outline) if outline and len(outline) >= 4 and outline[0] == outline[-1] else None
    if area is not None and not area.is_valid:
        area = None
    # Proximity to a station pin alone cannot identify an unbranded charger.
    branded = [p["lat_lon"] for p in site["posts"] if p["tags"]]
    places, post_tags = [], []
    for post in site["posts"]:
        p = post["lat_lon"]
        if not post["tags"]:
            if area is not None:
                if not area.covers(Point(p)):
                    continue
            elif not any(distance(p, q) < 4 for q in branded):
                continue
        places.append(p)
        post_tags.append(post.get("evidence", post["tags"]))
    station_tags = site.get("station_tags", [tags])
    levels = {t.get("level", "0") for t in post_tags}
    headings, bays = layout(site["lat_lon"], places, site.get("bays", []), area,
                            allow_pairs=len(levels) == 1 and (not stalls or stalls == len(places)))
    kw = max((kw for t in station_tags + post_tags for kw in outputs(t)), default=None)
    link = tesla_website(tags)
    item = {
        "id": site["id"],
        "at": [round(v, 6) for v in site["lat_lon"]],
        "name": station_name(tags),
        "region": site["region"],
        "address": address(tags),
        "stalls": stalls or len(places) or None,
        "kw": kw,
        "hours": tags.get("opening_hours"),
        "web": link if re.match(r"https://(www\.)?tesla\.com/", link) else None,
        "posts": [
            [*(round(v, 7) for v in place), turn]
            for place, turn in zip(places, headings)
        ],
        "bays": [[[round(v, 7) for v in c] for c in bay] for bay in bays],
        "outline": outline if area is not None else None,
        "axis": axis(site["outline"]) if site.get("outline") and not places else None,
    }
    apply_hardware(item, station_tags, post_tags)
    appearance(item, site.get("ref"))
    return {k: v for k, v in item.items() if v not in (None, [], False)}


def build(inputs):
    docs = [json.loads(f.read_text()) for f in sorted(inputs)]
    for doc in docs:
        # The discovery index has no redistribution grant. Accept only our OSM extracts.
        if doc.get("license") != "ODbL-1.0" or "OpenStreetMap" not in doc["attribution"]:
            raise ValueError("the public explorer takes OpenStreetMap extracts only")
    return {
        "license": "ODbL-1.0",
        "attribution": docs[0]["attribution"],
        "updated": min(d["timestamp"] for d in docs),
        "sites": sites(docs),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, default=Path("out/site/sites.json"))
    args = parser.parse_args()
    data = build(args.inputs)
    write(args.output, data)
    totals = Counter(s["region"] for s in data["sites"])
    print(len(data["sites"]), "sites", dict(totals))
