# Private worldwide hardware audit

Use the published OSM explorer snapshot and raw Supercharge.info allSites feed from the README. Keep both local. Run from the repository root.

```sh
cargo run --locked --bin survey -- out/published-sites.json worldwide all --hardware-only out/world-feed.json
```

The offline command replaces only `out/surveys/worldwide/hardware.json`. Keep this file private. It records both input SHA-256 hashes and one row per OSM ID. Retain those exact snapshots for replay. No imagery, Overpass, meshes or viewer build are needed.

Candidates come from the case-insensitive Tesla location ID (Find Us Supercharger path, unique Find Us `location` parameter or guest charging site path) or the numeric OSM reference in allSites. The latter lacks an object type. Shared numbers, conflicting candidates and reverse collisions stay ambiguous, including claims by inactive records. The full map is required for these checks. A 300 m separation limit screens gross mismatches after matching. Nearby sites can still be confused. Inspect the parcel before relying on a match.

| Result | Meaning |
| --- | --- |
| confirmed | One inventory hardware type at an open site. The breakdown sums to capacity and the map count agrees. Any mapped post count also agrees. |
| inventoryOnly | Same single-type checks, with no map count or posts for corroboration. |
| mixed | Multiple reported types with consistent totals. No assignment to individual posts. |
| review | Unique candidate with one or more issues. Issue totals overlap. |
| ambiguous | Multiple claims in either direction. |
| unmatched | No shared identifier or published detail. |

Confirmation is limited to inventory consistency. OSM counts may derive from sockets or posts. Urban is a hardware category. Accessible and trailer-friendly counts can overlap other groups. Power never establishes generation. The explorer V4 hint can trigger review. Dated ground evidence is still needed to verify the installation, mounting and later changes.

Use `candidates` to look up numeric IDs in the raw feed. `unclaimedActive` lists open or expanding records with no candidate on the map. Missing or changed identifiers can cause this even for mapped sites. A station marked permanently closed in OSM stays in review even if the inventory lists it as open. The audit itself writes no scenes. A private survey can use the report for model selection and withhold previews on conflicts.

## Checking former station nodes

A mapper can replace a station pin with a way and reuse its node for a post or a boundary. To check active European conflicts on the same snapshots, start with the plain audit above using `out/site/sites.json` for the map. Then run from the repository root.

```sh
python scripts/conversions.py --fetch
python scripts/atlas.py --conversions out/surveys/worldwide/conversions.json
```

The first command requests small batches of OpenStreetMap revisions for candidate ways and their former nodes. It caches responses privately by map hash under `out/surveys/worldwide/history`. Omit `--fetch` for offline replay after rerunning the plain audit. Keep the cache and the conversions file with the original snapshots. The second command checks both hashes and records the evidence digest. The default audit still works offline without history.

Only a unique Tesla location match can use this evidence. The same changeset must replace the nearby Tesla station node with a station way. A retained node must belong to the boundary or coincide with a mapped charge point. A deleted node needs its original Tesla identifier or a newly created enclosing way with unchanged capacity.

For a two-step post conversion, the way creation must also reduce the old station to one stall. The same mapper must retag that point at the same position within five minutes, in the very next node revision. The original capacity must match the new way, and all three node versions must carry the same Tesla ID as the way. Both changesets are recorded.

A later Find Us rename requires the old station node and the first way revision to share a single ID. No current map marker or inventory record may claim that ID. Check every revision through the current way, up to 20 revisions. Require exactly one ID change, the same charging capacity and a closed station outline retaining at least two original vertices throughout. Record the former ID and the revision that first used the new one.

When no shared edit explains a stale number, the old pin can still be retired. Its complete history, up to 50 revisions, must show that it once mapped a charging station within 50 m and no longer does. It must carry the same Tesla ID as the current station. A pin with no ID or with a former one needs Tesla branding and no other mapped Tesla station within 1 km. No map marker or inventory record may claim the former ID. The station can be a node, way or relation. This link explains the number only.

Conflicting identifiers, reverse claims, capacity discrepancies and mixed hardware still block assignments. The search checks up to fifteen later edits of an unmoved post or untagged boundary node, plus the first twenty and latest way revisions. Missing evidence leaves the original conflict in review.

## Matching explicit station references

OSM edits can move a station URL from `website` to `contact:website`. The extractor accepts a direct HTTPS Find Us Supercharger link there if its location ID is uncontested. For older regional extracts, the world merge checks the identical OSM object and matching capacity before filling a missing URL. A host link or a nearby marker is insufficient. Conversion history checks include both website tags.

For European station ways with no identifier candidate, add `--station-refs` to the conversion step. A numeric OSM `ref:supercharge_info` can identify the inventory record directly. A conflicting Tesla ID, website, different country, changed name or capacity, or more than 50 m of separation prevents the new link. The station must be open, the matching OSM area must be closed and the OSM revision must predate or coincide with the map snapshot. The worldwide collision checks still apply.

The same option links stations that carry no identifier at all when both sources publish the same detail: Tesla's location ID in `ref`, the exact opening date in `start_date`, or the inventory's town in the OSM name, branch, description or city. The row is marked `described` and lists the shared details. The station must also be open, have the same count and country, lie within 50 m and carry no other identifier. No other inventory record in any status, and no other mapped Tesla station, may lie within 1 km of either side. Distance only screens a pair. Without a shared detail it stays unmatched. Review stations in this group by hand if two sources could have copied the same mistake.

For France, optionally add `--irve PATH_TO_CSV --metadata PATH_TO_JSON`. Keep the [Tesla France operator CSV](https://www.data.gouv.fr/datasets/infrastructures-de-recharge-pour-vehicules-electriques-organisation-tesla-5) and its corresponding [dataset metadata](https://www.data.gouv.fr/api/1/datasets/62ea8cd6af9f2e745fa84023/) private. The analysis checksum and byte length must match the release. The audit records the resource ID, URL, attribution and SHA-256 digest. Use `ref:EU:EVSE` to look up the complete roaming code and read the separate local station ID. Require unique station and port identifiers and distinct local stall labels. Count conflicts and duplicated labels need manual review.

An IRVE link requires the former station node's deletion and the way's creation by the same mapper in the same changeset. Check the name, references, capacity and retained vertices across every way revision, up to twenty. A simultaneous capacity change must preserve both the roaming code and opening date. An operator reference supplies no post geometry. Keep any contrary field report visible on the private pin even after the inventory identity is known.
