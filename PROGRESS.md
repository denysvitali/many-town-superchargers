# Supercharger mapping progress

## Phase 1 — Europe · in progress

**0 of 1,869 active sites documented as fully verified** under the completion criteria in [AGENTS.md](AGENTS.md). Keep the worldwide map running while completing Europe first.

The 2027-01-01 snapshot covers 1,857 open and 12 expanding sites. It uses the Supercharge.info Europe region, including all of Turkey and excluding Morocco. Recheck the scope as countries and stations are added.

| Scope | Active sites | Matched to OSM | Single hardware type with matching count | Also has a mapped 3D layout | Fully verified |
| --- | ---: | ---: | ---: | ---: | ---: |
| Europe | 1,869 | 1,318 | 1,217 | 115 | 0 |
| Slovenia | 8 | 7 | 7 | 1 | 0 |
| Italy | 113 | 72 | 62 | 1 | 0 |
| Germany | 335 | 251 | 237 | 18 | 0 |
| Austria | 56 | 38 | 38 | 5 | 0 |
| Switzerland | 40 | 32 | 31 | 22 | 0 |

The country rows show the initial priorities. The Europe total includes all countries in scope. The columns narrow from left to right. A match requires a unique inventory link with no audit issues. Hardware counts come from inventory records. The layout column additionally requires a scene accepted by the Rust survey. Neither check establishes photographic accuracy.

## 2027-01-01 survey

The 14:13 UTC worldwide OSM snapshot contains 6,060 sites against 9,389 active inventory records. Reading more Tesla URL formats and checking [station conversions](validation/hardware.md#checking-former-station-nodes) raised European matches from 1,139 to 1,318. Of 224 candidate ways, 173 have evidence of a conversion. Other conflicts still apply. Count-matched OSM scenes increased from 57 to 115 with 1,464 mapped posts. These are newly linked layouts, not new measurements.

### Combined private review · 15:07 UTC

The first two consolidated batches cover 1,804 OSM records and retain all 1,869 active inventory IDs in the queue. The second has 296 registered aerials, 171 current reviews and no stale reviews. Nine additional private traces cover 108 approximate post positions at Ljubljana, Maribor, Kozina, Brennero, Harderwijk, Heerlen, Emmen, Xinzo de Limia and Algeciras. These are separate from the OSM layouts above. One trace has mixed inventory hardware. None has independent position verification.

Of 156 preview scenes across all OSM records, 93 lack complete bay geometry and 63 await independent measurements. The total includes illustrative and unmatched scenes. Private reviews found 11 mapped posts against 19 listed at Langkampfen. Akersloot has 8 in OSM, 16 in inventory and 20 listed by Tesla. Both stay on hold.

An OSM-only replay recovered six previously filtered station pins and replaced two loose post clusters with four station relations. The replay reached 6,068 map records. It remains separate from the baseline above. Only 19 of 32 scenery batches were available locally before Overpass throttled the refresh.

## Next work

1. Reconcile 551 active sites without a clean OSM match. Of these, 210 have no identifier candidate. Check the remaining 341 for conflicting, ambiguous or incomplete evidence.
2. Verify the nine traces against newer imagery, both ends of each row and independent measurements. Check additional aerials and resolve expansion conflicts before using their previews.
3. Verify each site’s equipment, mounting, full parking layout and surroundings from overhead and eye level. Apply each reusable fix across Europe and rerun affected sites.
4. Start the worldwide reconstruction campaign once Europe meets the completion criteria.

## Updating this tracker

Run the [private atlas build and combined survey](README.md#private-3d-inventory) on the same OSM snapshot. Use the optional OSM history step above. The combined survey records its source batches in `queue.json`. The queue includes open and expanding European sites even when they have no OSM candidate.

Filter active inventory IDs by the scope above. Join the [hardware audit](validation/hardware.md) by candidate ID and the survey by OSM ID. Count clean matches from `confirmed`, `inventoryOnly` and `mixed`, then restrict to `confirmed`, then require a survey scene. Record completed sites only after reviewing all evidence. Keep raw records and reviews local.

After each batch, date the new counts, explain changes and update the next work. Reopen a site when an expansion, relocation or contradictory evidence invalidates its review.
