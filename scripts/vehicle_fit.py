"""Project our packed GLBs into measured photo views, without loading any photos."""

import argparse
import json
from math import atan, cos, degrees, radians, sin
from pathlib import Path
from struct import iter_unpack, unpack_from

from PIL import Image, ImageChops, ImageDraw
from vehicles import cross

REFERENCES = Path(__file__).resolve().parents[1] / "validation/vehicles.json"


def geometry(raw, material=None):
    """Read the exporter's flat, uncompressed triangle meshes into vehicle XYZ."""

    n = unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20 : 20 + n])
    payload = memoryview(raw)[28 + n :]

    def read(i):
        stream = gltf["accessors"][i]
        view = gltf["bufferViews"][stream["bufferView"]]
        offset = view["byteOffset"]
        fmt = {5123: "<H", 5125: "<I", 5126: "<3f"}[stream["componentType"]]
        return iter_unpack(fmt, payload[offset : offset + view["byteLength"]])

    xyz, triangles = [], []
    for node in gltf["nodes"]:
        transform = node.get("matrix")
        tx, ty, tz = node["translation"] if not transform else transform[12:15]
        for part in gltf["meshes"][node["mesh"]]["primitives"]:
            if material and gltf["materials"][part["material"]]["name"] != material:
                continue
            start = len(xyz)
            for x, y, z in read(part["attributes"]["POSITION"]):
                if transform:
                    x, y, z = (
                        a * x + b * y + c * z
                        for a, b, c in zip(transform[:3], transform[4:7], transform[8:11])
                    )
                xyz.append((-tz - z, -tx - x, ty + y))
            indices = (start + i for (i,) in read(part["indices"]))
            triangles.extend(zip(indices, indices, indices, strict=True))
    return xyz, triangles


def basis(pose):
    """Azimuth, depression and roll in degrees. X forward, Y left, Z up."""
    az, down, roll, distance, shift, height, _, _, _ = pose
    a, b, r = map(radians, (az, down, roll))
    right = (-sin(a), cos(a), 0)
    out = (cos(b) * cos(a), cos(b) * sin(a), sin(b))
    up = cross(out, right)
    eye = tuple(distance * f + shift * x + z for f, x, z in zip(out, right, (0, 0, height)))
    return (
        eye,
        tuple(cos(r) * x + sin(r) * y for x, y in zip(right, up)),
        tuple(sin(r) * x - cos(r) * y for x, y in zip(right, up)),
        tuple(-x for x in out),
    )


def native(view):
    """Pose relative to the rear axle, vertical FOV and an off-axis projection."""
    eye, _, _, forward = basis(view["pose"])
    f, cx, cy = view["pose"][-3:]
    w, h = view["size"]
    target = [e + z for e, z in zip(eye, forward)]
    # The principal point shifts the projected image after the divide.
    # Turning the camera to compensate would change the perspective.
    optics = [radians(view["pose"][2]), 2 * cx / w - 1, 1 - 2 * cy / h]
    axle = {"model3": 1.383, "cybercab": 1.277}[view["model"]]

    def world(pt):
        x, y, z = pt
        return [-y, z + 0.012, -x - axle]

    return [world(eye), world(target), degrees(2 * atan(h / 2 / f)), optics]


def project(view, xyz):
    """Return pixel coordinates in the uncropped reference frame."""
    (i, j, k), right, down, forward = basis(view["pose"])
    f, cx, cy = view["pose"][-3:]
    pts = []
    for x, y, z in xyz:
        x, y, z = x - i, y - j, z - k
        depth = x * forward[0] + y * forward[1] + z * forward[2]
        if depth <= 0:
            raise ValueError("reference camera inside mesh")
        u = cx + f * (x * right[0] + y * right[1] + z * right[2]) / depth
        v = cy + f * (x * down[0] + y * down[1] + z * down[2]) / depth
        pts.append((round(u), round(v)))
    return pts


def render(view, mesh):
    """Binary silhouette only. The complete shell is in front of the lens."""
    xyz, triangles = mesh
    pts = project(view, xyz)
    img = Image.new("L", view["size"])
    draw = ImageDraw.Draw(img)
    for a, b, c in triangles:
        draw.polygon((pts[a], pts[b], pts[c]), fill=255)
    return img


def score(view, mesh, overlay=None):
    actual = render(view, mesh)
    expected = Image.new("L", actual.size)
    ImageDraw.Draw(expected).polygon([tuple(p) for p in view["silhouette"]], fill=255)
    intersection = ImageChops.darker(expected, actual).histogram()[255]
    union = ImageChops.lighter(expected, actual).histogram()[255]
    if overlay:
        # White intersection, orange overshoot, cyan missing.
        result = Image.new("RGB", actual.size, "#18222b")
        result.paste("#ff7345", mask=actual)
        result.paste("#23ccdb", mask=expected)
        result.paste("#f3f4f5", mask=ImageChops.darker(expected, actual))
        result.save(overlay, format="PNG")
    return intersection / union


def feature_miss(view, raw):
    """Distance in reference pixels from each annotation to its nearest matching vertex."""
    for material, targets in view["features"].items():
        xyz, _ = geometry(raw, material)
        if not xyz:
            raise ValueError(f"{view['view']} has no {material}")
        vertices = project(view, xyz)
        for x, y in targets:
            yield material, (x, y), min((x - u) ** 2 + (y - v) ** 2 for u, v in vertices) ** 0.5


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, default=Path("out/vehicles"))
    parser.add_argument("--references", type=Path, default=REFERENCES)
    parser.add_argument("--overlays", type=Path)
    parser.add_argument("--native", choices=["model3", "cybercab"])
    parser.add_argument(
        "--features", action="store_true", help="include worst projected feature distance in pixels"
    )
    args = parser.parse_args()
    views = json.loads(args.references.read_text())
    if args.native:
        print(json.dumps([native(v) for v in views if v["model"] == args.native]))
        return
    if args.overlays:
        args.overlays.mkdir(parents=True, exist_ok=True)
    for name in sorted({v["model"] for v in views}):
        raw = (args.models / (name + ".glb")).read_bytes()
        mesh = geometry(raw)
        for view in views:
            if view["model"] != name:
                continue
            key = view["view"]
            path = args.overlays / (key + ".png") if args.overlays else None
            line = f"{key:20} {score(view, mesh, path):.2%}"
            if args.features:
                worst = max(miss for _, _, miss in feature_miss(view, raw))
                line += f"  {worst:.1f} px"
            print(line)


if __name__ == "__main__":
    main()
