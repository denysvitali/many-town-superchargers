"""Build a self-contained comparison of the five CC0 photographs and native renders."""

import argparse
import json
from base64 import b64encode
from collections import Counter
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from PIL import Image
from vehicle_fit import REFERENCES, geometry, score

TEMPLATE = REFERENCES.parents[1] / "studio/study.html"
SERIES = {
    "model3": ("highland-white", "highland-white"),
    "cybercab": ("cybercab", "cybercab-study"),
}


def encoded(raw, fmt):
    return f"data:image/{fmt};base64," + b64encode(raw).decode("ascii")


def picture(path, view, *, original=False):
    raw = path.read_bytes()
    if original and (view["license"] != "CC0-1.0" or sha256(raw).hexdigest() != view["sha256"]):
        raise ValueError(f"Expected the reviewed CC0 original for {path}")
    w, h = view["size"]
    with Image.open(BytesIO(raw)) as image:
        if abs(image.width * h / w - image.height) > 1:
            raise ValueError(f"Check aspect ratio of {path}")
        image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        buf = BytesIO()
        image.convert("RGB").save(buf, "JPEG", quality=95, subsampling=0)
        return encoded(buf.getvalue(), "jpeg")


def build(photos, vehicles, cycles=None):
    studies = []
    counts = Counter()
    meshes = {}
    for view in json.loads(REFERENCES.read_text()):
        name = view["view"]
        model, stem = SERIES[view["model"]]
        if model not in meshes:
            meshes[model] = geometry((vehicles / (model + ".glb")).read_bytes())
        # The capture order comes from vehicle_fit.py --native for each model.
        frame = vehicles / f"{stem}.{counts[model]}.png"
        counts[model] += 1
        photo = photos / view["source"].split("/wiki/File:")[1]
        if not photo.exists():
            photo = photos / (name + ".jpg")
        mask = BytesIO()
        overlap = score(view, meshes[model], mask)
        studies.append(
            {
                "view": name,
                "ratio": "/".join(map(str, view["size"])),
                "author": view["author"],
                "url": view["source"],
                "score": f"{overlap:.2%}",
                "capture": picture(photo, view, original=True),
                "native": picture(frame, view),
                "cycles": picture(cycles / (name + ".png"), view) if cycles else None,
                "mask": encoded(mask.getvalue(), "png"),
            }
        )
    payload = json.dumps(studies, ensure_ascii=False).replace("<", "\\u003c")
    page = TEMPLATE.read_text().replace("__STUDIES__", payload)
    dest = vehicles / "photo-comparison.html"
    dest.write_text(page)
    return dest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "photos", type=Path, help="directory of original JPEGs from Wikimedia Commons"
    )
    parser.add_argument("--vehicles", type=Path, default=Path("out/vehicles"))
    parser.add_argument(
        "--cycles", type=Path, help="optional matched Cycles renders named VIEW.png"
    )
    args = parser.parse_args()
    print(build(args.photos, args.vehicles, args.cycles))
