# many-town-superchargers

A worldwide Supercharger map with an offline rendering experiment at Arbedo-Castione. [European mapping progress](PROGRESS.md) · [Initial country report](coverage.md) · [Source and reuse registry](sources.json)

The first European inventory import found **1,815 open** locations across 32 countries, plus 12 expanding and three temporarily closed. The full 2,455 records include voting candidates and closed sites. Arbedo has a full native scene. The [Find Us compiler](#find-us-3d-pipeline) also builds local 3D post layouts in batches. Explore the mapped sites and both cars at [denysvitali.github.io/many-town-superchargers](https://denysvitali.github.io/many-town-superchargers/).

## Worldwide maps

[Open the public map](https://denysvitali.github.io/many-town-superchargers/). Search by name or address, filter by region and select a cluster to zoom. Locations remain visible when stall counts, parking geometry or post positions are missing. The public map uses OSM only. Geofabrik extract polygons provide approximate region labels, including combined regions and some overlapping border areas.

For a larger private inventory, run the following from the repository root with Rust, curl and Node 22.

```sh
mkdir -p out
curl -fsSL https://supercharge.info/service/supercharge/allSites -o out/world-feed.json
npm ci --prefix studio --ignore-scripts --no-audit --no-fund
cargo run --locked --bin world -- out/world-feed.json
```

Open `out/world/index.html` directly in a WebGL 2 browser. It embeds the open and expanding station records and the map renderer. The OpenFreeMap basemap needs internet access. The snapshot has no live occupancy or inferred geometry. Keep the entire directory and source feed local. Never copy them into Pages or release artifacts.

### Private 3D inventory

With the feed above and a built public explorer in `out/site`, use these commands.

```sh
python scripts/atlas.py
python -m http.server 8012 --bind 127.0.0.1 --directory out/world/atlas
```

Open [the private atlas](http://127.0.0.1:8012). The script runs both Rust inventory commands, checks the [hardware audit](validation/hardware.md) against the input snapshots and builds a separate local map. It keeps all active inventory pins. Only unambiguous, count-matched single-generation V2, V3 and V4 records can receive OSM geometry. V2 and V3 use the same approximate hoop. Inventory hardware never supplies coordinates. Search by name or open a link ending in `#site/<inventory-id>`. The private atlas and audit must stay out of Pages and releases.

To combine [survey batches](#layout-survey) on the same snapshot, choose a **new** destination under `out/surveys`. For example, after building the private atlas and the pilot survey, run

```sh
python scripts/europe.py europe-01 pilot
python scripts/atlas.py --survey europe-01
```

Append any further source batch names after `pilot`. The first command replays private imagery, notes, context and measurements offline, rejects conflicting files and rebuilds the scenes. Inspect `out/surveys/europe-01/queue.json` for every open or expanding European inventory record, including unmatched sites. Open the batch’s `index.html` for aerial review. The second command links **Survey preview** on matching private map entries. It checks the audit and viewer hashes. When using [OSM history](validation/hardware.md#checking-former-station-nodes), supply the same `--conversions` file on both atlas runs.

For observations without a confirmed OSM match, save `inventory/<numeric-id>.json` in the source survey batch. Include the inventory `id` and `name`, the exact `feedSha256` from the hardware audit, a dated `note`, HTTPS page `links` and an optional positive integer `reported` for the observed total. Keep media external. Inventory notes never supply OSM links or geometry. The private atlas shows current notes on the inventory pin and withholds model assignments and previews on stale reviews or count conflicts.

When identifiers compete or counts disagree, the private atlas lists each candidate OSM object separately with its own review and audit issues. Use the object link to investigate the conflict. These notes cannot supply a model or a preview.

### Moving private evidence

Everything under `out/` is ignored by Git, so a fresh clone has no surveys. With the Python environment active, `scripts/workspace.sh` rebuilds the snapshots, explorer, hardware audit, private atlas and region indexes. It keeps any existing snapshots. Aerials need a separate `--fetch`.

Reviews, traces, context sketches, frames, measurements and inventory notes cannot be fetched again. Before leaving a workspace, pack them from each batch into one private file and copy it by hand. Never commit it.

```sh
python scripts/evidence.py export europe-13 out/evidence/europe-13.json
python scripts/evidence.py import europe-14 out/evidence/europe-13.json
```

The import checks the digest and refuses to overwrite different evidence. OSM reviews keep their fingerprints, so the next survey marks them stale if the map object or image changed. Import saved `frames` before fetching aerials. Inventory notes carry over to a new feed only if the station record is unchanged. Aerial notes also need the same image in the destination batch. The command lists anything to recheck.

### Official charge-point registers

`python scripts/registers.py` compares inventory counts with the German, Dutch, Finnish and French registers fetched by `scripts/workspace.sh`. It writes `out/surveys/worldwide/registers.json`. The combined survey copies each count into `queue.json`. A register address belongs to a station only if the pin is within 150 m and no other station is a plausible candidate.

A matching count supports the inventory figure on the register’s date. It cannot link an OSM object, place a post or complete a site. Editors may have used the same register, so agreement is not fully independent evidence. Registers can omit new stations, list stations twice and lag behind removals. Check every `differs` result by hand, including stations the hardware audit confirmed.

### Probable OSM objects

An OSM station without a Tesla link leaves its inventory record unmatched. The combined survey adds `probable` to such records in `queue.json` when exactly one station lies within 400 m on each side, both are unclaimed, the capacities agree and they are at most 100 m apart. Use this only to choose the next parcel to inspect. The audit still never matches on distance, and these leads receive no model, preview link or match count.

### Aerials for unmatched inventory records

After building the private atlas, review European entries with no identifier candidate in the worldwide audit. Use the same map and feed snapshots. If the German and Italian boundary files are missing, add `--fetch` to the first two commands to cache them.

```sh
python scripts/aerial_regions.py --inventory out/world-feed.json
python scripts/aerial_regions.py --inventory out/world-feed.json --country Italy
cargo run --release --locked --bin survey -- out/site/sites.json missing-01 all \
  --inventory-images out/world-feed.json --hardware-audit out/surveys/worldwide/hardware.json
```

Open `out/surveys/missing-01/inventory-aerials/index.html` locally. The default run is offline. Replace `all` with comma-separated numeric inventory IDs and append `--fetch 3` to request up to three uncached aerials. Each run lists all eligible entries and retains earlier images. Check provider limits and acquisition dates before interpreting a frame.

Save each exported review under `inventory-aerials/reviews/<id>.json` and rerun offline. The review fingerprint binds the feed, inventory ID and image bytes. These observations stay separate from the combined survey and private atlas. An inventory pin centres the 120 m frame only. It supplies no OSM association, post position or 3D scene.

## Build the European index

Use current stable Rust, Python 3.11 or 3.12, Bash and curl.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
scripts/update.sh
```

The first run downloads the [Supercharge.info feed](https://supercharge.info/service/supercharge/allSites) and one bounded [OSM extract](https://www.openstreetmap.org/way/1323418861). To repeat offline, supply `SITES=out/sites.json EXTRACT=out/reference.osm scripts/update.sh`. The reference input is XML. For wider processing, feed regional PBF subsets to `scripts/layout.py` directly. This regional extraction needs no Overpass requests.

* `out/inventory.json` contains versioned records sorted by provider ID. Latitude precedes longitude in signed 10⁻⁷ degrees. Search positions and counts never create geometry. Mixed generations, accessibility counts and trailer counts stay at site scope.
* `out/coverage.md`, `coverage.svg` and `updated.txt` give the country totals, geographic distribution in a European viewport and UTC refresh time. A missing country in the feed has zero imported records. The SVG clips outlying locations.
* `out/review.jsonl` flags conflicting counts, shared coordinates or identifiers and uncertain assignments. Identical records collapse by ID. Different sites at one address remain distinct. `changes.json` compares consecutive local snapshots. The refresh checks for country losses over 5% against the initial report.
* `out/layout.json` is independent of the feed. It uses OSM node and way IDs, WGS84 decimal degrees and clockwise bearings from north. The input hash, evidence, geometry and review notes travel together. [Reviewed observations](overrides/286042.json) survive refresh. Identity or capacity changes stop the build.

Keep the feed, derived inventory, point map and per-site deltas local. No redistribution grant was established for allSites. GitHub Actions runs checks on main and PRs, refreshes on Tuesdays, prints aggregate counts, and packages the separate OSM layout and sources with SHA-256 checksums. Scheduled builds also compile and validate the reference store. Manual runs exercise the renderers. Only the OSM explorer is published automatically.

## Layout survey

Use the project skill `$survey-superchargers` for aerial and forum review. With the Python environment above and Node 22, run from the repository root.

```sh
mkdir -p out
curl -fsSL https://denysvitali.github.io/many-town-superchargers/sites.json -o out/published-sites.json
npm ci --prefix studio --ignore-scripts --no-audit --no-fund
cargo build --release --locked --bin survey
target/release/survey out/published-sites.json pilot pilot --fetch 10
target/release/survey out/published-sites.json europe all
```

The arguments are an OSM explorer snapshot, a local batch name and a selector. Use `pilot` for Ljubljana, three sites in South Tyrol, three in Bavaria and three in Austria. Use `all`, comma-separated country codes like `IT,DE,AT` or exact OSM IDs like `way/1171084777` for other batches. An existing explorer export works offline. Reuse the same batch and selector to rebuild from cache. Each batch owns its images, reviews and generated scenes.

Open `out/surveys/pilot/index.html` locally. The Rust compiler projects the map onto a north-up 120 m square, widening it up to 300 m to fit mapped geometry. It searches for parallel bright segments 2.1–3.9 m apart. Green highlights candidates within 65 cm of a long mapped bay edge. Inspect the plain image too. Resolution, shadows, roofs, age and alignment can produce missed or false matches. These hints never generate paint or post coordinates. The 3D viewer prefers complete, distinct OSM post positions with derived headings and illustrative hardware. In the survey, V4 posts without a photo or a trace stand with the wide panel toward the bay and the reader a quarter turn to the left. That fits about half of the reviewed V4 posts, more than any other rule, so these scenes stay flagged until a photo settles them.

Use `--hardware-audit out/surveys/worldwide/hardware.json` on the matching OSM snapshot to add inventory evidence to a private survey. An open, unambiguous V2, V3 or V4 record with matching capacity and post count can supply the model. Count conflicts and non-open status on unique matches withhold previews. Traces keep their own observed model.

### Walk around a survey in 3D

Run `target/release/survey out/published-sites.json pilot pilot --context 7` for a small local OSM survey. The optional budget covers up to ten uncached neighbourhoods per run, only for renderable sites. The compiler reads complete ways for buildings, roads, parking and woodland, plus individual trees and lamps. Local extracts stay in `osm/` under the batch and are reused offline. Remove an obsolete extract before refreshing it. Use regional data and the worldwide pipeline for bulk coverage.

After building the public assets with `npm run site --prefix studio`, run `node studio/photoreal.mjs out/surveys/pilot`. Open the resulting private `photoreal.html` in a WebGL browser. **Site view** frames nearby buildings. **Parking lot** fits the surrounding parking rows when available. Drag to orbit or zoom with the wheel. Rebuild after changing a survey. The offline file embeds the charger meshes, skies and scanned surfaces.

Append `--explorer` to reuse matching OSM scenery from `out/site` where a mapped row lacks a local extract. The first mapped post anchors that scenery. Use `#<slug>` from the survey index to open one site directly in either viewer.

Use `python scripts/surroundings.py pilot` to include OSM scenery around traced rows as well. This offline build checks the OSM snapshot, projects the surrounding features into the survey frame and clips access roads at the edges of the measured lot. It preserves traced features and uses any local OSM extract first. The combined European survey runs this step automatically.

For local aerial details, save `context/<slug>.json` in the batch with the current `id`, `fingerprint` and source attribution in `source` for external surveys. Use survey pixel coordinates with the first measured post as the common anchor. Use these optional fields.

* `lot` is the main polygon. `parking`, `islands` and `woods` hold additional paved, raised and wooded polygons. `trees` and `lights` hold individual points.
* Eye level starts on the aisle side of the first traced row. For sideways posts without bay geometry, point `aisleBearing` from the first charger toward the driving aisle in degrees clockwise from north. Otherwise the camera uses the paving direction if known, then the post facing.
* Each entry in `surfaces` has a polygon `ring` and a `material` of `redAsphalt`, `darkAsphalt`, `greenAsphalt`, `blueAsphalt`, `gravel`, `greyGravel`, `blockPaving`, `darkPaving`, `interlocking`, `darkInterlocking`, `grassGrid`, `concrete`, `artificialTurf` or `poolWater`. A pool polygon stays outside the parking camera fit. For I-shaped blocks use an interlocking finish. Set `bearing` on paving surfaces to orient the pattern clockwise from north. Trace the row and aisle separately where the material changes. Use `pavers: true` only for a full grid with red inserts aligned to the posts. For sideways installations specify the direction of the strips with `paverBearing` in degrees clockwise from north.
* Each building has a `ring`, metre `height`, optional `kind` and optional OSM way `id` to replace an existing footprint. Use `wallColour` or `roofColour` in `#RRGGBB` for observed finishes. The kinds `roof` and `canopy` stay open underneath. Footprints under 6 m² are only drawn as `power_cabinet`. Each rooflight in `rooflights` has a two-point `line` and roof `height`. Each boundary in `edges` has a two-point `line` and optional `kind` of `kerb`, `hedge`, `wall`, `fence`, `timberRail` or `timberScreen`. For a wall, supply the observed `height` in metres including its cap. A `kerb` also accepts an observed `height` up to 0.4 m and otherwise stands 20 cm tall.
* Each entry in `markings` has a two-point `line`, optional `color` (white, yellow, red, green or blue for paint, `greyPavers`, `darkPavers` or `redPavers` for individual blocks) and optional metre `width` of at most 0.6. Trace all visible ordinary rows, crossings and hatching. This layer replaces automatic bay dividers by default and preserves the survey’s charging paint. For additions like a crossing on an otherwise mapped lot, check for overlap and set `retainMappedParking` to `true` to keep mapped spaces and dividers. Set `accessiblePaint` to `white` where the accessible bays have no yellow lines. None of these options changes charger capacity.
* Each measured rubber stop in `wheelStops` has a two-point `line` along its centre and an optional reflector `color` of `white` or `yellow`. Omit obscured stops. Use the `power_cabinet` building kind for visible electrical enclosures.
* Use `footings` for individual raised concrete pads visible in ground photos. Set `post` to the zero-based index in scene order and supply metre `width` across the cable face, `depth` along the facing direction and `height` above grade. Set `rounded: true` for a visible round-ended precast pad. Note any estimates. Pads replace the generic base and lift only the indicated charger.
* Each painted symbol in `stencils` has a `kind` of `evPlug` (car with plug), `plug` (plug alone), `riservato`, `tesla` (lettering) or `teslaT` (emblem). The optional `color` accepts the same paint colours as `markings` and defaults to white. Measure a two-point `line` through its centre from left to right as seen by an approaching driver. Include only visible markings. The viewer uses an illustrative icon or lettering within that span.

Keep the sketch local. Heights estimated from levels, window patterns, landscaping and lighting are illustrative. The neighbourhood importer omits complex multipolygon relations.

### Tracing a local layout

When OSM has no posts, compare dated photos and local planning records with the orthophoto. Check for later expansions and confirm the address and stall count. Use **Trace from this aerial** only where the evidence supports individual positions. Choose a post style and **New row**. Mark the first divider from the curb to the aisle. Click a post, then the next divider in the same direction. Repeat for each bay. Start another row across an aisle or gap. Mark accessible rows separately. Set the aisle cap length only for visible T-shaped paint. Use Undo to correct points. Export before closing the browser. All such measurements are approximate and private.

If the marker misses the charging row, first identify the correct parcel from independent landmarks and ground photos. For a marker without mapped posts, bays or outline, save `frames/<slug>.json` under the private batch with `id`, the original `at` array as `osmAt`, a new `centre` in [latitude, longitude] order within 300 m, and a `source` explaining the choice. Fetch the new image and review it again before tracing. The image, neighbourhood and measurement checks use the new frame. The marker stays in place and contributes no post coordinates. A change of frame invalidates earlier reviews.

Some providers publish a newer partial flight or a sharper product next to their usual mosaic, listed under `editions` in [sources.json](sources.json). If the mosaic predates a station or is too coarse, save the same frame file with `edition` set to the listed name and leave out `centre` to stay on the marker. This also works for stations with mapped posts. The image takes the date of the edition or of its `captured` query. Outside the area flown, the fetch fails as a blank raster. Provisional editions can disappear once the final product is out, so keep the cached frame. Other sites keep their frame and review.

For batch work a review can include `trace` with `model` set to `slab` or `hoop` and a `rows` array. Each row contains `posts` as ordered [x,y] points and `edges` as one more [rear, aisle] point pair than posts, with optional `accessible` and `capMetres`. Use the image pixel frame from the index, with the origin at top left. Rust checks coverage, counts, spacing and direction, converts to metres relative to the first post and draws shared dividers once in the offline viewer. Without a complete valid trace, missing OSM positions still withhold 3D. Where OSM has no capacity, a clean inventory link to an open station supplies the expected count. Never copy traces into OSM or the public explorer.

When photos show side-facing or reversed chargers, set **Post faces** for that row. Its `facingOffsetDegrees` is measured clockwise from the rear-to-aisle direction. Use `-90`, `0` (default), `90` or `180`. Split rows at a change in facing and reuse the common divider. At a station with V4 and older posts, set `model` to `slab` or `hoop` on the rows, or on single `trace.posts` entries, that differ from `trace.model`. Only ground photos can show which posts are which. Rotation leaves the paint and post positions fixed. A side-facing charger can also stand along a measured long edge within 75 cm of that segment.

If OSM maps too few or too many posts, the editor can offer a separate full trace (`trace.replaceIncomplete`, set to `true` in JSON). The hardware audit must show a single open match, matching capacities, one compatible generation and only the OSM post list in dispute. Independently check every position and facing, enter the reported total and describe the missing or surplus posts. Surplus posts can mean an expansion, so the trace needs imagery newer than any reported one. The local viewer keeps the OSM overlay separate. The audit remains in dispute and the public map stays unchanged.

If OSM's stall count is outdated, along with any bays or posts drawn for it, set the review's `replaceCount` to the reason, for example an expansion that OSM lacks. Enter the observed total in `reported` from dated evidence, and trace every post. The open station must have one inventory match, the inventory must give the same total and the OSM count, or that and the matching post list, must be the only issue. The index shows both counts. The inventory link stays in review until OSM is corrected.

If the mapped count is correct but the positions disagree with the aerial and dated photographs, first record the reported count, field notes and a site-wide `photoHardware` review as described below. With an unambiguous single-generation audit and a traceable aerial the editor then accepts a separate complete layout. A station that mixes only V2 and V3 needs no `photoHardware`, because both are hoops. Describe the disagreement in `trace.replaceMapped` and trace all positions with their own directions. Keep the OSM overlay for comparison. Remove any OSM-indexed `photoFacing` or `aisleReversals` before switching to the new order. A layout hold still blocks the preview. The replacement counts only as an approximate trace.

If every post and facing is visible but the old paint no longer corresponds to the chargers, select **Posts only** before starting. Click each base and then a point in the direction it faces. In JSON use `trace.posts` in place of `trace.rows`. Each entry has a `point` in image pixels and a `bearing` measured clockwise from north in degrees from 0 up to, excluding, 360. This preview retains the incomplete bay geometry flag even when a sketch shows nearby markings.

Choose the observed bay divider for each row. The optional `dividerStyle` accepts `paint` (default), `greyPavers` for a strip of grey blocks, `redPavers` for red blocks or `unpainted` for a measured edge without a stripe. Adjacent rows must agree on a shared edge. Only painted lines accept `capMetres` or undergo paint profile checks. Keep the endpoints of other edges for spacing and independent measurements.

Use discussion links and browser-mcp to check dated ground photos. Save **Export review** to the batch’s `reviews/` directory under the suggested filename, then rerun without `--fetch`. The compiler withholds a preview on a conflicting reported count or a changed map record or image until reviewed again. The JSON index records sources, hashes, flags and results. The review is local to that batch.

When a documented rebuild calls the mapped positions into question, enter the reason under **Withhold 3D** (`layoutHold` in the review). This keeps the private layout on hold even if the stall count is unchanged. Clear the reason only after checking the new layout against current evidence.

For a complete OSM post list, a dated site-wide photo review can identify the hardware. Add `photoHardware` to the review with `type` (`v2`, `v3` or `v4`), `published` (YYYY-MM-DD) and `source` (a page under a registered `photoPrefix`). Describe the observations and include `reported`. Rebuild with `--hardware-audit`. The count must match and the audit must be unmatched or confirm the same single generation. A station whose only audit issue is a different OSM number also qualifies when Tesla's location ID, the count and the single generation agree. The audit link stays in review. Any discrepancy with this observation withholds the private preview. Keep photos external.

For a photographed orientation correction, use `photoFacing` with the same `published` and `source` fields and a `bearings` array in OSM post order. For an undated picture replace `published` with `viewed`, the day you opened it, and say in the note that its age is unknown. Supply one entry per post. Use degrees clockwise from north in [0, 360) or `null` to retain an unobserved heading. A hoop faces through its opening. A V4 points along the base toward the narrow reader edge, perpendicular to the normal of the wide logo panel. Record any 180° uncertainty. This requires a complete mapped bank, a matching reported count and a known shape from the audit or a valid `photoHardware` review. A mix of V2 and V3 shares the hoop convention without assigning individual generations. Corrections affect only the private preview and leave post positions unchanged.

For a count-matched V2 or V3 row with a clear aisle in traceable imagery, `aisleReversals` lists zero-based OSM post indices whose mapped axes need a 180° reversal. Document the observed aisle, obstructions and uncertainty in the note and include the reported count. These are private estimates. Leave ambiguous posts out. A `photoFacing` review supersedes the estimate, so remove the list when adding photographed bearings.

If the aerial is sharp enough to show a V2 or V3 post's cap as a distinct ellipse or its shadow as an open ring, `shadowFacing` records the axis in the form of the `bearings` array above. The cap is long across the opening. An open ring means the sun shines through the hoop, a thin solid bar means it lies in the hoop's plane. Caps alone settle a row only if the same aerial also shows a cap on another axis or an open ring, or a photo agrees. Otherwise sideways lean may have stretched them. Leave unreadable posts `null`, describe what was seen in the note and state that the 180° sign is uncertain. It uses the same conditions as `aisleReversals` and cannot be combined with it or with `photoFacing`. Never use it for a V4.

Run `python scripts/caps.py out/surveys/BATCH --hardware-audit out/surveys/worldwide/hardware.json` after a survey. It measures the post tops in the cached aerials and lists sites whose drawn headings disagree. Treat each as a lead and check the aerial and photos by eye. In a photo taken along a row, openings that narrow with distance face across the row. Openings that stay wide face along it.

If the aerial is older than the station, a newer elevated photo can still give positions. List at least six ground points visible in both as `{"pairs": [[photo x, photo y, aerial x, aerial y], ...], "points": [[photo x, photo y], ...]}` and run `python scripts/rectify.py out/surveys/BATCH way/ID PHOTO CONTROL.json OUT.png`. It fits the ground plane, prints the residuals and the miss of each point when it is left out, locates the `points` and draws the flattened photo beside the aerial. Use post bases, foundations, kerbs and line ends, spread over the site. Anything above the ground leans away from the camera. Put the residual in the note. Keep the photo and the sheet outside Git. Pixels read from a paused video on its own page work the same way. Do not download the video, and cite its upload date and time stamp.

Only `--fetch N` enables imagery requests. Each uncached site uses one slot, which may cover several WMTS tiles. Tiles come from level 18 unless the source sets a sharper `zoom`. Changing it replaces the cached frames and marks their reviews stale. The survey stops fetching on HTTP 403 or 429. Coverage is limited to the registered extents in [sources.json](sources.json). Dates marked rolling have unknown capture dates. Where a source has a `captured` query, as in Spain, France, Switzerland, the Czech Republic and most German states, the survey asks it for the flight date at the centre of the frame. This uses one slot and only works within a week of the fetch, since the mosaic may change later. A frame flown before the inventory opening date is flagged. Stations are often built months before they open, so check the frame before rejecting a trace. For a refresh move the old JPEG out of the batch before fetching again. Keep the entire survey directory private and forum pictures external. The Pages build reads none of these outputs.

Run `python scripts/aerial_regions.py out/site/sites.json --fetch` for German coverage and repeat with `--country Italy` for Italy. This privately caches the BKG state and ISTAT province boundaries. Omit `--fetch` to reuse the boundaries on a new map. Each index is bound to one map hash. A regional service requires an unambiguous interior point. Without a matching index only sources with explicit geographic bounds are eligible. A source marked `visualOnly` permits manual comparison only. The survey disables both automatic stripe detection and tracing for those images.

### Dated Swiss imagery

For Swiss stations without cached images, use the [SWISSIMAGE download service](https://www.swisstopo.admin.ch/en/orthoimage-swissimage-10). Use WMS only for small interactive comparisons. Install the optional Rasterio dependency in the local Python environment and start with a private survey created without any fetch budget.

```sh
python -m pip install rasterio==1.4.4
target/release/survey out/published-sites.json swiss CH
python scripts/swissimage.py swiss --fetch 3
target/release/survey out/published-sites.json swiss CH
```

Each budget slot covers one station and up to four one-kilometre tiles. Use `--ids` with comma-separated OSM IDs for selected frames. The importer verifies STAC checksums, chooses the newest common acquisition year across the frame, reads the RGB bands at 10 cm and reprojects a north-up crop from LV95 to the survey grid. It skips existing images. Keep the source tiles in `out/surveys/coverage/swissimage` and the frame records in the batch's `rasters` directory. Omit `--fetch` for offline preparation. The acquisition year is approximate for any particular feature. Check the site again before replacing a stale review.

### Checking position accuracy

Every survey run writes a private `precision.json` with per-site reasons, unverified candidate points and any measurement residuals. Only whole sites meeting the tolerance appear in `qualified.geojson` as named points. An empty collection is a valid result. The HTML and glTF files remain exploratory previews. For automation, append `--require-cm 25` to the survey command to return a failing status if any selected layout misses the target. The default audit tolerance is 25 cm, configurable from 1 to 100 cm. Use a separate batch for a different selection.

For complete layouts, copy the blank `form` listed in the report to the listed `file` under `checks/`. Keep originals outside the generated forms directory. Have two independent surveys identify the same physical points without copying the candidate coordinates. For each source enter a distinct acquisition identifier in `origin`, an ISO observation date in `observed`, a documented positive horizontal error bound in centimetres in `boundCm` and WGS84 [longitude, latitude] for every point. Include registration and datum transformation errors in the bound. Do not substitute pixel size or RMS for a maximum error. Use `field` for a measured ground survey or `as-built` for surveyed completion records. At least one must be a field survey. Confirm `independent` only after checking that neither record derives from the candidate or from the other acquisition.

Point names are zero-based in review order. Measure the centre of each post at pavement level. In traced rows measure the two ends of each divider centreline and both ends of any crossbar. From rear to aisle in the north-up image, cap A is on the right and cap B on the left. OSM layouts use post and bay vertex indices. Preserve the site ID and revision. A changed image, OSM record or trace requires reassessment.

The audit compares absolute coordinates without fitting. Each candidate-to-reference horizontal distance plus that reference’s declared bound must fit the target. Reference separation must also fit their combined bounds. A single failing point excludes the entire layout. The audit rejects incomplete coverage, duplicated coordinate sets, shared acquisition IDs, future observations and observations over 365 days old. Source identity, independence and accuracy declarations still require human verification. Passing applies to the named horizontal points only. It says nothing about hardware, headings, omitted features or later changes.

For aerial traces, `profiles` samples 21 cross-sections per divider. At least 14 must show a clear bright ridge to report a median offset. Positive offsets are to the right when facing the aisle from the rear. The search spans four pixels either side (50 cm at the review scale). Occlusions, broad paint and vehicles can mislead this check. A match cannot establish absolute accuracy or substitute for either measurement set.

## Find Us 3D pipeline

Run from the repository root with the Python environment above. The Rust binary uses curl for [Tesla Find Us](https://www.tesla.com/findus), invokes the existing procedural mesh exporter and writes glTF 2.0 scenes. Keep the whole snapshot local under `out/`, separate from Pages and release artifacts.

```sh
dir=out/findus
cargo run --locked --bin findus -- fetch "$dir" world 25
cargo run --locked --bin findus -- build "$dir"
# Optional offline review in a WebGL 2 browser
npm ci --prefix studio --ignore-scripts --no-audit --no-fund
node studio/findus.mjs "$dir"
```

Open `review.html` in the snapshot directory. Pick a site and drag to orbit. The grid is one metre. Each scene contains the charger posts only. For other viewers, keep the two shared binary buffers beside the glTF files. `index.json` lists every imported location, its scene or review reason, and the source of the layout and hardware.

* `fetch` caches [locations.json](https://www.tesla.com/api/findus/get-locations?locale=en_US) and requests up to 25 uncached charger details in this example, one at a time. Repeat to resume, then rebuild. Use a fresh directory for a new snapshot. Use `cn` in a separate directory for [Tesla China](https://www.tesla.cn/api/findus/get-locations). A failed HTTP request stops the batch. Previously saved records remain usable. Delete an incomplete detail file to retry it. Filenames use the SHA-256 of the exact Tesla slug.
* These website endpoints can change or return 403. A browser-saved locations response can seed the same workflow. To build offline directly from English Find Us station pages instead, supply `pages.json` in a directory without `locations.json`. It is an array of captures like `[{"url":"https://www.tesla.com/findus/location/supercharger/example","name":"Example","lines":["4 Superchargers","Up to 250kW max"]}]`. Keep missing lines empty. Missing or ambiguous counts, restricted sites and known non-open sites are withheld.
* To include mapped posts after regional extraction, run `python scripts/explorer.py out/osm-public/points/*.json --output out/osm.json` then `cargo run --locked --bin findus -- build "$dir" out/osm.json`. Alternatively pass `out/layout.json` for the native reference. The compiler requires a unique Tesla slug and matching post count. Mapped headings are derived and may face the wrong side. The first post defines local zero. Tesla search coordinates stay in the index. glTF axes are east, up and south.
* [Three photo reviews](validation/stations.json) describe Arbedo-Castione, Cadenazzo and Locarno. The photographs remain external. A changed count disables the corresponding review. Without usable mapped posts the compiler estimates rows at 2.8 m spacing, aligned to a mapped station outline when available. Without photo evidence it uses the V2/V3 hoop through 250 kW and a V4 slab above that. Mixed installations, exact bay assignments and site surroundings need additional evidence.

The Swiss pilot used 40 links captured from [Tesla’s Swiss list](https://www.tesla.com/findus/list/superchargers/Switzerland) and a Swiss OSM extract. Of 37 layouts with 428 stalls, 22 used mapped post positions, four used outline axes and 11 used estimated rows. Three links lacked counts. This sample does not establish nationwide coverage.

## Regional evidence

The [first 32-country audit](regional.md) found 1,753 candidate points at 134 sites. Of these, 29 sites with 323 points matched by identifier and count. There were 105 sites flagged for review and 102 additional points withheld. Passing those checks does not establish the generation, orientation or wiring of a specific pedestal.

The [regional workflow](.github/workflows/regional.yml) processes all 32 countries monthly, two downloads at a time. It keeps only the small OSM point extracts, a country audit, source registry and checksums. Overlapping extracts use the latest OSM node version. A conflicting observation at the same version stops the join. The resulting OSM data is available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

After building the index, run either of these from the repository root.

```sh
python scripts/regional.py /path/to/*.osm.pbf
# Or download individual countries, checking the provider's file digest
scripts/extract.sh switzerland liechtenstein
python scripts/regional.py out/osm-public/points/*.json
```

Read `out/regional.md` alongside the inventory. The regional audit counts observed points, including incomplete installations. The inventory's Posts column counts only reviewed layouts. Keep `out/matches.json` local. It includes the source hashes, matched nodes, confidence, issues and rejected points. A proximity match requires one site within 50 m and at least 35 m separation in candidate distances. Identifiers must resolve uniquely within 180 m. The audit excludes inactive records, contradictory references, multi-stall points and coincident nodes. It derives straight segments separately by level. A row axis does not identify the side that faces vehicles. Unmatched and curved layouts retain their source positions without extrapolation.

## Public explorer

The [Pages workflow](.github/workflows/pages.yml) publishes a map of the Supercharger sites found in OSM and the vehicle studio. It runs weekly, after regional extraction and when the scripts or studio change. A single worldwide Overpass query supplies station nodes, way and relation centres and individually mapped charge points. Existing regional detail takes precedence when merging. The build rejects partial responses and unexpectedly small snapshots. For offline builds pass saved JSON responses with `--overpass FILE --regions FILE` to `scripts/world.py`. The site list holds OSM data only and is offered under ODbL as `sites.json`. The Supercharge.info inventory stays out, so the counts differ from the coverage report. Stations mapped twice are merged, nearby posts attach to their station, and other networks with a Tesla plug are dropped.

Sites without mapped posts open on the map with the station pin and any mapped boundary and charging spaces. The explorer never creates positions from a stall count. Sites marked **3D** open in an orbit view. Choose **Show map** to see the same posts and bays from above.

The importer accepts unbranded posts inside the station boundary or, without a boundary, within 4 m of a branded post. It keeps charging spaces inside the station or beside a post and simplifies straight bay edges within 5 cm. Posts face their matched bay or stand square to their row. The viewer turns a V4 a quarter left of that, so its wide panel faces the bay as most ground photos show. Bay matching is one-to-one and may be incomplete. Dashed outlines on the map show parking polygons. They do not establish where paint exists. The worldwide refresh queries mapped surface lots and ordinary spaces around stations with posts. For offline rebuilds pass the corresponding Overpass response with `--parking` alongside `--overpass`. Ordinary spaces remain separate from charging bays. **Parking lot** shows the long sides of ordinary spaces and shared charging dividers. A reviewed row with matching capacity can use grid paving instead. **Site view** looks toward a nearby facade. Hardware is approximate unless reviewed. A 250 kW label alone cannot distinguish V3 from V4. For paired V4 installations check dated photos of the specific parcel, then add an appearance review under `overrides/` with station ID, Tesla reference, capacity and source permalinks. The [Dresden Elbepark review](overrides/30221.json) uses the line between two mapped posts to orient each pair and replaces assumed paint with block paving. Changed counts or ambiguous neighbours withhold the paired treatment. The importer keeps the original OSM positions. Choose **Eye level** to look along a mapped row or **Overview** to reset. Where individual posts are missing, **3D area** opens the surroundings or tilts the vector map when no scene is available.

After the worldwide refresh, `scripts/neighbourhoods.py` fetches nearby OSM features in batches worldwide. A station’s own way or simple multipolygon supplies its boundary. The importer tests mapped charge points against nearby stations across all batches. It accepts an unbranded point only within the station boundary in this pass. Explicit, consistent model and surface tags can refine the equipment and paving. Matched photo reviews take priority. The browser loads one file from `scenery/` on demand. Local buildings, woods, roads and lots fall back to OpenFreeMap tiles when absent. Individual trees, lamps, fences, power cabinets and ordinary parking spaces depend on mapped detail. The importer uses tagged colours and resolves gabled, hipped and pyramidal roofs on simple rectangular buildings. Roof pitch, ridge direction and cabinet heights may be approximate. Additional layouts require distinct mapped points matching the declared count with no competing indexed station within 90 m. Parking polygons and charger counts are independent. Heights without measurements, facades, surfaces, trees, parked cars and the horizon are illustrative.

The automatic Pages build caches compressed Overpass results by exact query outside the publish directory for seven days. Stable grouping limits the number of batches that change when the index grows. Keep the pre-enrichment `sites.json` and the entire `out/cache/neighbourhoods` directory to reproduce a run with `python scripts/neighbourhoods.py --offline out/cache/neighbourhoods`. Start from a fresh index and empty scenery directory. A missing replay file or incomplete Overpass response fails the build.

`scripts/chargers.py` builds both posts. The V4 follows the dimensions of the native scene, and the V2/V3 proportions are estimated from photographs. `studio/assets.mjs` downloads the CC0 skies and surfaces from Poly Haven.

After building the studio as described below, preview it with some regional extracts.

```sh
python scripts/chargers.py
python scripts/explorer.py out/osm-public/points/*.json --output out/regions.json
python scripts/world.py out/regions.json
python scripts/neighbourhoods.py
npm run site --prefix studio
python -m http.server --directory out/site
```

## Reproduce the pictures

Run on Linux with Vulkan and the Rust native build prerequisites. On a CPU-only runner set `VK_ICD_FILENAMES` to Chrome's `vk_swiftshader_icd.json`. Allow several GB for two disposable source archives and Cargo builds.

```sh
scripts/reference.sh
```

The reference build also exports the compiled tiles around the car through many-town's GLB exporter. It checks the seven post envelopes against the mapped positions and headings, the height and local coordinates on the enamel covers, and the continuity of the parking grid. The intermediate file in `out/cache/station/` carries local coordinates for those finishes. The procedural lettering, paving shader and moving cables belong to the renderers. Keep the export and credits local.

Run `scripts/compare.sh` after the reference build for two fitted views at the photographs’ original resolutions. Open `out/comparison/index.html` for corresponding crops, an opacity slider and per-post offsets. The browser loads the originals from [Megatron](https://forum.supercharge.info/t/supercharger-arbedo-castione-switzerland/2934/4) and [Teslari](https://forum.supercharge.info/t/supercharger-arbedo-castione-switzerland/2934/1). The build never downloads or packages them.

The camera fit estimates pinhole poses from mapped post spacing, top edges, lower returns and wordmark centres, with final adjustments against the renders. Both views retain the same seven OSM locations. The picture of the parked car uses a simulated Model 3 Highland with no connection signal. Its camera anchor is the fourth post from the north. The roadside camera height is relative to the renderer’s road surface. The low wall is a visual estimate based on how much of the bases remains visible. The checks compare framing with approximate hand-marked targets. They cannot verify the map coordinates or recover camera metadata.

## Vehicle models

Build the models in the Python environment above. The optional standalone viewer uses Node 22 at build time.

```sh
python scripts/vehicles.py
(cd out/vehicles && sha256sum -c SHA256SUMS)
python scripts/vehicle_fit.py --features --overlays out/vehicles/outlines
npm ci --prefix studio --ignore-scripts --no-audit --no-fund
npm run build --prefix studio
```

Open `out/vehicles/vehicle-studio.html` locally in a WebGL 2 browser. Drag to orbit, inspect each side and the charge port, save a frame or download the exact GLB. The one-file viewer has no network dependencies. The CI vehicle artifact includes the viewer, GLBs, checksums, projected outlines, measurements and credits.

* `highland-white.glb` and `model3.glb` share the same Long Range body, left-hand-drive cockpit, 19-inch Nova wheels and hinged CCS2 door. Pearl white matches the [Japan launch photos](https://commons.wikimedia.org/wiki/File:Tesla_Model_3_%282023%29,_long_range,_Japan,_left-front.jpg), which show a right-hand-drive car. Graphite keeps the original preview finish. [Tesla's measurements](https://www.tesla.com/ownersmanual/model3/en_us/GUID-56562137-FC31-4110-A13C-9A9FC6657BF0.html) give 4,720 × 1,850 × 1,440 mm, a 2,875 mm wheelbase and 1,584 mm tracks.
* `cybercab.glb` represents the [gold display car](https://commons.wikimedia.org/wiki/File:Tesla_Cybercab_font_right_20261126.jpg), with staggered wheels, a two-seat cabin, painted roof, a slim front light bar and an unlit tail lamp recessed under its gloss bar. The [rider guide](https://www.tesla.com/robotaxi/riderguides/cybercab/en_us/GUID-3229BCDF-16D8-447B-BCED-77E3E067AFBB.html) gives 1,754 mm overall width, 1,408 mm height and 144 mm clearance. Width includes the fender cameras and clearance is at the wheel-arch deflectors. The 4.52 m length (±0.06) and 2.68 m wheelbase (±0.03) are estimates from Tesla’s [side view](https://www.tesla.com/robotaxi/riderguides/cybercab/en_us/GUID-669E83C2-E7DE-40F4-9DBD-C9A32E7F6DFF.html), scaled by the height and tyre sizes. Its front and rear views are squeezed sideways by roughly 5 to 10%. Details also follow the [compliance guide](https://www.tesla.com/robotaxi/riderguides/cybercabCompliance/en_us/Cybercab-Compliance-Guide.pdf). Unlike the guide car, the display car wears door lettering. Do not transfer these proportions to a different prototype or production revision.

The meshes are original procedural reconstructions. Panels, optics, glass and interior details are estimates. Passenger doors are fixed. The exporter maps metres from forward, left, up to glTF −Z, −X, +Y. The fsdviz rig pivots at the rear axle. The charge door exposes its open matrix in node extras. Explicit clearcoat and emissive light guides feed the native lighting paths. The offline studio also uses angle-dependent reflections on the glazing, a reflected floor, and shared tread and brake textures. The Highland’s bonnet, door, boot and bumper joints are cut into the mesh, with rounded painted edges. Identical wheel buffer data is shared across the moving nodes.

[Photo measurements](validation/vehicles.json) include source hashes, hand-traced outlines, feature pixels and fitted cameras. The pose stores azimuth, downward pitch and roll in degrees, distance, lateral offset and pivot height in metres, then focal length and principal point in pixels. The fit tool projects exported triangles at those fixed poses. It measures silhouette intersection over union and distance from marked details to the nearest projected vertex of the named material. White shows agreement, orange excess and cyan missing area. These are regression checks in the calibration views. They cannot verify depth, visibility of a particular vertex or real-world dimensional accuracy.

After `scripts/reference.sh`, run `scripts/vehicles.sh` for native fsdviz captures in `out/vehicles/`. The original cameras cover graphite and gold. Additional views use the photo poses, including camera roll and lens shift, then a synthetic host connection to a mapped V4 in daylight and at night. The standard regression sequence retains the stock vehicle. The earlier parked car in the Arbedo forum photograph appears to be a Model S. Use that image to compare the site and use the Highland photographs for the Model 3.

The Highland study includes head-on and straight rear views alongside the profile and two three-quarter angles. The straight views expose the shape of the lower intake, the taper of the rear bumper and the ends of the light guides. Separate mesh tests check for breaks in the reflection across each windscreen and the Highland rear window.

To compare all seven cameras offline, run `python scripts/photos.py` to fetch the original CC0 JPEGs linked in [the measurements](validation/vehicles.json) into `out/photos/`. Run `python scripts/vehicle_study.py out/photos` after `scripts/vehicles.sh` and open `out/vehicles/photo-comparison.html`. Drag the divider, fade between views or inspect outline differences. The builder checks each original against its SHA-256 before embedding a preview. Optionally pass `--cycles DIRECTORY` with matching Cycles captures named after each view, such as `highland-front.png`, to compare lighting.

For a quick check without the native renderer, install `bpy==4.5.18` with Python 3.11 and run `python scripts/photo_render.py`. It renders each GLB at the photo cameras and stacks photograph and render in `out/cycles/*-pair.jpg`. Name views to limit the run and zoom into a detail with `--scale 3 --crop X Y W H` in reference pixels.

## Station close-ups and gallery

After a full build, run `scripts/features.sh` for three 1920 × 900 map close-ups and two 1920 × 1080 connected Highland night views in `out/features`. The map shots use a narrow lens and an optional depth-aware camera finish. The capture pipeline carries defocus in the intermediate alpha channel of opaque surfaces. Transparent edges and fine wires can show halos. The normal viewer and both fsdviz captures retain their stock camera finish. Twilight is an art-directed many-town light preset.

`scripts/reference.sh` validates staged PNGs before replacing the previous captures. Open `out/views/index.html` to compare the original fsdviz row, mapped geometry and connection states. For a matched aerial comparison, use the [2024 SWISSIMAGE tile](https://data.geo.admin.ch/ch.swisstopo.swissimage-dop10/swissimage-dop10_2024_2723-1121/swissimage-dop10_2024_2723-1121_0.1_2056.tif) and run the following after capture.

```sh
gdal_translate -of PNG -srcwin 4842 5632 1000 800 swissimage-dop10_2024_2723-1121_0.1_2056.tif out/views/swissimage.png
python scripts/gallery.py out/views
```

The rendered overhead view matches the nominal ground footprint and LV95 grid direction of this crop. It is perspective-projected. Compare ground features first, since elevated objects shift relative to the orthophoto. The inferred pavement extensions carry no stall assignments.

Use `--build-only` for the many-town store without pictures. The script pins both public source archives and applies local adapters beneath ignored `out/`. To refresh after changing an adapter, start with fresh archives. Real coordinates, OSM fixtures and screenshots stay outside fsdviz. The binary gets a synthetic route, an explicit connection and the host's chosen OSM node via runtime inputs. It uses fsdviz's own generic car. No recordings or manufacturer models.

### Architecture

1. The Rust importer reconciles the index with a separately built layout by Tesla location ID. Evidence is field-specific. Verified means independently checked physical geometry, observed means directly mapped or seen, derived means calculated, estimated means plausible and unknown means absent.
2. Python uses libosmium and GEOS offline to match individual charging nodes to the ends of mapped bay polygons. It checks overlaps, building footprints and minimum road centreline clearance. An assignment can remain ambiguous despite a one-to-one fit.
3. [many-town](https://github.com/denysvitali/many-town) owns projection, elevation, roads, tiles and the runtime. Its builder consumes the layout through a generated constant table in a disposable build. The detailed mesh replaces generic platforms by exact node ID. The existing tile owner, local scale, terrain grid, material batches, zstd objects and snapshot loader remain in use. The hotel follows the mapped footprint. The paving is specific to this reviewed row.
4. [fsdviz](https://github.com/denysvitali/fsdviz) uses that store via FSDVIZ_MAPS. The native preview loads the same layout separately. Its adapter projects the physical cable exit through the current map pose, keeps a selected post until disconnect and instances unused leads. The existing parked and connected checks, port rig, pulse and camera control remain. A mapped connection frames the car from the aisle and disables the map cutaway along the camera ray at this outdoor site. Frame 6 checks the live preset without simulated input. Frame 7 switches to Signals mode to check the original seven-stall fallback. Unknown sites retain the illustration. Ambiguous nearby matches suppress the cable. A row ordinal cannot identify a physical post. A local terrain refresh fix resamples the centre when finer tiles replace coarse terrain.

### Reference evidence and limits

[Tesla](https://www.tesla.com/it_IT/findus/location/supercharger/286042) reports seven stalls at up to 250 kW at the Arbed Smart Living Hotel. [OSM](https://www.openstreetmap.org/way/1323418861) has seven individual nodes and seven bays, although the station lists 12 CCS sockets. [Site photographs](https://forum.supercharge.info/t/supercharger-arbedo-castione-switzerland/2934) show the white V4 posts, open-grid paving, red inserts, low roadside wall and glazed lower façade. An early text report said eight. SWISSIMAGE 2024 sheet 2723-1121 corroborates the parking strip between the hotel and road. Cars obscure several bays.

Mapped spacing varies from 2.95 to 3.35 m. Bay headings are around 63.6°. Neither absolute placement nor stall labels have been surveyed. [swissBUILDINGS3D](https://www.swisstopo.admin.ch/en/landscape-model-swissbuildings3d-3-0-beta) sheet 1313-22 (June 2024) gives roof elevations of 254.19, 260.81 and 264.12 m LN02. [The roof override](overrides/hotel.json) records the archive digest, building UUID and simplified tier rectangles. These approximate the principal roof planes within the OSM footprint. A lower annex, green roof and façade details are missing. The nearest swissSURFACE3D point cloud predates the installation.

The [V4 dimension drawing](https://www.rexelenergy.com/uploads/1/0/4/4/10445827/tesla_supercharger_datasheet.pdf#page=4) informs the 1.946 m height, 680 × 334 mm body, rear outlet at 1.69 m and opposite cradle at 1.13 m above the mount. Compare [the finished row](https://forum.supercharge.info/t/supercharger-arbedo-castione-switzerland/2934/4) and [the Goodwood handle recess](https://www.notateslaapp.com/news/1518/tesla-shows-off-v4-supercharger-with-space-for-screen-and-payment-terminal/). The latter illustrates a hardware variant and cannot establish payment functionality in Arbedo. Photos and drawings stay external.

The reference adapter reserves frosted metal for the enamel shell. The adapter stores the face bearing in the low three bits of each tint channel on the white panel. This lets the shader reconstruct continuous curved normals despite vertex rounding. Both faces use local metre coordinates. The [Voltflow photograph](https://voltflow.fr/medias/tesla-supercharger-v4-500-kw.webp) informs the spacing and height of the five letters. The surface and reflected-tile shaders share the same red lens and emission functions. Emission follows the map lamp control. Night brightness and scatter are artistic estimates. Reflections use the existing filtered map caches, which can lose small details. These letters do not cast dynamic light on nearby objects. Rebuild tiles and viewer together. Inspect `wordmark.png` and `illuminated.png` for the same framing in day and night and `replay.1.png` for cable clearance. The panel curvature, lettering size, mounting angle, cable shape and façade rhythm are estimates. The paving pattern and red accents are procedural. The compiler checks the reviewed alignment, heading and spacing before using the single-strip paving model. No cabinet, solar installation or extra charger was inferred. The reference renderer assumes one ground-level row. It omits some street furniture, markings, night fixtures and distant industrial detail. Five multipolygons were incomplete at the extract boundary. The explorer draws the fixed hardware. Movable leads are in the native scene.

The selection pass rejects ties within 0.75 m, distances above 2.65 m and lead curves over 3 m. The curve limit uses the nominal lead length. The other thresholds are preview heuristics. `cargo bench --locked --bench selection` times ranking and length checks on 4, 12, 32, 64 and 128 candidates. It excludes projection, curve sampling, rendering and uploads.

Static geometry is batched into tiles. Full equipment instancing, other generations, precise collision-aware cable simulation, expanded regional matching, aerial inference and vehicle performance certification remain open. The preview requires a matched layout and store, with no production discovery protocol yet. Its synthetic live frame is a software-renderer check only.

### Credits

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0. Regional extracts via [Geofabrik](https://download.geofabrik.de/). Source: Federal Office of Topography swisstopo. Terrain and distant imagery via [Mapterhorn and its providers](https://mapterhorn.com/attribution/). Inventory aggregates from Supercharge.info. The repository and CI artifacts contain no source photographs.
