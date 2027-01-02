#!/usr/bin/env python3
"""Compare the charger tops seen in cached aerials with the headings drawn in a survey.

A hoop's cap is long across its opening, a V4 top is long along its reader axis. A
disagreement is a lead for a closer look, never a correction: paint, shade or a
leaning aerial can stretch a top as well.
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

ZOOM = 8
REACH = 0.7
AGREE = 25


def cap(image, point, scale):
    """Axis in degrees (0 to 180) of the bright top at a pixel, or None if it has no clear shape."""
    radius = round(1.3 / scale) + 1
    x, y = int(point[0]), int(point[1])
    if not (radius <= x < image.width - radius and radius <= y < image.height - radius):
        return None
    crop = image.crop((x - radius, y - radius, x + radius + 1, y + radius + 1))
    data = np.asarray(crop.resize((crop.width * ZOOM,) * 2, Image.Resampling.BICUBIC), float)
    rows, columns = np.mgrid[: data.shape[0], : data.shape[1]]
    centre = [(value - int(value) + radius + 0.5) * ZOOM for value in point]
    distance = np.hypot(columns - centre[0], rows - centre[1]) * scale / ZOOM
    near = np.where(distance < REACH, data, -1)
    seed = np.unravel_index(near.argmax(), data.shape)
    ground = np.median(data[distance < 1.3])
    if data[seed] - ground < 25:
        return None
    bright = data > (data[seed] + ground) / 2
    found, queue = set(), [tuple(map(int, seed))]
    while queue:
        row, column = queue.pop()
        if (row, column) in found or not (0 <= row < data.shape[0] and 0 <= column < data.shape[1]):
            continue
        if bright[row, column]:
            found.add((row, column))
            queue += [(row + 1, column), (row - 1, column), (row, column + 1), (row, column - 1)]
    if len(found) < 3:
        return None
    spread, axes = np.linalg.eigh(np.cov((np.array(sorted(found)) * scale / ZOOM).T))
    short, long = 4 * np.sqrt(np.maximum(spread, 1e-9))
    if not 0.45 < long < 1.5 or long < 1.35 * short:
        return None
    return math.degrees(math.atan2(axes[1, 1], -axes[0, 1])) % 180


def difference(axis, other):
    return abs((axis - other + 90) % 180 - 90)


def heading(node):
    turn = node.get("rotation", [0, 0, 0, 1])
    return -2 * math.degrees(math.atan2(turn[1], turn[3])) % 360


def place(nodes, points, scale):
    """Pixel of every scene post. The scene origin is one of the posts, in no fixed order."""
    best = None
    for origin in points:
        placed = [
            (
                origin[0] + node.get("translation", [0, 0, 0])[0] / scale,
                origin[1] + node.get("translation", [0, 0, 0])[2] / scale,
            )
            for node in nodes
        ]
        error = max(min(math.dist(a, b) for b in points) for a in placed) * scale
        if best is None or error < best[0]:
            best = error, placed
    return best[1] if best and best[0] < 0.6 else None


def model(site, types):
    trace = site.get("trace")
    if trace:
        groups = trace.get("rows", []) + trace.get("posts", [])
        found = {group.get("model") or trace.get("model") for group in groups}
    else:
        found = {"slab" if name == "v4" else "hoop" for name in types if name in ("v2", "v3", "v4")}
    return found.pop() if len(found) == 1 else None


def check(folder, site, types):
    """Returns (agreeing, oblique, perpendicular, unreadable) posts, or None when not comparable."""
    kind, trace = model(site, types), site.get("trace")
    picture = (site.get("image") or {}).get("file")
    if not site.get("scene") or not picture or kind not in ("hoop", "slab"):
        return None
    scene = json.loads((folder / site["scene"]).read_text())
    nodes = [node for node in scene["nodes"] if node.get("name", "").startswith("Post ")]
    points = site["posts"]
    if trace:
        points = [post["point"] for post in trace.get("posts", [])]
        points += [post for row in trace.get("rows", []) for post in row["posts"]]
    scale = site["metres"] / site["size"]
    placed = place(nodes, points, scale)
    if not placed:
        return None
    image = Image.open(folder / picture).convert("L")
    result = [0, 0, 0, 0]
    for node, point in zip(nodes, placed):
        axis = cap(image, point, scale)
        if axis is None:
            result[3] += 1
            continue
        gap = difference(axis, heading(node) + (90 if kind == "hoop" else 0))
        result[0 if gap <= AGREE else 1 if gap < 60 else 2] += 1
    return kind, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("surveys", nargs="+", type=Path)
    parser.add_argument("--hardware-audit", required=True, type=Path)
    options = parser.parse_args()
    audit = json.loads(options.hardware_audit.read_text())["sites"]
    types = {site["id"]: [k for k, n in (site.get("hardware") or {}).items() if n] for site in audit}
    total, leads = {}, []
    for folder in options.surveys:
        for site in json.loads((folder / "index.json").read_text())["sites"]:
            checked = check(folder, site, types.get(site["id"], []))
            if not checked:
                continue
            kind, counts = checked
            total[kind] = [a + b for a, b in zip(total.get(kind, [0] * 4), counts)]
            wrong = counts[1] + counts[2]
            if wrong >= 2 and wrong >= 0.2 * sum(counts):
                leads.append((-wrong / sum(counts), folder.name, site["name"], site["id"], kind, counts))
    print("agree / oblique / perpendicular / unreadable")
    for kind, counts in sorted(total.items()):
        print(kind, *counts)
    for _, *lead, counts in sorted(leads):
        print(*lead, *counts, sep="\t")


if __name__ == "__main__":
    main()
