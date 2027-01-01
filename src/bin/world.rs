//! Private, standalone global inventory. Never write provider data into Pages.
use serde_json::{Value as V, json};
use std::{collections::BTreeSet, env, fs, path::Path, process::Command};
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

fn inventory(data: &V) -> Result<V> {
    let mut sites = vec![];
    let mut seen = BTreeSet::new();
    for row in data.as_array().ok_or("expected allSites array")? {
        let status = match row["status"].as_str() {
            Some("OPEN") => "Open",
            Some("EXPANDING") => "Expanding",
            _ => continue,
        };
        let id = row["id"].as_u64().ok_or("missing site ID")?;
        if !seen.insert(id) {
            return Err(format!("duplicate station {id}").into());
        }
        let gps = &row["gps"];
        let lat = gps["latitude"]
            .as_f64()
            .filter(|n| n.abs() <= 85.)
            .ok_or("invalid latitude")?;
        let lon = gps["longitude"]
            .as_f64()
            .filter(|n| n.abs() <= 180.)
            .ok_or("invalid longitude")?;
        let address = &row["address"];
        let street = ["street", "city", "state", "zip"]
            .iter()
            .filter_map(|k| address[*k].as_str())
            .filter(|s| !s.is_empty())
            .collect::<Vec<_>>()
            .join(", ");
        let link = row["locationId"]
            .as_str()
            .filter(|s| {
                !s.is_empty()
                    && s.bytes()
                        .all(|b| b.is_ascii_alphanumeric() || b"-_".contains(&b))
            })
            .map(|s| format!("https://www.tesla.com/findus/location/supercharger/{s}"));
        sites.push(
            json!({"id":format!("site/{id}"),"name":row["name"],"at":[lat,lon],
            "region":address["country"].as_str().ok_or("missing country")?,
            "address":street,"stalls":row["stallCount"].as_u64(),"kw":row["powerKilowatt"].as_u64(),
            "status":status,"web":link}),
        );
    }
    if sites.is_empty() {
        return Err("no active sites".into());
    }
    Ok(json!({"sites":sites,"distribution":"local only"}))
}

fn main() -> Result<()> {
    let path = env::args_os().nth(1).ok_or("usage: world allSites.json")?;
    let data = inventory(&serde_json::from_slice(&fs::read(path)?)?)?;
    let dir = Path::new("out/world");
    fs::create_dir_all(dir)?;
    fs::write(dir.join("inventory.json"), serde_json::to_vec(&data)?)?;
    if !Command::new("node")
        .arg("studio/world.mjs")
        .status()?
        .success()
    {
        return Err("failed to bundle local map".into());
    }
    println!(
        "{} sites in out/world/index.html",
        data["sites"].as_array().unwrap().len()
    );
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_active_pins_no_synthetic_posts() {
        let row = json!({"id":1,"status":"OPEN","locationId":"../bad","gps":{"latitude":-1.0,"longitude":120.0},"address":{"country":"Test"}});
        let d = inventory(&json!([row,{"status":"CLOSED_TEMP"},{"status":"PLAN"}])).unwrap();
        assert_eq!(d["sites"].as_array().unwrap().len(), 1);
        assert!(d["sites"][0]["posts"].is_null() && d["sites"][0]["web"].is_null());
        assert!(inventory(&json!([row, row])).is_err());
    }
}
