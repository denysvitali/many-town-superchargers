# Supercharger mapping progress

## Phase 1 — Europe · in progress

**0 of 1,869 active sites documented as fully verified** under the completion criteria in [AGENTS.md](AGENTS.md). Keep the worldwide map running while completing Europe first.

The 2027-01-01 baseline covers 1,857 open and 12 expanding sites. It uses the Supercharge.info Europe region, including all of Turkey and excluding Morocco. Recheck the scope as countries and stations are added.

| Scope | Active sites | Matched to OSM | Single hardware type with matching count | Also has a mapped 3D layout | Fully verified |
| --- | ---: | ---: | ---: | ---: | ---: |
| Europe | 1,869 | 1,139 | 1,053 | 57 | 0 |
| Slovenia | 8 | 6 | 6 | 0 | 0 |
| Italy | 113 | 67 | 59 | 1 | 0 |
| Germany | 335 | 226 | 214 | 10 | 0 |
| Austria | 56 | 34 | 34 | 1 | 0 |
| Switzerland | 40 | 17 | 17 | 10 | 0 |

The country rows show the initial priorities. The Europe total includes all countries in scope. The columns narrow from left to right. A match requires a unique inventory link with no audit issues. Hardware counts come from inventory records. The layout column additionally requires a scene accepted by the Rust survey. Neither check establishes photographic accuracy.

## Next work

1. Reconcile 730 active sites without a clean OSM match. Of these, 255 have no identifier candidate. Check the remaining 475 for conflicting, ambiguous or incomplete evidence.
2. Start with Ljubljana, then work through Italy, Germany and Austria. Validate the automated parking detections against dated imagery and ground photos. The pilot found 12 candidate dividers in Ljubljana and 10 in Brennero.
3. Verify each site’s equipment, mounting, full parking layout and surroundings from overhead and eye level. Apply each reusable fix across Europe and rerun affected sites.
4. Start the worldwide reconstruction campaign once Europe meets the completion criteria.

## Updating this tracker

Run the [private atlas build](README.md#private-3d-inventory) and the Rust survey on the same OSM snapshot. For this baseline the survey command was `cargo run --locked --bin survey -- out/site/sites.json global-check all`.

Filter active inventory IDs by the scope above. Join the [hardware audit](validation/hardware.md) by candidate ID and the survey by OSM ID. Count clean matches from `confirmed`, `inventoryOnly` and `mixed`, then restrict to `confirmed`, then require a survey scene. Record completed sites only after reviewing all evidence. Keep raw records and reviews local.

After each batch, date the new counts, explain changes and update the next work. Reopen a site when an expansion, relocation or contradictory evidence invalidates its review.
