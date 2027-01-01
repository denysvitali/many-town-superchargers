# Supercharger mapping progress

## Phase 1 — Europe · in progress

**0 of 1,869 active sites documented as fully verified** under the completion criteria in [AGENTS.md](AGENTS.md). Keep the worldwide map running while completing Europe first.

The 2027-01-01 snapshot covers 1,857 open and 12 expanding sites. It uses the Supercharge.info Europe region, including all of Turkey and excluding Morocco. Recheck the scope as countries and stations are added.

| Scope | Active sites | Matched to OSM | Single hardware type with matching count | Also has a mapped 3D layout | Fully verified |
| --- | ---: | ---: | ---: | ---: | ---: |
| Europe | 1,869 | 1,354 | 1,253 | 119 | 0 |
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

The country rows show the initial priorities. The Europe total includes all countries in scope. The columns narrow from left to right. A match requires a unique inventory link with no audit issues. Hardware counts come from inventory records. The layout column additionally requires a scene accepted by the Rust survey. Neither check establishes photographic accuracy.

## 2027-01-01 survey

The 15:50 UTC public OSM snapshot contains 6,087 map records worldwide against 9,389 active inventory records. Compared with 15:10 it adds 19 stations, including 12 UK partner sites and six more in continental Europe and Iceland. It preserves all 4,321 mapped post positions worldwide. The three perimeter rows at Nootdorp now face into the parking court.

Reading additional Tesla URL formats and checking [station conversions](validation/hardware.md#checking-former-station-nodes) raised the European match total from the original 1,139 to 1,354. Of 224 candidate ways, 192 have conversion evidence and 190 could use it after checking competing claims. Other conflicts still apply. Count-matched OSM scenes increased from 57 to 119 with 1,484 posts. These counts measure linkage and consistency only.

### Combined private review · 16:23 UTC

The fourth combined survey covers 1,830 OSM records and keeps all 1,869 active inventory IDs in the queue. There are 924 registered aerials, 872 current reviews and no stale reviews. The 15:41 batch had 903 aerials and 289 reviews. The private survey now has aerials for all 298 French, 113 Spanish, 69 Austrian, 57 Dutch and 28 Belgian OSM records. Some images predate construction.

There are 199 private previews including 53 approximate aerial traces of 651 posts. Three traces cover individual posts without matching bay edges. Of all traces, 52 link to active inventory sites and cover 635 posts across Germany (14 sites), the Netherlands (12), France (9), Spain (9), Austria (3), Slovenia (3), Belgium (1) and Italy (1). The remaining Austrian trace has no clean link. The private atlas links 170 previews, including 51 traces. It excludes mixed hardware and disputes from model assignments.

Of the 199 previews, 91 lack complete bay geometry and 108 await independent measurements. No layout passed the 25 cm test. At Vegamót the operator and inventory give six stalls against twelve in OSM. At Zaventem the operator gives 24 against 16 in OSM. At Aosta the same 16 stalls appear across three separate entrances but the counts disagree at two entrances. Keep disputed previews on hold.

### Further field work

Edegem has a separate 18-post approximation with visible wheel stops, equipment cabinets and tree islands. Check the angled units and uncertain bay ends against recent ground evidence. Include this and additional French and German traces in the next combined batch.

## Next work

1. Reconcile 515 active sites without a clean OSM match. Of these, 185 have no identifier candidate, 19 are ambiguous and 311 need conflict review.
2. Rebuild the combined survey on the next public snapshot. Verify the traces against newer imagery, both ends of each row and independent measurements. Check additional aerials and resolve expansion conflicts before using their previews.
3. Verify each site’s equipment, mounting, full parking layout and surroundings from overhead and eye level. Apply each reusable fix across Europe and rerun affected sites.
4. Start the worldwide reconstruction campaign once Europe meets the completion criteria.

## Updating this tracker

Run the [private atlas build and combined survey](README.md#private-3d-inventory) on the same OSM snapshot. Use the optional OSM history step above. The combined survey records its source batches in `queue.json`. The queue includes open and expanding European sites even when they have no OSM candidate.

Filter active inventory IDs by the scope above. Join the [hardware audit](validation/hardware.md) by candidate ID and the survey by OSM ID. Count clean matches from `confirmed`, `inventoryOnly` and `mixed`, then restrict to `confirmed`, then require a survey scene. Record completed sites only after reviewing all evidence. Keep raw records and reviews local.

After each batch, date the new counts, explain changes and update the next work. Reopen a site when an expansion, relocation or contradictory evidence invalidates its review.
