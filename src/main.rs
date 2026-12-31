//! Local research index. No site centre is a renderable object.
use serde_json::{Value as V, json};
use sha2::{Digest, Sha256};
use std::{collections::BTreeMap, env, error::Error, fs, path::PathBuf};
type Result<T> = std::result::Result<T, Box<dyn Error>>;
type Rows = BTreeMap<u64, V>;
const STATES: [&str; 8] = [
    "OPEN",
    "EXPANDING",
    "CLOSED_TEMP",
    "CLOSED_PERM",
    "CONSTRUCTION",
    "PERMIT",
    "PLAN",
    "VOTING",
];

fn import(bytes: &[u8], countries: &BTreeMap<String, String>) -> Result<Rows> {
    let mut rows = Rows::new();
    for s in serde_json::from_slice::<Vec<V>>(bytes)? {
        let name = s["address"]["country"].as_str().ok_or("missing country")?;
        let Some((iso, _)) = countries
            .iter()
            .find(|(_, n)| n.as_str() == name || (name == "Czechia" && *n == "Czech Republic"))
        else {
            continue;
        };
        let id = s["id"].as_u64().ok_or("invalid id")?;
        let state = s["status"].as_str().ok_or("missing status")?;
        if !STATES.contains(&state) {
            return Err(format!("unknown status {state} at {id}").into());
        }
        let mut issues = vec![];
        let point = match (
            s["gps"]["latitude"].as_f64(),
            s["gps"]["longitude"].as_f64(),
        ) {
            (Some(a), Some(b)) if a.abs() <= 90. && b.abs() <= 180. && (a, b) != (0., 0.) => {
                json!([(a * 1e7).round() as i32, (b * 1e7).round() as i32])
            }
            _ => {
                issues.push("missing or invalid position");
                V::Null
            }
        };
        let count = s["stallCount"].as_u64().filter(|n| *n > 0);
        let known: u64 = ["v2", "v3", "v4"]
            .iter()
            .map(|k| s["stalls"][k].as_u64().unwrap_or(0))
            .sum();
        if count.is_none() {
            issues.push("no capacity")
        }
        if known > 0 && count != Some(known) {
            issues.push("generation totals disagree with capacity")
        }
        let mut r = json!({"id":format!("sci:{id}"),"country":iso,"lat_lon_e7":point,"status":state,
 "capacity":count,"confidence":{"search_position":if point.is_null(){"unknown"}else{"observed"},
 "count":if count.is_some(){"observed"}else{"unknown"},"generation":if known>0{"observed"}else{"unknown"},
 "pedestals":"unknown","orientation":"unknown","parking":"unknown","surface":"unknown","buildings":"unknown","equipment":"unknown"},"review":issues});
        for k in [
            "name",
            "locationId",
            "stalls",
            "plugs",
            "powerKilowatt",
            "dateOpened",
            "otherEVs",
            "facilityName",
            "osmId",
            "solarCanopy",
            "battery",
            "address",
        ] {
            if !s[k].is_null() {
                r[k] = s[k].clone()
            }
        }
        if let Some(previous) = rows.insert(id, r.clone())
            && previous != r
        {
            return Err(format!("conflicting id {id}").into());
        }
    }
    let mut refs = BTreeMap::<String, Vec<u64>>::new();
    for (id, r) in &rows {
        for k in ["locationId", "lat_lon_e7"] {
            if !r[k].is_null() && r[k] != "" {
                refs.entry(format!("{k}={}", r[k])).or_default().push(*id)
            }
        }
    }
    for (key, ids) in refs.iter().filter(|(_, ids)| ids.len() > 1) {
        for id in ids {
            rows.get_mut(id).unwrap()["review"]
                .as_array_mut()
                .unwrap()
                .push(json!(format!("shared {key} with {ids:?}")))
        }
    }
    Ok(rows)
}

fn main() -> Result<()> {
    let mut args = env::args_os().skip(1);
    let bytes = fs::read(
        args.next()
            .ok_or("usage: superchargers allSites.json OUT [layout.json]")?,
    )?;
    let out = PathBuf::from(args.next().ok_or("missing output directory")?);
    let countries: BTreeMap<String, String> =
        serde_json::from_str(include_str!("../countries.json"))?;
    let mut rows = import(&bytes, &countries)?;
    if rows.is_empty() {
        return Err("empty inventory".into());
    }
    if let Some(file) = args.next() {
        let l: V = serde_json::from_slice(&fs::read(file)?)?;
        if l["version"] != 1 || l["posts"].as_array().is_none_or(Vec::is_empty) {
            return Err("invalid layout".into());
        }
        let matches: Vec<_> = rows
            .values_mut()
            .filter(|r| r["locationId"] == l["tesla"] && l["tesla"].is_string())
            .collect();
        if matches.len() != 1 {
            return Err("layout identity changed".into());
        }
        let r = matches.into_iter().next().unwrap();
        if r["capacity"] != l["posts"].as_array().unwrap().len() {
            return Err("capacity changed, review layout".into());
        }
        r["layout"] = l["station"].clone();
        for k in ["pedestals", "orientation", "parking", "surface"] {
            r["confidence"][k] = l["confidence"][k].clone()
        }
        r["review"]
            .as_array_mut()
            .unwrap()
            .extend_from_slice(l["review"].as_array().ok_or("missing review")?);
    }
    fs::create_dir_all(&out)?;
    let digest = format!("{:x}", Sha256::digest(&bytes));
    let mut report = format!(
        "# European inventory\n\n[Supercharge.info](https://supercharge.info/service/supercharge/allSites) SHA-256 `{digest}`\n\nCountry|Records|Open|Expanding|Temp closed|Closed|Building|Permit|Plan|Voting|Located|Generation¹|Posts|Verified bays|Detailed surroundings|Review\n:--|{}\n",
        "--:|".repeat(15)
    );
    let mut totals = [0; 15];
    for (code, name) in &countries {
        let mut n = [0; 15];
        for r in rows.values().filter(|r| r["country"] == *code) {
            n[0] += 1;
            n[1 + STATES.iter().position(|k| r["status"] == *k).unwrap()] += 1;
            n[9] += i32::from(!r["lat_lon_e7"].is_null());
            n[10] += i32::from(r["confidence"]["generation"] == "observed");
            n[11] += i32::from(!r["layout"].is_null());
            n[14] += i32::from(r["review"] != json!([]));
        }
        for (t, v) in totals.iter_mut().zip(n) {
            *t += v
        }
        report += &line(name, n);
    }
    report += &line("Total", totals);
    report += "\nLocated counts search coordinates. ¹At least one reported generation. Posts counts sites with an independently imported layout. Zero means no evidence imported. Review counts flagged records.\n";
    fs::write(out.join("coverage.md"), report)?;
    let mut review = String::new();
    let mut map = String::from(
        r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 900"><rect width="960" height="900" fill="#112536"/><g fill="#a4bbce" font-family="sans-serif"><text x="32" y="34" font-size="21">European Superchargers · Supercharge.info</text><text x="32" y="60" fill="#45e6bc">Open / expanding</text><text x="210" y="60">Other records</text>"##,
    );
    for lon in (-20..40).step_by(10) {
        let x = (lon + 26) * 15;
        map += &format!(
            r##"<path d="M{x} 90v770" stroke="#274256"/><text x="{x}" y="886">{lon}°</text>"##
        )
    }
    for lat in (35..75).step_by(5) {
        let y = 850 - (lat - 35) * 20;
        map += &format!(
            r##"<path d="M40 {y}h900" stroke="#274256"/><text x="5" y="{y}">{lat}°</text>"##
        )
    }
    for r in rows.values() {
        if r["review"] != json!([]) {
            review += &format!("{}\n", json!({"id":r["id"],"issues":r["review"]}))
        }
        let p = &r["lat_lon_e7"];
        if let (Some(a), Some(b)) = (p[0].as_f64(), p[1].as_f64()) {
            let (x, y) = ((b / 1e7 + 26.) * 15., 850. - (a / 1e7 - 35.) * 20.);
            let color = if r["status"] == "OPEN" || r["status"] == "EXPANDING" {
                "#45e6bc"
            } else {
                "#a4bbce"
            };
            if (40. ..940.).contains(&x) && (90. ..860.).contains(&y) {
                map += &format!(r#"<circle cx="{x:.2}" cy="{y:.2}" r="2" fill="{color}"/>"#)
            }
        }
    }
    fs::write(out.join("coverage.svg"), map + "</g></svg>")?;
    fs::write(out.join("review.jsonl"), review)?;
    fs::write(
        out.join("inventory.json"),
        serde_json::to_vec(
            &json!({"version":1,"source":"supercharge.info","sha256":digest,"stations":rows.into_values().collect::<Vec<_>>()}),
        )?,
    )?;
    Ok(())
}
fn line(label: &str, n: [i32; 15]) -> String {
    format!("{label}|{}\n", n.map(|v| v.to_string()).join("|"))
}

#[cfg(test)]
mod tests {
    use super::*;
    fn site(id: u32) -> V {
        json!({"id":id,"address":{"country":"Czechia"},"gps":{"latitude":49.01,"longitude":13.12},
        "status":"EXPANDING","stallCount":12,"stalls":{"v2":4,"v4":8,"accessible":2}})
    }
    fn parse(data: V) -> Result<Rows> {
        let countries = serde_json::from_str(include_str!("../countries.json"))?;
        import(&serde_json::to_vec(&data)?, &countries)
    }
    #[test]
    fn mixed_site_does_not_invent_posts() {
        let mut other = site(2);
        other["address"]["country"] = json!("Turkey");
        let rows = parse(json!([site(1), site(1), other])).unwrap();
        assert_eq!(rows.len(), 1);
        let row = &rows[&1];
        assert_eq!(row["country"], "CZ");
        assert_eq!(row["confidence"]["pedestals"], "unknown");
        assert_eq!(row["review"], json!([]));
        assert_eq!(row["lat_lon_e7"], json!([490100000, 131200000]));
    }
    #[test]
    fn identity_conflicts_are_not_silently_merged() {
        let mut changed = site(1);
        changed["status"] = json!("CLOSED_TEMP");
        assert!(parse(json!([site(1), changed])).is_err());
        let a = parse(json!([site(1), site(2)])).unwrap();
        assert_eq!(a, parse(json!([site(2), site(1)])).unwrap());
        assert_ne!(a[&1]["review"], json!([]));
    }
    #[test]
    fn invalid_point_and_capacity() {
        let mut r = site(3);
        r["gps"]["latitude"] = json!(91);
        r["stallCount"] = json!(5);
        let rows = parse(json!([r])).unwrap();
        assert!(rows[&3]["lat_lon_e7"].is_null());
        assert_eq!(rows[&3]["review"].as_array().unwrap().len(), 2);
    }
    #[test]
    fn attribution() {
        let providers: Vec<V> = serde_json::from_str(include_str!("../sources.json")).unwrap();
        for p in providers {
            for k in [
                "provider",
                "url",
                "license",
                "attribution",
                "coverage",
                "frequency",
                "redistribution",
                "derivatives",
                "use",
            ] {
                assert!(p[k].as_str().is_some_and(|s| !s.trim().is_empty()), "{k}");
            }
        }
    }
}
