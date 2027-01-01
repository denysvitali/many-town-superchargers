"""Rebuild a private European survey and inventory queue from local evidence."""

import argparse
import hashlib
import json
import math
import re
import shutil
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

from surroundings import preview

ROOT = Path("out/surveys")
OSM = Path("out/site/sites.json")
FEED = Path("out/world-feed.json")
AUDIT = ROOT / "worldwide/hardware.json"
REGISTERS = ROOT / "worldwide/registers.json"


def active(feed):
    return {
        s["id"]: s for s in feed
        if s["status"] in ("OPEN", "EXPANDING")
        and s["address"]["region"] == "Europe" and s["address"]["country"] != "Morocco"
    }


def inventory_review(path, record, feed_hash):
    """Keep field evidence keyed to the inventory, even with no OSM object."""
    note = json.loads(path.read_bytes())
    key = record["id"]
    if (type(note.get("id")) is not int or note["id"] != key
            or not isinstance(note.get("name"), str)
            or not re.fullmatch("[a-f0-9]{64}", str(note.get("feedSha256", "")))
            or not isinstance(note.get("note"), str) or not note["note"].strip()
            or not isinstance(note.get("links"), list)):
        raise ValueError(f"invalid inventory review for {key}")
    for url in note["links"]:
        if not isinstance(url, str) or not url.startswith("https://") or "\\" in url:
            raise ValueError(f"invalid inventory reference for {key}")
        parsed = urlsplit(url)
        if not parsed.hostname or parsed.username is not None or any(c.isspace() for c in url):
            raise ValueError(f"invalid inventory reference for {key}")
    if note["feedSha256"] != feed_hash or note["name"] != record["name"]:
        return dict(status="stale")
    review = dict(status="current", note=note["note"], links=note["links"])
    if "reported" in note:
        n = note["reported"]
        if type(n) is not int or n <= 0:
            raise ValueError(f"invalid inventory count for {key}")
        review["reported"] = n
        if n != record.get("stallCount"):
            review["status"] = "count conflict"
    return review


def survey_review(site, stalls):
    """Summarize observations without copying private coordinates or assets."""
    if "stale review" in site.get("flags", []):
        return dict(status="stale")
    if not site.get("note") and not site.get("layoutHold") and "pendingTrace" not in site:
        return None
    links = list(site.get("links", []))
    for key in ("photoHardware", "photoFacing"):
        source = site.get("evidence", {}).get(key, {}).get("source")
        if source and source not in links:
            links.append(source)
    review = dict(status="current", note=site.get("note", ""), links=links)
    if site.get("layoutHold"):
        review.update(status="layout on hold", reason=site["layoutHold"])
    elif "pendingTrace" in site:
        review.update(status="layout on hold", reason="Check the withheld trace before using this layout.")
    if site.get("reported"):
        review["reported"] = site["reported"]
        if review["reported"] != stalls:
            review["status"] = "count conflict"
    return review


def inventory_queue(records, audit, survey, reviews=None):
    claims = defaultdict(list)
    for row in audit["sites"]:
        for key in row["candidates"]:
            if key in records:
                claims[key].append(row)
    queue = []
    for key, record in sorted(records.items()):
        candidates = claims[key]
        status = "missing identifier"
        if candidates:
            status = "ambiguous" if len(candidates) > 1 else candidates[0]["result"]
        item = dict(id=key, name=record["name"], country=record["address"]["country"],
                    status=record["status"], stalls=record.get("stallCount"),
                    match=status, candidates=[r["id"] for r in candidates])
        if reviews and key in reviews:
            item["inventoryReview"] = reviews[key]
        if status in ("confirmed", "mixed", "inventoryOnly"):
            site = survey[candidates[0]["id"]]
            if review := survey_review(site, item["stalls"]):
                item["surveyReview"] = review
            if site.get("scene") and all(item[k]["status"] == "current"
                                         for k in ("inventoryReview", "surveyReview") if k in item):
                if site.get("trace"):
                    item["layout"] = "approximate aerial trace"
                elif status == "confirmed" and site["evidence"].get("inventory"):
                    item["layout"] = "count-matched OSM"
                else:
                    item["layout"] = "illustrative OSM"
            item["flags"] = site["flags"]
            item["aerial"] = bool(site["image"])
            item["review"] = bool(site.get("note"))
        else:
            item["issues"] = sorted({i for r in candidates for i in r.get("issues", [])})
            # Keep each disputed object's observations separate. They are not
            # observations of the inventory pin and cannot confer a layout.
            for source in candidates:
                osm = source["id"]
                if review := survey_review(survey.get(osm, {}), item["stalls"]):
                    item.setdefault("candidateReviews", []).append(
                        dict(osm=osm, issues=source.get("issues", []), **review))
        queue.append(item)
    return queue


def probable_pairs(feed, sites, audit):
    """Suggest objects to inspect where neither side has any identifier.

    Both must be alone within 400 m and agree on capacity. This is a lead for
    field review. It never becomes an audit match or confers a model.
    """
    def near(at, points):
        for key, other in points:
            dy = (at[0] - other[0]) * 111_320
            if abs(dy) < 400:
                gap = math.hypot(dy, (at[1] - other[1]) * 111_320 * math.cos(math.radians(at[0])))
                if gap < 400:
                    yield gap, key

    stations = [(r["id"], (r["gps"]["latitude"], r["gps"]["longitude"]), r) for r in feed
                if r.get("gps") and r["status"] != "VOTING"]
    places = [(k, at) for k, at, _ in stations]
    objects = [(s["id"], s["at"]) for s in sites]
    mapped = {s["id"]: s for s in sites}
    unmatched = {r["id"] for r in audit["sites"] if r["result"] == "unmatched"}
    records = active(feed)
    missing = set(audit["unclaimedActive"])
    pairs = {}
    for key, at, record in stations:
        if key not in missing or key not in records:
            continue
        around = list(near(at, objects))
        if len(around) != 1:
            continue
        gap, osm = around[0]
        site = mapped[osm]
        region = site["region"].replace("Ireland & Northern Ireland", record["address"]["country"])
        if (osm in unmatched and gap <= 100 and region == record["address"]["country"]
                and site.get("stalls") and site["stalls"] == record.get("stallCount")
                and [k for _, k in near(site["at"], places)] == [key]):
            pairs[key] = dict(osm=osm, metres=round(gap))
    return pairs


def register_counts(document, report):
    """Index official counts by inventory ID. They never change a match."""
    if any(document[k] != report[k] for k in ("feedSha256", "mapSha256")):
        raise ValueError("rerun scripts/registers.py on these inputs")
    return {row["id"]: dict(verdict=row["verdict"], count=row["register"], snapshot=source["snapshot"],
                            attribution=source["attribution"])
            for source in document["registers"] for row in source["sites"] if "register" in row}


def copy_file(source, dest, name):
    path = source / name
    if not path.is_file():
        return
    target = dest / name
    if target.exists():
        if target.read_bytes() != path.read_bytes():
            raise ValueError(f"conflicting evidence in {source.name}: {name}")
        return
    target.parent.mkdir(exist_ok=True)
    shutil.copy2(path, target)  # The survey dates only recently fetched frames.


def copy_evidence(batch, dest, selected, records=()):
    source = ROOT / batch
    index = json.loads((source / "index.json").read_bytes())
    if index.get("distribution") != "local only" or index.get("source") != "OSM survey":
        raise ValueError(f"expected private OSM survey {batch}")
    for path in (source / "inventory").glob("*.json"):
        if not re.fullmatch(r"[1-9][0-9]*", path.stem):
            raise ValueError(f"invalid inventory review filename in {batch}")
        if int(path.stem) in records:
            copy_file(source, dest, f"inventory/{path.name}")
    for row in index["sites"]:
        if row["id"] not in selected:
            continue
        slug = hashlib.sha256(row["id"].encode()).hexdigest()
        if slug != row["slug"]:
            raise ValueError("survey slug does not match OSM ID")
        paths = [f"{folder}/{slug}.json" for folder in ("reviews", "context", "osm", "checks", "frames", "rasters")]
        if image := row.get("image"):
            if not re.fullmatch(r"images/[a-f0-9]{64}\.jpg", image["file"]):
                raise ValueError("invalid aerial path")
            if hashlib.sha256((source / image["file"]).read_bytes()).hexdigest() != image["sha256"]:
                raise ValueError(f"changed image for {row['id']}")
            paths += [image["file"], image["file"].removesuffix("jpg") + "json"]
        for name in paths:
            copy_file(source, dest, name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", help="new destination batch under out/surveys")
    parser.add_argument("sources", nargs="*", help="private survey batches to combine")
    args = parser.parse_args()
    if not all(re.fullmatch(r"[A-Za-z0-9-]+", name) for name in [args.batch, *args.sources]):
        raise ValueError("invalid survey batch")
    audit = AUDIT.read_bytes()
    report = json.loads(audit)
    osm, feed = OSM.read_bytes(), FEED.read_bytes()
    if (report["distribution"] != "local only" or report["mapSha256"] != hashlib.sha256(osm).hexdigest()
            or report["feedSha256"] != hashlib.sha256(feed).hexdigest()):
        raise ValueError("rebuild the worldwide hardware audit on these inputs")
    records = active(json.loads(feed))
    regions = {s["address"]["country"] for s in records.values()} | {"Ireland & Northern Ireland"}
    selected = {r["id"] for r in report["sites"]
                if r["region"] in regions or records.keys() & set(r["candidates"])}
    if not records or not selected:
        raise ValueError("empty European inventory or map")
    dest = ROOT / args.batch
    # Never overwrite original field notes or carry a previous run's files forward.
    dest.mkdir()
    for batch in args.sources:
        copy_evidence(batch, dest, selected, records)
    reviews = {int(p.stem): inventory_review(p, records[int(p.stem)], report["feedSha256"])
               for p in (dest / "inventory").glob("*.json")}
    subprocess.run(["cargo", "run", "--quiet", "--release", "--locked", "--bin", "survey", "--",
                    OSM, args.batch, ",".join(sorted(selected)), "--hardware-audit", AUDIT], check=True)
    survey = json.loads((dest / "index.json").read_bytes())
    rows = {r["id"]: r for r in survey["sites"]}
    if survey["mapSha256"] != report["mapSha256"] or rows.keys() != selected:
        raise ValueError("survey does not cover the expected OSM snapshot")
    queue = inventory_queue(records, report, rows, reviews)
    pairs = probable_pairs(json.loads(feed), json.loads(osm)["sites"], report)
    for item in queue:
        if item["id"] in pairs:
            item["probable"] = pairs[item["id"]]
    print(len(pairs), "probable OSM objects to inspect")
    if REGISTERS.is_file():
        counts = register_counts(json.loads(REGISTERS.read_bytes()), report)
        for item in queue:
            if item["id"] in counts:
                item["register"] = counts[item["id"]]
    document = {k: report[k] for k in ("distribution", "mapSha256", "feedSha256", "attribution")}
    document.update(sites=queue, batches=args.sources, auditSha256=hashlib.sha256(audit).hexdigest())
    print(len(queue), "active European sites", dict(Counter(s["match"] for s in queue)))
    print(dict(Counter(s.get("layout", "unresolved") for s in queue)))
    print(len(reviews), "inventory reviews", dict(Counter(r["status"] for r in reviews.values())))
    print(sum(bool(s.get("note")) for s in rows.values()), "current reviews",
          sum("stale review" in s["flags"] for s in rows.values()), "stale")
    if any(r.get("scene") for r in rows.values()):
        preview(dest, survey, osm)
        document["previewSha256"] = hashlib.sha256((dest / "photoreal.html").read_bytes()).hexdigest()
    if AUDIT.read_bytes() != audit or OSM.read_bytes() != osm or FEED.read_bytes() != feed:
        raise ValueError("survey inputs changed during the build")
    (dest / "queue.json").write_text(json.dumps(document, indent=2) + "\n")


if __name__ == "__main__":
    main()
