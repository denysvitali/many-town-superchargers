"""Add worldwide OSM coverage to the regional explorer without mixing providers."""
import argparse
import json
import re
import subprocess
import time
from collections import Counter
from pathlib import Path

from shapely import Point, Polygon, STRtree
from shapely.geometry import shape

from explorer import distance, genuine, layout, number, power, sites, station_name
from regional import bay_corners, destination_only, is_tesla, tesla_contact, tesla_id, tesla_website, write

API = "https://overpass-api.de/api/interpreter"
INDEX = "https://download.geofabrik.de/index-v1.json"
QUERY = """[out:json][timeout:120];
(
 nwr["brand:wikidata"="Q17089620"];
 nwr["socket:tesla_supercharger"];
 nwr["socket:tesla_supercharger_ccs"];
 nwr["ref:tesla"];
 nwr["amenity"="charging_station"]["name"~"Supercharger|特斯拉|超級充電|超级充电|슈퍼차저|スーパーチャージャー",i];
 nwr["amenity"="charging_station"]["brand"~"Tesla|特斯拉",i];
 nwr["amenity"="charging_station"]["operator"~"Tesla|特斯拉",i];
 nwr["amenity"="charging_station"]["network"~"Tesla|特斯拉",i];
)->.candidates;
(way.candidates["amenity"="charging_station"]["surface"];
 rel.candidates["amenity"="charging_station"]["type"="multipolygon"];)->.surfaced;
(.candidates; - .surfaced;);
out center;
.surfaced out geom;
"""


def download(url, *args):
    return json.loads(subprocess.check_output([
        "curl", "-fsSL", "--retry", "2", "--retry-connrefused", "--retry-delay", "30", "--max-time", "160",
        "-A", "many-town-superchargers/1.0 (+https://github.com/denysvitali/many-town-superchargers)",
        url, *args,
    ]))


def region_index():
    """curl's normal HTTP retries do not include failure to connect (exit 7)."""
    for delay in (5, 20):
        try:
            return download(INDEX)
        except subprocess.CalledProcessError as error:
            if error.returncode != 7:
                raise
            time.sleep(delay)
    return download(INDEX)


class Regions:
    """Extract areas overlap. Prefer country tags, then the most interior match."""

    def __init__(self, index):
        self.names = []
        self.codes = []
        self.areas = []
        for item in index["features"]:
            props = item["properties"]
            codes = props.get("iso3166-1:alpha2", [])
            if not codes or not item.get("geometry"):
                continue
            self.names.append(props["name"])
            self.codes.append(codes)
            self.areas.append(shape(item["geometry"]))
        self.tree = STRtree(self.areas)

    def lookup(self, at, country):
        point = Point(*reversed(at))
        matches = self.tree.query(point, predicate="intersects")
        if not len(matches):
            return country or "Other regions", None
        i = max(matches, key=lambda j: (
            country in self.codes[j], point.distance(self.areas[j].boundary)
        ))
        codes = self.codes[i]
        return self.names[i], country if country in codes else codes[0] if len(codes) == 1 else None


def tesla_dc_station(tags):
    """Tesla-operated CCS hubs can carry a partner's name instead of the network."""
    if tags.get("amenity") != "charging_station":
        return False
    capacity = tags.get("capacity", "")
    ccs = tags.get("socket:type2_combo", "")
    brand = tags.get("brand", "").casefold()
    operator = tags.get("operator", "").casefold()
    operated = operator in ("tesla", "tesla, inc.")
    output = tags.get("socket:type2_combo:output")
    if not capacity or not ccs:
        # Some operators supply only a CCS rating or an EVSE station reference.
        # Do not interpret a Tesla hotel charger or a mixed hub as a DC bank.
        network = tags.get("network", "").casefold()
        if (not operated or brand not in ("", "tesla") or network not in ("", "tesla")
                or tags.get("brand:wikidata", "Q478214") != "Q478214"
                or tags.get("capacity:motorcar") not in (None, capacity or ccs)
                or "destination" in tags.get("description", "").casefold()
                or any(key.startswith("socket:") and key.split(":")[1] != "type2_combo"
                       and value not in ("no", "0") for key, value in tags.items())):
            return False
        if capacity:
            return ((number(capacity) or 0) >= 2 and "socket:type2_combo" not in tags
                    and (power({"socket:type2_combo:output": output or ""}) or 0) >= 100)
        return (network == "tesla" and "capacity" not in tags and (number(ccs) or 0) >= 2
                and re.fullmatch(r"FR\*TSL\*P[1-9][0-9]*", tags.get("ref:EU:EVSE", "")) is not None
                and (output is None or (power({"socket:type2_combo:output": output}) or 0) >= 100))
    if not ccs.isdecimal() or int(ccs) < 2 or capacity != ccs:
        return False
    own = brand == "tesla" and (operated or (
        not operator and tags.get("brand:wikidata") == "Q478214"))
    partner = operated and brand in ("ev on the move", "ev point")
    if not (own or partner):
        return False
    if output is None:
        # An unlabelled CCS row needs explicit Tesla operation and branding.
        return own and operated and not power(tags)
    return (power({"socket:type2_combo:output": output}) or 0) >= 100


def legacy_name(tags):
    """Require independent operator, station identifier and DC evidence."""
    if (tags.get("name") != "Tesla Destination Charger"
            or tags.get("operator") != "Tesla"
            or tags.get("amenity") != "charging_station"
            or not tags.get("capacity", "").isdecimal()
            or tags.get("socket:type2_combo") != tags["capacity"]
            or (power({"socket:type2_combo:output": tags.get("socket:type2_combo:output", "")}) or 0) < 100):
        return False
    web = tags.get("website", "")
    if tags.get("brand") == "Tesla Supercharger":
        return (tags.get("brand:wikidata") == "Q17089620" and tags.get("ref:tesla")
                and tesla_id({"website": web}) == tags["ref:tesla"])
    return (tags.get("brand") == "Tesla" and tags.get("brand:wikidata") == "Q478214"
            and tags.get("operator:wikidata") == "Q478214" and not tags.get("ref:tesla")
            and re.fullmatch(r"https://(?:www\.)?tesla\.com/(?:[a-zA-Z_]+/)?findus\?location=[1-9][0-9]*",
                             web) is not None)


def unconfirmed_type2(tags):
    """A small tethered Type 2 installation needs independent DC evidence.

    Early European Superchargers can also use the Type 2 connector. Keep
    station references, high-power ratings, mixed sockets and larger banks.
    Check only complete OSM tags because compact regional extracts omit keys.
    """
    count = tags.get("socket:type2_cable")
    return (tags.get("amenity") == "charging_station" and count in ("1", "2")
            and tags.get("capacity") == count
            and tags.get("capacity:motorcar", count) == count
            and not any(tags.get(key) for key in (
                "ref:tesla", "ref:supercharge_info", "ref:EU:EVSE", "website",
                "charge_point:output", "capacity:charging", "model"))
            and not any(k.startswith("socket:") and k != "socket:type2_cable"
                        and v not in ("no", "0") for k, v in tags.items()))


def extract(data):
    if data.get("remark") or "openstreetmap.org" not in data["osm3s"]["copyright"]:
        raise ValueError("incomplete or unattributed Overpass snapshot")
    doc = {"source": "world", "stations": [], "posts": [], "nearby": {"points": [], "bays": []}}
    countries = {}
    for e in data["elements"]:
        tags = e.get("tags", {}).copy()
        if legacy_name(tags):
            tags["name"] = "Tesla Supercharger"
        names = " ".join(tags.get(k, "") for k in ("name", "brand", "operator", "network"))
        if re.search("目的地|destination", names, re.I):
            continue
        if (("特斯拉" in names and re.search("超级充电|超級充電|超充", names))
                or ("Tesla" in names and re.search("슈퍼차저|スーパーチャージャー", names))):
            tags["name"] = tags.get("name", "") + " · Tesla Supercharger"
        if tags.get("network:wikidata") == "Q17089620":
            tags["network"] = "Tesla Supercharger"
        if not is_tesla(tags):
            if not tesla_dc_station(tags):
                continue
            if not tags.get("name"):
                tags["name"] = (tags.get("brand") or "Tesla") + " Supercharger"
        if not genuine(tags) or unconfirmed_type2(tags):
            continue
        outline = None
        geom = e.get("geometry", [])
        if (e["type"] == "way" and tags.get("amenity") == "charging_station"
                and len(geom) >= 4 and all(geom) and geom[0] == geom[-1]):
            ring = [[p["lat"], p["lon"]] for p in geom]
            if Polygon(ring).is_valid:
                outline = ring
        pos = e.get("center", e)
        if "bounds" in e:
            bounds = e["bounds"]
            pos = {k: (bounds["min" + k] + bounds["max" + k]) / 2 for k in ("lat", "lon")}
        elif outline:
            pos = {k: (min(p[k] for p in geom) + max(p[k] for p in geom)) / 2
                   for k in ("lat", "lon")}
        if "lat" not in pos or "lon" not in pos:
            continue  # Empty relations have no position.
        at = [pos["lat"], pos["lon"]]
        if not (-85 <= at[0] <= 85 and -180 <= at[1] <= 180):
            raise ValueError("invalid station coordinates")
        key = f'{e["type"]}/{e["id"]}'
        countries[key] = tags.get("addr:country", "").upper()
        if tags.get("name") in (None, "Tesla", "Tesla Supercharger", "Supercharger"):
            city = ", ".join(filter(None, (tags.get("addr:city"), tags.get("addr:state"))))
            place = tags.get("branch") or city or tags.get("addr:street")
            if place:
                tags["name"] = f"{place} · Tesla Supercharger"
        if tags.get("amenity") == "charging_station":
            doc["stations"].append(dict(id=key, lat_lon=at, tags=tags, outline=outline))
        elif e["type"] == "node" and tags.get("man_made") == "charge_point":
            doc["posts"].append(dict(node=e["id"], lat_lon=at, tags=tags, version=0))
    return sites([doc]), countries


def station_areas(element):
    """Accept only closed, disjoint outer rings. Never fill holes or join islands."""
    from shapely import MultiPolygon
    from shapely.ops import linemerge

    lines = []
    for member in element.get("members", []):
        geom = member.get("geometry", [])
        if (member["type"] != "way" or member.get("role") != "outer"
                or len(geom) < 2 or not all(geom)):
            return None
        lines.append([(p["lat"], p["lon"]) for p in geom])
    if not lines:
        return None
    merged = linemerge(lines)
    rings = list(getattr(merged, "geoms", [merged]))
    if not all(r.is_ring for r in rings):
        return None
    area = MultiPolygon([Polygon(r) for r in rings])
    return area if area.is_valid else None


def replace_groups(regional, worldwide, data):
    """Resolve loose regional post clusters using explicit OSM station relations."""
    elements = {f"{e['type']}/{e['id']}": e for e in data["elements"]}
    original = {s["id"] for s in regional}
    partitions = []
    occurrences = Counter(tuple(p[:2]) for s in regional for p in s.get("posts", []))
    for site in worldwide:
        key = site["id"]
        if key in original or not key.startswith("relation/") or not site.get("posts"):
            continue
        relation = elements[key]
        tags = relation["tags"]
        if (tags.get("type") != "multipolygon" or tags.get("amenity") != "charging_station"
                or tags.get("capacity") != str(len(site["posts"]))):
            continue
        area = station_areas(relation)
        if area is not None:
            partitions.append((site, area))
    result = []
    for group in regional:
        element = elements.get(group["id"], {})
        if (element.get("tags", {}).get("man_made") != "charge_point"
                or element["tags"].get("amenity") == "charging_station"
                or any(group.get(k) for k in ("web", "outline", "bays", "pairs"))
                or not group.get("posts")):
            result.append(group)
            continue
        points = {tuple(p[:2]) for p in group["posts"]}
        covered = set()
        replacements = []
        for site, area in partitions:
            inside = {p for p in points if area.covers(Point(p))}
            if not inside:
                continue
            if (inside & covered or len(inside) != len(site["posts"])
                    or inside != {tuple(p[:2]) for p in site["posts"]}):
                break
            covered.update(inside)
            replacements.append(dict(site, region=group["region"]))
        else:
            if len(covered) == len(group["posts"]) and all(occurrences[p] == 1 for p in covered):
                result.extend(replacements)
                continue
        result.append(group)
    return result


def rejoin_posts(rows, elements):
    """Some post groups still link to the original station after a Find Us rename."""
    # A shared town or a nearby pin is insufficient. Every individual mapped
    # point must still carry the old ID and be inside the new station outline.
    posts = {}
    stations = {}
    owners = Counter((tesla_id({"website": s.get("web", "")}) or "").lower() for s in rows.values())
    post_count = Counter()
    for element in elements:
        tags = element.get("tags", {})
        ref = (tesla_id(tags) or "").lower()
        if not ref or tags.get("ref:tesla", ref).lower() != ref:
            continue
        if (element["type"] == "node" and tags.get("man_made") == "charge_point"
                and tags.get("amenity") != "charging_station" and genuine(tags)):
            posts.setdefault((element["lat"], element["lon"]), []).append((element["id"], ref))
            post_count[ref] += 1
        elif (element["type"] == "way" and tags.get("amenity") == "charging_station"
              and ref.endswith("-selfservedemodrive") and genuine(tags)):
            key = f'way/{element["id"]}'
            if (key in rows
                    and (tesla_id({"website": rows[key].get("web", "")}) or "").lower() == ref):
                old = ref.removesuffix("-selfservedemodrive") + "supercharger"
                stations.setdefault(old, []).append((rows[key], number(tags.get("capacity"))))

    for key, group in list(rows.items()):
        points = [tuple(p[:2]) for p in group.get("posts", [])]
        old = (tesla_id({"website": group.get("web", "")}) or "").lower()
        choices = stations.get(old, [])
        if (len(choices) != 1 or owners[old] != 1 or post_count[old] != len(points)
                or len(points) < 2 or len(set(points)) != len(points)
                or not key.startswith("node/") or group.get("outline") or group.get("pairs")
                or any(group.get(k) for k in ("v4", "pavers", "blockPaving"))):
            continue
        area, count = choices[0]
        ring = area.get("outline", [])
        if (len(ring) < 4 or ring[0] != ring[-1]
                or count != len(points) or area.get("stalls") != count or group.get("stalls") != count
                or group.get("region") != area.get("region")):
            continue
        shape = Polygon(ring)
        if not shape.is_valid or not all(shape.contains(Point(p)) for p in points):
            continue
        if any(len(posts.get(p, [])) != 1 or posts[p][0][1] != old for p in points):
            continue
        if key not in {f"node/{posts[p][0][0]}" for p in points}:
            continue
        if area.get("posts"):
            # A previously enriched regional snapshot can already contain this
            # exact join. Retain its bays, headings and scenery on replay.
            mapped = [tuple(p[:2]) for p in area["posts"]]
            if (len(mapped) == count and set(mapped) == set(points)
                    and not any(group.get(k) for k in ("bays", "parkingSpaces", "parkingLots"))):
                del rows[key]
            continue
        bays = area.get("bays", []) + group.get("bays", [])
        turns, spaces = layout(area["at"], points, bays, shape)
        if len(spaces) != len(bays):
            continue
        joined = dict(area, posts=[[*p, h] for p, h in zip(points, turns, strict=True)])
        joined.pop("axis", None)
        if spaces:
            joined["bays"] = spaces
        for field in ("parkingSpaces", "parkingLots"):
            if group.get(field):
                joined[field] = area.get(field, []) + group[field]
        rows[area["id"]] = joined
        del rows[key]


def merge(regional, data, index):
    if regional.get("license") != "ODbL-1.0" or "OpenStreetMap" not in regional["attribution"]:
        raise ValueError("expected OSM explorer data")
    worldwide, tags = extract(data)
    regions = Regions(index)
    rich = replace_groups(regional["sites"], worldwide, data)
    # Compacted regional extracts can omit socket details or motorcar counts.
    # Resolve only the identical station object, never a neighbouring pin.
    station_tags = {f'{e["type"]}/{e["id"]}': e["tags"] for e in data["elements"]
                    if e.get("tags", {}).get("amenity") == "charging_station"}
    ids = {}
    for s in rich:
        raw = station_tags.get(s["id"], {})
        if not s.get("posts") and (destination_only(raw) or unconfirmed_type2(raw)):
            continue
        if not s.get("stalls") and not raw.get("capacity"):
            if count := number(raw.get("capacity:motorcar")):
                s = dict(s, stalls=count)
        if not s.get("name") and (name := station_name(raw)):
            s = dict(s, name=name)
        # Earlier regional extracts did not retain contact:website.
        if (not s.get("web") and (contact := tesla_contact(raw))
                and genuine(raw) and tesla_website(raw) == contact
                and s.get("stalls") and s["stalls"] == number(raw.get("capacity"))):
            s = dict(s, web=contact)
        ids[s["id"]] = s
    # A station outline and a POI can represent the same location. Keep the
    # regional feature (including its links, surveyed bays and individual posts).
    by_lat = {}
    for s in ids.values():
        by_lat.setdefault(round(s["at"][0], 2), []).append(s)
    for s in worldwide:
        key = round(s["at"][0] * 100)
        nearby = (other for i in range(key - 1, key + 2) for other in by_lat.get(i / 100, []))
        if s["id"] in ids or any(
            distance(s["at"], other["at"]) < 40
            and not (s.get("web") and other.get("web") and s["web"] != other["web"])
            for other in nearby
        ):
            continue
        s["region"], code = regions.lookup(s["at"], tags.get(s["id"], ""))
        if code:
            s["countryCode"] = code
        ids[s["id"]] = s
    rejoin_posts(ids, data["elements"])
    stamp = data["osm3s"]["timestamp_osm_base"]
    return dict(regional, updated=min(regional["updated"], stamp), worldUpdated=stamp,
                sites=sorted(ids.values(), key=lambda s: s["id"]))


def parking_query(sites):
    # One bounded query around OSM objects, never a polyline connecting station pins.
    groups = []
    for kind in ("node", "way", "relation"):
        ids = [s["id"].split("/")[1] for s in sites
               if s.get("posts") and re.fullmatch(kind + r"/[0-9]+", s["id"])]
        if ids:
            groups.append(kind + "(id:" + ",".join(ids) + ");")
    if not groups:
        return None
    return ("[out:json][timeout:65];(" + "".join(groups)
            + ')->.stations;way(around.stations:75)["amenity"~"^(parking_space|parking)$"];out geom;')


def add_parking(sites, data):
    """Keep ordinary surface spaces separate from station capacity and bay matching."""
    if data.get("remark") or "openstreetmap.org" not in data["osm3s"]["copyright"]:
        raise ValueError("incomplete parking response")
    mapped = [s for s in sites if s.get("posts")]
    for item in data["elements"]:
        tags = item.get("tags", {})
        geom = item.get("geometry", [])
        if (len(geom) < 4 or not all(geom) or geom[0] != geom[-1]
                or tags.get("location") in ("underground", "indoor") or tags.get("level", "0") != "0"):
            continue
        ring = [[p["lat"], p["lon"]] for p in geom[:-1]]
        lot = tags.get("amenity") == "parking"
        if lot:
            if tags.get("parking", "surface") != "surface" or not Polygon(ring).is_valid:
                continue
        else:
            if (tags.get("amenity") != "parking_space"
                    or tags.get("parking_space", "normal") not in ("normal", "disabled", "parent")
                    or tags.get("capacity", "1") != "1" or "capacity:charging" in tags):
                continue
            ring = bay_corners(ring)
            if not ring:
                continue
        for site in mapped:
            if abs(site["at"][0] - ring[0][0]) > (.006 if lot else .0015):
                continue
            if lot:
                if min(distance(site["at"], p) for p in ring) < 130 or Polygon(ring).covers(Point(site["at"])):
                    site.setdefault("parkingLots", []).append(ring)
            elif any(distance(post[:2], ring[0]) < 85 for post in site["posts"]):
                site.setdefault("parkingSpaces", []).append(ring)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("regional", type=Path)
    parser.add_argument("--overpass", type=Path)
    parser.add_argument("--regions", type=Path)
    parser.add_argument("--parking", type=Path)
    parser.add_argument("--output", type=Path, default=Path("out/site/sites.json"))
    args = parser.parse_args()
    index = json.loads(args.regions.read_text()) if args.regions else region_index()
    data = (json.loads(args.overpass.read_text()) if args.overpass else
            download(API, "-G", "--data-urlencode", "data=" + QUERY))
    result = merge(json.loads(args.regional.read_text()), data, index)
    query = parking_query(result["sites"])
    if args.parking:
        add_parking(result["sites"], json.loads(args.parking.read_text()))
    elif query and not args.overpass:
        add_parking(result["sites"], download(API, "-G", "--data-urlencode", "data=" + query))
    counts = Counter(s["region"] for s in result["sites"])
    if len(result["sites"]) < 5000 or len(counts) < 40:
        raise ValueError("worldwide snapshot incomplete, keeping previous deployment")
    write(args.output, result)
    print(len(result["sites"]), "sites", len(counts), "regions", counts)


if __name__ == "__main__":
    main()
