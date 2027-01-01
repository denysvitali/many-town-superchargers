"""Add nearby OSM scenery outside private aerial sketches, offline."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess

from shapely import LineString, MultiPoint, Point, Polygon, get_parts, prepare, union_all

PUBLIC = Path("out/site")


def projection(row):
    """Project existing OSM scenery to the same north-up pixels as survey::View."""
    lat, lon = map(math.radians, row.get("frame", {}).get("centre", row["at"]))
    y = math.asinh(math.tan(lat))
    centre = row["size"] / 2
    scale = 6378137 * math.cos(lat) * row["size"] / row["metres"]

    def project(point):
        a, b = map(math.radians, point)
        return [round(centre + scale * (b - lon), 2),
                round(centre + scale * (y - math.asinh(math.tan(a))), 2)]
    return project


def protected(trace, sketch, ppm):
    """Keep the measured lot, plantings and equipment clear of duplicate scenery."""
    posts = [p["point"] for p in trace.get("posts", [])]
    shapes = []
    for bank in trace.get("rows", []):
        posts.extend(bank["posts"])
        shapes.extend(Polygon([*a, *reversed(b)]).buffer(0)
                      for a, b in zip(bank["edges"], bank["edges"][1:]))
    if not posts:
        raise ValueError("aerial trace has no measured posts")
    heads = MultiPoint(posts)
    shapes.append(heads.convex_hull.buffer(2*ppm))
    if "lot" in sketch:
        shapes.append(Polygon(sketch["lot"]).buffer(0))
    for key in ("buildings", "surfaces", "parking", "islands", "woods"):
        for item in sketch.get(key, []):
            ring = item["ring"] if isinstance(item, dict) else item
            shapes.append(Polygon(ring).buffer(0))
    # Road centre lines meet the pavement boundary directly. A margin around
    # individual trees and lamps would cut gaps into the adjacent access road.
    pavement = union_all(shapes)
    shapes = [pavement]
    for key in ("markings", "wheelStops", "edges", "stencils"):
        shapes.extend(LineString(item["line"]) for item in sketch.get(key, []))
    for key in ("trees", "lights"):
        shapes.extend(Point(point) for point in sketch.get(key, []))
    return heads.centroid, pavement, union_all(shapes).buffer(ppm, quad_segs=3)


def exterior(row, sketch, scenery):
    project = projection(row)
    ppm = row["size"] / row["metres"]
    anchor, pavement, mask = protected(row["trace"], sketch, ppm)
    bounds = anchor.buffer(220*ppm, quad_segs=8)
    prepare(mask)
    result = {}
    for key in ("buildings", "parking", "parkingSpaces", "woods"):
        for obj in scenery.get(key, []):
            ring = [project(p) for p in (obj["ring"] if key == "buildings" else obj)]
            if len(ring) < 3:
                continue
            area = Polygon(ring)
            if not area.is_valid or not bounds.intersects(area) or mask.intersects(area):
                continue
            if key == "parkingSpaces" and (len(ring) != 4 or anchor.distance(area) > 75*ppm):
                continue
            if key == "buildings":
                shape = {k: obj[k] for k in ("kind", "base", "height", "roofColour", "wallColour", "ridge")
                         if k in obj}
                shape["ring"] = ring
            elif key == "woods":
                # Long polygons would otherwise cover the horizon and exhaust the tree budget.
                for part in get_parts(area.intersection(bounds)):
                    if part.geom_type == "Polygon" and not part.interiors:
                        result.setdefault(key, []).append(list(part.exterior.coords)[:-1])
                continue
            else:
                shape = ring
            result.setdefault(key, []).append(shape)
    for key in ("trees", "lights"):
        for item in scenery.get(key, []):
            pixel = project(item)
            point = Point(pixel)
            if anchor.distance(point) < 140*ppm and mask.distance(point) > ppm:
                result.setdefault(key, []).append(pixel)
    for key in ("roads", "edges"):
        space = pavement if key == "roads" else mask.buffer(.5 * ppm, quad_segs=3)
        available = bounds.difference(space)
        for obj in scenery.get(key, []):
            line = LineString([project(p) for p in obj["line"]])
            for section in get_parts(line.intersection(available)):
                if section.geom_type == "LineString" and section.length > ppm:
                    result.setdefault(key, []).append(dict(kind=obj["kind"], line=list(section.coords)))
    return result


def backgrounds(directory, index, osm):
    """Return pixels and display attributes only. Do not forward station or inventory data."""
    if (index.get("source") != "OSM survey" or index.get("distribution") != "local only"
            or index["mapSha256"] != hashlib.sha256(osm).hexdigest()):
        raise ValueError("expected private survey on this OSM snapshot")
    sites = {s["id"]: s for s in json.loads(osm)["sites"]}
    output = {}
    for row in index["sites"]:
        if not row.get("scene") or not row.get("trace") or row.get("surroundings"):
            continue
        key, slug = row["id"], row["slug"]
        name = sites[key].get("scenery")
        if not name:
            continue
        if (not re.fullmatch(r"(?:node|way|relation)/[0-9]+", key)
                or name != "scenery/" + key.replace("/", "-") + ".json"
                or slug != hashlib.sha256(key.encode()).hexdigest()):
            raise ValueError("invalid OSM scenery reference")
        path = directory / "context" / (slug + ".json")
        sketch = json.loads(path.read_bytes()) if path.exists() else {}
        if sketch and (sketch["id"] != key or sketch["fingerprint"] != row["fingerprint"]):
            raise ValueError("stale private context")
        if (PUBLIC / name).is_file():
            scenery = json.loads((PUBLIC / name).read_bytes())
            if geometry := exterior(row, sketch, scenery):
                output[slug] = geometry
    return output


def preview(directory, index, osm):
    data = backgrounds(directory, index, osm)
    print(len(data), "aerial scenes with additional OSM surroundings")
    subprocess.run(["node", "studio/photoreal.mjs", directory, "--explorer", "--backgrounds"],
                   input=json.dumps(data, separators=(",", ":"), allow_nan=False).encode(), check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", args.batch):
        parser.error("invalid survey batch")
    directory = Path("out/surveys") / args.batch
    preview(directory, json.loads((directory / "index.json").read_bytes()),
            (PUBLIC / "sites.json").read_bytes())


if __name__ == "__main__":
    main()
