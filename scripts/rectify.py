#!/usr/bin/env python3
"""Read an oblique photo as a plan by fitting its ground plane to a cached aerial.

Helps where the aerial is older than the station but shares fixed ground points with a
newer elevated photo. Only points on the ground are valid: anything above it leans
away from the camera.
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

LEAST = 6
SPREAD = 0.1


def normalise(points):
    centre = points.mean(0)
    scale = math.sqrt(2) / np.linalg.norm(points - centre, axis=1).mean()
    return np.array([[scale, 0, -scale * centre[0]], [0, scale, -scale * centre[1]], [0, 0, 1]])


def apply(matrix, points):
    points = np.asarray(points, float).reshape(-1, 2)
    moved = np.c_[points, np.ones(len(points))] @ matrix.T
    return moved[:, :2] / moved[:, 2:]


def fit(photo, aerial):
    """Homography from photo pixels to aerial pixels."""
    photo, aerial = np.asarray(photo, float), np.asarray(aerial, float)
    before, after = normalise(photo), normalise(aerial)
    rows = []
    for (x, y), (u, v) in zip(apply(before, photo), apply(after, aerial)):
        rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y, -u])
        rows.append([0, 0, 0, x, y, 1, -v * x, -v * y, -v])
    matrix = np.linalg.svd(np.array(rows))[2][-1].reshape(3, 3)
    return np.linalg.inv(after) @ matrix @ before


def check(pairs):
    """Refuse control that cannot fix a plane or reveal its own mistakes."""
    if pairs.ndim != 2 or pairs.shape[1] != 4 or not np.isfinite(pairs).all():
        raise ValueError("each pair needs photo x, photo y, aerial x, aerial y")
    if len(pairs) < LEAST:
        raise ValueError(f"give at least {LEAST} pairs")
    for points in (pairs[:, :2], pairs[:, 2:]):
        for left in range(len(points)):
            rest = np.delete(points, left, 0)
            long, short = np.linalg.svd(rest - rest.mean(0), compute_uv=False)
            if short < SPREAD * long:
                raise ValueError("control points lie almost on one line, add some beside it")


def errors(pairs):
    """Residual of each pair, and its miss when the fit has not seen it, in aerial pixels."""
    photo, aerial = pairs[:, :2], pairs[:, 2:]
    residual = np.linalg.norm(apply(fit(photo, aerial), photo) - aerial, axis=1)
    unseen = []
    for index in range(len(pairs)):
        rest = np.delete(pairs, index, 0)
        unseen.append(math.dist(apply(fit(rest[:, :2], rest[:, 2:]), photo[index])[0], aerial[index]))
    return residual, np.array(unseen)


def sheet(aerial, photo, matrix, marks, box, zoom):
    """The aerial beside the rectified photo, with the same marks on both."""
    left, top, right, bottom = box
    size = round((right - left) * zoom), round((bottom - top) * zoom)
    back = np.linalg.inv(matrix) @ np.array([[1 / zoom, 0, left], [0, 1 / zoom, top], [0, 0, 1]])
    back /= back[2, 2]
    flat = photo.transform(size, Image.Transform.PERSPECTIVE, tuple(back.ravel()[:8]), Image.Resampling.BICUBIC)
    plain = aerial.crop(box).resize(size, Image.Resampling.BICUBIC)
    result = Image.new("RGB", (size[0] * 2 + 6, size[1]))
    for offset, view in ((0, plain), (size[0] + 6, flat)):
        draw = ImageDraw.Draw(view)
        for colour, points in marks:
            for x, y in points:
                x, y = (x - left) * zoom, (y - top) * zoom
                draw.ellipse((x - 4, y - 4, x + 4, y + 4), outline=colour, width=2)
        result.paste(view, (offset, 0))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("survey", type=Path)
    parser.add_argument("site", help="OSM ID such as way/1104080350")
    parser.add_argument("photo", type=Path)
    parser.add_argument("control", type=Path, help='JSON with "pairs" and optional photo "points" to locate')
    parser.add_argument("sheet", type=Path, help="private PNG to write")
    arguments = parser.parse_args()
    sites = json.loads((arguments.survey / "index.json").read_text())["sites"]
    site = next((site for site in sites if site["id"] == arguments.site), None)
    if not site or not site.get("image"):
        parser.error("the survey has no aerial for that site")
    control = json.loads(arguments.control.read_text())
    pairs = np.array(control["pairs"], float)
    try:
        check(pairs)
    except ValueError as error:
        parser.error(str(error))
    scale = site["metres"] / site["size"]
    residual, unseen = errors(pairs)
    matrix = fit(pairs[:, :2], pairs[:, 2:])
    points = apply(matrix, control.get("points", []))
    print(f"residual {math.sqrt((residual**2).mean()) * scale:.2f} m rms, {residual.max() * scale:.2f} m most")
    print(f"left out {math.sqrt((unseen**2).mean()) * scale:.2f} m rms, {unseen.max() * scale:.2f} m most")
    for pair, seen, missed in zip(control["pairs"], residual * scale, unseen * scale):
        print(f"  {pair} {seen:.2f} {missed:.2f}")
    print(json.dumps({"points": points.round(1).tolist()}))
    every = np.vstack([pairs[:, 2:], points])
    margin = 12 / scale
    aerial = Image.open(arguments.survey / site["image"]["file"]).convert("RGB")
    low, high = np.maximum(every.min(0) - margin, 0), np.minimum(every.max(0) + margin, aerial.size)
    box = (*np.floor(low).astype(int).tolist(), *np.ceil(high).astype(int).tolist())
    marks = (("yellow", pairs[:, 2:]), ("red", points))
    zoom = min(8, 1400 / (box[2] - box[0]))
    sheet(aerial, Image.open(arguments.photo).convert("RGB"), matrix, marks, box, zoom).save(arguments.sheet)


if __name__ == "__main__":
    main()
