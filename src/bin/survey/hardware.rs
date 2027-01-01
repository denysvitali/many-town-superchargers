//! Offline site-level evidence only. Never assign inventory counts to individual posts.
use super::{Path, Result, V, coord, fs, hash, json, list, precision, select};
use std::collections::{BTreeMap, BTreeSet};

const MAX_GAP_M: f64 = 300.;

fn location(s: &str) -> Option<String> {
    (!s.is_empty()
        && s.bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"-_".contains(&b)))
    .then(|| s.to_ascii_lowercase())
}

fn tesla(web: &V) -> Option<String> {
    let url = web
        .as_str()?
        .split(['?', '#'])
        .next()?
        .trim_end_matches('/');
    let (host, path) = url.strip_prefix("https://")?.split_once('/')?;
    if !matches!(host, "tesla.com" | "www.tesla.com") {
        return None;
    }
    let parts: Vec<_> = path.split('/').collect();
    match parts.as_slice() {
        ["findus", "location", "supercharger", id]
        | [_, "findus", "location", "supercharger", id] => location(id),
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

fn assess(row: &mut V, site: &V, record: &V, number: u64, web: Option<&str>) {
    let mut issues = Vec::new();
    let mut evidence = Vec::new();
    if let Some(id) = record["osmId"].as_u64() {
        if id == number {
            evidence.push("osmId")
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
    let distance = gap(site, record);
    if distance.is_none_or(|d| d > MAX_GAP_M) {
        issues.push("missing or distant position")
    }
    if record["status"] != "OPEN" {
        issues.push("not open")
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

fn reconcile(doc: &V, feed: &V) -> Result<V> {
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
    for site in sites {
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
        for &id in &candidates {
            *claims.entry(id).or_default() += 1
        }
        matches.push((site, number, web, candidates));
    }
    let mut rows = vec![];
    let mut results = BTreeMap::new();
    let mut issues = BTreeMap::new();
    let mut confirmed = BTreeMap::new();
    for (site, number, web, candidates) in matches {
        let mut row = json!({
            "id":site["id"], "region":site["region"], "capacity":site["stalls"],
            "posts":list(&site["posts"]).len(), "candidates":candidates,
        });
        match candidates.first() {
            None => row["result"] = json!("unmatched"),
            Some(id) if candidates.len() == 1 && claims[id] == 1 => {
                assess(&mut row, site, records[id], number, web.as_deref())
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

pub(super) fn run(map: &Path, feed: &Path, dir: &Path) -> Result<()> {
    let output = dir.join("hardware.json");
    if output.try_exists()? {
        fs::remove_file(&output)?
    }
    let osm = fs::read(map)?;
    let inventory = fs::read(feed)?;
    let mut report = reconcile(
        &serde_json::from_slice(&osm)?,
        &serde_json::from_slice(&inventory)?,
    )?;
    report["mapSha256"] = json!(hash(osm));
    report["feedSha256"] = json!(hash(inventory));
    fs::create_dir_all(dir)?;
    fs::write(&output, serde_json::to_vec_pretty(&report)?)?;
    println!("{} {}", output.display(), report["summary"]);
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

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
