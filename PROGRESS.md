# Supercharger mapping progress

## Phase 1 — Europe · in progress

**0 of 1,869 active sites documented as fully verified** under the completion criteria in [AGENTS.md](AGENTS.md). Keep the worldwide map running while completing Europe first.

The 2027-01-01 snapshot covers 1,857 open and 12 expanding sites. It uses the Supercharge.info Europe region, including all of Turkey and excluding Morocco. Recheck the scope as countries and stations are added.

| Scope | Active | Matched to OSM | Single type and count | Count-matched OSM layout | Approximate trace | Fully verified |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Europe | 1,869 | 1,412 | 1,305 | 115 | 281 | 0 |
| Austria | 56 | 41 | 41 | 5 | 7 | 0 |
| Belgium | 27 | 19 | 14 | 1 | 11 | 0 |
| Bulgaria | 3 | 3 | 3 | 0 | 0 | 0 |
| Croatia | 17 | 11 | 11 | 0 | 0 | 0 |
| Czech Republic | 12 | 12 | 12 | 2 | 3 | 0 |
| Denmark | 45 | 35 | 33 | 20 | 6 | 0 |
| Estonia | 3 | 2 | 2 | 0 | 0 | 0 |
| Finland | 54 | 43 | 36 | 1 | 8 | 0 |
| France | 288 | 242 | 216 | 6 | 89 | 0 |
| Germany | 335 | 260 | 244 | 12 | 73 | 0 |
| Greece | 8 | 8 | 8 | 0 | 0 | 0 |
| Hungary | 21 | 19 | 17 | 1 | 0 | 0 |
| Iceland | 20 | 8 | 8 | 0 | 0 | 0 |
| Ireland | 15 | 11 | 10 | 7 | 0 | 0 |
| Italy | 113 | 75 | 64 | 1 | 20 | 0 |
| Latvia | 3 | 3 | 3 | 0 | 0 | 0 |
| Liechtenstein | 1 | 1 | 1 | 0 | 0 | 0 |
| Lithuania | 1 | 0 | 0 | 0 | 0 | 0 |
| Luxembourg | 1 | 1 | 1 | 0 | 0 | 0 |
| Netherlands | 57 | 43 | 38 | 7 | 24 | 0 |
| Norway | 182 | 116 | 109 | 4 | 0 | 0 |
| Poland | 29 | 18 | 17 | 1 | 0 | 0 |
| Portugal | 12 | 12 | 12 | 8 | 0 | 0 |
| Romania | 16 | 15 | 14 | 0 | 0 | 0 |
| Serbia | 2 | 2 | 2 | 0 | 0 | 0 |
| Slovakia | 6 | 6 | 6 | 2 | 0 | 0 |
| Slovenia | 8 | 8 | 8 | 1 | 4 | 0 |
| Spain | 109 | 95 | 85 | 0 | 33 | 0 |
| Sweden | 105 | 66 | 61 | 1 | 1 | 0 |
| Switzerland | 40 | 36 | 35 | 24 | 2 | 0 |
| Turkey | 39 | 30 | 28 | 0 | 0 | 0 |
| United Kingdom | 241 | 171 | 166 | 11 | 0 | 0 |

A match requires a unique inventory link with no audit issues. Hardware counts come from inventory records. The OSM layout column requires a single type, matching counts and a scene accepted by the Rust survey. The trace column counts separate approximate aerial reconstructions with a clean link, including 25 mixed stations. Both columns come from `europe-27` of 2027-01-02. Neither column establishes photographic accuracy.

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

[Official registers](README.md#official-charge-point-registers) give an outside check on inventory counts in four countries. They do not change the match totals or verify a layout.

| Register | Snapshot | Active sites | Supports inventory | Supports map only | Differs or several addresses | No usable entry |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Germany | 2026-12-08 | 335 | 304 | 8 | 15 | 8 |
| Netherlands | 2027-01-01 | 57 | 55 | 0 | 2 | 0 |
| Finland | 2027-01-01 | 54 | 54 | 0 | 0 | 0 |
| France | 2026-03-20 | 288 | 141 | 2 | 15 | 130 |

The register backs the inventory at 72 sites in conflict review, four with ambiguous links and 32 with no identifier candidate. OSM is probably out of date at many of the 72. It differs at 20 sites whose OSM and inventory counts agree, so agreement between those two is not enough. The French file is nine months old and repeats stall labels at 92 of 260 stations. Those remain unusable. Half of its usable rows had reversed coordinates, which the parser now corrects.

Hungary’s free orthophotos are limited to 2.5 m pixels and cannot support a review. Norway’s terms rule out tracing. The Polish and Slovak services could not be reached from this workspace.

### Rebuilt private review · 21:25 UTC

`europe-14` is a fresh survey in the current workspace. It covers the same 1,825 European OSM records with 1,151 aerials and 148 previews, made of 147 mapped layouts and one new trace. The earlier reviews and 156 traces are not included. No site is fully verified.

`missing-13` has dated reviews of all 74 inventory aerials it could fetch. Seven show finished installations at stations with no identifier candidate. These are Viby J, Hillerød, Rødekro Kometvej, Engen, Portes-lès-Valence Ouest, Gothenburg Alelyckan and Oberhausen Bero Zentrum. Most other frames predate the site or have an unknown date. Two pins fall on large roofs, where an aerial cannot help. Four Icelandic frames have incomplete coverage.

Of the 178 records with no identifier candidate, 45 have one [probable OSM object](README.md#probable-osm-objects). These are leads and do not count as matches.

Viby J has an approximate trace of all 20 V4 posts. An aerial and a photo posted on 2024-12-19 agree on 11 posts to the south and nine to the north. The overhead and eye-level views were inspected. The first version had 19 posts turned by 90°. A closer look at the photo corrected this, and hatching, lamps, access road, white bay lines and a lower kerb were added.

### UK and Ireland evidence · 2027-01-01

All 31 conflicts, three probable leads and 44 missing stations now have dated inventory notes. Nothing was traced, because no aerial source is registered for either country. The match counts are unchanged.

Most conflicts look like old OSM capacities, duplicate objects or swapped motorway sides. Twelve of those rest mainly on Zapmap counts, which may share the operator’s data. Dundee, Dorking, Michaelwood Southbound, Gretna Green and Knowsley Earlsfield stay unresolved. Newport is V4 in the inventory and V3 in a forum report.

The search for open orthophotos found one useful source. The [Channel Coastal Observatory](https://coastalmonitoring.org/CCO_OGL.pdf) WMS covers four stations with frames from the opening year or later. These are Exeter services, Exeter, Darts Farm and Dover. It serves EPSG:27700 only, so the survey needs that projection with the OSTN15 grid shift before the source can be registered. Environment Agency and Northern Irish open imagery predates the stations it covers. No usable open source was found for Scotland, Wales or Ireland.

### Central and South-East Europe · 2027-01-01

Four sites have new approximate traces covering 30 posts. They are Čestlice (8 V4), Krško (8 V3), Žirovnica (8 V3) and Kozina (6 V2). Overlays, overhead views and eye-level views were compared with the aerials. Many ordinary bays and much of the landscaping are missing. Čestlice’s reader side could be reversed, and Žirovnica’s eighth post rests on a kerb shadow and one photo. Kozina’s ground photos are undated.

Another 31 mapped sites have notes that explain why they cannot be traced yet. The usual causes are hidden posts, an aerial older than the site, or comparison-only imagery in Croatia. Olomouc is on hold after a rebuild in late 2025.

All 16 count or identity conflicts have notes. Dated reports support the inventory at Fót, Szigetszentmiklós, Jastrebarsko, Aydın and İstanbul Gürpınar. Edirne and İstanbul Asia show expansions whose completion is unconfirmed. The other nine remain open. The 11 stations missing from OSM were not researched in this batch.

Bulgaria has a working orthophoto WMS in EPSG:32635, but its licence is unclear. Wrocław’s open 5 cm imagery predates its station. Slovakia’s service still returns 503. No usable source was found for the rest of Poland, Romania, Serbia, Greece or Turkey.

### Germany · 2027-01-01

Fourteen sites have new approximate traces covering 190 posts. They are Nörten-Hardenberg, Bad Oeynhausen, Schönefeld, Wetzlar, Posthausen, Herrieden, Lehre, Limburg Süd, Kösching, Soest, Lutterberg, Nottuln, Winsen and Bielefeld Beckhausstraße. The last three replace incomplete OSM post lists. Overlays were checked on all 14. The aerials have no capture date, and V3 facing relies on the connector holster seen in photos.

Seventeen other sites have notes on why they cannot be traced yet, and 51 inventory records have conflict notes. GoingElectric agrees with the inventory at 46 compared sites but may share its sources. Engen and Oberhausen Bero Zentrum are confirmed by photos but need a Tesla link in OSM. TFF Forum and GoingElectric now refuse requests from this workspace, which limits further German ground evidence.

#### Second round

Four more sites have approximate traces covering 40 posts. They are Ursensollen (8 V4), Murr (12 V3), Eschborn (16 V3) and the temporary unit at Köln/Bonn airport (4 V4), which may have been rebuilt since 2024. Hirschberg, Wörrstadt, Hemsbach, Hattersheim and Alsfeld have measured posts and stay on hold because no photo settles their facing.

All 19 mapped layouts now have notes. Eight are withheld because the aerial contradicts the mapped posts or headings. They are Jettingen, Dresden-Kaditz, Wustermark, Gensingen, Erlangen, Türkheim, Kaufering and Lindau. Bissendorf and Karlsruhe have corrected facings. Another 24 sites have notes on why they cannot be traced, mostly because the aerial predates the station.

The official services of Hamburg, Schleswig-Holstein, Bremen and Saxony-Anhalt publish open orthophotos, but all four servers time out from this workspace. They are not registered until their capabilities can be read.

#### Third round

All 220 German sites that had an aerial but no review have now been checked. Ten have a new approximate trace: Solingen, Krefeld, Windischeschenbach, Eichenzell, `node/13243014121`, Langenhagen, Panketal, Leer Ems Park, Linstow and Montabaur. Alsfeld, Hattersheim and Wörrstadt were released from hold. Together these 13 sites add 151 posts. Their ground photos are undated PlugShare pictures, which are public and allowed by the site’s crawling rules.

Seven more sites have measured posts on hold. Viernheim and Friedrichsdorf have end posts that no source shows. Soltau, Öhringen, Bergkamen, Heede and Illertissen lack a photo or a post. Another 203 sites have notes: 116 aerials show no posts and may predate the station, 72 show posts or bays without enough evidence, 13 are hidden and two have a bad OSM entry. Newer imagery is the main limit in Germany.

OSM and the inventory disagree on the count at 34 of the checked sites. The notes name both values.

### Nordics and Baltics · 2027-01-01

Nine sites have new approximate traces covering 144 posts. They are Næstved, Korsør, Struer, Vejle South, Högsbo, Kuopio South, Espoo East, Hartola and Kempele. Struer and Vejle South replace OSM layouts that disagree with the aerial. Headings at Korsør and Hartola could be reversed. Kolding has 40 measured posts but stays on hold because no photo shows which way 20 of them face.

Another 63 sites have notes, and 33 inventory records have evidence notes. Haverslev shows 40 posts against 24 in the inventory, and Slagelse shows 26 against 28. Rødekro’s ten-post OSM outline is attached to the wrong inventory record. No Norwegian site was traced.

Lantmäteriet has 16 cm orthophotos of Sweden. Its public flight catalogue dates 89 of the 105 active stations after their listed opening. The official service needs an account and approval. Its Min karta web map proxies the same images without a login, but using that from the survey would bypass the access control, so it is not a source. Without an account, Sweden depends on municipal imagery that is openly offered without a login. Gothenburg and Karlstad are registered so far, and Karlstad covers one station.

#### Second round

All 114 open Nordic and Baltic records now have a note, and 104 have a settled count. They cover 62 conflicts, 49 stations with no identifier candidate and three probable leads. Dated connector lists from Elton, laddtorsk.se and hledslukort.is and the Finnish register support the inventory over OSM wherever a count was settled. These lists show capacity only and can lag. Elton shows nine connectors at Beitostølen against 25 in the inventory.

- Still open: conflicts at Lyngdal, Alvdal, Eidsvoll Verk, Skei and Ullevaal, and missing stations at Bollnäs, Tallinn, Stjørdal North, Gol and the second Lyngdal record.
- New disagreements between Elton and the inventory: Hellerudsletta, Hokksund, Porsgrunn Downtown, Seljord, Gjennestad and Hafslo.
- Kliplev has all 48 posts measured, 24 V3 and 24 V4, and the overlay fits. It stays on hold because no photo shows which way 19 of them face.
- The 2025 Karlstad aerial shows six posts, while two current lists give 12. It probably predates the rebuild, so nothing was traced.
- Ten more Swedish stations have photo notes. Kalmar, Trollhättan and Sundsvall Birsta show construction only.
- Iceland’s open frames of 2025-08-20 cover one station after it opened, Egilsstaðir Kaupvangur. They are GeoTIFF files, which the survey cannot fetch yet.

### Italy, Iberia and the Alps · 2027-01-01

Six sites have new approximate traces covering 80 posts. They are Dalmine, Mérida, Xinzo de Limia, Torija, Sallent and Caldes de Malavella. Headings at Xinzo and Sallent could be reversed, the eastern bank at Dalmine is not photographed, and Caldes has photos of one bank only. Kemptthal, Egerkingen and Pratteln have 40 measured posts but stay on hold because no ground photo shows which way the posts face. Sources also disagree on the models at Pratteln.

Another 99 mapped sites have notes, including 25 Spanish candidates flown before they opened. Notes on 32 of the 74 conflicts include dated support for the inventory at Mogliano, Arese, Ondara, Occhiobello, Roma South West, Rovereto, Valdepeñas and Rivas. Landquart shows 20 posts against 24 in OSM. The other 42 conflicts, 17 layout reviews and about 145 trace candidates are untouched.

### France and Benelux · 2027-01-01

Ten sites have new approximate traces covering 140 posts. They are Groningen, Roosendaal, Haarlem, Avallon, Morlaix, Villedieu, Val-de-Reuil, Aurillac, Dunkerque and Laval. Headings at Avallon and on Roosendaal’s north row could be reversed. Six posts at Dunkerque are interpolated behind parked cars, and a hedge hides the posts at Aurillac. Hengelo has 16 measured posts but stays on hold without a photo of the finished site.

Another 30 mapped sites and 39 inventory records have notes. Dated evidence explains ten of the 13 register contradictions, where the register lags behind an expansion. Saint-Jean-de-Maurienne has 16 stalls against eight in the inventory. Two wrong OSM web tags (`way/1510482872` and `way/1497913323`) confuse four French records. Nine Dutch and 25 French conflicts are untouched.

### Second round in France, Benelux and the south · 2027-01-01

France and the Netherlands have 13 more approximate traces covering 186 posts. Saint-Gaudens and Val-de-Meuse are the first shown stations that combine V4 with older posts. The others are Montauban, Les Herbiers, Orléans, Aix-en-Provence, Bourges, Manissieux, Terville, Beauvais, Strasbourg Sud, Poulet de Bresse and Ridderkerk. Longvic has 16 measured posts on hold. All 34 open conflicts have notes, and the inventory count is supported at Eemnes, Nieuwerkerk, Bunnik, Limoges and Orgeval. Five mapped layouts are withheld: Saint-Julien, Saint-Louis, La Roche-sur-Yon, Bayonne and Le Mans.

Italy, Spain and Switzerland have ten more shown sites covering 90 posts. They are Jaén, Antequera, Jerez, Fuenlabrada, Cúllar, Tarquinia, Vogogna, Conegliano, Busto Arsizio and Egerkingen, whose hold was lifted by dated photos. Antas has eight measured posts on hold because one row is not photographed. Sallent’s headings were corrected by 90 degrees. Every open record in these countries now has a review. Campi Bisenzio has 16 stalls in the inventory and eight in two other sources.

### Third round in Benelux and southern France · 2027-01-01

All 178 open sites with an aerial in Benelux and France south of 47° N now have an outcome. Twenty-one have a new approximate trace covering 246 posts. Benelux has Heerlen, Vuren, Apeldoorn, Apeldoorn Oost, Emmeloord, 's-Hertogenbosch, Leusden, Zaltbommel and Charleroi. France has Tournus, Agen, Cagnes-sur-Mer, Vidauban Sud, Nice, La Léchère, Labouheyre, Montluçon, Caylar, Jura, Vienne-Chasse and Saint-Priest. Most photos are undated, and most hoop headings could be reversed.

Ten sites have measured posts on hold. At Liège, Gouda and Chambéry no source shows some end posts. The others lack a photo of a row. Nieuwerkerk, Megève and Saint-Jean-de-Maurienne have traces that the inventory check withholds. Another 144 sites have notes: 46 have unclear posts, 37 aerials predate the station, 20 sites were rebuilt, 17 are covered, 13 are closed or unconfirmed and 11 cannot be assigned.

Saint-Julien and La Roche-sur-Yon are shown again after a closer look at their photos. Weert is now on hold because a photo contradicts its heading. Twenty-nine sites disagree on the count. Two OSM entries link to stations more than 200 km away, at Coignières and Saint-Raphaël, and the audit rejects both.

### Northern France · 2027-01-02

All 108 open sites with an aerial in France north of 47° N, left over from the earlier rounds, now have an outcome. Nineteen have a new approximate trace covering 260 posts: Angers, Neuville-en-Ferrain, Tinqueux, Rungis, Boulogne-sur-Mer, Bourg-Achard, Caen, Baie de Somme, Loudéac, Le Touquet, Buchelay, Champfleury, Vannes, Laxou, Lesquin, Saint-Brieuc, Carpiquet and both Eurotunnel sites. Saint-Brieuc combines V4 with older posts. Three posts at Champfleury and one at Laxou are hidden by cars and placed within their rows. The facing of the north post at Buchelay is inferred.

Calais, Orgeval, Villabé and Noyelles-Godault have measured posts on hold. At Noyelles-Godault no source shows one end post. Another 85 sites have notes. Saint-Louis is shown again after its photos settled the facing.

The survey now compares the V4 posts in every trace with the inventory. Before, it skipped stations listed with a single generation. No existing trace was withheld by the change.

### Austria and remaining Nordic sites · 2027-01-01

All 75 open Austrian, Danish and Finnish sites with an aerial now have a trace or a note. Austria has four approximate traces covering 41 V4 posts: Völkermarkt, Niederndorf, Villach Ost and Stumm. The reader side at Villach Ost and Stumm could be reversed. Kalwang and St. Georgen have 16 measured posts each and stay on hold until photos show their rows.

The Austrian service has tiles at 0.2 m per pixel, twice as sharp as the survey used before. All 65 Austrian frames were replaced, and the reviews had already been checked at that level. Even so, 18 Austrian frames probably predate their station and 14 hide some posts.

The aerials support the inventory at Espoo West and Slagelse. They contradict it at Haverslev, Laßnitzhöhe and Liezen, which show 40, about 12 and eight posts against 24, eight and six. The ten-post site at Rødekro appears to belong to the separate Åbenrå record. Sixteen further count or identity conflicts are open.

### Photo pass outside France and Benelux · 2027-01-02

A search for ground photos in ten countries gave eight sites an approximate trace covering 96 posts: Soltau, Burgdorf, Hannover, Gießen, Berlin EUREF-Campus, Ringsheim, Köln Carlswerk and Äänekoski. Except at Ringsheim, the photos are undated. At Köln Carlswerk a photo shows all twelve posts, but trees hide most of them from above, so seven are placed by bay spacing. The connector side is assumed at Berlin and on the island at Burgdorf.

Ten more sites have measured posts on hold: Engen, Plauen, Ljubljana, Rhüden, Torri di Quartesolo, Mogliano Veneto, Verona, Poysdorf, Liezen and Espoo West. Ljubljana needs only one photo, of the separate post beside the accessible bays. Forums, host pages and local news were only sampled. New count conflicts are open at Landquart, Bergkamen, Dettelbach, Bispingen and Rüsselsheim. OSM gives Oberhausen Bero 250 chargers where the aerial shows eight. OSM `way/1414693215` at Rødekro is matched to the wrong inventory record.

### Photo pass in France and Benelux · 2027-01-02

Eleven more sites have an approximate trace covering 176 posts. France has Châtellerault, Cherbourg, Parly 2, Chasse-sur-Rhône, Biganos and Noyelles-Godault. The Netherlands has Hengelo, Emmen, Breda, Deventer and Houten. At Biganos only some hoops were seen, in both lines of the bank. Two posts at Houten are hidden by a tree and interpolated. Panoramas at Chasse-sur-Rhône settle the count at 24.

Schiedam and Mont-Saint-Michel have measured posts on hold, because photos show too few hoops to settle the facing. Pontarlier is also on hold, since photos show V4 posts facing along the row where the scene drew hoops. Uden needs only its count settled, 12 in OSM against 24 in the inventory and aerial. OSM counts that look wrong also block Villabé and Orgeval. Calais and Bayonne need a newer aerial. Counts conflict at Atlantis, Maastricht and Saint-Dizier. Nine sites on hold were not searched again in this pass, and most other noted sites still need a photo search.

### Second photo search in France and Benelux · 2027-01-02

Nine more sites have an approximate trace covering 104 posts: Aire de Cambarette, Blois, Fontainebleau, Besançon, Vesoul, Falaise, Paris Bercy, Kortrijk and Liège. Inventory and OSM agree with each count. Four posts at Falaise stand behind the cabinets and were placed from their shadows. The reader side at Paris Bercy is inferred for most posts. At Liège the three western posts are visible only in the aerial.

Poitiers has eight measured posts on hold, because its north end post stands at its own angle with no photo. The inventory and OSM disagree at Limoges, Wavre, Zaventem, Remouchamps, Namur and Aire du Granier, and the aerial shows 17 posts at Manosque against 16 listed. Nivelles, Dardilly, Béziers and Beaune have good photos and need a clearer aerial. The Panoramax licences are now recorded in the French and Benelux reviews. Of 154 candidates, 118 brought no new finding, and not all of them were studied one by one. Another 130 sites were skipped because their aerial is too old or hides the posts.

### Second photo search in Germany · 2027-01-02

Eight more German sites have an approximate trace covering 73 posts: Essen, Offenburg, Nürburgring, Mönchengladbach, Bad Rappenau, Wiesbaden, Bruchsal and Kerpen. At Kerpen the photo shows two of nine posts in the east row and six of ten in the west row. Single posts at Mönchengladbach, Bad Rappenau, Essen and Bruchsal are placed by spacing, and photos show that they exist. Hockenheim is on hold at eight posts against seven in OSM. Schwarzheide is on hold because two of its three blocks have no photo. Siegen, Reiskirchen and Frechen have clear posts and need only a photo.

Many German notes of the first round were written from thumbnails. Most of the new traces stand at sites whose note said that the aerial shows no posts. The [recheck](#recheck-of-the-german-thumbnail-notes--2027-01-02) covers the rest.

### Recheck of the German thumbnail notes · 2027-01-02

All 142 notes written from thumbnails were checked again at five times the size. Posts or bays are visible at 64 sites. Another 39 show no finished station, mostly because the aerial is too old, and 39 are hidden or unclear. Five more sites have an approximate trace covering 68 posts: Brinkum, Paderborn, Bonn, Erharting and Vaterstetten. At Brinkum and Vaterstetten the photo shows about five posts of the single row.

Ten more sites have measured posts on hold. Leipzig-Flughafen, Lohfelden, Northeim Nord, Bersteland, Wildau, Baden-Baden Cité, Münster and Zusmarshausen need a photo of the row. Oberhausen has 20 in OSM against 12 in the inventory. Herne has photos of all eight posts, but no OSM count and no inventory link. The aerial supports the inventory at Dettelbach, Bersteland and Rüsselsheim. Five OSM objects look like mapping errors: `node/9495203886`, `node/7908789926`, `node/11442899629`, `node/7926875973` and `node/3262401224`.

### Second photo search in the Alps, the south and the Nordics · 2027-01-02

Ten more sites have an approximate trace covering 72 posts: Granada, Torrent Southbound, Estepona, Mondovì, Oristano, Dorno Ovest, Sondrio, Chivasso, Cadenazzo and Kuopio North. The forum photos at Granada, Chivasso and Cadenazzo are dated, the others are not. At Kuopio North one post is hidden and the spacing comes from a camera fit. Three posts at Chivasso and single posts at Estepona and Mondovì are placed by spacing, and photos show that they exist. The aerials at Oristano and Mondovì are coarse.

Seven more sites have measured posts on hold. Torino Grugliasco, Moncalieri, Aarhus, Paimio and Sodankylä lack a photo of some posts. Totana has eight posts and the inventory lists 12. Valdepeñas has eight V3, while the inventory adds four V4. Counts also conflict at Nyborg, Ondara and Hartberg. Of 305 sites with only a note, 210 had no update in this pass.

Chivasso has no capacity in OSM. The survey now takes the count from the inventory when the link is clean and the station is open.

### Recheck of blurred notes · 2027-01-02

The 81 notes in France, Italy and Spain that called posts unclear were read again at five times or more. Seventeen sites could be traced after all. Seven are shown: Nîmes Nimotel, Châteauroux, Épinal, Limoges, Avignon Le Pontet, Affi and Lugo, with 106 posts. Ten are on hold because a post or its facing has no ground evidence. The other notes now name the real obstacle, mostly solar roofs, trees or an aerial older than the station. This completes the recheck that began in Germany.

### Count conflicts · 2027-01-02

A review can now correct an outdated OSM count with [`replaceCount`](README.md#layout-survey) when its own dated count and the inventory agree and nothing else is disputed. Nieuwerkerk, Uden, Espoo West, Megève, Villabé and Orgeval were released first. Then 84 disputed sites with an aerial were counted in the Benelux, Germany, Austria, France, Italy, Spain and the Nordics. The aerial supports the inventory at 16 sites, and 15 of them are traced. Eemnes and Barbastro are shown. Thirteen wait for ground photos, including Grandate, where one post stands apart. The other sites have aerials that fit the older OSM count, hidden posts or no clear count.

### Identity by shared details · 2027-01-02

The audit now links an isolated station when OSM and the inventory publish the same town, opening date or Tesla ID. This raised the European matches from 1,364 to 1,391. Most of the 27 stations opened after their aerial. Mons gained a link but stays on hold, as its photo shows two of 16 posts.

### Replaced station pins · 2027-01-02

The audit now accepts a stale OSM number in the inventory when the full history of the old pin shows it was [retired](validation/hardware.md#checking-former-station-nodes) at the same station. This cleared 21 European conflicts and raised the matches from 1,391 to 1,412. Eight more lost that issue but still have a count dispute.

### Ground photos for held layouts · 2027-01-02

The 93 layouts held at the time with a lead to follow were searched for dated photos. Thirteen are released with 208 posts: Ljubljana, Paimio, Saint-Quentin, Dijon, Poitiers, Mons, Dietikon, Billund, Alcácer do Sal, Obfelden, Wildau, Schwarzheide and Neumünster. Landquart was traced separately with 20 posts, because OSM maps 24 and the aerial shows 20.

YouTube Shorts may only be watched on the original page. Six German layouts first relied on downloaded frames, which were deleted. A second viewer then watched the same Shorts on YouTube without the earlier result. Only Neumünster was confirmed. Leipzig-Flughafen, Zusmarshausen, Dresden Kaditz and Wustermark got contradicting descriptions and Münster was too small to read, so those five stay on hold.

### Hoop rows settled by the aerial · 2027-01-02

Where the aerial shows the cap or the open ring shadow of every V2 or V3 post on one axis, a single agreeing photo of that row now settles it. All 160 untraced sites whose notes mention visible posts were enlarged. Six are released with 72 posts: Châlons-en-Champagne, Frechen, Norden, Kirchheim, Hoorn and Machelen. The side each hoop faces is inferred from its bay. Another 16 are sharp enough but lack a photo, including Sallanches, Holdorf, Dordrecht, Modena and six stations with V4 posts. The other 138 fail on resolution, trees, roofs, cars or V4 shadows that do not show the reader edge.

### Cap check of every drawn heading · 2027-01-02

`scripts/caps.py` measures the post tops in the cached aerials and compares them with the headings in the built scenes. Of about 2,100 readable V2 and V3 posts, more than nine in ten agree. The V2 and V3 outliers were viewed one by one. Six V4 sites with a few deviating posts show no provable error. Their aerials are shaded or older than the current posts, and at Hjørring they still show hoops where the inventory lists V4. Bissendorf had all 16 posts turned by 90 degrees, and in Lille seven posts face the lane, which its dated photo confirms. Both are corrected. Sassenheim, Maribo, Weert and parts of Randers South and Seedamm were corrected from caps and shadows just before.

Ten held layouts with 208 posts are released: Zwolle, Dordrecht, Drachten, Duiven, Maastricht, Bunnik, Kemptthal, Heede, Leipzig-Flughafen and Kolding. Schiedam follows with 16 on the single-photo rule. Each of the ten shows open ring shadows or caps on two different axes in the same aerial. At Kolding the rings narrow to bars as the posts turn around the curve. Leipzig's rings settle the disagreement between the two Shorts viewings. The side each hoop faces can still be reversed. Seven of the ten had no surroundings. Those were added, as were the ones at Mondovì, Oristano and Torrent.

Caps alone are not enough. At Kortrijk they seemed to contradict two dated photos. That reading of Kortrijk was wrong and is [corrected](#flemish-aerials-of-2026--2027-01-02). Öhringen, whose caps merge with the bay lines, and Berlin EUREF, where photo and caps disagreed, were later [settled by a video](#layouts-from-videos--2027-01-02). Odense is on hold because its shadows contradict the derived headings. Schaan is on hold because its two end posts look wrong and the terms of the Liechtenstein aerial allow comparison only.

### Search for overlooked rows · 2027-01-02

All 755 cached aerials without a scene or trace were searched for evenly spaced bright tops. The 200 best of 362 hits were viewed. About 40 show real charger rows, the rest are road paint, crossings and solar roofs. The earlier reviews had already seen nearly all of the 40. They stay untraced because the aerial predates an extension or a V4 rebuild, or because the V4 posts need a photo. Only Leiderdorp could be settled. Its 24 hoops match the inventory, while OSM maps 22. The last three tops are blurred by branches and need a ground photo. Newer imagery or dated photos will therefore help more than another look at the same frames.

### Newer and sharper aerial editions · 2027-01-02

Some providers publish a partial newer flight or a finer product beside the usual mosaic. The survey can now take such an [edition](README.md#layout-survey) for a single site. France has a 2026 flight over 99 of its 299 mapped sites, Bavaria a 20 cm product with flight dates, North Rhine-Westphalia a preliminary flight, and Spain and Catalonia recent partial flights. About 115 stations without a finished layout, or with one that needed checking, were fetched again and reviewed.

There are 27 new traces with 358 posts: 15 in France, eight in Germany and four in Spain. Aire du Granier, Hernani and Deauville replace an outdated OSM count. The largest are Bron with 40 posts and Aire du Granier with 28. At Kleinostheim the old headings were 90 degrees off. Several V4 rows rest on a construction photo and may face the other way. Caen, Blois and St Raphaël are the weakest.

Eight older Bavarian layouts were tested against the 20 cm image. All six traced ones kept their headings. At Ursensollen and Vaterstetten the posts had been placed on their shadows and moved by 0.5 to 0.8 m. Türkheim could be traced. Kaufering stays on hold because trees hide about a third of the row.

A review may now replace a wrong OSM count together with the posts mapped to it, which Deauville needed. The studio warns when a sketched cabinet covers a post, since the scene leaves that cabinet out. The two cases found, Saint-Brieuc and Krško, are corrected.

More layouts are on hold than before, because the sharper images show complete rows whose facing no photo settles. Solar roofs and trees block most of the rest.

### Panoramax sources

The robots file of `panoramax.openstreetmap.fr` bars AI agents, which the earlier reviews had missed. It hosts 92 of the 158 cited pictures, and 25 shown scenes use at least one of them. No image was stored, and automated reviews no longer fetch from that host. The owner decided on 2027-01-02 to keep these scenes and their observations.

### Derived headings

Mapped posts have positions but no facing, so the map derives one that usually points at the aisle. In traced rows V4 posts face along the row at 215 of 252 posts, and older posts at 148 of 244. Some of those headings are inferred, and V4 panels also face along the row at several sites. The survey flags each scene that has only a derived facing. There were 69 in the regional batches before the facing review below. They need a photo before their orientation counts as evidence.

On 2027-01-02 all 92 mapped layouts outside France that needed a facing check received a review. Photos settle some or all headings at 54 shown sites. Another 15 are on hold and 23 have no usable photo. At Mons, Dietikon, Obfelden, Maribo, Alcácer, Guarda and Fátima a photo disproves the derived heading, but the audit cannot accept the correction. Since then a dated photo can settle the hardware where only the OSM number differs and Tesla's location ID, the count and the generation agree. Pontarlier was the first site corrected this way. Undated photos still do not qualify. At Billund, Randers and Seedamm some headings are known only from the aerial. Freesen has a second row that no photo shows. Loulé mixes eight V3 with 16 V4 where the inventory lists 24 V4.

Counting posts seen in a photo or assumed to match those seen, the derived V4 heading was right on 42, off by 90 degrees on 167 and reversed on 16. Older posts were right on 237 and off by 90 degrees on 239. The wide V4 panel therefore usually faces the bays, as it does in the traced rows. Hoops look the same from both sides, and several V4 photos do not show which edge has the reader, so those headings could be reversed.

Over 635 reviewed V4 posts, photographed or traced, a quarter turn to the left of the bay direction fits 331, the old default 95, a quarter turn to the right 112 and a reversal 97. The survey now uses the left turn for V4 scenes with neither a photo nor a trace, and still flags them. This changed 21 scenes. Mealhada is on hold instead, because a photo supports its old heading and cannot be entered yet.

## Flight dates

On 2027-01-01 all 166 Spanish, Swiss and Czech aerials received a flight date from their providers. The frame predates the inventory opening at 43 mapped sites, 33 in Spain, six in Switzerland and four in the Czech Republic. Another 18 stations without an OSM candidate have the same problem across five countries. These sites need newer imagery before their layout can be checked. Sallent and the site at `node/13336064706` keep their traces, because photos show both finished before the flight or soon after it. Dates describe the centre of each frame.

On 2027-01-02 France and ten German states joined. Every cached French and German frame now has a flight day, or only a year for the French 2026 edition, Saxony, Saarland and Berlin. It predates the inventory opening at 110 mapped sites, 50 in Germany and 60 in France. Five traced layouts among them already show every post, because they were flown shortly before the opening. About 270 sites with neither a layout nor a hold were flown after the opening, so a note that calls the aerial too old is wrong there. Stuckenborstel is the first example: its bays stand 50 m east of the OSM marker. Austria's flight dates need an account. Bavaria gives one date per flight block, so a frame can be some time older: at Gilching photos named a day before the recorded date show finished posts where the aerial still has open pits. Do not settle a case of a few weeks by that date.

The 222 of those sites without a roof were then reviewed one by one. Eight could be traced, with 142 posts:

| Site | Posts | Flown | Main doubt |
| --- | --- | --- | --- |
| Troyes Saint-Parres | 26 V3 | 2025-04-28 | surroundings approximate |
| Le Bosc | 16 V3, 8 V4 | 2024-07-10 | V4 reader side seen on one post, 2026 extension not drawn |
| Nantes Atlantis | 12 V3, 8 V4 | 2025-05-15 | one hoop known only from the aerial |
| Roissy-en-France | 12 V3 | 2024-08-12 | one cap merges with the road paint |
| Wertheim-Almosenberg | 20 V4 | 2026-05-25 | far posts assumed to face like the near ones |
| Bernau | 16 V4 | 2026-05-01 | reader side inferred for the single post and the south-east pairs |
| Rosengarten | 16 V4 | 2026-03-18 | facing seen on at most four of eight pairs |
| Wilnsdorf | 8 V4 | 2025-06-20 | reader side seen on four posts |

Another 14 layouts went on hold, nearly all for lack of a photo that shows the V4 reader edge. The remaining 200 stay open. Trees, cars or shade hide posts at about half of them. Others were flown before an extension or conversion was finished, or show no station at the OSM marker. The flight date alone therefore does not prove that a frame shows the present layout.

### Elevated photos over older aerials · 2027-01-02

An aerial older than the station can still place the posts when a newer elevated photo shares fixed ground points with it. `scripts/rectify.py` fits the photo to the aerial and reports the error. Two Austrian sites were traced this way from the installer's project pages. At Asten the fit leaves 0.15 m rms on 20 posts and shows all 32 V4, including the 12 that replaced the first hoops and the repainted bays. At Amstetten all 12 V4 stand on the foundations seen in the aerial, with 0.20 m rms. Both photos are undated. At Liezen the same installer shows six V4 since October 2026, so the held trace of eight hoops is outdated.

A first search then covered 169 sites flown before their opening: 58 in France, 47 in Germany and 64 in Spain, Italy, Portugal, Belgium, Switzerland and the Czech Republic. Six could be traced:

| Site | Posts | Basis | Main doubt |
| --- | --- | --- | --- |
| Wörnitz | 8 V4 | drone photo, 0.40 m rms | about 0.5 m absolute |
| Gilching | 8 V4 | pits in the aerial matched along the row | last post placed by the spacing |
| Balma | 8 V4 | elevated photo, 0.25 m rms | four bases hidden, placed from their tops |
| Le Cannet-des-Maures | 8 V4 | camera fit, 0.28 m rms | facing may be reversed |
| Zličín | 12 V4 | three photos solved together, 0.20 m rms | new bays unknown |
| Lodi | 8 V4 | foundation blocks in the aerial | cabinets not placed |

Tarbes and Wolfsburg have a trace on hold. Matosinhos has its facing settled. Most other sites received only one or two searches, and about 25 outside Germany and France received almost none. Avrillé is the best French lead. Vöhringen has 28 posts according to its installer, where OSM has 25.

A second pass over 31 of them, mostly Italian, Spanish, Swiss and Czech, placed Hradec Králové (12), Noventa di Piave (8) and Mestre (20), all V4. Each rests on two or more forum photos solved together, or on old bay lines still visible in one. At Mestre the posts are spaced evenly by assumption and the ends of the row may be 0.7 m off. Ostrava is traced but on hold, because all its control lies on one side. At Udine a good elevated photo shows all eight posts, but the surroundings were rebuilt after the 2023 aerial.

### Flemish aerials of 2026 · 2027-01-02

Nine Flemish stations had never been fetched or reviewed. Their 2026 winter frames show single posts at 12.5 cm per pixel. Together with new editions for southern Flanders, Helsinki and Bern, 17 stations were checked.

Six are new, with 96 posts: Gent (24 V4), Edegem (18), Lokeren, Brugge and Heusden-Zolder (14 each) and Aalst (12), which was on hold. At Brugge, Aalst and Heusden-Zolder the facing rests on caps and shadows alone. Heusden-Zolder corrects two posts that OSM places up to 2.2 m off and a quarter turn wrong. It needed a code change, because the survey refused to replace mapped posts where V2 and V3 are mixed.

Kortrijk was turned by 90 degrees. Its two photos had been misread, and its cooling units had been sketched as charger cabinets. The EUREF layout in Berlin rested on the same kind of reading and was held until a video settled it. Machelen moved by 0.9 m. The frames confirm Bruxelles Docks and Westside Bern.

Hasselt and Vantaa (12 each) are on hold for want of a photo, and Aartselaar because the inventory lists it as closed. In Antwerp branches hide two of 14 posts. At Stekene trees hide about five of 20. Zaventem gained eight V4 after the flight.

Another 17 unreviewed sites in Switzerland, Spain, Italy and Portugal now have a dated note. None shows a finished station. Every European site with a traceable aerial has now been reviewed once. The Icelandic aerial source is removed because its robots.txt bars automated access. No layout used it.

### Held traces against photos · 2027-01-02

All 101 held traces were checked for a photo that settles their facing or model. Six could be released, with 114 posts: Kliplev (48), Arese (20), Grandate, Magliano Sabina and Baden-Baden Cité (12 each), and Verona (10). A drone photo published by Tesla covers all of Kliplev and turned 14 of its posts. At Verona the front is read on one post only. Bearings were also corrected at Saarbrücken and Salaise, which stay on hold. Search engines failed for Aalst, Aarhus, Nyborg, Hartberg, St. Georgen and the Finnish and Dutch sites, so those deserve another try.

### Layouts from videos · 2027-01-02

Ordinary YouTube videos, watched on their own pages without downloads, settled what the aerials and photos left open. They give 47 new traces with 535 posts: 21 in Spain and 26 elsewhere. Thirty of them had been on hold.

| Country | Posts | Sites |
| --- | ---: | --- |
| Spain | 226 | Albacete, Antas, Aranda, Ariza, Béjar, Bembibre, Castellón, L’Aldea, Lerma, L’Hospitalet de l’Infant, Manzanares, Marmolejo, Ocaña, Ondara, Puebla de Valverde, Rivas, Saelices, Sagunto, Valdepeñas, Valladolid, Villar de Chinchilla |
| Germany | 125 | Aichstetten, Berlin EUREF, Eging am See, Friedrichsdorf, Hemsbach, Kamen, Öhringen, Pfaffenhofen, Plauen, Saarbrücken |
| Italy | 76 | Borca di Cadore, Grugliasco, Modena, Mogliano Veneto, Moncalieri, Torri di Quartesolo |
| France | 68 | Besançon, Béziers, Chambéry, Farébersviller, Périgueux, Sallanches |
| Others | 40 | Pratteln, Jyväskylä, Zevenaar, Poysdorf |

In Spain the posts are mostly newer than the aerial, so they were fitted to ground points visible in both. Elsewhere the aerial mostly shows the posts and the video shows the facing. Manzanares, Ariza, Mogliano Veneto and Zevenaar replace an outdated OSM count. Marmolejo stands about 100 m north of its OSM marker.

Every layout was compared with its aerial. That moved the posts at Sagunto and Puebla de Valverde by up to 0.8 m and turned Poysdorf to face its bays. Few videos show every post closely, so some headings are carried along a row. Farébersviller and Eging am See rest on the cable edge, because the reader itself is hidden. At Pratteln six of 18 posts rest on foundations and caps. The side a hoop faces is often still uncertain.

Nine more Spanish layouts are on hold, including Toledo, where the inventory adds four V4 to the eight V3 in the video. At Hartberg a hoop-shaped shadow contradicts the stored V4 model. At Erftstadt only the facing of the western V4 pair is missing. Another 41 held or doubtful sites were searched without a usable video.

## Next work

The country batches `eu13-*` hold all traces and notes. `europe-27` combines them on 2027-01-02, with 1,171 current reviews and 325 traces covering 4,230 posts, of which 281 belong to an inventory entry with a unique link and no audit issue. The others have a renumbered OSM object or a disputed OSM count. Rebuild it after the next regional round.

1. Reconcile 457 active sites without a clean OSM match. Of these, 151 have no identifier candidate, 18 are ambiguous and 288 need conflict review. Most of the 151 need a mapper to add the station to OSM. Of the count conflicts, 84 with a usable aerial are [reviewed](#count-conflicts--2027-01-02). The rest need newer aerials or dated reports. Another 97 layouts are on hold, 78 with a stored trace. Most need a dated photo of the whole row. Start with Schwandorf, Erftstadt, Dreux and Dardilly Nord, where one photo would settle the layout. Public PlugShare galleries often hold dated photos that earlier notes missed.
2. Recheck the French and German sites [flown after they opened](#flight-dates) whose notes found no posts, searching the whole frame. Register newer editions for Italy, Austria and the Czech Republic. Retry the aerial servers of Hamburg, Schleswig-Holstein, Bremen and Saxony-Anhalt, which refuse connections and leave 27 German sites without an image, and those of Slovakia, Poland, Greece and Tuscany. Find newer imagery for the 43 mapped sites and 18 missing stations [flown before they opened](#flight-dates). Trace the stations that combine V4 with older posts, now that rows and posts can name their own model. There are 51 with an aerial, and the survey checks each trace against the inventory split. Keep the eye-level camera clear of cabinets. Inspect the 45 probable OSM objects and the 20 sites where a register contradicts matching counts. Check the Icelandic entries against the flight index. Seek current street photos and as-built layouts for unresolved banks and new sites. Keep the underground garage at Luxembourg and the replacements at Vierumäki in the queue. The Italian aerial gaps are Parma North and two sites each in Basilicata and Calabria.
3. Verify each site’s equipment, mounting, full parking layout and surroundings from overhead and eye level. Apply each reusable fix across Europe and rerun affected sites.
4. Start the worldwide reconstruction campaign once Europe meets the completion criteria.

## Updating this tracker

Run the [private atlas build and combined survey](README.md#private-3d-inventory) on the same OSM snapshot. Use the optional OSM history step above. The combined survey records its source batches in `queue.json`. The queue includes open and expanding European sites even when they have no OSM candidate.

Filter active inventory IDs by the scope above. Join the [hardware audit](validation/hardware.md) by candidate ID and the survey by OSM ID. Count clean matches from `confirmed`, `inventoryOnly` and `mixed`, then restrict to `confirmed`, then require a survey scene. Record completed sites only after reviewing all evidence. Keep raw records and reviews local.

After each batch, date the new counts, explain changes and update the next work. Reopen a site when an expansion, relocation or contradictory evidence invalidates its review.
