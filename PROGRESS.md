# Supercharger mapping progress

## Phase 1 — Europe · in progress

**0 of 1,869 active sites documented as fully verified** under the completion criteria in [AGENTS.md](AGENTS.md). Keep the worldwide map running while completing Europe first.

The 2027-01-01 snapshot covers 1,857 open and 12 expanding sites. It uses the Supercharge.info Europe region, including all of Turkey and excluding Morocco. Recheck the scope as countries and stations are added.

| Scope | Active | Matched to OSM | Single type and count | Count-matched OSM layout | Approximate trace | Fully verified |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Europe | 1,869 | 1,364 | 1,261 | 116 | 124 | 0 |
| Austria | 56 | 39 | 39 | 5 | 3 | 0 |
| Belgium | 27 | 18 | 13 | 1 | 3 | 0 |
| Bulgaria | 3 | 3 | 3 | 0 | 0 | 0 |
| Croatia | 17 | 11 | 11 | 0 | 0 | 0 |
| Czech Republic | 12 | 12 | 12 | 2 | 0 | 0 |
| Denmark | 45 | 28 | 26 | 20 | 0 | 0 |
| Estonia | 3 | 2 | 2 | 0 | 0 | 0 |
| Finland | 54 | 43 | 36 | 1 | 1 | 0 |
| France | 288 | 234 | 211 | 7 | 30 | 0 |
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
| Slovenia | 8 | 7 | 7 | 1 | 4 | 0 |
| Spain | 109 | 90 | 80 | 0 | 13 | 0 |
| Sweden | 105 | 65 | 60 | 0 | 1 | 0 |
| Switzerland | 40 | 34 | 33 | 21 | 2 | 0 |
| Turkey | 39 | 30 | 28 | 0 | 0 | 0 |
| United Kingdom | 241 | 167 | 162 | 10 | 0 | 0 |

A match requires a unique inventory link with no audit issues. Hardware counts come from inventory records. The OSM layout column requires a single type, matching counts and a scene accepted by the Rust survey. The trace column counts separate approximate aerial reconstructions with a clean link, including two mixed stations. Neither column establishes photographic accuracy.

## 2027-01-01 survey

The 18:31 UTC public OSM snapshot contains 6,082 worldwide map records against 9,389 active inventory records. The update adds map-only records in Viernheim and Roissy-en-France and excludes an AC-only location in Racale. Both additions have count discrepancies. All 4,321 post positions and 2,127 charging bays worldwide are preserved.

Reading additional Tesla URL formats and checking [station conversions](validation/hardware.md#checking-former-station-nodes) raised the European match total from the original 1,139 to 1,358. Of 225 candidate ways, 197 have conversion evidence and 195 could use it after checking competing claims. The [explicit station references](validation/hardware.md#matching-explicit-station-references) add six matches. Four French areas have both an operator ID and the same OSM edit replacing a former station node. Two UK outlines carry explicit Supercharge.info references. Faversham remains on hold at 16 reported versus 15 listed. The site identity does not resolve that discrepancy.

### Combined private review · 19:05 UTC

The tenth survey combines 350 source batches. All 1,825 European OSM records have current reviews, with no stale entries and 1,073 registered aerials. Every active inventory entry has an observation in the private queue. All 178 missing identifiers and 18 ambiguous matches have separate inventory notes. The atlas shows the individual OSM candidates for the 18 ambiguous and 309 conflicting links.

There are 273 previews. The 116 count-matched OSM layouts cover 1,446 posts. The 132 approximate traces cover 1,534 posts, up from 129 traces of 1,510 posts at 18:46. Of these, 124 traces representing 1,407 posts link to an active inventory site without audit issues. The private atlas links 238 European previews, including 122 traces. It excludes mixed hardware and disputes from model assignments.

New traces include eight posts at Krško and eight at Torija, where footage showed a ninth apparent position was a vacant footing. At Weert, Eindhoven, Tilburg, Rijswijk and Bissendorf, 57 hoop headings now follow the visible aisle in the private viewer. These are estimates. Morbio, Olomouc, Neuchâtel, Enköping and Riga remain on hold after ground or aerial review.

Seven sets of individually traced posts remain in dispute because the OSM post list is short. These cover 111 posts at Bielefeld, Soetebier, Leer, Egerkingen, Pratteln, Dijon and Laxou. One Austrian trace of 16 posts lacks a clean identifier.

No layout passed the 25 cm test. Of the 273 previews, 125 lack complete bay geometry and 148 await independent measurements. Forty traces have post positions only.

### OSM refresh · 19:18 UTC

The newer OSM export still has 6,082 stations worldwide and 4,321 post positions. Charging bays rose to 2,146. Colmar changed from a node to an area. The European counts above still use the 18:31 snapshot until the affected reviews are checked. Poitiers Sud moved its Tesla link to `contact:website`. Two OSM stations in Göttingen and Kassel reference the same location ID. Keep both in review.

## Next work

1. Reconcile 505 active sites without a clean OSM match. Of these, 178 have no identifier candidate, 18 are ambiguous and 309 need conflict review. Check specific station references, historical moves and disagreements between the OSM and inventory counts.
2. Review the newly available Finnish and Danish orthophotos. Check permitted aerials near inventory entries without OSM identifiers and revisit the finer regional Italian imagery. Keep the underground garage at Luxembourg and the replacements at Vierumäki in the queue. The Italian aerial gaps are Parma North and two sites each in Basilicata and Calabria.
3. Verify each site’s equipment, mounting, full parking layout and surroundings from overhead and eye level. Apply each reusable fix across Europe and rerun affected sites.
4. Start the worldwide reconstruction campaign once Europe meets the completion criteria.

## Updating this tracker

Run the [private atlas build and combined survey](README.md#private-3d-inventory) on the same OSM snapshot. Use the optional OSM history step above. The combined survey records its source batches in `queue.json`. The queue includes open and expanding European sites even when they have no OSM candidate.

Filter active inventory IDs by the scope above. Join the [hardware audit](validation/hardware.md) by candidate ID and the survey by OSM ID. Count clean matches from `confirmed`, `inventoryOnly` and `mixed`, then restrict to `confirmed`, then require a survey scene. Record completed sites only after reviewing all evidence. Keep raw records and reviews local.

After each batch, date the new counts, explain changes and update the next work. Reopen a site when an expansion, relocation or contradictory evidence invalidates its review.
