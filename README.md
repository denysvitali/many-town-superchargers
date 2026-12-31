# many-town-superchargers

A European discovery index and an offline rendering experiment at Arbedo-Castione. [Initial country report](coverage.md) · [Source and reuse registry](sources.json)

The first import found **1,815 open** locations across 32 countries, plus 12 expanding and three temporarily closed. The full 2,455 records include voting candidates and closed sites. Only one installation has a compiled layout here. No changes have shipped to the public map or cars.

## Build the index

Use current stable Rust, Python 3.11 or 3.12, Bash and curl.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
scripts/update.sh
```

The first run downloads the [Supercharge.info feed](https://supercharge.info/service/supercharge/allSites) and one bounded [OSM extract](https://www.openstreetmap.org/way/1323418861). To repeat offline, supply `SITES=out/sites.json EXTRACT=out/reference.osm scripts/update.sh`. The reference input is XML. For wider processing, feed regional PBF subsets to `scripts/layout.py` directly. No Overpass requests.

* `out/inventory.json` contains versioned records sorted by provider ID. Latitude precedes longitude in signed 10⁻⁷ degrees. Search positions and counts never create geometry. Mixed generations, accessibility counts and trailer counts stay at site scope.
* `out/coverage.md`, `coverage.svg` and `updated.txt` give the country totals, geographic distribution in a European viewport and UTC refresh time. A missing country in the feed has zero imported records. The SVG clips outlying locations.
* `out/review.jsonl` flags conflicting counts, shared coordinates or identifiers and uncertain assignments. Identical records collapse by ID. Different sites at one address remain distinct. `changes.json` compares consecutive local snapshots. The refresh checks for country losses over 5% against the initial report.
* `out/layout.json` is independent of the feed. It uses OSM node and way IDs, WGS84 decimal degrees and clockwise bearings from north. The input hash, evidence, geometry and review notes travel together. [Reviewed observations](overrides/286042.json) survive refresh. Identity or capacity changes stop the build.

Keep the feed, derived inventory, point map and per-site deltas local. No redistribution grant was established for allSites. GitHub Actions runs checks on main and PRs, refreshes on Tuesdays, prints aggregate counts, and packages the separate OSM layout and sources with SHA-256 checksums. Scheduled builds also compile and validate the reference store. Manual runs exercise the renderers. No automatic world publication.

## Reproduce the pictures

Run on Linux with Vulkan and the Rust native build prerequisites. On a CPU-only runner set `VK_ICD_FILENAMES` to Chrome's `vk_swiftshader_icd.json`. Allow several GB for two disposable source archives and Cargo builds.

```sh
scripts/reference.sh
python scripts/check_views.py out/views
```

Use `--build-only` for the many-town store without pictures. The script pins both public source archives and applies local adapters beneath ignored `out/`. To refresh after changing an adapter, start with fresh archives. Real coordinates, OSM fixtures and screenshots stay outside fsdviz. The binary gets a synthetic route, an explicit connection and the host's chosen OSM node via runtime inputs. It uses fsdviz's own generic car. No recordings or manufacturer models.

### Architecture

1. The Rust importer reconciles the index with a separately built layout by Tesla location ID. Evidence is field-specific. Verified means independently checked physical geometry, observed means directly mapped or seen, derived means calculated, estimated means plausible and unknown means absent.
2. Python uses libosmium and GEOS offline to match individual charging nodes to the ends of mapped bay polygons. It checks overlaps, building footprints and minimum road centreline clearance. An assignment can remain ambiguous despite a one-to-one fit.
3. [many-town](https://github.com/denysvitali/many-town) owns projection, elevation, roads, tiles and the runtime. Its builder consumes the layout through a generated constant table in a disposable build. The detailed mesh replaces generic platforms by exact node ID. The existing tile owner, local scale, terrain grid, material batches, zstd objects and snapshot loader remain in use. The hotel follows the mapped footprint. The paving is specific to this reviewed row.
4. [fsdviz](https://github.com/denysvitali/fsdviz) uses that store via FSDVIZ_MAPS. The native preview loads the same layout separately. Its adapter projects the physical cable exit through the current map pose, keeps a selected post until disconnect and instances unused leads. The existing parked and connected checks, port rig, pulse and camera control remain. Unknown sites retain the illustration. Ambiguous nearby matches suppress the cable. A row ordinal cannot identify a physical post. A local terrain refresh fix resamples the centre when finer tiles replace coarse terrain.

### Reference evidence and limits

[Tesla](https://www.tesla.com/it_IT/findus/location/supercharger/286042) reports seven stalls at up to 250 kW at the Arbed Smart Living Hotel. [OSM](https://www.openstreetmap.org/way/1323418861) has seven individual nodes and seven bays, although the station lists 12 CCS sockets. [Site photographs](https://forum.supercharge.info/t/supercharger-arbedo-castione-switzerland/2934) show the white V4 posts, open-grid paving, red inserts, low roadside wall and glazed lower façade. An early text report said eight. SWISSIMAGE 2024 sheet 2723-1121 corroborates the parking strip between the hotel and road. Cars obscure several bays.

Mapped spacing varies from 2.95 to 3.35 m. Bay headings are around 63.6°. Neither absolute placement nor stall labels have been surveyed. The V4 envelope, mounting angle, cable shape, façade rhythm and building height are estimates. The paving pattern and red accents are procedural. No cabinet, solar installation or extra charger was inferred. The reference renderer assumes one ground-level row. It omits some street furniture, markings, night fixtures and distant industrial detail. Five multipolygons were incomplete at the extract boundary. The explorer draws the fixed hardware. Movable leads are in the native scene.

Static geometry is batched into tiles. Full equipment instancing, other generations, precise collision-aware cable simulation, expanded regional matching, aerial inference and vehicle performance certification remain open. The preview requires a matched layout and store, with no production discovery protocol yet. Its synthetic live frame is a software-renderer check only.

### Credits

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0. Source: Federal Office of Topography swisstopo. Terrain and distant imagery via [Mapterhorn and its providers](https://mapterhorn.com/attribution/). Inventory aggregates from Supercharge.info. No source photographs are distributed.
