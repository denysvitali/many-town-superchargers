# Supercharger mapping progress

## Phase 1 — Europe · in progress

**0 of 1,869 active sites documented as fully verified** under the completion criteria in [AGENTS.md](AGENTS.md). Keep the worldwide map running while completing Europe first.

The 2027-01-01 snapshot covers 1,857 open and 12 expanding sites. It uses the Supercharge.info Europe region, including all of Turkey and excluding Morocco. Recheck the scope as countries and stations are added.

| Scope | Active | Matched to OSM | Single type and count | Count-matched OSM layout | Approximate trace | Fully verified |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Europe | 1,869 | 1,364 | 1,261 | 113 | 146 | 0 |
| Austria | 56 | 39 | 39 | 5 | 3 | 0 |
| Belgium | 27 | 18 | 13 | 1 | 5 | 0 |
| Bulgaria | 3 | 3 | 3 | 0 | 0 | 0 |
| Croatia | 17 | 11 | 11 | 0 | 0 | 0 |
| Czech Republic | 12 | 12 | 12 | 2 | 0 | 0 |
| Denmark | 45 | 28 | 26 | 18 | 4 | 0 |
| Estonia | 3 | 2 | 2 | 0 | 0 | 0 |
| Finland | 54 | 43 | 36 | 1 | 3 | 0 |
| France | 288 | 234 | 211 | 7 | 30 | 0 |
| Germany | 335 | 258 | 242 | 19 | 49 | 0 |
| Greece | 8 | 8 | 8 | 0 | 0 | 0 |
| Hungary | 21 | 15 | 13 | 1 | 0 | 0 |
| Iceland | 20 | 8 | 8 | 0 | 0 | 0 |
| Ireland | 15 | 11 | 10 | 7 | 0 | 0 |
| Italy | 113 | 72 | 62 | 1 | 13 | 0 |
| Latvia | 3 | 3 | 3 | 0 | 0 | 0 |
| Liechtenstein | 1 | 1 | 1 | 1 | 0 | 0 |
| Lithuania | 1 | 0 | 0 | 0 | 0 | 0 |
| Luxembourg | 1 | 1 | 1 | 0 | 0 | 0 |
| Netherlands | 57 | 43 | 38 | 7 | 17 | 0 |
| Norway | 182 | 116 | 109 | 4 | 0 | 0 |
| Poland | 29 | 18 | 17 | 1 | 0 | 0 |
| Portugal | 12 | 4 | 4 | 4 | 0 | 0 |
| Romania | 16 | 15 | 14 | 0 | 0 | 0 |
| Serbia | 2 | 2 | 2 | 0 | 0 | 0 |
| Slovakia | 6 | 6 | 6 | 2 | 0 | 0 |
| Slovenia | 8 | 7 | 7 | 1 | 4 | 0 |
| Spain | 109 | 90 | 80 | 0 | 15 | 0 |
| Sweden | 105 | 65 | 60 | 0 | 1 | 0 |
| Switzerland | 40 | 34 | 33 | 21 | 2 | 0 |
| Turkey | 39 | 30 | 28 | 0 | 0 | 0 |
| United Kingdom | 241 | 167 | 162 | 10 | 0 | 0 |

A match requires a unique inventory link with no audit issues. Hardware counts come from inventory records. The OSM layout column requires a single type, matching counts and a scene accepted by the Rust survey. The trace column counts separate approximate aerial reconstructions with a clean link, including two mixed stations. Neither column establishes photographic accuracy.

## 2027-01-01 survey

The 19:29 UTC public OSM snapshot contains 6,082 map records worldwide against 9,389 active inventory records. It includes 4,321 mapped posts and 2,146 charging bays, up 19 bays since 18:31. Colmar changed from a node to a way. Poitiers Sud now gives its Tesla link in `contact:website`. Göttingen and Kassel share a location ID and remain in review.

Tesla links and [station conversions](validation/hardware.md#checking-former-station-nodes) raised the European match total from the original 1,139 to 1,358. Of 226 candidate ways, 198 have conversion evidence and 196 could use it after checking competing claims. The [explicit station references](validation/hardware.md#matching-explicit-station-references) add six matches. Four French areas have both an operator ID and the same OSM edit replacing a former station node. Two UK outlines carry explicit Supercharge.info references. Faversham remains on hold at 16 reported versus 15 listed.

### Combined private review · 20:17 UTC

The twelfth survey (`europe-12`) combines 350 source batches. All 1,825 European OSM records have current reviews, with no stale entries and 1,163 registered aerials. Every active inventory entry has an observation in the private queue. All 178 missing identifiers and 18 ambiguous matches have separate inventory notes. The atlas shows each OSM candidate for the 18 ambiguous and 309 conflicting links.

There are 294 previews, up from 292 at 20:04. The 113 count-matched OSM layouts cover 1,398 posts. The 156 approximate traces cover 1,836 posts. Of these, 146 traces representing 1,649 posts link to an active inventory site without audit issues. The private atlas links 257 previews, including 144 traces. It excludes mixed hardware and disputes from model assignments.

Charleroi and Liège add 28 traced positions. Liège has a conflicting report of 12 versus 16 and needs a fresh count. Billund, Esbjerg and eight Portuguese sites have updated photo or parking evidence. All 46 Danish and 46 of 47 Finnish OSM records now have aerial comparisons. The Finnish exception is physically in Sweden. The available Icelandic mosaic covered one of 16 OSM records, a closed location. Aerials vary in age and can predate construction.

Vejle and Struer have separate private layouts for 36 V4 chargers. Their OSM counts agree, but the Vejle distribution across banks and the position of Struer’s eastern bank disagree with the imagery. Preserve the OSM overlay for comparison. Kaufering is on hold because the mapped row crosses tree islands.

Eight traces covering 151 posts are in dispute because mapped post lists are short. These are Bielefeld, Soetebier, Leer, Kolding, Egerkingen, Pratteln, Dijon and Laxou. Two other traces covering 36 posts lack a clean identity or count match.

No layout passed the 25 cm test. Of the 294 previews, 138 lack complete bay geometry and 156 await independent measurements. Fifty-five traces have post positions only.

### Unmatched inventory aerials

The separate [inventory review](README.md#aerials-for-unmatched-inventory-records) in `out/surveys/missing-12/inventory-aerials` lists all 178 European records with no identifier candidate. Of 73 cached aerials, 48 have dated observations and 25 await review. Five Icelandic entries need a coverage check and 100 entries lack a configured source. These frames add no OSM matches or 3D layouts.

### Workspace recovery · 20:45 UTC

The private files behind `europe-12` and `missing-12` are absent from the current workspace. The counts above describe that survey and cannot be reproduced here until its evidence is restored. `scripts/workspace.sh` rebuilt the same 1,869 active sites, 1,364 matches, 309 conflicts, 18 ambiguous links and 178 records with no candidate from public sources. Reviews, traces and sketches need either a copy from the earlier workspace or new work. Export them with `scripts/evidence.py` after every batch.

### Official register comparison · 21:15 UTC

[Official registers](README.md#official-charge-point-registers) give an outside check on inventory counts in three countries. They do not change the match totals or verify a layout.

| Register | Snapshot | Active sites | Supports inventory | Supports map only | Differs or several addresses | No usable entry |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Germany | 2026-12-08 | 335 | 304 | 8 | 15 | 8 |
| Netherlands | 2027-01-01 | 57 | 55 | 0 | 2 | 0 |
| France | 2026-03-20 | 288 | 141 | 2 | 15 | 130 |

The register backs the inventory at 70 sites in conflict review, four with ambiguous links and 23 with no identifier candidate. OSM is probably out of date at many of the 70. It differs at 20 sites whose OSM and inventory counts agree, so agreement between those two is not enough. The French file is nine months old and repeats stall labels at 92 of 260 stations. Those remain unusable. Half of its usable rows had reversed coordinates, which the parser now corrects.

Hungary’s free orthophotos are limited to 2.5 m pixels and cannot support a review. Norway’s terms rule out tracing. The Polish and Slovak services could not be reached from this workspace.

### Rebuilt private review · 21:25 UTC

`europe-14` is a fresh survey in the current workspace. It covers the same 1,825 European OSM records with 1,151 aerials and 148 previews, made of 147 mapped layouts and one new trace. The earlier reviews and 156 traces are not included. No site is fully verified.

`missing-13` has dated reviews of all 74 inventory aerials it could fetch. Seven show finished installations at stations with no identifier candidate. These are Viby J, Hillerød, Rødekro Kometvej, Engen, Portes-lès-Valence Ouest, Gothenburg Alelyckan and Oberhausen Bero Zentrum. Most other frames predate the site or have an unknown date. Two pins fall on large roofs, where an aerial cannot help. Four Icelandic frames have incomplete coverage.

Of the 178 records with no identifier candidate, 45 have one [probable OSM object](README.md#probable-osm-objects). These are leads and do not count as matches.

Viby J has an approximate trace of all 20 V4 posts. An aerial and a photo posted on 2024-12-19 agree on 11 posts to the south and nine to the north. The overhead and eye-level views were inspected. Hatching, lamps and the access road are missing. Kerb height and the colour of the accessible bay lines are wrong.

### UK and Ireland evidence · 2027-01-01

All 31 conflicts, three probable leads and 44 missing stations now have dated inventory notes. Nothing was traced, because no aerial source is registered for either country. The match counts are unchanged.

Most conflicts look like old OSM capacities, duplicate objects or swapped motorway sides. Twelve of those rest mainly on Zapmap counts, which may share the operator’s data. Dundee, Dorking, Michaelwood Southbound, Gretna Green and Knowsley Earlsfield stay unresolved. Newport is V4 in the inventory and V3 in a forum report.

The search for open orthophotos found one useful source. The [Channel Coastal Observatory](https://coastalmonitoring.org/CCO_OGL.pdf) WMS covers four stations with frames from the opening year or later. These are Exeter services, Exeter, Darts Farm and Dover. It serves EPSG:27700 only, so the survey needs that projection with the OSTN15 grid shift before the source can be registered. Environment Agency and Northern Irish open imagery predates the stations it covers. No usable open source was found for Scotland, Wales or Ireland.

### Central and South-East Europe · 2027-01-01

Four sites have new approximate traces covering 30 posts. They are Čestlice (8 V4), Krško (8 V3), Žirovnica (8 V3) and Kozina (6 V2). Overlays, overhead views and eye-level views were compared with the aerials. Many ordinary bays and much of the landscaping are missing. Čestlice’s reader side could be reversed, and Žirovnica’s eighth post rests on a kerb shadow and one photo. Kozina’s ground photos are undated.

Another 31 mapped sites have notes that explain why they cannot be traced yet. The usual causes are hidden posts, an aerial older than the site, or comparison-only imagery in Croatia. Olomouc is on hold after a rebuild in late 2025.

All 16 count or identity conflicts have notes. Dated reports support the inventory at Fót, Szigetszentmiklós, Jastrebarsko, Aydın and İstanbul Gürpınar. Edirne and İstanbul Asia show expansions whose completion is unconfirmed. The other nine remain open. The 11 stations missing from OSM were not researched in this batch.

Bulgaria has a working orthophoto WMS in EPSG:32635, but its licence is unclear. Wrocław’s open 5 cm imagery predates its station. Slovakia’s service still returns 503. No usable source was found for the rest of Poland, Romania, Serbia, Greece or Turkey.

The traces above and the UK notes are in the country batches. `europe-14` does not include them until the next combined survey.

## Next work

1. Reconcile 505 active sites without a clean OSM match. Of these, 178 have no identifier candidate, 18 are ambiguous and 309 need conflict review. Check specific station references, historical moves and disagreements between the OSM and inventory counts.
2. Trace the other six visible installations after finding ground photos. Inspect the 45 probable OSM objects and the 20 sites where a register contradicts matching counts. Check the Icelandic entries against the flight index. Seek current street photos and as-built layouts for unresolved banks and new sites. Keep the underground garage at Luxembourg and the replacements at Vierumäki in the queue. The Italian aerial gaps are Parma North and two sites each in Basilicata and Calabria.
3. Verify each site’s equipment, mounting, full parking layout and surroundings from overhead and eye level. Apply each reusable fix across Europe and rerun affected sites.
4. Start the worldwide reconstruction campaign once Europe meets the completion criteria.

## Updating this tracker

Run the [private atlas build and combined survey](README.md#private-3d-inventory) on the same OSM snapshot. Use the optional OSM history step above. The combined survey records its source batches in `queue.json`. The queue includes open and expanding European sites even when they have no OSM candidate.

Filter active inventory IDs by the scope above. Join the [hardware audit](validation/hardware.md) by candidate ID and the survey by OSM ID. Count clean matches from `confirmed`, `inventoryOnly` and `mixed`, then restrict to `confirmed`, then require a survey scene. Record completed sites only after reviewing all evidence. Keep raw records and reviews local.

After each batch, date the new counts, explain changes and update the next work. Reopen a site when an expansion, relocation or contradictory evidence invalidates its review.
