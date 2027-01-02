//! Offline site-level evidence only. Never assign inventory counts to individual posts.
use super::{Path, Result, V, coord, fs, hash, json, list, precision, select};
use std::collections::{BTreeMap, BTreeSet};
use time::{Date, macros::format_description};

const MAX_GAP_M: f64 = 300.;
const RIVAL_M: f64 = 1000.;

fn location(s: &str) -> Option<String> {
    (!s.is_empty()
        && s.bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"-_".contains(&b)))
    .then(|| s.to_ascii_lowercase())
}

fn tesla(web: &V) -> Option<String> {
    let url = web.as_str()?.split('#').next()?;
    let (url, query) = url.split_once('?').unwrap_or((url, ""));
    let (host, path) = url.strip_prefix("https://")?.split_once('/')?;
    if !matches!(host, "tesla.com" | "www.tesla.com") {
        return None;
    }
    let mut ids = query
        .split('&')
        .filter_map(|arg| arg.strip_prefix("location="));
    let query_id = ids.next();
    if ids.next().is_some() {
        return None;
    }
    let parts: Vec<_> = path.trim_end_matches('/').split('/').collect();
    match parts.as_slice() {
        ["findus"] | [_, "findus"] => location(query_id?),
        ["findus", "location", "supercharger", id]
        | [_, "findus", "location", "supercharger", id]
        | ["charging", "guest", "site", id] => {
            if query_id.is_some_and(|q| !q.eq_ignore_ascii_case(id)) {
                return None;
            }
            location(id)
        }
        _ => None,
    }
}

fn gap(site: &V, record: &V) -> Option<f64> {
    let [a, b] = coord(&site["at"]).ok()?;
    let gps = &record["gps"];
    let [x, y] = coord(&json!([gps["latitude"], gps["longitude"]])).ok()?;
    if [a, b] == [0., 0.] || [x, y] == [0., 0.] {
        return None;
    }
    Some(precision::cm([b, a], [y, x]) / 100.)
}

pub(super) fn closed(site: &V) -> bool {
    site["hours"].as_str().is_some_and(|hours| {
        matches!(
            hours.trim().to_ascii_lowercase().as_str(),
            "closed" | "off" | "mo-su closed" | "mo-su off" | "24/7 closed" | "24/7 off"
        )
    })
}

fn assess(
    row: &mut V,
    site: &V,
    record: &V,
    number: u64,
    web: Option<&str>,
    conversion: &V,
    reference: &V,
) {
    let mut issues = Vec::new();
    let mut evidence = Vec::new();
    if let Some(id) = record["osmId"].as_u64() {
        if id == number {
            evidence.push("osmId")
        } else if conversion["node"] == id
            && (conversion["link"] == "retired"
                || site["id"].as_str().is_some_and(|s| s.starts_with("way/")))
            && (web.is_some_and(|w| conversion["locationId"] == w)
                || (reference["kind"] == "ref:EU:EVSE"
                    && reference["locationId"] == conversion["locationId"]))
            && conversion["changeset"].as_u64().is_some_and(|n| n > 0)
            && matches!(
                conversion["link"].as_str(),
                Some("post" | "boundary" | "deleted" | "enclosed" | "retired")
            )
        {
            evidence.push("osmConversion");
            row["conversion"] = conversion.clone();
        } else {
            issues.push("different OSM number")
        }
    }
    if let (Some(a), Some(b)) = (web, record["locationId"].as_str().filter(|s| !s.is_empty())) {
        if a.eq_ignore_ascii_case(b) {
            evidence.push("locationId")
        } else {
            issues.push("different Tesla ID")
        }
    }
    if let Some(tag) = reference["kind"].as_str() {
        evidence.push(tag);
        row["stationReference"] = reference.clone();
    }
    let distance = gap(site, record);
    if distance.is_none_or(|d| d > MAX_GAP_M) {
        issues.push("missing or distant position")
    }
    if record["status"] != "OPEN" {
        issues.push("not open")
    }
    if closed(site) {
        issues.push("OSM marks site closed")
    }
    let capacity = record["stallCount"].as_u64().filter(|n| *n > 0);
    let posts = list(&site["posts"]).len() as u64;
    if let Some(n) = capacity {
        if !site["stalls"].is_null() && site["stalls"] != n {
            issues.push("capacity disagreement")
        }
        if posts > 0 && posts != n {
            issues.push("post count disagreement")
        }
    } else {
        issues.push("missing capacity")
    }

    let mut generations = BTreeMap::new();
    let mut total = Some(0u64);
    if let Some(groups) = record["stalls"].as_object() {
        for (key, value) in groups {
            if matches!(key.as_str(), "accessible" | "trailerFriendly") {
                continue;
            }
            let Some(n) = value.as_u64() else {
                issues.push("invalid breakdown");
                continue;
            };
            if n == 0 {
                continue;
            }
            if !matches!(key.as_str(), "v2" | "v3" | "v4" | "urban") {
                issues.push("unknown hardware");
                continue;
            }
            generations.insert(key.as_str(), n);
            total = total.and_then(|t| t.checked_add(n));
        }
    }
    if generations.is_empty() {
        issues.push("no known hardware")
    } else if total != capacity {
        issues.push("generation total disagreement")
    }
    // The explorer flag can be a power heuristic. It cannot confirm a model.
    if site["v4"] == true && !generations.is_empty() && !generations.contains_key("v4") {
        issues.push("explorer V4 disagreement")
    }
    issues.sort_unstable();
    issues.dedup();
    row["matchedBy"] = json!(evidence);
    row["gapMetres"] = json!(distance.map(f64::round));
    row["status"] = record["status"].clone();
    row["inventoryCapacity"] = record["stallCount"].clone();
    row["breakdown"] = record["stalls"].clone();
    row["issues"] = json!(issues);
    if issues.is_empty() {
        row["result"] = json!(if generations.len() > 1 {
            "mixed"
        } else if site["stalls"].is_null() && posts == 0 {
            "inventoryOnly"
        } else {
            "confirmed"
        });
        row["hardware"] = json!(generations);
    } else {
        row["result"] = json!("review");
    }
}

// The private station reference file is bound to both input hashes. Recheck
// the identity, release provenance and parcel before admitting another claim.
fn reference_id(
    site: &V,
    proof: &V,
    operator: &V,
    records: &BTreeMap<u64, &V>,
    sites: &[&V],
) -> Option<u64> {
    let id = proof["inventoryId"].as_u64()?;
    let record = records.get(&id)?;
    let key = location(record["locationId"].as_str()?)?;
    if !(site["id"].as_str()?.starts_with("way/") || proof["kind"] == "described")
        || !site["web"].is_null()
        || proof["version"].as_u64()? == 0
        || proof["locationId"] != key
        || site["stalls"].as_u64()? == 0
        || site["stalls"] != record["stallCount"]
        || record["status"] != "OPEN"
        || record["address"]["region"] != "Europe"
        || !site["region"].is_string()
        || site["region"] != record["address"]["country"]
        || gap(site, record)? > 50.
    {
        return None;
    }
    if proof["kind"] == "described" {
        // Both sources must publish the same detail, and no other station on
        // either side may be near enough to be confused with this one.
        let facts = proof["facts"].as_array()?;
        let alone = records
            .values()
            .filter(|r| gap(site, r).is_some_and(|d| d <= RIVAL_M))
            .count()
            == 1
            && sites
                .iter()
                .filter(|s| gap(s, record).is_some_and(|d| d <= RIVAL_M))
                .count()
                == 1;
        return (alone
            && record["osmId"].is_null()
            && !facts.is_empty()
            && facts
                .iter()
                .all(|f| matches!(f.as_str(), Some("ref" | "start_date" | "town"))))
        .then_some(id);
    }
    let value = proof["ref"].as_str()?;
    match proof["kind"].as_str()? {
        "ref:supercharge_info" if value == id.to_string() && proof["conversion"].is_null() => {
            Some(id)
        }
        "ref:EU:EVSE" => {
            let station = value.strip_prefix("FR*TSL*P")?;
            let digest = operator["sha256"].as_str()?;
            let link = &proof["conversion"];
            (site["region"] == "France"
                && !station.is_empty()
                && station
                    .bytes()
                    .all(|c| c.is_ascii_uppercase() || c.is_ascii_digit())
                && operator["dataset"] == "62ea8cd6af9f2e745fa84023"
                && digest.len() == 64
                && digest.bytes().all(|c| c.is_ascii_hexdigit())
                && operator["resource"].is_string()
                && proof["updated"].is_string()
                && link["locationId"] == key
                && link["node"].as_u64()? > 0
                && link["node"] == record["osmId"]
                && link["link"] == "deleted"
                && link["wayVersion"] == 1
                && link["nodeVersion"].as_u64()? > 1
                && link["changeset"].as_u64()? > 0)
                .then_some(id)
        }
        _ => None,
    }
}

fn reconcile(doc: &V, feed: &V, history: &V) -> Result<V> {
    let sites = select(doc, "all")?;
    let mut records = BTreeMap::new();
    let mut by_number = BTreeMap::<u64, Vec<u64>>::new();
    let mut by_location = BTreeMap::<String, Vec<u64>>::new();
    for record in feed.as_array().ok_or("expected allSites array")? {
        let id = record["id"]
            .as_u64()
            .filter(|n| *n > 0)
            .ok_or("invalid station ID")?;
        if records.insert(id, record).is_some() {
            return Err(format!("duplicate station {id}").into());
        }
        if let Some(number) = record["osmId"].as_u64() {
            by_number.entry(number).or_default().push(id);
        }
        if let Some(key) = record["locationId"].as_str().and_then(location) {
            by_location.entry(key).or_default().push(id);
        }
    }
    let active: Vec<_> = records
        .iter()
        .filter_map(|(&id, r)| {
            matches!(r["status"].as_str(), Some("OPEN" | "EXPANDING")).then_some(id)
        })
        .collect();
    if active.is_empty() {
        return Err("no active inventory".into());
    }
    // Check both directions across the whole map, including inactive rivals.
    let mut claims = BTreeMap::<u64, usize>::new();
    let mut matches = vec![];
    let references = &history["references"];
    if !references.is_null() && !references.is_object() {
        return Err("invalid station references".into());
    }
    let mut checked = 0;
    for &site in &sites {
        let id = site["id"].as_str().unwrap();
        let number = id
            .split_once('/')
            .and_then(|(kind, n)| {
                matches!(kind, "node" | "way" | "relation")
                    .then(|| n.parse::<u64>().ok())
                    .flatten()
            })
            .filter(|n| *n > 0)
            .ok_or("invalid OSM ID")?;
        let web = tesla(&site["web"]);
        let mut candidates = BTreeSet::new();
        if let Some(ids) = by_number.get(&number) {
            candidates.extend(ids.iter().copied())
        }
        if let Some(ids) = web.as_ref().and_then(|k| by_location.get(k)) {
            candidates.extend(ids.iter().copied())
        }
        let reference = &references[id];
        if !reference.is_null() {
            let candidate = reference_id(site, reference, &history["operator"], &records, &sites)
                .ok_or_else(|| format!("invalid station reference for {id}"))?;
            candidates.insert(candidate);
            if reference["kind"] == "ref:EU:EVSE" {
                candidates.extend(
                    by_location[reference["locationId"].as_str().unwrap()]
                        .iter()
                        .copied(),
                );
            }
            checked += 1;
        }
        for &id in &candidates {
            *claims.entry(id).or_default() += 1
        }
        matches.push((site, number, web, candidates, reference));
    }
    if references.as_object().is_some_and(|r| r.len() != checked) {
        return Err("station reference outside the current map".into());
    }
    let mut rows = vec![];
    let mut results = BTreeMap::new();
    let mut issues = BTreeMap::new();
    let mut confirmed = BTreeMap::new();
    for (site, number, web, candidates, reference) in matches {
        let mut row = json!({
            "id":site["id"], "region":site["region"], "capacity":site["stalls"],
            "posts":list(&site["posts"]).len(), "candidates":candidates,
        });
        match candidates.first() {
            None => row["result"] = json!("unmatched"),
            Some(id) if candidates.len() == 1 && claims[id] == 1 => {
                let record = records[id];
                row["opened"] = record["dateOpened"].clone();
                // A history link can explain a stale number only after the normal
                // worldwide match. Never use it to choose between claimants.
                let conversion = record["osmId"]
                    .as_u64()
                    .filter(|n| by_number[n].len() == 1)
                    .map(|_| {
                        if reference.is_null() {
                            &history["stations"][site["id"].as_str().unwrap()]
                        } else {
                            &reference["conversion"]
                        }
                    })
                    .unwrap_or(&V::Null);
                assess(
                    &mut row,
                    site,
                    record,
                    number,
                    web.as_deref(),
                    conversion,
                    reference,
                )
            }
            _ => row["result"] = json!("ambiguous"),
        }
        *results
            .entry(row["result"].as_str().unwrap().to_owned())
            .or_insert(0usize) += 1;
        for issue in list(&row["issues"]) {
            *issues
                .entry(issue.as_str().unwrap().to_owned())
                .or_insert(0usize) += 1
        }
        if row["result"] == "confirmed" {
            for k in row["hardware"].as_object().unwrap().keys() {
                *confirmed.entry(k.clone()).or_insert(0usize) += 1
            }
        }
        rows.push(row);
    }
    let unclaimed: Vec<_> = active
        .iter()
        .filter(|id| !claims.contains_key(id))
        .collect();
    Ok(json!({
        "version":1, "distribution":"local only", "source":"Supercharge.info allSites",
        "attribution":doc["attribution"], "updated":doc["updated"], "worldUpdated":doc["worldUpdated"],
        "maxGapMetres":MAX_GAP_M, "unclaimedActive":unclaimed, "sites":rows,
        "summary":{
            "map":rows.len(), "inventory":records.len(), "active":active.len(),
            "unclaimedActive":unclaimed.len(), "results":results,
            "issues":issues, "confirmed":confirmed,
        }
    }))
}

pub(super) fn run(map: &Path, feed: &Path, dir: &Path, history: Option<&Path>) -> Result<()> {
    let output = dir.join("hardware.json");
    if output.try_exists()? {
        fs::remove_file(&output)?
    }
    let osm = fs::read(map)?;
    let inventory = fs::read(feed)?;
    let map_hash = hash(&osm);
    let feed_hash = hash(&inventory);
    let mut conversions = V::Null;
    let mut digest = None;
    if let Some(path) = history {
        let raw = fs::read(path)?;
        let data: V = serde_json::from_slice(&raw)?;
        if data["mapSha256"] != map_hash
            || data["feedSha256"] != feed_hash
            || data["distribution"] != "local only"
            || !data["stations"].is_object()
        {
            return Err("conversion evidence does not match audit inputs".into());
        }
        conversions = data;
        digest = Some(hash(raw));
    }
    let mut report = reconcile(
        &serde_json::from_slice(&osm)?,
        &serde_json::from_slice(&inventory)?,
        &conversions,
    )?;
    report["mapSha256"] = json!(map_hash);
    report["feedSha256"] = json!(feed_hash);
    if let Some(h) = digest {
        report["conversionsSha256"] = json!(h);
    }
    fs::create_dir_all(dir)?;
    fs::write(&output, serde_json::to_vec_pretty(&report)?)?;
    println!("{} {}", output.display(), report["summary"]);
    Ok(())
}

pub(super) fn report(path: &Path, map: &[u8]) -> Result<V> {
    let audit: V = serde_json::from_slice(&fs::read(path)?)?;
    if audit["mapSha256"] != hash(map)
        || audit["distribution"] != "local only"
        || audit["source"] != "Supercharge.info allSites"
        || audit["version"] != 1
        || !audit["feedSha256"]
            .as_str()
            .is_some_and(|s| s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit()))
    {
        return Err("hardware audit does not match survey inputs".into());
    }
    Ok(audit)
}

/// Load a private, snapshot-bound report without changing the OSM document.
pub(super) fn index(path: &Path, map: &[u8]) -> Result<BTreeMap<String, V>> {
    let mut audit = report(path, map)?;
    let digest = audit["feedSha256"].clone();
    let mut rows = BTreeMap::new();
    for mut row in audit["sites"]
        .as_array_mut()
        .ok_or("missing audit sites")?
        .drain(..)
    {
        let key = row["id"].as_str().ok_or("missing audit ID")?.to_owned();
        row["feedSha256"] = digest.clone();
        if rows.insert(key, row).is_some() {
            return Err("duplicate audit ID".into());
        }
    }
    Ok(rows)
}

/// Only corroborated single-generation layouts may use inventory hardware.
/// A trace has its own photograph-based model and never takes this path.
pub(super) fn model(row: &V, count: usize) -> Option<(&str, usize)> {
    let types = row["hardware"].as_object()?;
    if row["result"] != "confirmed"
        || row["status"] != "OPEN"
        || list(&row["candidates"]).len() != 1
        || !list(&row["issues"]).is_empty()
        || count == 0
        || row["posts"] != count
        || row["inventoryCapacity"] != count
        || row["capacity"] != count
        || types.len() != 1
    {
        return None;
    }
    let name = types.keys().next()?;
    if types[name] != count {
        return None;
    }
    match name.as_str() {
        "v2" | "v3" => Some((name, 0)),
        "v4" => Some((name, 1)),
        _ => None,
    }
}

/// V2 and V3 share the hoop shape and its heading convention, so a clean link
/// to a station that mixes only those two still settles what a post looks like.
fn mixed_hoops(site: &V, row: &V, count: usize) -> bool {
    let of = |kind: &str| row["breakdown"][kind].as_u64().unwrap_or(0) as usize;
    count > 0
        && site["v4"] != true
        && row["result"] == "mixed"
        && row["status"] == "OPEN"
        && list(&row["candidates"]).len() == 1
        && list(&row["issues"]).is_empty()
        && row["posts"] == count
        && row["capacity"] == count
        && row["inventoryCapacity"] == count
        && of("v2") + of("v3") == count
}

pub(super) fn conflict(row: &V) -> bool {
    row["result"] == "review"
        && list(&row["issues"]).iter().any(|issue| {
            matches!(
                issue.as_str(),
                Some(
                    "capacity disagreement"
                        | "post count disagreement"
                        | "not open"
                        | "OSM marks site closed"
                )
            )
        })
}

/// The only admissible discrepancy for a complete, separately measured
/// replacement is a short OSM post list. Never merge it with the trace.
pub(super) fn partial_mesh(row: &V, posts: usize, count: usize) -> Option<&'static str> {
    if posts == 0
        || posts == count
        || row["posts"] != posts
        || row["capacity"] != count
        || row["inventoryCapacity"] != count
        || row["result"] != "review"
        || row["status"] != "OPEN"
        || list(&row["candidates"]).len() != 1
        || row["issues"] != json!(["post count disagreement"])
    {
        return None;
    }
    let mut generations = row["breakdown"].as_object()?.iter().filter(|(kind, n)| {
        !matches!(kind.as_str(), "accessible" | "trailerFriendly") && n.as_u64() != Some(0)
    });
    let (kind, n) = generations.next()?;
    if *n != count || generations.next().is_some() {
        return None;
    }
    match kind.as_str() {
        "v2" | "v3" => Some("hoop"),
        "v4" => Some("slab"),
        _ => None,
    }
}

/// A clean link to an open station gives the expected count where OSM has none.
/// It never supplies positions, so a layout still needs its own trace.
pub(super) fn listed(row: &V) -> Option<u64> {
    (row["result"] == "inventoryOnly" && row["status"] == "OPEN")
        .then(|| row["inventoryCapacity"].as_u64())
        .flatten()
}

/// An outdated OSM capacity must not withhold a separate trace forever. The
/// reviewer's own total and the inventory have to agree against it, and it has
/// to be the only thing in dispute. Posts mapped to the same outdated total may
/// be replaced with it. The inventory link stays in review.
pub(super) fn recount(
    row: &V,
    review: &V,
    fingerprint: &str,
    posts: usize,
) -> Option<(usize, String)> {
    let reason = review["replaceCount"].as_str()?.trim();
    let n = review["reported"].as_u64().filter(|n| *n > 0)?;
    (review["fingerprint"] == fingerprint
        && review["trace"].is_object()
        && !reason.is_empty()
        && row["result"] == "review"
        && row["status"] == "OPEN"
        && row["posts"].as_u64().unwrap_or(0) == posts as u64
        && row["issues"]
            == match posts {
                0 => json!(["capacity disagreement"]),
                _ => json!(["capacity disagreement", "post count disagreement"]),
            }
        && list(&row["candidates"]).len() == 1
        && row["inventoryCapacity"] == n)
        .then(|| (n as usize, reason.to_owned()))
}

/// The traced V4 posts must match the inventory wherever its generations add
/// up to the whole station. Other records have no split to compare.
pub(super) fn split_agrees(row: &V, slabs: usize, count: usize) -> bool {
    let of = |key: &str| row["breakdown"][key].as_u64().unwrap_or(0) as usize;
    of("v2") + of("v3") + of("v4") != count || of("v4") == slabs
}

/// The inventory can keep the number of an OSM object that was replaced. When
/// Tesla's own location ID, count and single generation agree, a dated photo
/// may still settle the hardware. The inventory link itself stays in review.
fn renumbered(row: &V, count: usize, kind: &str) -> bool {
    row["result"] == "review"
        && row["status"] == "OPEN"
        && row["issues"] == json!(["different OSM number"])
        && list(&row["candidates"]).len() == 1
        && list(&row["matchedBy"]).contains(&json!("locationId"))
        && row["inventoryCapacity"] == count
        && row["breakdown"].as_object().is_some_and(|all| {
            all.iter().all(|(key, n)| {
                matches!(key.as_str(), "accessible" | "trailerFriendly")
                    || *n == if key == kind { count } else { 0 }
            })
        })
        && row["breakdown"][kind] == count
}

/// Dated, site-wide observations may identify existing OSM posts. They never
/// establish an inventory link or overrule a mixed or disputed assignment.
pub(super) fn photo_mesh(
    site: &V,
    review: &V,
    audit: Option<&V>,
    sources: &[V],
    today: Date,
) -> Option<usize> {
    let count = list(&site["posts"]).len();
    let photo = &review["photoHardware"];
    let kind = photo["type"].as_str()?;
    let mesh = match kind {
        "v2" | "v3" if site["v4"] != true => 0,
        "v4" => 1,
        _ => return None,
    };
    let row = audit?;
    if count == 0
        || site["stalls"] != count
        || review["reported"] != count
        || review["note"].as_str()?.trim().is_empty()
        || row["posts"] != count
        || row["capacity"] != count
        || !(row["result"] == "unmatched"
            && list(&row["candidates"]).is_empty()
            && list(&row["issues"]).is_empty()
            || model(row, count) == Some((kind, mesh))
            || renumbered(row, count, kind))
    {
        return None;
    }
    check_photo(photo, sources, today)?;
    Some(mesh)
}

/// A full count can conceal a misplaced bank. A substitute layout needs both
/// the site-wide photo review and the matching single-generation audit. A V2
/// and V3 mix has no site-wide type to photograph, so its audit has to do.
pub(super) fn retrace_model(
    site: &V,
    review: &V,
    audit: Option<&V>,
    sources: &[V],
    today: Date,
) -> Option<&'static str> {
    if review["image"]["visualOnly"] == true
        || !review["image"]["sha256"].is_string()
        || review.get("photoFacing").is_some()
        || review.get("aisleReversals").is_some()
        || review.get("shadowFacing").is_some()
        || closed(site)
    {
        return None;
    }
    let count = list(&site["posts"]).len();
    if mixed_hoops(site, audit?, count) {
        return (site["stalls"] == count
            && review["reported"] == count
            && !review["note"].as_str()?.trim().is_empty())
        .then_some("hoop");
    }
    let (_, mesh) = model(audit?, count)?;
    if photo_mesh(site, review, audit, sources, today)? != mesh {
        return None;
    }
    Some(["hoop", "slab"][mesh])
}

fn check_photo(photo: &V, sources: &[V], today: Date) -> Option<()> {
    let published = Date::parse(
        photo["published"].as_str()?,
        format_description!("[year]-[month]-[day]"),
    )
    .ok()?;
    let url = photo["source"].as_str()?;
    if published > today
        || url
            .chars()
            .any(|c| c.is_control() || c.is_whitespace() || c == '\\')
        || !sources.iter().any(|source| {
            let Some(prefix) = source["photoPrefix"].as_str() else {
                return false;
            };
            if !prefix.starts_with("https://") || !prefix.ends_with('/') {
                return false;
            }
            let Some(path) = url.strip_prefix(prefix) else {
                return false;
            };
            match source["photoFragment"].as_str() {
                None => !path.is_empty(),
                Some(fragment) => path.strip_prefix(fragment).is_some_and(|id| {
                    id.len() == 36
                        && id.bytes().enumerate().all(|(i, c)| {
                            if matches!(i, 8 | 13 | 18 | 23) {
                                c == b'-'
                            } else {
                                c.is_ascii_hexdigit()
                            }
                        })
                }),
            }
        })
    {
        return None;
    }
    Some(())
}

/// A sharp aerial can show a hoop's axis from its cap and open shadow. An aisle
/// only tells which side of the mapped axis faces traffic. Neither shows the
/// reader edge of a V4, so both apply to hoops alone.
pub(super) fn aerial_bearings(site: &V, review: &V, audit: Option<&V>) -> Option<Vec<Option<f64>>> {
    let posts = list(&site["posts"]);
    let count = posts.len();
    let shadows = review.get("shadowFacing");
    if shadows.is_some() == review.get("aisleReversals").is_some()
        || !review["image"]["sha256"].is_string()
        || review["image"]["visualOnly"] == true
        || review.get("photoFacing").is_some()
        || review["note"].as_str()?.trim().is_empty()
        || review["reported"] != count
        || site["stalls"] != count
        || site["v4"] == true
        || !(mixed_hoops(site, audit?, count)
            || model(audit?, count).is_some_and(|(_, mesh)| mesh == 0))
    {
        return None;
    }
    if let Some(angles) = shadows {
        return headings(angles, count);
    }
    let reversed = review["aisleReversals"].as_array()?;
    if reversed.is_empty() {
        return None;
    }
    let mut headings = vec![None; count];
    for index in reversed {
        let i = usize::try_from(index.as_u64()?).ok()?;
        let bearing = posts.get(i)?[2].as_f64()?;
        if headings[i].is_some() || !bearing.is_finite() {
            return None;
        }
        headings[i] = Some((bearing + 180.).rem_euclid(360.));
    }
    Some(headings)
}

/// Apply observed orientations only in the order of an intact OSM post list.
/// A null entry retains the mapped heading. Bearings never imply a generation.
pub(super) fn photo_bearings(
    site: &V,
    review: &V,
    audit: Option<&V>,
    sources: &[V],
    today: Date,
) -> Option<Vec<Option<f64>>> {
    let photo = &review["photoFacing"];
    // An undated picture can show an axis but never the current generation.
    let mut dated = photo.clone();
    if photo["published"].is_null() {
        dated["published"] = photo["viewed"].clone();
    }
    check_photo(&dated, sources, today)?;
    let row = audit?;
    let count = list(&site["posts"]).len();
    if count == 0
        || site["stalls"] != count
        || row["posts"] != count
        || row["capacity"] != count
        || review["reported"] != count
        || review["note"].as_str()?.trim().is_empty()
    {
        return None;
    }
    let photographed = photo_mesh(site, review, audit, sources, today).is_some();
    if !list(&row["issues"]).is_empty() && !photographed {
        return None;
    }
    // Never rotate an unidentified mix of hoops and slabs using one
    // convention for the entire station.
    if !mixed_hoops(site, row, count) && model(row, count).is_none() && !photographed {
        return None;
    }
    headings(&photo["bearings"], count)
}

/// One entry per post in OSM order. Null retains the mapped heading.
fn headings(angles: &V, count: usize) -> Option<Vec<Option<f64>>> {
    let angles = angles.as_array()?;
    if angles.len() != count || angles.iter().all(V::is_null) {
        return None;
    }
    angles
        .iter()
        .map(|v| {
            if v.is_null() {
                Some(None)
            } else {
                v.as_f64().filter(|a| (0.0..360.).contains(a)).map(Some)
            }
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn reconcile(doc: &V, feed: &V) -> Result<V> {
        super::reconcile(doc, feed, &V::Null)
    }

    fn inputs() -> (V, V) {
        let map = json!({"license":"ODbL-1.0","attribution":"OpenStreetMap contributors",
            "sites":[{"id":"way/7","at":[1,2],"stalls":3,"kw":250,
                "web":"https://www.tesla.com/xx_YY/findus/location/supercharger/Test-1/?a"}]});
        let feed = json!([{"id":10,"locationId":"test-1","osmId":7,"status":"OPEN",
            "gps":{"latitude":1,"longitude":2},"stallCount":3,
            "stalls":{"urban":0,"v4":3,"accessible":1,"trailerFriendly":2}}]);
        (map, feed)
    }

    #[test]
    fn retracing_a_complete_list_needs_matching_hardware_and_independent_directions() {
        let (mut map, feed) = inputs();
        map["sites"][0]["posts"] = json!([[1, 2, 0], [1, 2.00003, 0], [1, 2.00006, 0]]);
        let row = &reconcile(&map, &feed).unwrap()["sites"][0];
        let review = json!({
            "note":"Third post on opposite bank", "reported":3, "image":{"sha256":"a"},
            "photoHardware":{"source":"https://example.org/photos/9",
                "type":"v4","published":"2026-01-02"}
        });
        let sources = [json!({"photoPrefix":"https://example.org/photos/"})];
        let check = |review: &V, audit| {
            retrace_model(
                &map["sites"][0],
                review,
                audit,
                &sources,
                time::macros::date!(2026 - 01 - 03),
            )
        };
        assert_eq!(check(&review, Some(row)), Some("slab"));
        assert_eq!(check(&review, None), None);
        for (key, value) in [
            ("image", json!({"sha256":"a","visualOnly":true})),
            ("image", V::Null),
            ("photoHardware", V::Null),
            ("note", json!(" ")),
            ("reported", json!(4)),
            ("photoFacing", json!({})),
            ("aisleReversals", json!([0])),
            ("shadowFacing", json!([0, 0, 0])),
        ] {
            let mut changed = review.clone();
            changed[key] = value;
            assert_eq!(check(&changed, Some(row)), None);
        }
        let mut unmatched = row.clone();
        unmatched["result"] = json!("unmatched");
        unmatched["candidates"] = json!([]);
        assert_eq!(check(&review, Some(&unmatched)), None);

        let mut mixed = row.clone();
        mixed["result"] = json!("mixed");
        mixed["breakdown"] = json!({"v2":2, "v3":1});
        let mut noted = review.clone();
        noted["photoHardware"] = V::Null;
        assert_eq!(check(&noted, Some(&mixed)), Some("hoop"));
        noted["reported"] = json!(4);
        assert_eq!(check(&noted, Some(&mixed)), None);
        let mut slabs = mixed.clone();
        slabs["breakdown"] = json!({"v3":2, "v4":1});
        assert_eq!(check(&review, Some(&slabs)), None);
    }

    #[test]
    fn listed_count_needs_a_clean_open_link() {
        let row = json!({"result":"inventoryOnly","status":"OPEN","inventoryCapacity":8});
        assert_eq!(listed(&row), Some(8));
        for (key, value) in [("result", "review"), ("status", "EXPANDING")] {
            let mut bad = row.clone();
            bad[key] = json!(value);
            assert_eq!(listed(&bad), None);
        }
    }

    #[test]
    fn recount_needs_two_sources_and_no_other_dispute() {
        let row = json!({"result":"review","status":"OPEN","candidates":[10],
            "issues":["capacity disagreement"],"inventoryCapacity":8});
        let review = json!({"fingerprint":"a","reported":8,"trace":{},
            "replaceCount":"OSM says 9, photo and aerial show 8"});
        assert_eq!(recount(&row, &review, "a", 0).unwrap().0, 8);
        assert!(recount(&row, &review, "b", 0).is_none());
        for (key, value) in [
            ("issues", json!(["capacity disagreement", "not open"])),
            ("inventoryCapacity", json!(9)),
            ("candidates", json!([10, 11])),
            ("status", json!("EXPANDING")),
        ] {
            let mut bad = row.clone();
            bad[key] = value;
            assert!(recount(&bad, &review, "a", 0).is_none(), "{key}");
        }
        for (key, value) in [
            ("reported", json!(9)),
            ("replaceCount", json!(" ")),
            ("trace", V::Null),
        ] {
            let mut bad = review.clone();
            bad[key] = value;
            assert!(recount(&row, &bad, "a", 0).is_none(), "{key}");
        }
        let mut mapped = row.clone();
        mapped["posts"] = json!(9);
        assert!(recount(&mapped, &review, "a", 9).is_none());
        mapped["issues"] = json!(["capacity disagreement", "post count disagreement"]);
        assert!(recount(&mapped, &review, "a", 9).is_some());
        assert!(recount(&mapped, &review, "a", 0).is_none());
    }

    #[test]
    fn traced_models_follow_the_inventory_split() {
        let row = json!({"result":"mixed","breakdown":{"v3":16,"v4":14,"accessible":1}});
        assert!(split_agrees(&row, 14, 30));
        assert!(!split_agrees(&row, 0, 30));
        assert!(!split_agrees(&row, 30, 30));
        let single = json!({"result":"confirmed","breakdown":{"v3":30}});
        assert!(split_agrees(&single, 0, 30));
        assert!(!split_agrees(&single, 30, 30));
        assert!(split_agrees(&json!({"result":"unmatched"}), 30, 30));
    }

    #[test]
    fn partial_trace_needs_one_generation_and_only_a_post_shortfall() {
        let (mut map, feed) = inputs();
        map["sites"][0]["posts"] = json!([[1, 2, 0]]);
        let row = &reconcile(&map, &feed).unwrap()["sites"][0];
        assert_eq!(partial_mesh(row, 1, 3), Some("slab"));
        assert!(conflict(row));
        for (key, value) in [
            ("posts", json!(2)),
            ("status", json!("CLOSED")),
            ("inventoryCapacity", json!(4)),
            (
                "issues",
                json!(["different Tesla ID", "post count disagreement"]),
            ),
            ("breakdown", json!({"v3":2,"v4":1})),
            ("candidates", json!([1, 2])),
        ] {
            let mut changed = row.clone();
            changed[key] = value;
            assert_eq!(partial_mesh(&changed, 1, 3), None);
        }
        assert_eq!(partial_mesh(row, 3, 3), None);
        let mut surplus = row.clone();
        surplus["posts"] = json!(4);
        assert_eq!(partial_mesh(&surplus, 4, 3), Some("slab"));
    }

    #[test]
    fn picture_fragments_identify_one_external_photo() {
        let sources = [json!({"photoPrefix":"https://example.org/","photoFragment":"#pic="})];
        let check = |link: &str| {
            check_photo(
                &json!({"published":"2026-03-01","source":link}),
                &sources,
                time::macros::date!(2026 - 03 - 01),
            )
        };
        let link = "https://example.org/#pic=00000000-1111-2222-3333-444444444444";
        assert!(check(link).is_some());
        assert!(check("https://example.org/gallery").is_none());
        assert!(check(&link.replace("00000000-", "00000000Z")).is_none());
        assert!(check(&format!("{link}&x=all")).is_none());
    }

    #[test]
    fn dated_photos_identify_complete_mapped_banks_only() {
        let (mut map, feed) = inputs();
        map["sites"][0]["posts"] = json!([[1, 2, 0], [1, 2.0001, 0], [1, 2.0002, 0]]);
        let site = &map["sites"][0];
        let obs = json!({"note":"Checked both ends","reported":3,"photoHardware":{
            "type":"v4","published":"2026-03-05","source":"https://example.org/opening/"}});
        let sources = [json!({"photoPrefix":"https://example.org/"})];
        let check = |review: &V, row: Option<&V>| {
            photo_mesh(
                site,
                review,
                row,
                &sources,
                time::macros::date!(2026 - 03 - 06),
            )
        };
        let matched = reconcile(&map, &feed).unwrap();
        let mut other = feed.clone();
        other[0]["osmId"] = json!(55);
        other[0]["locationId"] = json!("other");
        let unmatched = reconcile(&map, &other).unwrap();
        let row = &unmatched["sites"][0];
        let known = &matched["sites"][0];
        assert_eq!(check(&obs, Some(row)), Some(1));
        assert_eq!(check(&obs, Some(known)), Some(1));
        assert_eq!(check(&obs, None), None);
        for (key, value) in [
            ("source", "https://example.org.other/page"),
            ("source", "https://example.org/"),
            ("published", "2026-03-07"),
            ("published", "2026-02-30"),
            ("type", "mixed"),
        ] {
            let mut bad = obs.clone();
            bad["photoHardware"][key] = json!(value);
            assert_eq!(check(&bad, Some(row)), None);
        }
        let mut bad = obs.clone();
        bad["photoHardware"]["type"] = json!("v3");
        assert_eq!(check(&bad, Some(known)), None);
        bad["reported"] = json!(2);
        assert_eq!(check(&bad, Some(row)), None);
        for result in ["ambiguous", "mixed", "review"] {
            let mut changed = row.clone();
            changed["result"] = json!(result);
            assert_eq!(check(&obs, Some(&changed)), None);
        }

        let mut other = feed.clone();
        other[0]["osmId"] = json!(55);
        let renumbered = reconcile(&map, &other).unwrap();
        let row = &renumbered["sites"][0];
        assert_eq!(row["issues"], json!(["different OSM number"]));
        assert_eq!(check(&obs, Some(row)), Some(1));
        let mut bad = obs.clone();
        bad["photoHardware"]["type"] = json!("v3");
        assert_eq!(check(&bad, Some(row)), None);
        for (key, value) in [
            ("issues", json!(["different OSM number", "not open"])),
            ("matchedBy", json!(["website"])),
            ("inventoryCapacity", json!(2)),
            ("breakdown", json!({"v3":1,"v4":2})),
            ("candidates", json!([1, 2])),
        ] {
            let mut changed = row.clone();
            changed[key] = value;
            assert_eq!(check(&obs, Some(&changed)), None, "{key}");
        }
    }

    #[test]
    fn individual_bearings_need_dated_evidence_and_known_axis_convention() {
        let (mut map, feed) = inputs();
        map["sites"][0]["posts"] = json!([[1, 2, 90], [1, 2.0001, 90], [1, 2.0002, 90]]);
        let site = &map["sites"][0];
        let obs = json!({"reported":3,"note":"End post photographed broadside","photoFacing":{
            "published":"2026-01-01","source":"https://example.org/photos/3","bearings":[0,null,193.5]
        }});
        let sources = [json!({"photoPrefix":"https://example.org/photos/"})];
        let check = |review: &V, row: &V| {
            photo_bearings(
                site,
                review,
                Some(row),
                &sources,
                time::macros::date!(2026 - 01 - 02),
            )
        };
        let row = &reconcile(&map, &feed).unwrap()["sites"][0];
        assert_eq!(check(&obs, row), Some(vec![Some(0.), None, Some(193.5)]));
        for invalid in [
            json!([]),
            json!([0, 0]),
            json!([null, null, null]),
            json!([360, 1, 2]),
            json!([-1, 1, 2]),
            json!([0, "1", 2]),
        ] {
            let mut bad = obs.clone();
            bad["photoFacing"]["bearings"] = invalid;
            assert_eq!(check(&bad, row), None);
        }
        for (key, bad) in [
            ("source", "https://other.example/photo"),
            ("published", "2026-01-03"),
        ] {
            let mut invalid = obs.clone();
            invalid["photoFacing"][key] = json!(bad);
            assert_eq!(check(&invalid, row), None);
        }
        let mut undated = obs.clone();
        undated["photoFacing"]["published"] = V::Null;
        assert_eq!(check(&undated, row), None);
        undated["photoFacing"]["viewed"] = json!("2026-01-02");
        assert!(check(&undated, row).is_some());
        undated["photoFacing"]["viewed"] = json!("2026-01-03");
        assert_eq!(check(&undated, row), None);
        let mut mixed = row.clone();
        mixed["result"] = json!("mixed");
        mixed["breakdown"] = json!({"v2":2,"v4":1});
        assert_eq!(check(&obs, &mixed), None);
        mixed["breakdown"] = json!({"v2":2,"v3":1});
        assert!(check(&obs, &mixed).is_some());
        mixed["issues"] = json!(["different Tesla ID"]);
        assert_eq!(check(&obs, &mixed), None);
        let mut unmatched = row.clone();
        unmatched["result"] = json!("unmatched");
        unmatched["candidates"] = json!([]);
        assert_eq!(check(&obs, &unmatched), None);
        let mut identified = obs.clone();
        identified["photoHardware"] =
            json!({"type":"v4","source":"https://example.org/photos/4","published":"2026-01-02"});
        assert!(check(&identified, &unmatched).is_some());
    }

    #[test]
    fn indefinite_closure_is_a_conflict_even_with_matching_capacity() {
        let (mut map, feed) = inputs();
        for hours in ["closed", " OFF ", "Mo-Su off", "24/7 closed"] {
            map["sites"][0]["hours"] = json!(hours);
            let report = reconcile(&map, &feed).unwrap();
            let row = &report["sites"][0];
            assert!(conflict(row));
            assert_eq!(row["issues"], json!(["OSM marks site closed"]));
        }
        for hours in ["Mo-Fr 09:00-22:00; Su off", "PH closed", "24/7"] {
            assert!(!closed(&json!({"hours":hours})));
        }
    }

    #[test]
    fn findus_links_require_one_explicit_location() {
        for path in [
            "findus?location=Ab-12",
            "xx_YY/findus/?bounds=0%2C1&location=Ab-12#map",
            "charging/guest/site/Ab-12",
        ] {
            assert_eq!(
                tesla(&json!(format!("https://tesla.com/{path}"))).as_deref(),
                Some("ab-12")
            );
        }
        for path in [
            "findus?mylocation=1",
            "findus?location=1&location=2",
            "findus?location=1%262",
            "findus#?location=1",
            "store?location=1",
            "findus/location/supercharger/one?location=two",
            "charging/guest/site/12/info",
        ] {
            assert!(tesla(&json!(format!("https://www.tesla.com/{path}"))).is_none());
        }
    }

    #[test]
    fn reviewed_aisle_only_reverses_listed_hoops_on_usable_imagery() {
        let (mut map, mut feed) = inputs();
        map["sites"][0]["posts"] = json!([[1, 2, 182], [1, 3, 270], [1, 4, 1]]);
        let review = json!({"image":{"sha256":"abc"},"reported":3,"note":"visible aisle",
                            "aisleReversals":[0,2]});
        let check = |feed: &V, review: &V| {
            let audit = reconcile(&map, feed).unwrap();
            aerial_bearings(&map["sites"][0], review, Some(&audit["sites"][0]))
        };
        assert!(check(&feed, &review).is_none());
        feed[0]["stalls"] = json!({"v3":3});
        assert_eq!(
            check(&feed, &review).unwrap(),
            vec![Some(2.), None, Some(181.)]
        );
        for invalid in [
            json!([3]),
            json!([1, 1]),
            json!([-1]),
            json!([]),
            json!([1.5]),
        ] {
            let mut bad = review.clone();
            bad["aisleReversals"] = invalid;
            assert!(check(&feed, &bad).is_none());
        }
        for (key, value) in [
            ("image", V::Null),
            ("image", json!({"sha256":"a","visualOnly":true})),
            ("photoFacing", json!({})),
            ("reported", json!(2)),
        ] {
            let mut bad = review.clone();
            bad[key] = value;
            assert!(check(&feed, &bad).is_none());
        }
        let mut shadows = review.clone();
        shadows["shadowFacing"] = json!([91.5, null, 271]);
        assert!(check(&feed, &shadows).is_none());
        shadows.as_object_mut().unwrap().remove("aisleReversals");
        assert_eq!(
            check(&feed, &shadows).unwrap(),
            vec![Some(91.5), None, Some(271.)]
        );
        for invalid in [json!([1, 2]), json!([null, null, null]), json!([0, 0, 360])] {
            shadows["shadowFacing"] = invalid;
            assert!(check(&feed, &shadows).is_none());
        }
        shadows["shadowFacing"] = json!([1, 2, 3]);
        feed[0]["stalls"] = json!({"v4":3});
        assert!(check(&feed, &shadows).is_none());
    }

    #[test]
    fn station_tag_adds_a_claim_but_never_resolves_collisions() {
        let (mut map, mut feed) = inputs();
        let address = json!({"region":"Europe","country":"United Kingdom"});
        feed[0]["address"] = address.clone();
        feed[0]["osmId"] = V::Null;
        map["sites"][0]["region"] = address["country"].clone();
        map["sites"][0]["web"] = V::Null;
        let proof = json!({"kind":"ref:supercharge_info","ref":"10","inventoryId":10,
                    "version":2,"locationId":"test-1"});
        let mut history = json!({"references":{"way/7":proof}, "stations":{}});
        let result = |map: &V, feed: &V, history: &V| {
            super::reconcile(map, feed, history).unwrap()["sites"][0].clone()
        };
        let row = result(&map, &feed, &history);
        assert_eq!(row["result"], "confirmed");
        assert_eq!(row["matchedBy"], json!(["ref:supercharge_info"]));
        feed[0]["osmId"] = json!(92);
        assert_eq!(result(&map, &feed, &history)["result"], "review");
        feed[0]["osmId"] = V::Null;
        let rival = json!({"id":30,"status":"CLOSED","osmId":7});
        assert_eq!(
            result(&map, &json!([feed[0], rival]), &history)["result"],
            "ambiguous"
        );
        let mut other = map["sites"][0].clone();
        other["id"] = json!("way/8");
        map["sites"].as_array_mut().unwrap().push(other);
        history["references"]["way/8"] = proof;
        assert_eq!(result(&map, &feed, &history)["result"], "ambiguous");
        history["references"]["way/7"]["ref"] = json!("101");
        assert!(super::reconcile(&map, &feed, &history).is_err());
    }

    #[test]
    fn shared_details_link_isolated_stations_only() {
        let (mut map, mut feed) = inputs();
        feed[0]["address"] = json!({"region":"Europe","country":"Spain"});
        feed[0]["osmId"] = V::Null;
        map["sites"][0]["id"] = json!("node/7");
        map["sites"][0]["region"] = json!("Spain");
        map["sites"][0]["web"] = V::Null;
        let mut history = json!({"stations":{}, "references":{"node/7":{"kind":"described",
            "facts":["town"],"inventoryId":10,"version":1,"locationId":"test-1"}}});
        let row = super::reconcile(&map, &feed, &history).unwrap()["sites"][0].clone();
        assert_eq!(row["result"], "confirmed");
        assert_eq!(row["matchedBy"], json!(["described"]));
        let mut rival = feed[0].clone();
        rival["id"] = json!(31);
        rival["status"] = json!("PLAN");
        rival["locationId"] = V::Null;
        let crowded = json!([feed[0], rival]);
        assert!(super::reconcile(&map, &crowded, &history).is_err());
        let mut busy = map.clone();
        let mut other = map["sites"][0].clone();
        other["id"] = json!("way/8");
        busy["sites"].as_array_mut().unwrap().push(other);
        assert!(super::reconcile(&busy, &feed, &history).is_err());
        let mut numbered = feed.clone();
        numbered[0]["osmId"] = json!(92);
        assert!(super::reconcile(&map, &numbered, &history).is_err());
        for facts in [json!([]), json!(["distance"]), V::Null] {
            history["references"]["node/7"]["facts"] = facts;
            assert!(super::reconcile(&map, &feed, &history).is_err());
        }
    }

    #[test]
    fn roaming_code_needs_operator_provenance_and_deleted_station_link() {
        let (mut map, mut feed) = inputs();
        feed[0]["address"] = json!({"region":"Europe","country":"France"});
        feed[0]["osmId"] = json!(8);
        map["sites"][0]["region"] = json!("France");
        map["sites"][0]["web"] = V::Null;
        let proof = json!({"kind":"ref:EU:EVSE","ref":"FR*TSL*P5","inventoryId":10,
                    "version":2,"locationId":"test-1","updated":"2026-01-01",
                    "conversion":{"node":8,"nodeVersion":2,"wayVersion":1,"locationId":"test-1",
                        "changeset":9,"link":"deleted"}});
        let mut history = json!({"references":{"way/7":proof}, "stations":{}});
        assert!(super::reconcile(&map, &feed, &history).is_err());
        history["operator"] = json!({"dataset":"62ea8cd6af9f2e745fa84023","resource":"sample",
                                   "sha256":"a".repeat(64)});
        let result = super::reconcile(&map, &feed, &history).unwrap();
        assert_eq!(
            result["sites"][0]["matchedBy"],
            json!(["osmConversion", "ref:EU:EVSE"])
        );
        assert_eq!(result["sites"][0]["result"], "confirmed");
        let inactive = json!({"id":12,"status":"CLOSED","locationId":"test-1"});
        let rivals = json!([feed[0], inactive]);
        let result = super::reconcile(&map, &rivals, &history).unwrap();
        assert_eq!(result["sites"][0]["result"], "ambiguous");
        history["references"]["way/7"]["conversion"]["node"] = json!(10);
        assert!(super::reconcile(&map, &feed, &history).is_err());
    }

    #[test]
    fn conversion_requires_a_unique_claim_and_changes_only_the_number_check() {
        let (map, mut feed) = inputs();
        feed[0]["osmId"] = json!(8);
        let history =
            json!({"way/7":{"node":8,"locationId":"test-1","changeset":1,"link":"boundary"}});
        let audit = |feed: &V, history: &V| {
            super::reconcile(&map, feed, &json!({"stations":history})).unwrap()["sites"][0].clone()
        };
        let row = audit(&feed, &history);
        assert_eq!(row["result"], "confirmed");
        assert_eq!(row["matchedBy"], json!(["osmConversion", "locationId"]));
        let mut pin = map.clone();
        pin["sites"][0]["id"] = json!("relation/7");
        for (link, result) in [("retired", "confirmed"), ("deleted", "review")] {
            let proof = json!({"node":8,"locationId":"test-1","changeset":1,"link":link});
            let history = json!({"stations":{"relation/7":proof}});
            let row = super::reconcile(&pin, &feed, &history).unwrap()["sites"][0].clone();
            assert_eq!(row["result"], result);
        }
        let mut bad = history.clone();
        bad["way/7"]["locationId"] = json!("other");
        assert_eq!(audit(&feed, &bad)["result"], "review");
        let mut rival = feed[0].clone();
        rival["id"] = json!(11);
        rival["locationId"] = json!("other");
        rival["status"] = json!("CLOSED");
        assert_eq!(
            audit(&json!([feed[0], rival]), &history)["result"],
            "review"
        );
        feed[0]["stallCount"] = json!(4);
        assert_eq!(audit(&feed, &history)["result"], "review");
    }

    #[test]
    fn survey_models_need_complete_undisputed_mapped_posts() {
        let (mut map, mut feed) = inputs();
        map["sites"][0]["posts"] = json!([[1, 2, 0], [1, 3, 0], [1, 4, 0]]);
        let get = |feed: &V| reconcile(&map, feed).unwrap()["sites"][0].clone();
        let row = get(&feed);
        assert_eq!(model(&row, 3), Some(("v4", 1)));
        assert!(model(&row, 2).is_none());
        for stalls in [json!({"urban":3}), json!({"v2":1,"v4":2})] {
            feed[0]["stalls"] = stalls;
            assert!(model(&get(&feed), 3).is_none());
        }
        feed[0]["stalls"] = json!({"v3":3});
        assert_eq!(model(&get(&feed), 3), Some(("v3", 0)));
        feed[0]["stallCount"] = json!(4);
        assert!(conflict(&get(&feed)));
        assert!(model(&get(&feed), 3).is_none());
    }

    #[test]
    fn count_support_and_mixed_hardware_stay_at_site_scope() {
        let (mut map, mut feed) = inputs();
        let report = reconcile(&map, &feed).unwrap();
        let row = &report["sites"][0];
        assert_eq!(row["matchedBy"], json!(["osmId", "locationId"]));
        assert_eq!(row["result"], "confirmed");
        assert_eq!(row["hardware"], json!({"v4":3}));
        assert!(row.get("at").is_none());
        map["sites"][0]["stalls"] = V::Null;
        assert_eq!(
            reconcile(&map, &feed).unwrap()["sites"][0]["result"],
            "inventoryOnly"
        );
        feed[0]["stalls"] = json!({"v2":1,"v3":2});
        assert_eq!(
            reconcile(&map, &feed).unwrap()["sites"][0]["result"],
            "mixed"
        );
    }

    #[test]
    fn reject_competing_keys_and_shared_claims() {
        let (mut map, mut feed) = inputs();
        let mut other = feed[0].clone();
        other["id"] = json!(11);
        other["locationId"] = json!("another");
        feed[0]["osmId"] = V::Null;
        let both = json!([feed[0], other]);
        assert_eq!(
            reconcile(&map, &both).unwrap()["sites"][0]["result"],
            "ambiguous"
        );
        assert!(reconcile(&map, &json!([other, other])).is_err());
        map["sites"][0]["web"] = V::Null;
        map["sites"]
            .as_array_mut()
            .unwrap()
            .push(json!({"id":"node/7"}));
        assert_eq!(
            reconcile(&map, &json!([other])).unwrap()["summary"]["results"]["ambiguous"],
            2
        );
    }

    #[test]
    fn proximity_and_power_cannot_create_a_match() {
        let (mut map, mut feed) = inputs();
        map["sites"][0]["web"] =
            json!("https://tesla.com.example/findus/location/supercharger/test-1");
        feed[0]["osmId"] = V::Null;
        let report = reconcile(&map, &feed).unwrap();
        assert_eq!(report["sites"][0]["result"], "unmatched");
        assert_eq!(report["unclaimedActive"], json!([10]));
    }

    #[test]
    fn withhold_on_each_conflict() {
        let (map, feed) = inputs();
        for patch in [
            json!({"stalls":{"v4":2}}),
            json!({"stalls":{"v4":3,"other":1}}),
            json!({"stalls":{"v4":3,"v3":-1}}),
            json!({"stalls":null}),
            json!({"status":"EXPANDING"}),
            json!({"gps":{"latitude":1,"longitude":3}}),
            json!({"osmId":8}),
            json!({"locationId":"another"}),
            json!({"stallCount":2,"stalls":{"urban":2}}),
        ] {
            let mut changed = feed.clone();
            changed[0]
                .as_object_mut()
                .unwrap()
                .extend(patch.as_object().unwrap().clone());
            let report = reconcile(&map, &changed).unwrap();
            let row = &report["sites"][0];
            assert_eq!(row["result"], "review", "{patch}");
            assert!(row.get("hardware").is_none());
        }
        let mut map = map;
        map["sites"][0]["posts"] = json!([[1, 2, 0]]);
        assert_eq!(
            reconcile(&map, &feed).unwrap()["summary"]["issues"]["post count disagreement"],
            1
        );
    }
}
