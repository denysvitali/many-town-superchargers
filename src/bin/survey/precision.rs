//! Absolute, point-by-point checks. Never shift or rotate a candidate to fit
//! its check data. Source independence and uncertainty are surveyor declarations.
use super::{Path, Result, SIZE, V, View, fs, hash, json, list, profile, read};
use std::collections::BTreeMap;
use time::{Date, OffsetDateTime, macros::format_description};

type Point = [f64; 2];
type Points = BTreeMap<String, Point>;

// Surface chord between WGS84 positions at zero ellipsoid height, in cm.
// No Web Mercator scale approximation or geographic rounding at the gate.
pub(super) fn cm(a: Point, b: Point) -> f64 {
    fn xyz([lon, lat]: Point) -> [f64; 3] {
        let (s, c) = lat.to_radians().sin_cos();
        let (y, x) = lon.to_radians().sin_cos();
        const E2: f64 = 0.0066943799901413165;
        let n = 6378137. / (1. - E2 * s * s).sqrt();
        [n * c * x, n * c * y, n * (1. - E2) * s]
    }
    xyz(a)
        .into_iter()
        .zip(xyz(b))
        .map(|(x, y)| (x - y).powi(2))
        .sum::<f64>()
        .sqrt()
        * 100.
}

struct Reference {
    origin: String,
    bound: f64,
    points: Points,
}
fn reference(v: &V, keys: &Points, today: Date) -> Result<Reference> {
    if v["independent"] != true || !matches!(v["method"].as_str(), Some("field" | "as-built")) {
        return Err("independent field or as-built source required".into());
    }
    let origin = v["origin"]
        .as_str()
        .map(|s| s.trim().to_lowercase())
        .filter(|s| !s.is_empty())
        .ok_or("missing acquisition ID")?;
    let date = Date::parse(
        v["observed"].as_str().ok_or("missing observation date")?,
        format_description!("[year]-[month]-[day]"),
    )?;
    if !(0..=365).contains(&(today - date).whole_days()) {
        return Err("expired or future observation".into());
    }
    let bound = v["boundCm"]
        .as_f64()
        .filter(|x| *x > 0. && *x <= 100.)
        .ok_or("invalid horizontal error bound")?;
    let mut points = Points::new();
    let data = v["points"].as_object().ok_or("missing measurements")?;
    if data.len() != keys.len() {
        return Err("incomplete or extra measurements".into());
    }
    for name in keys.keys() {
        let [lon, lat]: Point =
            serde_json::from_value(data.get(name).ok_or("unmatched point ID")?.clone())?;
        if lon.abs() > 180. || lat.abs() > 85. {
            return Err("invalid WGS84 coordinate".into());
        }
        points.insert(name.clone(), [lon, lat]);
    }
    Ok(Reference {
        origin,
        bound,
        points,
    })
}

fn compare(check: &V, points: &Points, today: Date, limit: u32) -> Result<V> {
    let [a, b] = list(&check["sources"]) else {
        return Err("provide two independent surveys".into());
    };
    if a["method"] != "field" && b["method"] != "field" {
        return Err("at least one field survey required".into());
    }
    let a = reference(a, points, today)?;
    let b = reference(b, points, today)?;
    // Sub-millimetre round trips between projected and geographic coordinates
    // must not turn a copied point table into an independent observation.
    let duplicate = |x: &Points, y: &Points| x.iter().all(|(k, p)| cm(*p, y[k]) < 0.1);
    if a.origin == b.origin
        || duplicate(&a.points, &b.points)
        || duplicate(&a.points, points)
        || duplicate(&b.points, points)
    {
        return Err("shared origin or duplicate coordinates".into());
    }
    let mut residuals = vec![];
    let mut worst: f64 = 0.;
    let mut failed = 0;
    for (key, &p) in points {
        let (x, y) = (a.points[key], b.points[key]);
        let (d1, d2, gap) = (cm(p, x), cm(p, y), cm(x, y));
        let upper = (d1 + a.bound).max(d2 + b.bound);
        let pass = upper <= limit as f64 && gap <= a.bound + b.bound;
        worst = worst.max(upper);
        failed += usize::from(!pass);
        residuals.push(json!({"point":key,"residualsCm":[d1,d2],"separationCm":gap,"upperCm":upper,"pass":pass}));
    }
    Ok(json!({"passed":failed==0,"failures":failed,"worstUpperCm":worst,"residuals":residuals}))
}

fn targets(site: &V, dir: &Path) -> Result<(Points, V)> {
    let view = View::new(
        View::centre(site)?,
        site["metres"].as_f64().ok_or("missing span")?,
    );
    let mut points = Points::new();
    let mut profiles = vec![];
    let mut add = |id, p| {
        points.insert(id, view.lon_lat(p));
    };
    if site["trace"].is_object() {
        let bytes = fs::read(dir.join(site["image"]["file"].as_str().ok_or("missing image")?))?;
        if site["image"]["sha256"] != hash(&bytes) {
            return Err("image changed during review".into());
        }
        if let Some(posts) = site["trace"]["posts"].as_array() {
            for (i, post) in posts.iter().enumerate() {
                add(
                    format!("post{i}"),
                    serde_json::from_value(post["point"].clone())?,
                );
            }
            return Ok((points, json!([])));
        }
        let gray = image::load_from_memory(&bytes)?.into_luma8();
        let scale = view.metres / SIZE as f64;
        for (i, row) in list(&site["trace"]["rows"]).iter().enumerate() {
            for (j, p) in list(&row["posts"]).iter().enumerate() {
                add(format!("r{i}.post{j}"), serde_json::from_value(p.clone())?);
            }
            for (j, line) in list(&row["edges"]).iter().enumerate() {
                let [rear, front]: [Point; 2] = serde_json::from_value(line.clone())?;
                let id = format!("r{i}.edge{j}");
                add(format!("{id}.rear"), rear);
                add(format!("{id}.aisle"), front);
                // A physical paving boundary is still a survey target, but a
                // bright-paint profile has no meaning there.
                if row["dividerStyle"].is_null() || row["dividerStyle"] == "paint" {
                    let mut m = profile::measure(&gray, [rear, front], scale);
                    m["id"] = json!(id);
                    profiles.push(m);
                }
                if let Some(cap) = row["capMetres"].as_f64() {
                    let [x, y] = front;
                    let (dx, dy) = (x - rear[0], y - rear[1]);
                    let f = cap / (2. * scale * dx.hypot(dy));
                    add(format!("{id}.capA"), [x - dy * f, y + dx * f]);
                    add(format!("{id}.capB"), [x + dy * f, y - dx * f]);
                }
            }
        }
    } else {
        for (i, p) in list(&site["posts"]).iter().enumerate() {
            add(format!("post{i}"), serde_json::from_value(p.clone())?);
        }
        for (i, bay) in list(&site["bays"]).iter().enumerate() {
            for (j, p) in list(bay).iter().enumerate() {
                add(format!("bay{i}.v{j}"), serde_json::from_value(p.clone())?);
            }
        }
    }
    Ok((points, json!(profiles)))
}

fn inspect(site: &V, dir: &Path, today: Date, limit: u32) -> Result<V> {
    let mut record =
        json!({"id":site["id"],"name":site["name"],"passed":false,"flags":site["flags"]});
    if site["scene"].is_null() {
        record["reason"] = json!("no usable scene");
        return Ok(record);
    }
    let (points, profiles) = targets(site, dir)?;
    let key = hash(json!([site["fingerprint"], site["trace"], points]).to_string());
    record["revision"] = json!(key);
    record["points"] = json!(points);
    record["profiles"] = profiles;
    let count = site["count"].as_u64().unwrap_or(0) as usize;
    let bays = list(&site["bays"]);
    let file = format!("checks/{}.json", site["slug"].as_str().unwrap());
    record["file"] = json!(file);
    let path = dir.join(&file);
    if count == 0
        || site["trace"]["posts"].is_array()
        || (site["trace"].is_null()
            && (bays.len() != count || bays.iter().any(|b| list(b).len() < 3)))
    {
        record["reason"] = json!("incomplete bay geometry");
    } else if !path.exists() {
        record["reason"] = json!("missing independent measurements");
        let empty: BTreeMap<_, _> = points.keys().map(|k| (k, [V::Null, V::Null])).collect();
        let source = |method: &str| json!({"origin":"","method":method,"observed":"","independent":false,"boundCm":null,"points":empty});
        let form =
            json!({"id":site["id"],"revision":key,"sources":[source("field"),source("as-built")]});
        fs::write(
            dir.join("forms").join(format!("{key}.json")),
            serde_json::to_vec_pretty(&form)?,
        )?;
        record["form"] = json!(format!("forms/{key}.json"));
    } else {
        let result = read(&path).and_then(|check| {
            if check["id"] != site["id"] || check["revision"] != key {
                return Err("stale measurements".into());
            }
            record["checksSha256"] = json!(hash(check.to_string()));
            compare(&check, &points, today, limit)
        });
        match result {
            Ok(details) => {
                record["passed"] = details["passed"].clone();
                record["reason"] = if details["passed"] == true {
                    json!("within declared bounds")
                } else {
                    json!("measurement disagreement")
                };
                record["comparison"] = details;
            }
            Err(e) => record["reason"] = json!(e.to_string()),
        }
    }
    Ok(record)
}

pub fn run(sites: &[V], dir: &Path, limit: u32) -> Result<usize> {
    let today = OffsetDateTime::now_utc().date();
    let mut reports = vec![];
    let mut reasons = BTreeMap::new();
    let mut features = vec![];
    let mut passed = 0;
    for site in sites {
        let r = inspect(site, dir, today, limit)?;
        if r["passed"] == true {
            passed += 1;
            for (name, p) in r["points"].as_object().unwrap() {
                features.push(json!({"type":"Feature","geometry":{"type":"Point","coordinates":p},
                    "properties":{"id":r["id"],"point":name,"revision":r["revision"],"boundCm":limit,
                    "attribution":site["evidence"]["attribution"]}}));
            }
        }
        *reasons
            .entry(r["reason"].as_str().unwrap().to_owned())
            .or_insert(0usize) += 1;
        reports.push(r)
    }
    let meta = json!({"reasons":reasons,"asOf":today.to_string(),"limitCm":limit,"passed":passed,"total":sites.len(),"distribution":"local only"});
    fs::write(
        dir.join("precision.json"),
        serde_json::to_vec_pretty(&json!({"summary":meta,"sites":reports}))?,
    )?;
    fs::write(
        dir.join("qualified.geojson"),
        serde_json::to_vec(&json!({"type":"FeatureCollection","audit":meta,"features":features}))?,
    )?;
    println!(
        "{passed}/{} layouts within {limit} cm under declared survey bounds",
        sites.len()
    );
    Ok(passed)
}

#[cfg(test)]
mod tests {
    use super::*;
    use time::macros::date;
    const TODAY: Date = date!(2026 - 11 - 25);
    fn fixture() -> (Points, V) {
        let points = Points::from([("p".into(), [0., 0.]), ("q".into(), [0., 0.001])]);
        let check = json!({"sources":[
            {"method":"field","independent":true,"observed":"2026-11-01","origin":"A","boundCm":5,
              "points":{"p":[0.0000001,0],"q":[0.0000001,0.001]}},
            {"method":"as-built","independent":true,"observed":"2026-11-02","origin":"B","boundCm":5,
              "points":{"p":[-0.0000001,0],"q":[-0.0000001,0.001]}}
        ]});
        (points, check)
    }
    #[test]
    fn horizontal_distance_and_error_budget() {
        assert!((cm([0., 0.], [0.000001, 0.]) - 11.13195).abs() < 0.0001);
        let (points, check) = fixture();
        assert_eq!(compare(&check, &points, TODAY, 7).unwrap()["passed"], true);
        assert_eq!(compare(&check, &points, TODAY, 6).unwrap()["passed"], false);
    }
    #[test]
    fn one_bad_point_or_disagreeing_sources_veto_the_site() {
        let (points, mut check) = fixture();
        check["sources"][1]["points"]["q"][0] = json!(0.0000015);
        let result = compare(&check, &points, TODAY, 25).unwrap();
        assert_eq!(result["failures"], 1);
        assert!(result["worstUpperCm"].as_f64().unwrap() < 25.);
        assert_eq!(result["passed"], false);
        check["sources"][0]["points"]["q"][0] = json!(0.00001);
        check["sources"][1]["points"]["q"][0] = json!(0.00001);
        assert_eq!(
            compare(&check, &points, TODAY, 25).unwrap()["passed"],
            false
        );
    }
    #[test]
    fn rejects_unusable_sources() {
        let (points, check) = fixture();
        for (key, value) in [
            ("origin", json!(" a ")),
            ("observed", json!("2026-11-26")),
            ("observed", json!("2025-01-01")),
            ("independent", json!(false)),
            ("boundCm", json!(0)),
            ("method", json!("proposal")),
            ("points", json!(points)),
            ("points", check["sources"][0]["points"].clone()),
            ("points", json!({"p":[1,2]})),
        ] {
            let mut v = check.clone();
            v["sources"][1][key] = value;
            assert!(compare(&v, &points, TODAY, 25).is_err(), "{key}");
        }
    }

    #[test]
    fn individual_post_locations_never_qualify_as_a_complete_layout() {
        let dir = std::env::temp_dir().join(format!(
            "survey-points-{}",
            OffsetDateTime::now_utc().unix_timestamp_nanos()
        ));
        fs::create_dir(&dir).unwrap();
        fs::write(dir.join("aerial"), b"example").unwrap();
        let s = json!({"id":"node/1","slug":"test","fingerprint":"test","at":[0.,0.],"metres":120.,
            "count":1,"scene":"preview","image":{"file":"aerial","sha256":hash(b"example")},
            "trace":{"model":"slab","posts":[{"point":[480.,480.],"bearing":0}]}});
        let report = inspect(&s, &dir, TODAY, 25).unwrap();
        assert_eq!(report["reason"], "incomplete bay geometry");
        assert_eq!(report["passed"], false);
        assert!(report["points"]["post0"].is_array());
        assert!(report["form"].is_null());
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn only_complete_current_sites_enter_the_export() {
        let dir = std::env::temp_dir().join(format!(
            "survey-test-{}",
            OffsetDateTime::now_utc().unix_timestamp_nanos()
        ));
        for sub in ["forms", "checks"] {
            fs::create_dir_all(dir.join(sub)).unwrap()
        }
        let mut sites = [
            json!({"id":"node/1","slug":"test","fingerprint":"old","at":[0.,0.],"metres":120.,
            "count":1,"scene":"preview","posts":[[480.,480.]],"bays":[[[470,480],[490,480],[490,520],[470,520]]]}),
        ];
        assert_eq!(run(&sites, &dir, 25).unwrap(), 0);
        let report = read(&dir.join("precision.json")).unwrap();
        let row = &report["sites"][0];
        let mut check = read(&dir.join(row["form"].as_str().unwrap())).unwrap();
        for i in 0..2 {
            let source = &mut check["sources"][i];
            source["observed"] = report["summary"]["asOf"].clone();
            source["independent"] = json!(true);
            source["origin"] = json!(format!("test-{i}"));
            source["boundCm"] = json!(5);
            for (k, v) in source["points"].as_object_mut().unwrap() {
                assert!(v[0].is_null());
                let lon = row["points"][k][0].as_f64().unwrap();
                *v = json!([lon + (i as f64 - 0.5) * 0.0000002, row["points"][k][1]]);
            }
        }
        fs::write(dir.join(row["file"].as_str().unwrap()), check.to_string()).unwrap();
        assert_eq!(run(&sites, &dir, 25).unwrap(), 1);
        let export = || {
            read(&dir.join("qualified.geojson")).unwrap()["features"]
                .as_array()
                .unwrap()
                .len()
        };
        assert_eq!(export(), 5);
        sites[0]["fingerprint"] = json!("new");
        assert_eq!(run(&sites, &dir, 25).unwrap(), 0);
        assert_eq!(export(), 0);
        fs::remove_dir_all(dir).unwrap();
    }
}
