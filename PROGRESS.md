# Supercharger mapping progress

## Phase 1 — Europe · in progress

**0 of 1,869 active sites documented as fully verified** under the completion criteria in [AGENTS.md](AGENTS.md). Keep the worldwide map running while completing Europe first.

The 2027-01-01 snapshot covers 1,857 open and 12 expanding sites. It uses the Supercharge.info Europe region, including all of Turkey and excluding Morocco. Recheck the scope as countries and stations are added.

| Scope | Active sites | Matched to OSM | Single hardware type with matching count | Also has a mapped 3D layout | Fully verified |
| --- | ---: | ---: | ---: | ---: | ---: |
| Europe | 1,869 | 1,340 | 1,239 | 119 | 0 |
| Slovenia | 8 | 7 | 7 | 1 | 0 |
| Italy | 113 | 72 | 62 | 1 | 0 |
| Germany | 335 | 255 | 241 | 20 | 0 |
| Austria | 56 | 39 | 39 | 5 | 0 |
| Switzerland | 40 | 33 | 32 | 22 | 0 |
| Netherlands | 57 | 43 | 38 | 7 | 0 |
| Spain | 109 | 90 | 80 | 0 | 0 |
| France | 288 | 229 | 206 | 7 | 0 |
| United Kingdom | 241 | 154 | 149 | 10 | 0 |

The country rows show the initial priorities. The Europe total includes all countries in scope. The columns narrow from left to right. A match requires a unique inventory link with no audit issues. Hardware counts come from inventory records. The layout column additionally requires a scene accepted by the Rust survey. Neither check establishes photographic accuracy.

## 2027-01-01 survey

The 15:10 UTC public OSM snapshot contains 6,068 map records worldwide against 9,389 active inventory records. It recovered six station pins and replaced two loose groups of charge points with four station relations. All 4,321 mapped post positions were preserved. Four more charging bays were mapped.

Reading additional Tesla URL formats and checking [station conversions](validation/hardware.md#checking-former-station-nodes) raised the European match total from the original 1,139 to 1,340. Of 224 candidate ways, 192 have conversion evidence and 190 could use it after checking competing claims. Other conflicts still apply. Count-matched OSM scenes increased from 57 to 119 with 1,484 posts. These counts measure linkage and consistency only.

### Combined private review · 15:41 UTC

The third consolidated batch covers 1,812 OSM records, with all 1,869 active inventory IDs in the queue. It has 903 registered aerials, 289 current reviews and no stale reviews. The previous combined batch had 296 aerials and 171 reviews. Private aerial traces increased from 9 to 25, covering 300 approximate posts across the Netherlands (12 sites), Spain (7), Slovenia (3), France (2) and Italy (1). The Italian trace has mixed inventory hardware. The private atlas links 143 previews, including 24 of the traces.

Of 171 preview scenes across all OSM records, 88 lack complete bay geometry and 83 await independent measurements. The total includes illustrative and unmatched scenes. No layout passed the 25 cm test. Langkampfen has 11 mapped posts against 19 listed. Akersloot has 8 in OSM, 16 in inventory and 20 listed by Tesla. At Aosta, Tesla and OSM agree on 16 stalls across three separate entrances but disagree on two of the individual capacities. Keep disputed previews on hold.

### Follow-up work · 15:51 UTC

The Spain and Netherlands batches now cover all 113 and 57 OSM records respectively. Spain has nine approximate private traces with 80 posts, including a separately centred aerial at Marmolejo. The original marker is 107 m from the reviewed forecourt centre. New German and French traces, Schaan and the remaining Belgian orthophotos await the next combined run. An offline OSM replay added 19 station markers worldwide, 18 in Europe. These updates are separate from the 15:41 counts.

## Next work

1. Reconcile 529 active sites without a clean OSM match. Of these, 200 have no identifier candidate, 19 are ambiguous and 310 need conflict review.
2. Rebuild the combined survey on the next public snapshot. Verify the traces against newer imagery, both ends of each row and independent measurements. Check additional aerials and resolve expansion conflicts before using their previews.
3. Verify each site’s equipment, mounting, full parking layout and surroundings from overhead and eye level. Apply each reusable fix across Europe and rerun affected sites.
4. Start the worldwide reconstruction campaign once Europe meets the completion criteria.

## Updating this tracker

Run the [private atlas build and combined survey](README.md#private-3d-inventory) on the same OSM snapshot. Use the optional OSM history step above. The combined survey records its source batches in `queue.json`. The queue includes open and expanding European sites even when they have no OSM candidate.

Filter active inventory IDs by the scope above. Join the [hardware audit](validation/hardware.md) by candidate ID and the survey by OSM ID. Count clean matches from `confirmed`, `inventoryOnly` and `mixed`, then restrict to `confirmed`, then require a survey scene. Record completed sites only after reviewing all evidence. Keep raw records and reviews local.

After each batch, date the new counts, explain changes and update the next work. Reopen a site when an expansion, relocation or contradictory evidence invalidates its review.
