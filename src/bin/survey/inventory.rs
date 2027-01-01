//! Inspect the area around an unclaimed inventory record. This path cannot
//! construct OSM objects, measure posts or feed the scene compiler.
use super::{Result, V, aerial, coord, coverage, hash, json, list, read};
use std::{collections::BTreeSet, fs, path::Path};

fn unclaimed<'a>(feed: &'a V, audit: &V) -> Result<Vec<&'a V>> {
    let ids = |v: &V| -> Result<BTreeSet<u64>> {
        v.as_array()
            .ok_or("missing inventory IDs")?
            .iter()
            .map(|id| {
                id.as_u64()
                    .filter(|n| *n > 0)
                    .ok_or_else(|| "invalid inventory ID".into())
            })
            .collect()
    };
    let missing = ids(&audit["unclaimedActive"])?;
    for row in audit["sites"].as_array().ok_or("missing audit sites")? {
        if !missing.is_disjoint(&ids(&row["candidates"])?) {
            return Err("inventory ID already has a map candidate".into());
        }
    }
    let mut rows = Vec::new();
    let mut seen = BTreeSet::new();
    for r in feed.as_array().ok_or("expected allSites array")? {
        let id = r["id"].as_u64().ok_or("missing station ID")?;
        if !missing.contains(&id) {
            continue;
        }
        if !seen.insert(id) || !matches!(r["status"].as_str(), Some("OPEN" | "EXPANDING")) {
            return Err("invalid unclaimed inventory record".into());
        }
        if r["address"]["region"] == "Europe" && r["address"]["country"] != "Morocco" {
            centre(r)?;
            rows.push(r);
        }
    }
    if seen != missing {
        return Err("unclaimed record absent from inventory".into());
    }
    Ok(rows)
}

fn centre(record: &V) -> Result<[f64; 2]> {
    let gps = &record["gps"];
    coord(&json!([gps["latitude"], gps["longitude"]]))
}

fn selection(records: &[&V], query: &str) -> Result<BTreeSet<u64>> {
    let eligible: BTreeSet<_> = records.iter().filter_map(|r| r["id"].as_u64()).collect();
    if query == "all" {
        return Ok(eligible);
    }
    let mut requested = BTreeSet::new();
    for key in query.split(',') {
        let id = key.parse::<u64>()?;
        if !eligible.contains(&id) || !requested.insert(id) {
            return Err(
                format!("expected distinct unclaimed European inventory IDs, check {id}").into(),
            );
        }
    }
    Ok(requested)
}

pub(super) fn review(
    feed: &Path,
    batch: &Path,
    query: &str,
    audit: &V,
    budget: &mut usize,
) -> Result<()> {
    let raw = fs::read(feed)?;
    let digest = hash(&raw);
    if audit["feedSha256"] != digest {
        return Err("hardware audit does not match inventory".into());
    }
    let feed: V = serde_json::from_slice(&raw)?;
    let records = unclaimed(&feed, audit)?;
    let selected = selection(&records, query)?;
    let states = coverage(&digest, "feedSha256")?;
    let sources: Vec<V> = serde_json::from_str(include_str!("../../../sources.json"))?;
    let dir = batch.join("inventory-aerials");
    fs::create_dir_all(dir.join("images"))?;
    fs::create_dir_all(dir.join("reviews"))?;
    // Always index all cached frames. The selection limits new requests only.
    let mut rows = Vec::new();
    let mut cached = 0;
    for record in records {
        let id = record["id"].as_u64().unwrap();
        let country = record["address"]["country"]
            .as_str()
            .ok_or("missing inventory country")?;
        let state = states[country][id.to_string()].as_str();
        let at = centre(record)?;
        let mut row = json!({"id":id, "name":record["name"], "country":country,
            "status":record["status"],"stalls":record["stallCount"],"opened":record["dateOpened"]});
        if let Some(p) = aerial::provider(&sources, country, at, state) {
            row["provider"] = p["provider"].clone();
            let mut offline = 0;
            let slots = if selected.contains(&id) {
                &mut *budget
            } else {
                &mut offline
            };
            match aerial::View::new(at, 120.).obtain(p, &dir, slots) {
                Ok(image) => {
                    cached += 1;
                    if let Some(flag) = aerial::predates(&image, &row["opened"]) {
                        row["flag"] = json!(flag);
                    }
                    let sha = image["sha256"].as_str().ok_or("missing aerial digest")?;
                    let key = hash(format!("inventory-aerial-v1:{digest}:{id}:{sha}"));
                    row["image"] = image;
                    row["fingerprint"] = json!(key);
                    let path = dir.join("reviews").join(format!("{id}.json"));
                    if path.try_exists()? {
                        let review = read(&path)?;
                        if review["id"] == id
                            && review["fingerprint"] == key
                            && review["note"]
                                .as_str()
                                .is_some_and(|v| !v.trim().is_empty())
                        {
                            row["note"] = review["note"].clone();
                        } else {
                            row["flag"] = json!("stale aerial review");
                        }
                    }
                }
                Err(e) => row["flag"] = json!(e.to_string()),
            }
        } else {
            row["flag"] = json!("no configured aerial coverage");
        }
        if selected.contains(&id) {
            eprintln!(
                "{id} · {country} · {} · {}",
                row["provider"],
                row["flag"].as_str().unwrap_or("aerial")
            );
        }
        rows.push(row);
    }
    let index = json!({"version":1,"distribution":"local only","source":"Supercharge.info allSites",
        "feedSha256":digest,"mapSha256":audit["mapSha256"],"metres":120,"sites":rows});
    let data = index.to_string().replace('<', "\\u003c");
    fs::write(
        dir.join("index.html"),
        include_str!("../../../studio/inventory-aerials.html").replace("__DATA__", &data),
    )?;
    fs::write(dir.join("index.json"), serde_json::to_vec_pretty(&index)?)?;
    println!(
        "{} unclaimed European records · {cached} aerials · {}",
        list(&index["sites"]).len(),
        dir.display()
    );
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn image_selection_excludes_claimed_and_inactive_sites_before_fetch() {
        let mut feed = json!([
            {"id":5,"address":{"region":"Europe","country":"Italy"},"status":"EXPANDING","gps":{"latitude":45.1,"longitude":8.2}},
            {"id":6,"address":{"region":"Europe","country":"Morocco"},"status":"OPEN"},
            {"id":7,"address":{"region":"Europe","country":"Iceland"},"status":"OPEN"},
            {"id":8,"address":{"region":"Asia","country":"India"},"status":"OPEN"}
        ]);
        let mut audit = json!({"unclaimedActive":[5,6,8],"sites":[{"candidates":[7]}]});
        let records = unclaimed(&feed, &audit).unwrap();
        assert_eq!(selection(&records, "all").unwrap(), BTreeSet::from([5]));
        assert_eq!(selection(&records, "5").unwrap(), BTreeSet::from([5]));
        assert_eq!(centre(records[0]).unwrap(), [45.1, 8.2]);
        for q in ["5,5", "6", "7", "8", "way/5", "5,0"] {
            assert!(selection(&records, q).is_err());
        }
        audit["sites"][0]["candidates"] = json!([5]);
        assert!(unclaimed(&feed, &audit).is_err());
        audit["sites"][0]["candidates"] = json!([7]);
        feed[0]["gps"]["longitude"] = json!(200.);
        assert!(unclaimed(&feed, &audit).is_err());
        feed[0]["status"] = json!("CLOSED");
        assert!(unclaimed(&feed, &audit).is_err());
    }
}
