# Supercharger mapping progress

## Phase 1 — Europe · in progress

**0 of 1,869 active sites documented as fully verified** under the completion criteria in [AGENTS.md](AGENTS.md). Keep the worldwide map running while completing Europe first.

The 2027-01-01 snapshot covers 1,857 open and 12 expanding sites. It uses the Supercharge.info Europe region, including all of Turkey and excluding Morocco. Recheck the scope as countries and stations are added.

| Scope | Active sites | Matched to OSM | Single hardware type with matching count | Also has a mapped 3D layout | Fully verified |
| --- | ---: | ---: | ---: | ---: | ---: |
| Europe | 1,869 | 1,354 | 1,253 | 118 | 0 |
| Slovenia | 8 | 7 | 7 | 1 | 0 |
| Italy | 113 | 72 | 62 | 0 | 0 |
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

Reading additional Tesla URL formats and checking [station conversions](validation/hardware.md#checking-former-station-nodes) raised the European match total from the original 1,139 to 1,354. Of 224 candidate ways, 192 have conversion evidence and 190 could use it after checking competing claims. Other conflicts still apply. The fifth batch has 118 count-matched OSM previews with 1,476 posts, down one from 16:23 while the Livorno imagery was changing. These counts measure linkage and consistency only.

### Combined private review · 16:58 UTC

The fifth survey covers 1,830 OSM records. The private queue keeps all 1,869 active inventory IDs, including 54 with separate inventory notes. Faversham has 16 stalls reported against 15 listed. Keep the count conflict visible and the preview on hold.

There are 1,034 registered aerials and 1,178 current reviews, up from 924 and 872 at 16:23. L’Aquila and Livorno need their new reviews in the next combined run. Italy now has 112 of 117 OSM records covered by aerials. Missing imagery includes Parma North and two sites each in Basilicata and Calabria. Some flights predate construction.

Of 224 previews, 79 are approximate traces of 942 individual posts. Fifteen traces have no confirmed bay edges. Of all traces, 78 link to active inventory sites and cover 926 posts across Germany (31 sites), France (13), the Netherlands (12), Spain (9), Italy (4), Austria (3), Slovenia (3), Belgium (2) and Sweden (1). The other Austrian trace lacks a clean link. The private atlas links 195 previews, including 77 traces. It excludes mixed hardware and disputes from model assignments.

No layout passed the 25 cm test. Of the 224 previews, 103 lack complete bay geometry and 121 await independent measurements. At Vegamót the operator and inventory give six stalls against twelve in OSM. At Zaventem the operator gives 24 against 16 in OSM. At Aosta the same 16 stalls appear across three separate entrances but the counts disagree at two entrances.

### Further field work

Include the next UK, Italian, Nordic, Irish and Balkan reviews. The Enköping rebuild invalidates the old layout despite an unchanged count. Recheck Belfast against the eight V4 units photographed at the service centre. At Dalmine, verify the double stripes, mounting and obscured paint. Compare the first three Finnish municipal aerials against dated ground photos.

## Next work

1. Reconcile 515 active sites without a clean OSM match. Of these, 185 have no identifier candidate, 19 are ambiguous and 311 need conflict review.
2. Rebuild the combined survey on the next public snapshot. Verify the traces against newer imagery, both ends of each row and independent measurements. Check additional aerials and resolve expansion conflicts before using their previews.
3. Verify each site’s equipment, mounting, full parking layout and surroundings from overhead and eye level. Apply each reusable fix across Europe and rerun affected sites.
4. Start the worldwide reconstruction campaign once Europe meets the completion criteria.

## Updating this tracker

Run the [private atlas build and combined survey](README.md#private-3d-inventory) on the same OSM snapshot. Use the optional OSM history step above. The combined survey records its source batches in `queue.json`. The queue includes open and expanding European sites even when they have no OSM candidate.

Filter active inventory IDs by the scope above. Join the [hardware audit](validation/hardware.md) by candidate ID and the survey by OSM ID. Count clean matches from `confirmed`, `inventoryOnly` and `mixed`, then restrict to `confirmed`, then require a survey scene. Record completed sites only after reviewing all evidence. Keep raw records and reviews local.

After each batch, date the new counts, explain changes and update the next work. Reopen a site when an expansion, relocation or contradictory evidence invalidates its review.
