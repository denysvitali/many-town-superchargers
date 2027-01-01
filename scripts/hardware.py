"""Interpret explicit OSM evidence for the explorer's site-wide appearance flags."""

import re

MODELS = ("manufacturer:model", "model", "model:name", "manufacturer:model:name")
GENERATIONS = ("generation", "manufacturer:generation", "model:generation",
               "supercharger:generation", "tesla:supercharger:generation")
FIELDS = ("manufacturer", "surface", *MODELS, *GENERATIONS)
SURFACES = {"grass_paver": "pavers", "grass_pavers": "pavers",
            "paving_stones": "blockPaving", "block_paving": "blockPaving"}

# Match a whole model, never a substring of a part number, comment or mixed list.
V4 = re.compile(r"(?:tesla )?(?:supercharger )?(?:v|version|gen|generation) ?4(?: supercharger)?")


def outputs(tags):
    """Individual socket or charge point ratings, excluding station totals."""
    return [
        round(float(kw.replace(",", ".")))
        for k, v in tags.items()
        if (k.startswith("socket:") or k == "charge_point:output")
        and k.endswith(":output") and "type2:" not in k and "tesla_destination:" not in k
        for kw in re.findall(r"(\d+(?:[.,]\d+)?)\s*kW", v, re.IGNORECASE)
    ]


def high_power(tags):
    ratings = outputs(tags)
    return min(ratings) > 250 if ratings else None


def normalized(value):
    return re.sub(r"[ _-]+", " ", value.strip().lower())


def explicit_v4(tags):
    """Unknown and mixed model strings veto a site-wide inference."""
    make = normalized(tags.get("manufacturer", "tesla"))
    if make not in ("tesla", "tesla inc", "tesla inc.", "tesla, inc.", "tesla motors"):
        return False
    values = {k: normalized(tags[k]) for k in MODELS + GENERATIONS if k in tags}
    for key in MODELS:
        if values.get(key) in ("supercharger", "tesla supercharger"):
            del values[key]
    if not values:
        return None
    return all(V4.fullmatch(v) or (k in GENERATIONS and v == "4")
               for k, v in values.items())


def consensus(stations, posts, read, complete):
    """Require a station declaration or agreement on every mapped post."""
    station = [read(t) for t in stations]
    points = [read(t) for t in posts]
    known = {v for v in station + points if v is not None}
    if len(known) > 1:
        return False
    if not known:
        return None
    if not any(v is not None for v in station) and (None in points or not complete):
        return False
    return known.pop()


def paving(tags):
    return SURFACES.get(tags["surface"], False) if "surface" in tags else None


def apply_hardware(site, station_tags, post_tags):
    """Use only tags from the station and the posts actually included in the layout."""
    complete = len(post_tags) == site.get("stalls", len(post_tags))
    generation = consensus(station_tags, post_tags, explicit_v4, complete)
    if generation is None:
        generation = consensus(station_tags, post_tags, high_power, complete)
    if generation is False:
        site.pop("v4", None)
    elif generation:
        site["v4"] = True

    if site.get("outline") and site.get("posts"):
        surface = consensus(station_tags, post_tags, paving, complete)
        if surface:
            site[surface] = True
