# Supercharger mapping progress

## Phase 1 — Europe · in progress

**0 of 1,869 active sites documented as fully verified** under the completion criteria in [AGENTS.md](AGENTS.md). Keep the worldwide map running while completing Europe first.

The 2027-01-01 snapshot covers 1,857 open and 12 expanding sites. It uses the Supercharge.info Europe region, including all of Turkey and excluding Morocco. Recheck the scope as countries and stations are added.

| Scope | Active sites | Matched to OSM | Single hardware type with matching count | Also has a mapped 3D layout | Fully verified |
| --- | ---: | ---: | ---: | ---: | ---: |
| Europe | 1,869 | 1,354 | 1,253 | 118 | 0 |
| Slovenia | 8 | 7 | 7 | 1 | 0 |
| Italy | 113 | 72 | 62 | 1 | 0 |
| Germany | 335 | 255 | 241 | 20 | 0 |
| Austria | 56 | 39 | 39 | 5 | 0 |
| Switzerland | 40 | 33 | 32 | 22 | 0 |
| Netherlands | 57 | 43 | 38 | 7 | 0 |
| Spain | 109 | 90 | 80 | 0 | 0 |
| France | 288 | 230 | 207 | 7 | 0 |
| Belgium | 27 | 18 | 13 | 1 | 0 |
| Liechtenstein | 1 | 1 | 1 | 1 | 0 |
| United Kingdom | 241 | 165 | 160 | 10 | 0 |
| Finland | 54 | 43 | 36 | 1 | 0 |
| Sweden | 105 | 65 | 60 | 0 | 0 |
| Norway | 182 | 116 | 109 | 4 | 0 |
| Denmark | 45 | 28 | 26 | 20 | 0 |
| Ireland | 15 | 11 | 10 | 7 | 0 |
| Poland | 29 | 18 | 17 | 1 | 0 |

The country rows show the initial priorities. The Europe total includes all countries in scope. The columns narrow from left to right. A match requires a unique inventory link with no audit issues. Hardware counts come from inventory records. The layout column additionally requires a scene accepted by the Rust survey. Neither check establishes photographic accuracy.

## 2027-01-01 survey

The 17:02 UTC public OSM snapshot contains 6,082 map records worldwide against 9,389 active inventory records. Compared with 15:50, it removes five AC-only Destination locations and recovers four stall counts from explicit motorcar capacities. It preserves all 4,321 mapped post positions. Membury Westbound now shows the two banks facing each other.

Reading additional Tesla URL formats and checking [station conversions](validation/hardware.md#checking-former-station-nodes) raised the European match total from the original 1,139 to 1,354. Of 224 candidate ways, 193 have conversion evidence and 191 could use it after checking competing claims. Other conflicts still apply. The sixth batch has 118 count-matched OSM previews with 1,468 posts. These counts measure linkage and consistency only.

### Combined private review · 17:32 UTC

The sixth survey covers 1,825 European OSM records. It has 1,042 registered aerials, 1,703 current reviews and no stale reviews. The private queue retains all 1,869 active inventory IDs. Of 159 separate inventory notes, one has a count conflict at Faversham. The reported 16 differs from the listed 15.

There are 235 previews. The 90 approximate traces cover 1,059 posts, up from 79 traces of 942 posts at 16:58. Of these, 84 traces representing 976 posts link to an active inventory site without audit issues. The private atlas links 201 European previews, including 83 traces. It excludes mixed hardware and disputes from model assignments.

Five sets of individually traced posts remain in dispute because the OSM post list is short. These cover 67 posts at Bielefeld, Soetebier, Leer, Egerkingen and Pratteln. One Austrian trace of 16 posts lacks a clean identifier. At Espoo East the end slab stands on hatching ahead of the other eleven. At Belfast the eight mapped posts use the V4 model in the private review after comparison with EVANI construction photographs.

No layout passed the 25 cm test. Of the 235 previews, 111 lack complete bay geometry and 124 await independent measurements. Twenty-three traces have post positions only. The old layouts at Enköping and Riga are on hold after reports of replacements.

### Further field work

Add the remaining 122 OSM reviews across Finland, Poland, Switzerland, Hungary, Slovakia and Luxembourg. Investigate the duplicated point and way at Oftringen. Recheck the conflicting counts at Espoo West and the underground access at Luxembourg. At Jyväskylä the 2022 flight shows construction. In Italy the aerial gaps are Parma North and two sites each in Basilicata and Calabria.

## Next work

1. Reconcile 515 active sites without a clean OSM match. Of these, 185 have no identifier candidate, 19 are ambiguous and 311 need conflict review.
2. Rebuild the combined survey on the next public snapshot. Verify the traces against newer imagery, both ends of each row and independent measurements. Check additional aerials and resolve expansion conflicts before using their previews.
3. Verify each site’s equipment, mounting, full parking layout and surroundings from overhead and eye level. Apply each reusable fix across Europe and rerun affected sites.
4. Start the worldwide reconstruction campaign once Europe meets the completion criteria.

## Updating this tracker

Run the [private atlas build and combined survey](README.md#private-3d-inventory) on the same OSM snapshot. Use the optional OSM history step above. The combined survey records its source batches in `queue.json`. The queue includes open and expanding European sites even when they have no OSM candidate.

Filter active inventory IDs by the scope above. Join the [hardware audit](validation/hardware.md) by candidate ID and the survey by OSM ID. Count clean matches from `confirmed`, `inventoryOnly` and `mixed`, then restrict to `confirmed`, then require a survey scene. Record completed sites only after reviewing all evidence. Keep raw records and reviews local.

After each batch, date the new counts, explain changes and update the next work. Reopen a site when an expansion, relocation or contradictory evidence invalidates its review.
