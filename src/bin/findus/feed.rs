//! Tesla Find Us discovery and resumable detail snapshots.
use super::{Result, V, read};
use serde_json::json;
use sha2::{Digest, Sha256};
use std::{collections::BTreeMap, fs, path::Path, process::Command, thread, time::Duration};

pub fn key(slug: &str) -> String {
    format!("{:x}", Sha256::digest(slug.as_bytes()))
}

pub fn locations(data: &V) -> Result<BTreeMap<&str, &V>> {
    let mut sites = BTreeMap::new();
    for row in data["data"]["data"]
        .as_array()
        .ok_or("expected Find Us data.data[]")?
    {
        if !row["location_type"]
            .as_array()
            .is_some_and(|types| types.iter().any(|t| t == "supercharger"))
        {
            continue;
        }
        let slug = row["location_url_slug"]
            .as_str()
            .filter(|s| !s.trim().is_empty())
            .ok_or("missing location slug")?;
        if let Some(old) = sites.insert(slug, row)
            && old != row
        {
            return Err(format!("conflicting Find Us records for {slug}").into());
        }
    }
    if sites.is_empty() {
        return Err("no Superchargers found".into());
    }
    Ok(sites)
}

fn get(url: &str, params: &[(&str, &str)]) -> Result<V> {
    let mut cmd = Command::new("curl");
    cmd.args(["-fsS", "--max-time", "60", "--get", url]);
    for (name, value) in params {
        cmd.args(["--data-urlencode", &format!("{name}={value}")]);
    }
    let response = cmd.output()?;
    if !response.status.success() {
        return Err(String::from_utf8_lossy(&response.stderr)
            .into_owned()
            .into());
    }
    Ok(serde_json::from_slice(&response.stdout)?)
}

fn save(path: &Path, data: &V) -> Result<()> {
    let tmp = path.with_extension("tmp");
    fs::write(&tmp, serde_json::to_vec(data)?)?;
    Ok(fs::rename(tmp, path)?)
}

pub fn fetch(dir: &Path, region: &str, limit: usize) -> Result<()> {
    let host = match region {
        "world" => "https://www.tesla.com/api/findus",
        "cn" => "https://www.tesla.cn/api/findus",
        _ => return Err("region must be world or cn".into()),
    };
    fs::create_dir_all(dir.join("details"))?;
    let stamp = dir.join("region.json");
    if stamp.exists() && read(&stamp)? != region {
        return Err("use separate snapshot directories for each region".into());
    }
    let path = dir.join("locations.json");
    let feed = if path.exists() {
        read(&path)?
    } else {
        let data = get(&format!("{host}/get-locations"), &[("locale", "en_US")])?;
        locations(&data)?;
        save(&path, &data)?;
        data
    };
    let sites = locations(&feed)?;
    save(&stamp, &json!(region))?;
    eprintln!("{} Supercharger records", sites.len());
    let pending = sites
        .into_iter()
        .filter(|(_, site)| super::status_issue(&site["supercharger_function"]).is_none())
        .filter(|(slug, _)| !dir.join(format!("details/{}.json", key(slug))).exists());
    for (slug, site) in pending.take(limit) {
        thread::sleep(Duration::from_secs(1));
        let hk = if site["inHkMoTw"] == true {
            "true"
        } else {
            "false"
        };
        let result = get(
            &format!("{host}/get-charger-details"),
            &[
                ("locationSlug", slug),
                ("programType", "supercharger"),
                ("locale", "en-US"),
                ("isInHkMoTw", hk),
            ],
        )?;
        let detail = &result["data"]["data"];
        if !detail.is_object() {
            eprintln!("no details for {slug}, withholding scene");
        }
        let record = json!({
            "slug":slug, "name":detail["name"], "count":detail["publicStallCount"],
            "kw":detail["maxPowerKw"], "public":detail["openToPublic"]
        });
        save(&dir.join(format!("details/{}.json", key(slug))), &record)?;
    }
    Ok(())
}
