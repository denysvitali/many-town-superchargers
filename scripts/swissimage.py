"""Prepare dated SWISSIMAGE crops for the private Rust survey from FSDI downloads."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile

from PIL import Image

ROOT = Path("out/surveys")
CACHE = ROOT / "coverage/swissimage"
COLLECTION = "ch.swisstopo.swissimage-dop10"


def frame(row, source):
    centre = row.get("frame", {}).get("centre", row["at"])
    lat, lon = centre
    west, south, east, north = source["survey"]["bounds"]
    size = row["size"]
    metres = row["metres"]
    if (row["region"] != source["survey"]["country"] or not (west <= lon <= east and south <= lat <= north)
            or size != 960 or not 120 <= metres <= 300
            or row["slug"] != hashlib.sha256(row["id"].encode()).hexdigest()):
        raise ValueError("not a registered Swiss survey frame")
    y = 6378137.0 * math.asinh(math.tan(math.radians(lat)))
    x = 6378137.0 * math.radians(lon)
    half = metres / 2 / math.cos(math.radians(lat))
    return centre, (x - half, y - half, x + half, y + half)


def selection(catalogue, source, tiles):
    """Require one acquisition year across the entire frame, including seams."""
    if any(link.get("rel") == "next" for link in catalogue["links"]):
        raise ValueError("partial STAC catalogue")
    dates = {}
    for item in catalogue["features"]:
        match = re.fullmatch(r"swissimage-dop10_(20[0-9]{2})_([0-9]{4}-[0-9]{4})", item["id"])
        if not match or item.get("collection") != COLLECTION:
            continue
        year, tile = match.groups()
        if tile not in tiles or item["properties"]["datetime"][:4] != year:
            continue
        name = f'{item["id"]}_0.1_2056.tif'
        asset = item["assets"].get(name)
        if not asset:
            continue
        url = source["download"]["assets"] + COLLECTION + "/" + item["id"] + "/" + name
        checksum = asset.get("checksum:multihash", "").lower()
        if (asset["href"] != url or asset.get("proj:epsg") != 2056 or asset.get("eo:gsd") != .1
                or not re.fullmatch("1220[0-9a-f]{64}", checksum)
                or tile in dates.setdefault(year, {})):
            raise ValueError("invalid or duplicate STAC asset")
        dates[year][tile] = (name, url, checksum[4:])
    years = [year for year, found in dates.items() if found.keys() == tiles]
    if not years:
        raise ValueError("missing complete 10 cm coverage")
    year = max(years)
    return year, dates[year]


def digest(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def file(name, url, fetch, checksum=None):
    path = CACHE / name
    if not path.exists():
        if not fetch:
            raise FileNotFoundError(f"{name} not cached")
        with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
            part = Path(tmp) / "download"
            subprocess.run(["curl", "-fsS", "--proto", "=https", "--max-time", "200",
                            "--max-filesize", "400000000" if checksum else "2000000",
                            "-A", "many-town-superchargers/1.0 (local orthophoto review)",
                            "-o", str(part), url], check=True)
            if checksum:
                if digest(part) != checksum:
                    raise ValueError("SWISSIMAGE checksum mismatch")
            else:
                json.loads(part.read_bytes())
            part.replace(path)
    elif checksum and digest(path) != checksum:
        raise ValueError("changed SWISSIMAGE tile")
    return path


def raster(paths, clip, bounds, size):
    import numpy as np
    import rasterio
    from rasterio.merge import merge
    from rasterio.warp import reproject, Resampling

    with ExitStack() as stack:
        sources = []
        for tile, path in paths.items():
            src = stack.enter_context(rasterio.open(path))
            x, y = (int(n) * 1000 for n in tile.split("-"))
            if (src.crs.to_epsg() != 2056 or src.bounds != (x, y, x+1000, y+1000)
                    or src.res != (.1, .1) or src.dtypes != ("uint8",) * src.count
                    or [b.name for b in src.colorinterp] not in (
                        ["red", "green", "blue"], ["red", "green", "blue", "nir"])):
                raise ValueError("unexpected tile projection, extent or bands")
            sources.append(src)
        pixels, transform = merge(sources, indexes=[1, 2, 3], bounds=clip, target_aligned_pixels=True,
                                  dtype="uint16", nodata=256)
    if (pixels > 255).any():
        raise ValueError("gap in Swiss aerial coverage")
    output = np.zeros((3, size, size), dtype="uint8")
    reproject(source=pixels.astype("uint8"), src_transform=transform, src_crs="EPSG:2056",
              destination=output, dst_transform=rasterio.transform.from_bounds(*bounds, size, size),
              dst_crs="EPSG:3857", resampling=Resampling.bilinear)
    if not (output != output[:, :1, :1]).any():
        raise ValueError("blank Swiss raster")
    return Image.fromarray(output.transpose((1, 2, 0)))


def crop(batch, row, source, fetch):
    from rasterio.warp import transform_bounds

    centre, bounds = frame(row, source)
    x1, y1, x2, y2 = transform_bounds("EPSG:3857", "EPSG:2056", *bounds)
    clip = (x1-1, y1-1, x2+1, y2+1)
    tiles = {f"{x}-{y}" for x in range(math.floor(clip[0]/1000), math.floor(clip[2]/1000)+1)
             for y in range(math.floor(clip[1]/1000), math.floor(clip[3]/1000)+1)}
    bbox = ",".join(f"{v:.7f}" for v in transform_bounds("EPSG:2056", "EPSG:4326", *clip))
    url = source["download"]["catalog"] + COLLECTION + "/items?bbox=" + bbox + "&limit=100"
    name = hashlib.sha256(url.encode()).hexdigest() + ".json"
    year, assets = selection(json.loads(file(name, url, fetch).read_bytes()), source, tiles)
    paths = {key: file(name, url, fetch, checksum) for key, (name, url, checksum) in assets.items()}
    image = raster(paths, clip, bounds, row["size"])
    folder = batch / "rasters"
    folder.mkdir(exist_ok=True)
    path = folder / (row["slug"] + ".json")
    tmp = path.with_suffix(".part")
    image.save(tmp, "JPEG", quality=95)
    sha = digest(tmp)
    tmp.replace(batch / "images" / (sha + ".jpg"))
    record = dict(id=row["id"], centre=centre, size=row["size"], metres=row["metres"],
                  collection=COLLECTION, year=int(year), tiles=sorted(tiles), sha256=sha)
    tmp.write_text(json.dumps(record) + "\n")
    tmp.replace(path)
    print(row["id"], year, *sorted(tiles), sha[:12], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch")
    parser.add_argument("--fetch", type=int, choices=range(1, 6), help="uncached site budget")
    parser.add_argument("--ids", help="restrict to comma-separated OSM identifiers")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", args.batch):
        parser.error("invalid survey batch")
    batch = ROOT / args.batch
    doc = json.loads((batch / "index.json").read_bytes())
    if doc.get("distribution") != "local only" or doc.get("source") != "OSM survey":
        parser.error("expected a private OSM survey")
    source, = [s for s in json.loads(Path("sources.json").read_bytes())
               if s.get("download", {}).get("collection") == COLLECTION]
    CACHE.mkdir(exist_ok=True, parents=True)
    selected = set(args.ids.split(",")) if args.ids else None
    used = 0
    for row in doc["sites"]:
        if (row["region"] != source["survey"]["country"] or row.get("image")
                or (selected is not None and row["id"] not in selected)
                or (batch / "rasters" / (row["slug"] + ".json")).exists()):
            continue
        if args.fetch and used >= args.fetch:
            break
        used += 1
        crop(batch, row, source, bool(args.fetch))
    print(used, "frames prepared. Replay the survey offline to review.")


if __name__ == "__main__":
    main()
