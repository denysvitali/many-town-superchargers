//! Small, private neighbourhood extracts. Never derive charger locations here.
use super::{Result, V, View, coord, json, list, read};
use std::{collections::HashMap, fs, path::Path, process::Command, thread, time::Duration};

fn metres(v: &V) -> Option<f64> {
    v.as_str()?
        .trim_end_matches('m')
        .trim()
        .parse::<f64>()
        .ok()
        .filter(|x| x.is_finite() && *x > 0. && *x < 500.)
}

fn geometry(doc: &V, view: &View) -> Result<V> {
    let elements = doc["elements"].as_array().ok_or("missing OSM elements")?;
    let mut nodes = HashMap::new();
    let mut buildings = vec![];
    let mut roads = vec![];
    let mut trees = vec![];
    let mut lights = vec![];
    let mut woods = vec![];
    let mut parking = vec![];
    let mut spaces = vec![];
    for e in elements.iter().filter(|e| e["type"] == "node") {
        let p = view
            .pixel(&json!([e["lat"], e["lon"]]))?
            .map(|x| (x * 100.).round() / 100.);
        nodes.insert(e["id"].as_u64().ok_or("missing node id")?, p);
        if e["tags"]["natural"] == "tree" {
            trees.push(p);
        }
        if e["tags"]["highway"] == "street_lamp" {
            lights.push(p);
        }
    }
    for e in elements.iter().filter(|e| e["type"] == "way") {
        let tags = &e["tags"];
        if tags.is_null() || tags["tunnel"] == "yes" || tags["location"] == "underground" {
            continue;
        }
        let Some(mut line) = list(&e["nodes"])
            .iter()
            .map(|n| nodes.get(&n.as_u64()?).copied())
            .collect::<Option<Vec<_>>>()
        else {
            continue;
        };
        if !line
            .iter()
            .any(|[x, y]| (-1280.0..2240.).contains(x) && (-1280.0..2240.).contains(y))
        {
            continue;
        }
        if let Some(kind) = tags["highway"].as_str()
            && line.len() >= 2
            && tags["area"] != "yes"
            && !matches!(kind, "construction" | "proposed")
        {
            roads.push(json!({"line":line,"kind":match kind {
                "footway"|"steps"|"cycleway"|"pedestrian"=>"path",
                "motorway_link"|"trunk_link"=>"minor", _=>kind
            }}));
            continue;
        }
        if line.len() < 4 || line.first() != line.last() {
            continue;
        }
        line.pop();
        if let Some(kind) = tags["building"].as_str().filter(|k| *k != "no") {
            let height = metres(&tags["height"])
                .or_else(|| metres(&tags["building:levels"]).map(|f| f * 3.3))
                .unwrap_or(match kind {
                    "garage" | "garages" | "shed" | "hut" | "service" => 3.,
                    "hotel" | "office" => 10.,
                    _ => 5.,
                });
            let base = metres(&tags["min_height"]).unwrap_or(if kind == "roof" {
                (height - 0.4).max(0.)
            } else {
                0.
            });
            buildings.push(json!({"id":e["id"],"ring":line,"height":height,"base":base,
                "kind": if tags["amenity"]=="casino"{"casino"}else{kind}}));
        } else if tags["natural"] == "wood" || tags["landuse"] == "forest" {
            woods.push(line);
        } else if tags["amenity"] == "parking_space"
            && line.len() == 4
            && matches!(
                tags["parking_space"].as_str(),
                None | Some("normal" | "parent" | "disabled")
            )
            && matches!(tags["level"].as_str(), None | Some("0"))
            && matches!(tags["capacity"].as_str(), None | Some("1"))
            && !matches!(tags["location"].as_str(), Some("underground" | "indoor"))
            && tags["capacity:charging"].is_null()
        {
            spaces.push(line);
        } else if tags["amenity"] == "parking"
            && (tags["parking"].is_null() || tags["parking"] == "surface")
        {
            parking.push(line);
        }
    }
    Ok(
        json!({"buildings":buildings,"roads":roads,"trees":trees,"lights":lights,"parking":parking,"parkingSpaces":spaces,"woods":woods}),
    )
}

pub fn add(site: &mut V, dir: &Path, budget: &mut usize, sources: &[V]) -> Result<()> {
    if !site["scene"].is_string() {
        return Ok(());
    }
    let file = dir.join("osm").join(format!(
        "{}.json",
        site["slug"].as_str().ok_or("missing slug")?
    ));
    let [lat, lon] = coord(&site["at"])?;
    let view = View::new([lat, lon], site["metres"].as_f64().ok_or("missing scale")?);
    let doc = if file.exists() {
        read(&file)?
    } else {
        if *budget == 0 {
            return Ok(());
        }
        *budget -= 1;
        let base = sources
            .iter()
            .find(|s| s["provider"] == "OpenStreetMap")
            .and_then(|s| s["map"].as_str())
            .ok_or("missing OSM source")?;
        let dy = 0.0018;
        let dx = dy / lat.to_radians().cos();
        let url = format!(
            "{base}?bbox={:.6},{:.6},{:.6},{:.6}",
            lon - dx,
            lat - dy,
            lon + dx,
            lat + dy
        );
        thread::sleep(Duration::from_secs(2));
        let result = Command::new("curl")
            .args([
                "-fsS",
                "--max-time",
                "40",
                "-A",
                "many-town-superchargers/1 (github.com/denysvitali/many-town-superchargers)",
                &url,
            ])
            .output()?;
        if !result.status.success() {
            return Err(format!(
                "OSM map request failed: {}",
                String::from_utf8_lossy(&result.stderr)
            )
            .into());
        }
        let data: V = serde_json::from_slice(&result.stdout)?;
        fs::write(&file, result.stdout)?;
        data
    };
    for (key, value) in [("lat", lat), ("lon", lon)] {
        let b = &doc["bounds"];
        if !(b[format!("min{key}")].as_f64().is_some_and(|v| v <= value)
            && b[format!("max{key}")].as_f64().is_some_and(|v| v >= value))
        {
            return Err(format!("stale OSM bounds in {}", file.display()).into());
        }
    }
    site["surroundings"] = geometry(&doc, &view)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn neighbourhood_keeps_closed_buildings_and_complete_ways() {
        let doc = json!({"elements":[
            {"type":"way","nodes":[1,2,3,1],"tags":{"building":"hotel","building:levels":"4"}},
            {"type":"way","nodes":[1,2,4,1],"tags":{"building":"yes"}},
            {"type":"way","nodes":[1,2],"tags":{"highway":"footway"}},
            {"type":"node","id":1,"lat":0,"lon":0,"tags":{"natural":"tree"}},
            {"type":"node","id":2,"lat":0.0001,"lon":0},
            {"type":"node","id":3,"lat":0,"lon":0.0001}
        ]});
        let g = geometry(&doc, &View::new([0., 0.], 120.)).unwrap();
        assert_eq!(list(&g["buildings"]).len(), 1);
        assert_eq!(g["buildings"][0]["height"], 13.2);
        assert_eq!(list(&g["buildings"][0]["ring"]).len(), 3);
        assert_eq!(g["trees"][0], json!([480., 480.]));
        assert_eq!(g["roads"][0]["kind"], "path");
    }
}
