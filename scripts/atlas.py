"""Build a private inventory map with matched OSM scenery and hardware in one pass."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path


def join(inventory, osm, report):
    if (
        inventory.get("distribution") != "local only"
        or report.get("distribution") != "local only"
        or osm.get("license") != "ODbL-1.0"
    ):
        raise ValueError("expected private inventory, reconciliation and OSM map")
    index = {s["id"]: s for s in osm["sites"]}
    pins = {s["id"]: s for s in inventory["sites"]}
    matched = set()
    for row in report["sites"]:
        if row["result"] not in ("confirmed", "mixed", "inventoryOnly"):
            continue
        if len(row["candidates"]) != 1 or row.get("issues"):
            raise ValueError("ambiguous hardware evidence")
        key = f"site/{row['candidates'][0]}"
        if key in matched:
            raise ValueError("multiple OSM claims")
        matched.add(key)
        pin = pins[key]
        if pin.get("reviewHold"):
            continue
        source = index[row["id"]]
        types = row["hardware"]
        model = (
            next(iter(types))
            if row["result"] == "confirmed" and len(types) == 1
            else None
        )
        label = " / ".join(f"{v} × {k.upper()}" for k, v in types.items())
        pin["status"] += " · " + label
        if row["result"] == "inventoryOnly":
            pin["status"] += " (inventory only)"
        if row["result"] != "confirmed" or model not in ("v2", "v3", "v4"):
            continue
        if source.get("posts") and len(source["posts"]) != pin["stalls"]:
            raise ValueError("post count changed during hardware match")
        if pin.get("separateTrace") and source.get("posts"):
            # A matching count can conceal a displaced or missing bank.
            # Keep the disputed OSM layer in the survey for comparison only.
            pin["status"] += " · mapped positions disputed, see survey preview"
            continue
        # Keep the marker from the inventory. Only the OSM geometry enters the scene.
        for field in (
            "posts",
            "outline",
            "bays",
            "parkingLots",
            "parkingSpaces",
            "pairs",
            "pavers",
            "blockPaving",
            "scenery",
        ):
            if field in source:
                pin[field] = source[field]
        if pin.get("posts"):
            pin["v4"] = model == "v4"
        if pin.get("scenery") or pin.get("posts"):
            pin["status"] += " · OSM geometry"
    return inventory


def link_previews(atlas, queue, audit, preview):
    """Attach notes to private pins. Only exact matches get a walkaround."""
    if (queue.get("distribution") != "local only"
            or queue.get("auditSha256") != hashlib.sha256(audit).hexdigest()
            or queue.get("previewSha256") != hashlib.sha256(preview).hexdigest()):
        raise ValueError("rebuild the survey on this audit and preview")
    objects = {row["id"]: row for row in json.loads(audit)["sites"]}
    matches = {row["id"]: row["candidates"] for row in objects.values()
               if row["result"] == "confirmed" and not row.get("issues")}
    pins = {s["id"]: s for s in atlas["sites"]}
    for row in queue["sites"]:
        pin = pins[f"site/{row['id']}"]
        for field in ("inventoryReview", "surveyReview"):
            if review := row.get(field):
                pin[field] = review
                if review["status"] != "current":
                    pin["reviewHold"] = True
        if candidates := row.get("candidateReviews"):
            for review in candidates:
                source = objects.get(review["osm"])
                if (not source or source["result"] not in ("review", "ambiguous")
                        or row["id"] not in source["candidates"] or review["osm"] not in row["candidates"]
                        or review["issues"] != source.get("issues", [])):
                    raise ValueError("changed disputed OSM candidate")
            pin["candidateReviews"] = candidates
            pin["reviewHold"] = True
        if pin.get("reviewHold"):
            continue
        if row.get("layout") not in ("count-matched OSM", "approximate aerial trace"):
            continue
        if row["match"] != "confirmed":
            continue
        source, = row["candidates"]
        if matches.get(source) != [row["id"]] or pin["stalls"] != row["stalls"]:
            raise ValueError("changed survey match")
        pin["preview"] = hashlib.sha256(source.encode()).hexdigest()
        if row["layout"] == "approximate aerial trace" and objects[source].get("posts"):
            pin["separateTrace"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conversions", type=Path, help="snapshot-matched OSM history evidence")
    parser.add_argument("--survey", help="private batch built by scripts/europe.py")
    args = parser.parse_args()
    history = ["--conversions", args.conversions] if args.conversions else []
    root = Path("out")
    public = root / "site"
    dest = root / "world" / "atlas"
    if dest.resolve().is_relative_to(public.resolve()):
        raise ValueError("keep the atlas outside Pages")
    feed = root / "world-feed.json"
    sites = public / "sites.json"
    cargo = ["cargo", "run", "--locked", "--bin"]
    subprocess.run(
        [*cargo, "survey", "--", sites, "worldwide", "all", "--hardware-only", feed, *history],
        check=True,
    )
    subprocess.run([*cargo, "world", "--", feed], check=True)
    audit = (root / "surveys/worldwide/hardware.json").read_bytes()
    report = json.loads(audit)
    for path, key in [(sites, "mapSha256"), (feed, "feedSha256")]:
        if hashlib.sha256(path.read_bytes()).hexdigest() != report[key]:
            raise ValueError("input changed during reconciliation")
    atlas = json.loads((root / "world/inventory.json").read_bytes())
    dest.mkdir(parents=True, exist_ok=True)
    if args.survey:
        if not re.fullmatch(r"[A-Za-z0-9-]+", args.survey):
            raise ValueError("invalid survey batch")
        batch = root / "surveys" / args.survey
        preview = (batch / "photoreal.html").read_bytes()
        link_previews(atlas, json.loads((batch / "queue.json").read_bytes()), audit, preview)
        (dest / "photoreal.html").write_bytes(preview)
    else:
        (dest / "photoreal.html").unlink(missing_ok=True)
    atlas = join(atlas, json.loads(sites.read_bytes()), report)
    for name in ("models", "scans", "maplibre"):
        shutil.copytree(public / name, dest / name, dirs_exist_ok=True)
    for name in ("explorer.js", "scene.js"):
        shutil.copyfile(public / name, dest / name)
    (dest / "scenery").mkdir(exist_ok=True)
    for pin in atlas["sites"]:
        if path := pin.get("scenery"):
            if not re.fullmatch(r"scenery/(way|relation|node)-[0-9]+\.json", path):
                raise ValueError("invalid OSM scenery reference")
            shutil.copyfile(public / path, dest / path)
    html = (public / "index.html").read_text()
    html = re.sub(r"<nav .*?</nav>", "<b>Private atlas</b>", html)
    marker = '<script type="module" src="explorer.js">'
    if html.count(marker) != 1:
        raise ValueError("unexpected map template")
    payload = json.dumps(atlas, separators=(",", ":")).replace("<", r"\u003c")
    (dest / "index.html").write_text(
        html.replace(
            marker,
            '<script type="application/json" id="inventory">'
            + payload
            + "</script>\n"
            + marker,
        )
    )
    print(
        dest,
        len(atlas["sites"]),
        "active sites",
        sum(bool(s.get("posts")) for s in atlas["sites"]),
        "model-matched layouts",
    )


if __name__ == "__main__":
    main()
