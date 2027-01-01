# Supercharger mapping progress

## Phase 1 — Europe · in progress

**0 of 1,869 active sites documented as fully verified** under the completion criteria in [AGENTS.md](AGENTS.md). Keep the worldwide map running while completing Europe first.

The 2027-01-01 snapshot covers 1,857 open and 12 expanding sites. It uses the Supercharge.info Europe region, including all of Turkey and excluding Morocco. Recheck the scope as countries and stations are added.

| Scope | Active | Matched to OSM | Single type and count | Count-matched OSM layout | Approximate trace | Fully verified |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Europe | 1,869 | 1,358 | 1,255 | 116 | 121 | 0 |
| Austria | 56 | 39 | 39 | 5 | 3 | 0 |
| Belgium | 27 | 18 | 13 | 1 | 3 | 0 |
| Bulgaria | 3 | 3 | 3 | 0 | 0 | 0 |
| Croatia | 17 | 11 | 11 | 0 | 0 | 0 |
| Czech Republic | 12 | 12 | 12 | 2 | 0 | 0 |
| Denmark | 45 | 28 | 26 | 20 | 0 | 0 |
| Estonia | 3 | 2 | 2 | 0 | 0 | 0 |
| Finland | 54 | 43 | 36 | 1 | 1 | 0 |
| France | 288 | 230 | 207 | 7 | 30 | 0 |
| Germany | 335 | 258 | 242 | 20 | 42 | 0 |
| Greece | 8 | 8 | 8 | 0 | 0 | 0 |
| Hungary | 21 | 15 | 13 | 1 | 0 | 0 |
| Iceland | 20 | 8 | 8 | 0 | 0 | 0 |
| Ireland | 15 | 11 | 10 | 7 | 0 | 0 |
| Italy | 113 | 72 | 62 | 1 | 8 | 0 |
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
| Slovenia | 8 | 7 | 7 | 1 | 3 | 0 |
| Spain | 109 | 90 | 80 | 0 | 11 | 0 |
| Sweden | 105 | 65 | 60 | 0 | 1 | 0 |
| Switzerland | 40 | 34 | 33 | 21 | 2 | 0 |
| Turkey | 39 | 30 | 28 | 0 | 0 | 0 |
| United Kingdom | 241 | 165 | 160 | 10 | 0 | 0 |

A match requires a unique inventory link with no audit issues. Hardware counts come from inventory records. The OSM layout column requires a single type, matching counts and a scene accepted by the Rust survey. The trace column counts separate approximate aerial reconstructions with a clean link, including two mixed stations. Neither column establishes photographic accuracy.

## 2027-01-01 survey

The 18:31 UTC public OSM snapshot contains 6,082 worldwide map records against 9,389 active inventory records. The update adds map-only records in Viernheim and Roissy-en-France and excludes an AC-only location in Racale. Both additions have count discrepancies. All 4,321 post positions and 2,127 charging bays worldwide are preserved.

Reading additional Tesla URL formats and checking [station conversions](validation/hardware.md#checking-former-station-nodes) raised the European match total from the original 1,139 to 1,358. Of 225 candidate ways, 197 have conversion evidence and 195 could use it after checking competing claims. Other conflicts still apply. The new history checks also link Nürburgring, Hilden and Gramschatzer Wald. The last two have mixed equipment.

### Combined private review · 18:46 UTC

The ninth survey combines 350 source batches. All 1,825 European OSM records have current reviews, with no stale entries and 1,073 registered aerials. Every active inventory entry has an observation in the private queue. All 184 missing identifiers and 18 ambiguous matches have separate inventory notes. Faversham remains in conflict at 16 reported versus 15 listed. The atlas shows the individual OSM candidates for the 18 ambiguous and 309 conflicting links.

There are 270 previews. The 116 count-matched OSM layouts cover 1,446 posts. The 129 approximate traces cover 1,510 posts, up from 117 traces of 1,354 posts at 18:21. Of these, 121 traces representing 1,383 posts link to an active inventory site without audit issues. The private atlas links 235 European previews, including 119 traces. It excludes mixed hardware and disputes from model assignments.

The survey adds 29 dated Swiss orthophotos and extends 124 private scenes with OSM scenery beyond the traced area. New traces include all fourteen posts in Brugge. Morbio and Olomouc join Neuchâtel, Enköping and Riga on hold after further ground or aerial review. Estimates for photographed bearings still need field confirmation, especially for reader and cable direction.

Seven sets of individually traced posts remain in dispute because the OSM post list is short. These cover 111 posts at Bielefeld, Soetebier, Leer, Egerkingen, Pratteln, Dijon and Laxou. One Austrian trace of 16 posts lacks a clean identifier.

No layout passed the 25 cm test. Of the 270 previews, 124 lack complete bay geometry and 146 await independent measurements. Thirty-nine traces have post positions only.

## Next work

1. Reconcile 511 active sites without a clean OSM match. Of these, 184 have no identifier candidate, 18 are ambiguous and 309 need conflict review. Check specific station references, historical moves and disagreements between the OSM and inventory counts.
2. Continue individual traces and photographic checks in Iberia, the UK, Austria and the Nordics. Check the remaining gaps in public aerial coverage. Keep the underground garage at Luxembourg and the replacements at Vierumäki in the queue. The Italian aerial gaps are Parma North and two sites each in Basilicata and Calabria.
3. Verify each site’s equipment, mounting, full parking layout and surroundings from overhead and eye level. Apply each reusable fix across Europe and rerun affected sites.
4. Start the worldwide reconstruction campaign once Europe meets the completion criteria.

## Updating this tracker

Run the [private atlas build and combined survey](README.md#private-3d-inventory) on the same OSM snapshot. Use the optional OSM history step above. The combined survey records its source batches in `queue.json`. The queue includes open and expanding European sites even when they have no OSM candidate.

Filter active inventory IDs by the scope above. Join the [hardware audit](validation/hardware.md) by candidate ID and the survey by OSM ID. Count clean matches from `confirmed`, `inventoryOnly` and `mixed`, then restrict to `confirmed`, then require a survey scene. Record completed sites only after reviewing all evidence. Keep raw records and reviews local.

After each batch, date the new counts, explain changes and update the next work. Reopen a site when an expansion, relocation or contradictory evidence invalidates its review.
