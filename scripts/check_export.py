"""Cross-check compiled station geometry in a many-town-export GLB."""

import json
import sys
from math import cos, hypot, radians, sin, sqrt
from pathlib import Path

from shapely import Point, Polygon

from generated_glb import Glb


def centre(lat_lon, origin):
    """Local east and south in metres, to first order over a parking area."""
    lat, lon = map(radians, lat_lon)
    phi, lam = map(radians, origin)
    e2 = 6.69437999014e-3
    d = 1 - e2 * sin(phi) ** 2
    n = 6378137 / sqrt(d)
    return (lon - lam) * n * cos(phi), (phi - lat) * n * (1 - e2) / d


def check(layout, path):
    file = Glb(path.read_bytes())
    data = file.data
    origin = data["asset"]["extras"]["manyTown"]["origin"]
    posts = {post["node"]: centre(post["lat_lon"], origin) for post in layout["posts"]}
    strip = Polygon([centre(p, origin) for p in layout["boundary"]])
    faces = {node: [] for node in posts}
    metal = []
    cells = set()
    for mesh in data["meshes"]:
        for part in mesh["primitives"]:
            material = data["materials"][part["material"]]
            attrs = part["attributes"]
            if material["name"] == "many-town:paint-white" and any(
                strip.contains(Point(x, z)) for x, _, z in file.read(attrs["POSITION"])
            ):
                raise ValueError("Unexpected white paint on the reviewed paver strip")
            if material["name"] == "many-town:metal":
                metal.extend(file.read(attrs["POSITION"]))
            if material["name"] == "many-town:paving.permeable-grid":
                cells.update(file.read(attrs["TEXCOORD_0"]))
            if material["name"] != "many-town:metal.frosted":
                continue
            if material.get("alphaMode", "OPAQUE") != "OPAQUE":
                raise ValueError("Transparent V4 panel")
            for (x, y, z), uv in zip(
                file.read(attrs["POSITION"]), file.read(attrs["TEXCOORD_0"]), strict=True
            ):
                hits = [i for i, (u, v) in posts.items() if hypot(x - u, z - v) < 0.4]
                if len(hits) != 1:
                    raise ValueError("V4 surface outside a unique mapped post")
                faces[hits[0]].append((x, y, z, *uv))
    if not cells:
        raise ValueError("Missing permeable paving")
    cols, rows = map(max, zip(*cells))
    if not (cols.is_integer() and 0 < cols <= 200 and rows == 18) or cells != {
        (u, v) for u in range(int(cols) + 1) for v in range(0, 19, 3)
    }:
        raise ValueError("Discontinuous parking grid in export")
    for post in layout["posts"]:
        i = post["node"]
        if not faces[i]:
            raise ValueError(f"Missing mesh for post {i}")
        bearing = radians(post["heading"])
        dx, dz = posts[i]
        along = [(x - dx) * cos(bearing) + (z - dz) * sin(bearing) for x, _, z, _, _ in faces[i]]
        depth = [(x - dx) * sin(bearing) - (z - dz) * cos(bearing) for x, _, z, _, _ in faces[i]]
        base = [y - v for _, y, _, _, v in faces[i]]
        _, _, _, u, v = zip(*faces[i])
        # A symmetrical cover passes the same bounds check when turned by
        # 180 degrees. The high rear outlet and low front cradle disambiguate.
        foot = sum(base) / len(base)
        fittings = [
            ((x - dx) * sin(bearing) - (z - dz) * cos(bearing), y - foot)
            for x, y, z in metal
            if abs(x - dx) < 0.43
            and abs(z - dz) < 0.43
            and abs((x - dx) * cos(bearing) + (z - dz) * sin(bearing)) < 0.08
        ]
        if not (
            any(d < -0.361 and 1.65 < h < 1.84 for d, h in fittings)
            and any(d > 0.372 and 1.06 < h < 1.21 for d, h in fittings)
        ):
            raise ValueError(f"Check cable outlet and cradle direction for post {i}")

        # The heights stored with the panels are relative to a single
        # foundation. Tile quantization and tangent-plane error are in mm.
        if (
            max(base) - min(base) > 0.005
            or abs(max(v) - 1.946) > 0.001
            or abs(min(u) + 0.34) > 0.001
            or abs(max(u) - 0.34) > 0.001
            or any(
                max(abs(min(axis) + radius), abs(max(axis) - radius)) > 0.018
                for axis, radius in [(along, 0.167), (depth, 0.34)]
            )
        ):
            raise ValueError(f"Check placement, height, bearing or panel UVs for post {i}")
    print(f"Checked {len(faces)} post envelopes and {int(cols)} paving columns")


if __name__ == "__main__":
    check(json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]))
