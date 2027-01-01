//! Local-only batch compiler. Discovery positions never enter scene generation.
mod feed;
use superchargers::scene;

use serde_json::{Value as V, json};
use std::{collections::BTreeMap, env, error::Error, fs, path::Path};
type Result<T> = std::result::Result<T, Box<dyn Error>>;
type Records = BTreeMap<String, V>;

fn read(path: &Path) -> Result<V> {
    Ok(serde_json::from_slice(&fs::read(path)?)?)
}

fn slug(url: &str) -> Option<&str> {
    url.strip_prefix("https://www.tesla.com/")?
        .split_once("findus/location/supercharger/")?
        .1
        .split(['?', '#', '/'])
        .next()
        .filter(|s| !s.is_empty())
}

fn pages(data: &V) -> Result<Records> {
    let mut records = Records::new();
    for page in data.as_array().ok_or("expected Find Us page captures")? {
        let id = page["url"]
            .as_str()
            .and_then(slug)
            .ok_or("invalid Find Us link")?;
        let mut counts = vec![];
        let mut kw = None;
        for line in page["lines"]
            .as_array()
            .ok_or("expected page lines")?
            .iter()
            .filter_map(V::as_str)
        {
            if let Some((n, "Superchargers" | "Supercharger")) = line.split_once(' ') {
                counts.push(n.parse::<usize>()?);
            }
            if let Some((power, _)) = line.strip_prefix("Up to ").and_then(|s| s.split_once("kW")) {
                kw = power.trim().parse::<u32>().ok();
            }
        }
        let count = if counts.len() == 1 {
            counts.first()
        } else {
            None
        };
        let item =
            json!({"slug":id,"name":page["name"],"count":count,"kw":kw,"source":page["url"]});
        if records.insert(id.into(), item).is_some() {
            return Err(format!("duplicate page {id}").into());
        }
    }
    if records.is_empty() {
        return Err("empty pages".into());
    }
    Ok(records)
}

fn inventory(dir: &Path) -> Result<Records> {
    let path = dir.join("locations.json");
    if !path.exists() {
        return pages(&read(&dir.join("pages.json"))?);
    }
    let data = read(&path)?;
    let mut records = Records::new();
    for (id, row) in feed::locations(&data)? {
        let path = dir.join(format!("details/{}.json", feed::key(id)));
        let mut item = if path.exists() {
            read(&path)?
        } else {
            json!({"slug":id})
        };
        if item["slug"] != id {
            return Err(format!("wrong details for {id}").into());
        }
        item["uuid"] = row["uuid"].clone();
        item["search"] = json!([row["latitude"], row["longitude"]]);
        let status = &row["supercharger_function"];
        item["status"] = json!({
            "access_type":status["access_type"],"project_status":status["project_status"],
            "site_status":status["site_status"]
        });
        records.insert(id.into(), item);
    }
    Ok(records)
}

fn evidence(files: &[String]) -> Result<Records> {
    let mut mapped = Records::new();
    for file in files {
        let mut doc = read(Path::new(file))?;
        if doc["license"] != "ODbL-1.0"
            || !doc["attribution"]
                .as_str()
                .is_some_and(|s| s.contains("OpenStreetMap"))
        {
            return Err(format!("expected OSM layout or explorer export at {file}").into());
        }
        if let Some(sites) = doc["sites"].as_array_mut() {
            for site in sites {
                if let Some(id) = site["web"].as_str().and_then(slug).map(str::to_owned)
                    && (site["posts"].is_array() || site["axis"].is_number())
                {
                    let item =
                        json!({"id":site["id"],"axis":site["axis"],"posts":site["posts"].take()});
                    if mapped.insert(id.clone(), item).is_some() {
                        return Err(format!("ambiguous OSM match for {id}").into());
                    }
                }
            }
        } else {
            let id = doc["tesla"]
                .as_str()
                .ok_or("missing Tesla identifier")?
                .to_owned();
            let item =
                json!({"id":doc["station"],"posts":doc["posts"].take(),"hash":doc["input_sha256"]});
            if mapped.insert(id.clone(), item).is_some() {
                return Err(format!("ambiguous OSM match for {id}").into());
            }
        }
    }
    Ok(mapped)
}

fn status_issue(status: &V) -> Option<&'static str> {
    if status["access_type"]
        .as_str()
        .is_some_and(|s| !s.eq_ignore_ascii_case("Public"))
    {
        return Some("restricted access");
    }
    if ["project_status", "site_status"].iter().any(|k| {
        status[k]
            .as_str()
            .is_some_and(|s| !s.eq_ignore_ascii_case("open"))
    }) {
        return Some("check opening status");
    }
    None
}

fn issue(site: &V) -> Option<&'static str> {
    if site["public"] == false {
        return Some("restricted access");
    }
    if let Some(reason) = status_issue(&site["status"]) {
        return Some(reason);
    }
    if !matches!(site["count"].as_u64(), Some(1..=1024)) {
        return Some("missing or invalid public stall count");
    }
    None
}

fn build(dir: &Path, files: &[String]) -> Result<()> {
    let sites = inventory(dir)?;
    let mapped = evidence(files)?;
    let refs: Vec<V> = serde_json::from_str(include_str!("../../../validation/stations.json"))?;
    let out = dir.join("scenes");
    let status = std::process::Command::new("python3")
        .args(["scripts/chargers.py", "--output"])
        .arg(&out)
        .status()?;
    if !status.success() {
        return Err("charger template generation failed".into());
    }
    let hoop = scene::Template::load(&out, "hoop")?;
    let slab = scene::Template::load(&out, "slab")?;
    let mut index = Vec::new();
    let mut rendered = 0;
    for (id, mut site) in sites {
        if let Some(reason) = issue(&site) {
            site["review"] = json!(reason);
            index.push(site);
            continue;
        }
        let n = site["count"].as_u64().unwrap() as usize;
        let photo = refs.iter().find(|p| p["tesla"] == id);
        let current = photo.filter(|p| p["count"] == n);
        let mut review = vec![];
        if current != photo {
            review.push("photo capacity changed")
        }
        let osm = mapped.get(&id);
        let observed = osm.and_then(|m| match scene::mapped(m["posts"].as_array()?, n) {
            Ok(poses) => Some(poses),
            Err(_) => {
                review.push("OSM post conflict");
                None
            }
        });
        let pattern = current.and_then(|p| p["pattern"].as_str());
        let model = current.and_then(|p| p["model"].as_str()).unwrap_or(
            if site["kw"].as_f64().unwrap_or(0.) > 250. {
                "slab"
            } else {
                "hoop"
            },
        );
        let axis = osm
            .and_then(|m| m["axis"].as_f64())
            .filter(|a| (0.0..=180.).contains(a));
        let source = if observed.is_some() {
            "OSM posts, derived headings"
        } else if axis.is_some() {
            "estimated along OSM outline"
        } else {
            "estimated"
        };
        let poses = observed.unwrap_or_else(|| scene::estimate(n, pattern, axis));
        let meta = json!({
            "positions":source, "model":model, "hardware":if current.is_some(){"photo"}else{"estimated"},
            "photo":current, "osm":osm.map(|m|&m["id"]), "review":review,
            "osm_sha256":osm.and_then(|m|m.get("hash")),
            "attribution":osm.map(|_|"© OpenStreetMap contributors, ODbL 1.0")
        });
        let template = if model == "slab" { &slab } else { &hoop };
        let doc = template.render(&poses, &meta);
        let file = format!("{}.gltf", feed::key(&id));
        fs::write(out.join(&file), serde_json::to_vec(&doc)?)?;
        site["scene"] = json!(format!("scenes/{file}"));
        site["evidence"] = meta;
        rendered += 1;
        index.push(site);
    }
    eprintln!(
        "{} locations, {rendered} scenes, {} withheld",
        index.len(),
        index.len() - rendered
    );
    let manifest =
        json!({"version":1,"source":"Tesla Find Us","distribution":"local only","sites":index});
    fs::write(
        dir.join("index.json"),
        serde_json::to_vec_pretty(&manifest)?,
    )?;
    Ok(())
}

fn main() -> Result<()> {
    let args: Vec<_> = env::args().skip(1).collect();
    match args.as_slice() {
        [cmd, dir, region, limit] if cmd == "fetch" => {
            feed::fetch(Path::new(dir), region, limit.parse()?)
        }
        [cmd, dir, files @ ..] if cmd == "build" => build(Path::new(dir), files),
        _ => Err(
            "findus fetch DIR world|cn LIMIT  or  findus build DIR [OSM_LAYOUT_OR_SITES ...]"
                .into(),
        ),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn filter_and_deduplicate_by_slug() {
        let record = json!({"location_type":["store","supercharger"],"location_url_slug":"alpha"});
        let mut input = json!({"data":{"data":[record,record,{"location_type":["store"]}]}});
        assert_eq!(feed::locations(&input).unwrap().len(), 1);
        input["data"]["data"][1]["uuid"] = json!("different");
        assert!(feed::locations(&input).is_err());
        assert!(feed::locations(&json!({"error":"denied"})).is_err());
    }

    #[test]
    fn ambiguous_counts_and_restricted_locations_are_withheld() {
        let mut page = json!({"url":"https://www.tesla.com/findus/location/supercharger/example",
            "lines":["4 Superchargers","Up to 250kW max"]});
        let site = &pages(&json!([page])).unwrap()["example"];
        assert_eq!(site["kw"], 250);
        assert_eq!(issue(site), None);
        page["lines"] = json!(["4 Superchargers", "2 Superchargers"]);
        assert!(issue(&pages(&json!([page])).unwrap()["example"]).is_some());
        assert!(issue(&json!({"count":4,"public":false})).is_some());
        assert!(issue(&json!({"count":4,"status":{"project_status":"Planned"}})).is_some());
        assert!(issue(&json!({"count":0})).is_some());
    }

    #[test]
    fn only_individual_posts_determine_local_positions() {
        let row = [
            json!([45., 9., 90]),
            json!({"lat_lon":[45.000025,9.],"heading":90}),
        ];
        let poses = scene::mapped(&row, 2).unwrap();
        assert_eq!(poses[0].0, 0.);
        assert!((poses[1].1 - 2.783).abs() < 0.001);
        assert!(scene::mapped(&row, 3).is_err());
        assert!(scene::mapped(&[row[0].clone(), row[0].clone()], 2).is_err());
        assert!(scene::mapped(&[json!([94., 9., 0])], 1).is_err());
    }

    #[test]
    fn estimated_rows_are_distinct_and_rotate_with_outline() {
        let posts = scene::estimate(25, None, None);
        assert_eq!(posts.len(), 25);
        assert_eq!(posts[12].2, 180.);
        assert_eq!(posts[24].1, 18.);
        let pair = scene::estimate(4, Some("split"), Some(0.));
        assert!(pair[1].0.abs() < 1e-6);
        assert_eq!(pair[1].1, -2.8);
        assert_eq!(pair[2].2, 270.);
    }
}
