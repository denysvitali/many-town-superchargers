# Private worldwide hardware audit

Use the published OSM explorer snapshot and raw Supercharge.info allSites feed from the README. Keep both local. Run from the repository root.

```sh
cargo run --locked --bin survey -- out/published-sites.json worldwide all --hardware-only out/world-feed.json
```

The offline command replaces only `out/surveys/worldwide/hardware.json`. Keep this file private. It records both input SHA-256 hashes and one row per OSM ID. Retain those exact snapshots for replay. No imagery, Overpass, meshes or viewer build are needed.

Candidates come from the case-insensitive Tesla Find Us Supercharger location ID or the numeric OSM reference in allSites. The latter lacks an object type. Shared numbers, conflicting candidates and reverse collisions stay ambiguous, including claims by inactive records. The full map is required for these checks. A 300 m separation limit screens gross mismatches after matching. Nearby sites can still be confused. Inspect the parcel before relying on a match.

| Result | Meaning |
| --- | --- |
| confirmed | One inventory hardware type at an open site. The breakdown sums to capacity and the map count agrees. Any mapped post count also agrees. |
| inventoryOnly | Same single-type checks, with no map count or posts for corroboration. |
| mixed | Multiple reported types with consistent totals. No assignment to individual posts. |
| review | Unique candidate with one or more issues. Issue totals overlap. |
| ambiguous | Multiple claims in either direction. |
| unmatched | No shared identifier. |

Confirmation is limited to inventory consistency. OSM counts may derive from sockets or posts. Urban is a hardware category. Accessible and trailer-friendly counts can overlap other groups. Power never establishes generation. The explorer V4 hint can trigger review. Dated ground evidence is still needed to verify the installation, mounting and later changes.

Use `candidates` to look up numeric IDs in the raw feed. `unclaimedActive` lists open or expanding records with no candidate on the map. Missing or changed identifiers can cause this even for mapped sites. Use the OSM IDs in the normal survey for further review. The report never changes scenes or published data.
