"""Private station IDs from tagged OSM ways and Tesla's French IRVE register."""
import csv
import hashlib
import io
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime

from explorer import distance, genuine
from regional import references

DATASET = "62ea8cd6af9f2e745fa84023"
RIVAL_M = 1000


def irve(payload, metadata):
    """Read an operator release only if its analysed digest and length agree."""
    if metadata.get("id") != DATASET:
        raise ValueError("expected Tesla France IRVE metadata")
    digest = hashlib.sha1(payload, usedforsecurity=False).hexdigest()
    resources = [r for r in metadata["resources"]
                 if r.get("extras", {}).get("analysis:checksum") == digest
                 and r["extras"].get("analysis:content-length") == len(payload)
                 and r["url"].startswith("https://static.data.gouv.fr/resources/")]
    if len(resources) != 1:
        raise ValueError("unrecognised IRVE file or stale resource metadata")
    provenance = dict(dataset=DATASET, resource=resources[0]["id"], url=resources[0]["url"],
                      sha256=hashlib.sha256(payload).hexdigest(), attribution="Tesla via data.gouv.fr")
    table = defaultdict(list)
    identities = defaultdict(set)
    ports = Counter()
    for row in csv.DictReader(io.StringIO(payload.decode("cp1252")), delimiter=";"):
        ref, local = row["id_station_itinerance"], row["id_station_local"]
        if (row["nom_operateur"] != "TESLA France SARL" or row["nom_enseigne"] != "TESLA SUPERCHARGER"
                or not local or not ref):
            raise ValueError("unexpected IRVE operator or station identifier")
        table[ref].append(row)
        identities[local].add(ref)
        ports[row["id_pdc_itinerance"]] += 1
    result = {}
    for ref, rows in table.items():
        first = rows[0]
        local = first["id_station_local"]
        if (len(identities[local]) != 1
                or any(len({r[key] for r in rows}) != 1 for key in
                       ["id_station_local", "nom_station", "coordonneesXY", "date_maj"])
                or any(not r["id_pdc_local"] or not r["id_pdc_itinerance"]
                       or ports[r["id_pdc_itinerance"]] != 1 or r["nbre_pdc"] != "1" for r in rows)
                or len({r["id_pdc_local"] for r in rows}) != len(rows)):
            continue
        # This operator mixes both axis orders in one file. The ranges cannot
        # overlap in metropolitan France, so the order is unambiguous. Never
        # derive a local ID from the roaming code or use a port as geometry.
        point = json.loads(first["coordonneesXY"])
        if len(point) == 2 and 41 <= point[1] <= 52 and -6 <= point[0] <= 10:
            point.reverse()
        if len(point) != 2 or not (41 <= point[0] <= 52 and -6 <= point[1] <= 10):
            continue
        result[ref] = dict(local=local, capacity=len(rows), at=point,
                           updated=date.fromisoformat(first["date_maj"]).isoformat())
    if not result:
        raise ValueError("no consistent stations in operator release")
    return result, provenance


def station(tags, name, capacity):
    return (tags.get("amenity") == "charging_station" and genuine(tags)
            and name and tags.get("name") == name and tags.get("capacity") == str(capacity))


def area(edit):
    ns = edit.get("nodes", [])
    return edit.get("visible") is not False and len(set(ns)) >= 3 and ns[0] == ns[-1]


def replacement(site, proof, old, deleted, versions):
    """A deleted station must be replaced in one edit and remain the same area."""
    first = versions[0]
    tags = old.get("tags", {})
    ref, local = proof["ref"], proof["locationId"]
    if not (deleted.get("visible") is False and old.get("visible") is not False
            and old["id"] == deleted["id"] and old["version"] + 1 == deleted["version"]
            and deleted["changeset"] == first["changeset"] and first["version"] == 1
            and first.get("uid") and first["uid"] == deleted.get("uid")
            and distance(site["at"], [old["lat"], old["lon"]]) <= 50
            and station(tags, site["name"], tags.get("capacity"))
            and re.fullmatch("[1-9][0-9]*", tags.get("capacity", ""))
            and re.sub(r"tesla|supercharg(?:er|eur)|[^a-z]", "", site["name"].lower())
            and references(tags) <= {local}
            and tags.get("ref:EU:EVSE", ref) == ref):
        return None
    # A simultaneous expansion must retain its explicit ID and opening date.
    if tags["capacity"] != str(site["stalls"]) and not (
        tags.get("ref:EU:EVSE") == first["tags"].get("ref:EU:EVSE") == ref
        and tags.get("start_date") and tags["start_date"] == first["tags"].get("start_date")
    ):
        return None
    original = set(first["nodes"])
    tagged = False
    for i, way in enumerate(versions, 1):
        current = way.get("tags", {})
        if not (way["id"] == first["id"] and way["version"] == i and area(way)
                and len(original.intersection(way["nodes"])) >= 2
                and station(current, site["name"], site["stalls"])
                and references(current) <= {local} and not current.get("ref:supercharge_info")):
            return None
        if "ref:EU:EVSE" in current:
            tagged = True
        if tagged and current.get("ref:EU:EVSE") != ref:
            return None
    if tagged:
        return dict(node=deleted["id"], nodeVersion=deleted["version"], changeset=deleted["changeset"],
                    wayVersion=1, locationId=local, link="deleted")
    return None


def words(text):
    plain = unicodedata.normalize("NFKD", text.casefold())
    return " " + " ".join(re.findall(r"[^\W_]+", "".join(c for c in plain if not unicodedata.combining(c)))) + " "


def facts(tags, record):
    """Published details shared by both sources. Position and count are not among them."""
    found = []
    loc = record["locationId"]
    if re.fullmatch("[0-9]{4,}", loc) and tags.get("ref") == loc:
        found.append("ref")
    if record.get("dateOpened") and tags.get("start_date") == record["dateOpened"]:
        found.append("start_date")
    town = words(re.sub(r"\[.*?\]|\(.*?\)", "", record["name"]).split(",")[0])
    if len(town) > 4 and any(town in words(tags.get(k, "")) for k in
                             ("name", "branch", "description", "addr:city", "object:city")):
        found.append("town")
    return found


def described(report, osm, records, load, regions, taken):
    """Link an isolated station when a published detail names it as well.

    Distance only screens: without a shared detail, or with any other Tesla
    station near either side, the pair stays unmatched.
    """
    sites = {s["id"]: s for s in osm["sites"]}
    stamp = datetime.fromisoformat(osm["worldUpdated"])
    pairs = {}
    near = [(r, [r["gps"]["latitude"], r["gps"]["longitude"]]) for r in records.values() if r.get("gps")]

    def around(at, metres):
        return ([r for r, p in near if abs(p[0] - at[0]) < .02 and distance(at, p) <= metres],
                [s for s in osm["sites"] if abs(s["at"][0] - at[0]) < .02 and distance(at, s["at"]) <= metres])

    for row in report["sites"]:
        site = sites[row["id"]]
        if (row["result"] != "unmatched" or row["region"] not in regions or row["id"] in taken
                or site.get("web") or not site.get("stalls")):
            continue
        close, _ = around(site["at"], 50)
        if len(close) != 1:
            continue
        record, = close
        address, loc = record["address"], record.get("locationId")
        if (record["status"] != "OPEN" or record.get("osmId") or not loc
                or not re.fullmatch(r"[a-zA-Z0-9_-]+", loc) or address["region"] != "Europe"
                or address["country"] != site["region"] or record["stallCount"] != site["stalls"]):
            continue
        rivals = [around(p, RIVAL_M) for p in
                  (site["at"], [record["gps"]["latitude"], record["gps"]["longitude"]])]
        if all(len(rs) == len(ss) == 1 for rs, ss in rivals):
            pairs[row["id"]] = record
    result = {}
    for kind in ("node", "way", "relation"):
        keys = [(int(k.split("/")[1]), 0) for k in pairs if k.startswith(kind + "/")]
        for (number, _), element in load(kind, keys).items():
            key = f"{kind}/{number}"
            tags, record = element.get("tags", {}), pairs[key]
            loc = record["locationId"].lower()
            if (element.get("visible") is False or datetime.fromisoformat(element["timestamp"]) > stamp
                    or tags.get("amenity") != "charging_station" or not genuine(tags)
                    or references(tags) - {loc}
                    or tags.get("ref:supercharge_info", str(record["id"])) != str(record["id"])):
                continue
            if shared := facts(tags, record):
                result[key] = dict(kind="described", facts=shared, inventoryId=record["id"],
                                   locationId=loc, version=element["version"])
    return result


def station_refs(report, osm, records, load, register):
    """Examine tags on unmatched European stations only. Never rank by proximity."""
    regions = {r["address"]["country"] for r in records.values()
               if r["address"]["region"] == "Europe" and r["address"]["country"] != "Morocco"
               and r["status"] in ("OPEN", "EXPANDING")} | {"Ireland & Northern Ireland"}
    sites = {s["id"]: s for s in osm["sites"]}
    stamp = datetime.fromisoformat(osm["worldUpdated"])
    ways = load("way", [(int(s["id"][4:]), 0) for s in report["sites"]
                        if s["id"].startswith("way/") and s["region"] in regions
                        and s["result"] == "unmatched"])
    by_id = defaultdict(list)
    for r in records.values():
        if r.get("locationId"):
            by_id[r["locationId"].lower()].append(r)
    result, investigate = {}, {}
    for (number, _), way in ways.items():
        key = f"way/{number}"
        site, tags = sites[key], way.get("tags", {})
        if (not area(way) or not site.get("outline") or not site.get("stalls")
                or datetime.fromisoformat(way["timestamp"]) > stamp
                or not station(tags, site.get("name"), site["stalls"])
                or site.get("web") or tags.get("website")):
            continue
        ref, code = tags.get("ref:supercharge_info"), tags.get("ref:EU:EVSE")
        if ref and not code and re.fullmatch("[1-9][0-9]*", ref):
            record = records.get(int(ref))
            if record is None:
                continue
            proof = dict(kind="ref:supercharge_info", ref=ref)
        elif (not ref and code and site["region"] == "France" and way["version"] <= 20
              and re.fullmatch(r"FR\*TSL\*P[A-Z0-9]+", code)):
            entry = register.get(code.replace("*", ""))
            if (not entry or entry["capacity"] != site["stalls"]
                    or len(by_id[entry["local"].lower()]) != 1
                    or distance(site["at"], entry["at"]) > 50
                    or date.fromisoformat(entry["updated"]) > stamp.date()):
                continue
            record, = by_id[entry["local"].lower()]
            if not record.get("osmId"):
                continue
            proof = dict(kind="ref:EU:EVSE", ref=code, updated=entry["updated"])
        else:
            continue
        address = record["address"]
        loc, gps = record.get("locationId"), record.get("gps")
        if (not loc or not gps or address["region"] != "Europe" or record["status"] != "OPEN"
                or address["country"] != site["region"] or site["stalls"] != record["stallCount"]
                or references(tags) - {loc.lower()} or not re.fullmatch(r"[a-zA-Z0-9_-]+", loc)
                or distance(site["at"], [gps["latitude"], gps["longitude"]]) > 50):
            continue
        proof.update(inventoryId=record["id"], locationId=loc.lower(), version=way["version"])
        if code:
            investigate[number] = (record["osmId"], proof)
        else:
            result[key] = proof
    nodes = load("node", [(n, 0) for n, _ in investigate.values()])
    previous = load("node", [(n, d["version"]-1) for (n, _), d in nodes.items()
                             if d["version"] > 1 and d.get("visible") is False])
    history = load("way", [(w, v) for w in investigate for v in range(1, ways[w, 0]["version"])])
    for w, (n, proof) in investigate.items():
        key, deleted = f"way/{w}", nodes[n, 0]
        old = previous.get((n, deleted["version"] - 1))
        if old is None or datetime.fromisoformat(deleted["timestamp"]) > stamp:
            continue
        versions = [history[w, v] for v in range(1, ways[w, 0]["version"])] + [ways[w, 0]]
        if link := replacement(sites[key], proof, old, deleted, versions):
            result[key] = dict(proof, conversion=link)
    result.update(described(report, osm, records, load, regions, result))
    return result
