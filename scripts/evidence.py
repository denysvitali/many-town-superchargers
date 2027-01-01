"""Move private field evidence between workspaces as one checked local file."""

import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path("out/surveys")
FEED = Path("out/world-feed.json")
OSM_FOLDERS = ("reviews", "context", "frames", "checks")
AERIALS = "inventory-aerials"


def digest(value):
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def record_key(record):
    """Identify the facts an inventory observation was checked against."""
    return digest({k: record.get(k) for k in ("id", "name", "status", "stallCount", "gps")})


def aerial_key(feed_hash, key, image_hash):
    # Same binding as src/bin/survey/inventory.rs.
    return hashlib.sha256(f"inventory-aerial-v1:{feed_hash}:{key}:{image_hash}".encode()).hexdigest()


def aerial_rows(batch):
    path = batch / AERIALS / "index.json"
    return json.loads(path.read_bytes()) if path.is_file() else dict(feedSha256=None, sites=[])


def pack(batch, feed):
    """Collect hand-made files. Everything else can be fetched or rebuilt."""
    feed_hash = hashlib.sha256(feed).hexdigest()
    records = {r["id"]: r for r in json.loads(feed)}
    files, stale = [], []
    for folder in OSM_FOLDERS:
        for path in sorted((batch / folder).glob("*.json")):
            files.append(dict(name=f"{folder}/{path.name}", data=json.loads(path.read_bytes())))
    for path in sorted((batch / "inventory").glob("*.json")):
        note = json.loads(path.read_bytes())
        if note.get("feedSha256") != feed_hash or note.get("id") not in records:
            stale.append(f"inventory/{path.name}")
            continue
        files.append(dict(name=f"inventory/{path.name}", data=note, record=record_key(records[note["id"]])))
    index = aerial_rows(batch)
    images = {r["id"]: r["image"]["sha256"] for r in index["sites"] if r.get("image")}
    for path in sorted((batch / AERIALS / "reviews").glob("*.json")):
        note = json.loads(path.read_bytes())
        key = note.get("id")
        if (index["feedSha256"] != feed_hash or key not in images or key not in records
                or note.get("fingerprint") != aerial_key(feed_hash, key, images[key])):
            stale.append(f"{AERIALS}/reviews/{path.name}")
            continue
        files.append(dict(name=f"{AERIALS}/reviews/{path.name}", data=note,
                          record=record_key(records[key]), image=images[key]))
    return dict(version=1, distribution="local only", files=files, sha256=digest(files)), stale


def unpack(bundle, batch, feed):
    """Validate everything before writing. Never replace different evidence."""
    files = bundle.get("files")
    if bundle.get("version") != 1 or bundle.get("distribution") != "local only" or not files:
        raise ValueError("expected a private evidence bundle")
    if digest(files) != bundle.get("sha256"):
        raise ValueError("evidence bundle is damaged")
    feed_hash = hashlib.sha256(feed).hexdigest()
    records = {r["id"]: r for r in json.loads(feed)}
    index = aerial_rows(batch)
    images = {r["id"]: r["image"]["sha256"] for r in index["sites"] if r.get("image")}
    writes, skipped = {}, []
    for item in files:
        name, data = item["name"], dict(item["data"])
        if re.fullmatch(rf"(?:{'|'.join(OSM_FOLDERS)})/[a-f0-9]{{64}}\.json", name):
            # Reviews carry their own map and image fingerprint. The survey
            # compiler marks them stale if either input differs here.
            slug = Path(name).stem
            if "id" in data and hashlib.sha256(str(data["id"]).encode()).hexdigest() != slug:
                raise ValueError(f"evidence does not match its OSM object: {name}")
        elif re.fullmatch(rf"(?:inventory|{AERIALS}/reviews)/[1-9][0-9]*\.json", name):
            key = data.get("id")
            if type(key) is not int or str(key) != Path(name).stem:
                raise ValueError(f"evidence does not match its inventory record: {name}")
            if key not in records or record_key(records[key]) != item.get("record"):
                skipped.append(f"{name}: inventory record changed")
                continue
            if name.startswith(AERIALS):
                if index["feedSha256"] != feed_hash or images.get(key) != item.get("image"):
                    skipped.append(f"{name}: fetch the same aerial first")
                    continue
                data["fingerprint"] = aerial_key(feed_hash, key, images[key])
            else:
                data["feedSha256"] = feed_hash
        else:
            raise ValueError(f"unexpected evidence path {name}")
        path = batch / name
        if name in writes or path.is_file() and json.loads(path.read_bytes()) != data:
            raise ValueError(f"conflicting evidence {name}")
        writes[name] = data
    for name, data in writes.items():
        path = batch / name
        if not path.is_file():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return sorted(writes), skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("export", "import"))
    parser.add_argument("batch", help="survey batch under out/surveys")
    parser.add_argument("file", type=Path, help="bundle below out/, outside out/site")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9-]+", args.batch):
        raise ValueError("invalid survey batch")
    path = args.file.resolve()
    if not path.is_relative_to(Path("out").resolve()) or path.is_relative_to(Path("out/site").resolve()):
        raise ValueError("keep evidence bundles under out and outside out/site")
    batch, feed = ROOT / args.batch, FEED.read_bytes()
    if args.action == "export":
        if not batch.is_dir():
            raise ValueError("unknown survey batch")
        bundle, left = pack(batch, feed)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(bundle, separators=(",", ":"), ensure_ascii=False) + "\n")
        print(len(bundle["files"]), "evidence files", path)
    else:
        written, left = unpack(json.loads(path.read_bytes()), batch, feed)
        print(len(written), "evidence files", batch)
    for name in left:
        print("recheck", name)


if __name__ == "__main__":
    main()
