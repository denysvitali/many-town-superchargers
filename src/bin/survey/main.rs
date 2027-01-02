//! Private OSM and orthophoto review. Never synthesize missing pedestals.
mod aerial;
mod context;
mod hardware;
mod inventory;
mod markings;
mod precision;
mod profile;
mod trace;
use aerial::{SIZE, View, coord};
use serde_json::{Value as V, json};
use sha2::{Digest, Sha256};
use std::{collections::BTreeSet, env, fs, path::Path, process::Command};
use superchargers::scene::{Pose, Template, mapped};

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
fn hash(bytes: impl AsRef<[u8]>) -> String {
    format!("{:x}", Sha256::digest(bytes))
}
const PILOT: [&str; 10] = [
    "node/7782276743", // Ljubljana
    "node/11948521495",
    "node/12117426582",
    "node/4243973705", // South Tyrol
    "way/1171084777",
    "way/1189622938",
    "way/1391101556", // Bavaria
    "way/1499317532",
    "way/1389325631",
    "way/1389327384", // Austria
];
fn read(path: &Path) -> Result<V> {
    Ok(serde_json::from_slice(&fs::read(path)?)?)
}
fn select<'a>(doc: &'a V, query: &str) -> Result<Vec<&'a V>> {
    if doc["license"] != "ODbL-1.0"
        || !doc["attribution"]
            .as_str()
            .unwrap_or("")
            .contains("OpenStreetMap")
    {
        return Err("expected OSM explorer sites.json".into());
    }
    let sites = doc["sites"].as_array().ok_or("missing sites")?;
    let countries: V = serde_json::from_str(include_str!("../../../countries.json"))?;
    let mut selected = vec![];
    let mut seen = BTreeSet::new();
    let terms = if query == "pilot" {
        PILOT.to_vec()
    } else {
        query.split(',').collect()
    };
    for term in terms {
        let mut found = false;
        for s in sites {
            let id = s["id"].as_str().ok_or("missing OSM ID")?;
            if term == "all"
                || term == id
                || s["countryCode"] == term
                || (term == "IE" && s["region"] == "Ireland & Northern Ireland")
                || countries.get(term) == Some(&s["region"])
            {
                found = true;
                if !seen.insert(id) {
                    return Err(format!("duplicate selection {id}").into());
                }
                selected.push(s)
            }
        }
        if !found {
            return Err(format!("no match for {term}").into());
        }
    }
    Ok(selected)
}
fn list(v: &V) -> &[V] {
    v.as_array().map_or(&[], |v| v.as_slice())
}
// A stale review may contain a real conflict. Keep the scene on hold
// until the evidence has been checked against the new map and image.
const DERIVED: &str = "OSM posts, derived headings";
const MESHES: [&str; 2] = ["hoop", "slab"];

/// The map turns every post toward its bay. A V4 reader usually points along
/// the row instead, a quarter turn to the left, with the wide panel to the bay.
fn face_bays(poses: &mut [Pose]) {
    for pose in poses {
        pose.2 = (pose.2 + 270.) % 360.;
    }
}

fn apply_review(
    row: &mut V,
    note: Option<&V>,
    flags: &mut Vec<String>,
    links: &mut Vec<String>,
) -> bool {
    let Some(note) = note else { return false };
    if note["fingerprint"] != row["fingerprint"]
        || note["id"] != row["id"]
        || !note["note"].is_string()
    {
        flags.push("stale review".into());
        return true;
    }
    row["note"] = note["note"].clone();
    for key in [
        "photoHardware",
        "photoFacing",
        "aisleReversals",
        "shadowFacing",
        "replaceCount",
    ] {
        if let Some(photo) = note.get(key) {
            row[key] = photo.clone();
        }
    }
    for url in list(&note["links"]).iter().filter_map(V::as_str) {
        // Evidence also comes from registers, galleries and host pages.
        if url.starts_with("https://") && !links.iter().any(|l| l == url) {
            links.push(url.to_string());
        }
    }
    // A replacement can have the same capacity as the former installation.
    if let Some(reason) = note.get("layoutHold") {
        let reason = reason.as_str().unwrap_or("").trim();
        let reason = if reason.is_empty() {
            "invalid layout hold, recheck the review"
        } else {
            reason
        };
        row["layoutHold"] = json!(reason);
        flags.push(format!("Layout on hold · {reason}"));
    }
    if !note["reported"].is_null() {
        let Some(n) = note["reported"].as_u64().filter(|n| *n > 0) else {
            flags.push("invalid reported count".into());
            return true;
        };
        row["reported"] = json!(n);
        if row["count"] != n {
            flags.push(format!("review reports {n} stalls"));
            return true;
        }
    }
    note.get("layoutHold").is_some()
}
/// A station marker may lie on an access road. Keep it for identity and
/// choose a separate aerial window only after reviewing the parcel. A frame
/// that only names a newer edition of the aerial stays on the marker.
fn frame_centre(site: &V, frame: &V) -> Result<[f64; 2]> {
    let [lat, lon] = coord(&site["at"])?;
    if frame["id"] != site["id"]
        || frame["osmAt"] != site["at"]
        || frame["source"].as_str().is_none_or(|s| s.trim().is_empty())
    {
        return Err("review the aerial frame against this OSM marker".into());
    }
    if frame.get("centre").is_none() && frame["edition"].is_string() {
        return Ok([lat, lon]);
    }
    if !["posts", "bays", "outline"]
        .iter()
        .all(|k| list(&site[*k]).is_empty())
        || list(&frame["centre"]).len() != 2
    {
        return Err("review the aerial frame against this OSM marker".into());
    }
    let [y, x] = coord(&frame["centre"])?;
    if precision::cm([lon, lat], [x, y]) > 30_000. {
        return Err("aerial centre more than 300 m from station".into());
    }
    Ok([y, x])
}

fn inspect(
    site: &V,
    sources: &[V],
    dir: &Path,
    budget: &mut usize,
    models: &[Template; 2],
    audit: Option<&V>,
    state: Option<&str>,
) -> Result<V> {
    let key = hash(site["id"].as_str().unwrap());
    let frame_path = dir.join("frames").join(format!("{key}.json"));
    let frame = frame_path
        .try_exists()?
        .then(|| read(&frame_path))
        .transpose()?;
    let at = match &frame {
        Some(f) => frame_centre(site, f)?,
        None => coord(&site["at"])?,
    };
    let country = site["region"].as_str().ok_or("missing region")?;
    let posts = list(&site["posts"]);
    let bays = list(&site["bays"]);
    let mut count = site["stalls"]
        .as_u64()
        .or_else(|| hardware::listed(audit?))
        .unwrap_or(0) as usize;
    let view = View::fit(
        at,
        posts
            .iter()
            .chain(list(&site["outline"]))
            .chain(bays.iter().flat_map(list)),
    )?;
    let dots = posts
        .iter()
        .map(|p| view.pixel(p))
        .collect::<Result<Vec<_>>>()?;
    let ring = |points: &V| {
        list(points)
            .iter()
            .map(|p| view.pixel(p))
            .collect::<Result<Vec<_>>>()
    };
    let spaces = bays.iter().map(ring).collect::<Result<Vec<_>>>()?;
    let outline = ring(&site["outline"])?;
    let mut flags = Vec::<String>::new();
    if dots
        .iter()
        .chain(spaces.iter().flatten())
        .chain(&outline)
        .flatten()
        .any(|x| !(0.0..SIZE as f64).contains(x))
    {
        flags.push("mapped geometry outside frame".into());
    }
    if !bays.is_empty() && bays.len() != count {
        flags.push("bay count differs".into())
    }
    let mut image = V::Null;
    if let Some(p) = aerial::provider(sources, country, at, state) {
        let record = dir.join("rasters").join(format!("{key}.json"));
        if record.try_exists()? {
            image = view.downloaded(p, dir, site["id"].as_str().unwrap(), &read(&record)?)?;
        } else {
            let wanted = frame.as_ref().and_then(|f| f.get("edition"));
            match aerial::edition(p, wanted).and_then(|p| view.obtain(&p, dir, budget)) {
                Ok(v) => image = v,
                Err(e) => flags.push(format!("{}: {e}", p["provider"])),
            }
        }
    } else {
        flags.push("no configured aerial coverage".into())
    }
    flags.extend(audit.and_then(|row| aerial::predates(&image, &row["opened"])));
    let (lines, parking) = if image["visualOnly"] == true {
        flags.push("visual comparison only · tracing disabled".into());
        (vec![], V::Null)
    } else if let Some(name) = image["file"].as_str() {
        let gray = image::open(dir.join(name))?.into_luma8();
        let ppm = SIZE as f64 / view.metres;
        let seeds = markings::candidates(&gray, ppm);
        let rows = markings::rows::detect(&gray, &seeds, ppm);
        (
            seeds,
            json!({"method":"ridge-rows-v1","status":"unverified parking only",
            "imageSha256":image["sha256"],"rows":rows}),
        )
    } else {
        (vec![], V::Null)
    };
    let (matches, lines): (Vec<_>, Vec<_>) = lines
        .into_iter()
        .partition(|&line| markings::near_edge(line, &spaces, SIZE as f64 / view.metres));
    let mut inputs = json!([site, image["sha256"], view.metres, SIZE]);
    if let Some(frame) = &frame {
        inputs.as_array_mut().unwrap().push(frame.clone());
    }
    let fingerprint = hash(inputs.to_string());
    let mut result = json!({"name":site["name"].as_str().unwrap_or(site["id"].as_str().unwrap()),"id":site["id"],"region":country,
        "count":count,"slug":key,"image":image,"metres":view.metres,"size":SIZE,
        "parkingEvidence":parking,"matches":matches,"lines":lines,"posts":dots,"bays":spaces,"outline":outline,"fingerprint":fingerprint,"at":site["at"]});
    if let Some(frame) = frame {
        if frame.get("centre").is_some() {
            let [lat, lon] = coord(&site["at"])?;
            let distance = precision::cm([lon, lat], [at[1], at[0]]) / 100.;
            flags.push(format!("Aerial centred {distance:.0} m from OSM marker"));
        }
        result["frame"] = frame;
    }
    let id = site["id"].as_str().unwrap();
    let mut links: Vec<_> = sources
        .iter()
        .filter_map(|p| p["topics"][id].as_str())
        .map(String::from)
        .collect();
    let note_path = dir.join("reviews").join(format!("{key}.json"));
    let note = note_path.exists().then(|| read(&note_path)).transpose()?;
    // Mapped bays carry the old count too, so only a full trace may replace them.
    let traced = note.as_ref().is_some_and(|n| n["trace"].is_object());
    let recount = (posts.is_empty() && (bays.is_empty() || traced))
        .then(|| hardware::recount(audit?, note.as_ref()?, &fingerprint))
        .flatten();
    if let Some((n, reason)) = &recount {
        flags.push(format!("OSM count of {count} replaced by {n} · {reason}"));
        count = *n;
        result["count"] = json!(n);
    }
    let conflict = apply_review(&mut result, note.as_ref(), &mut flags, &mut links);
    result["links"] = json!(links);
    let mut mixed = None;
    let mut model = usize::from(site["v4"] == true);
    let mut evidence = json!({"positions":DERIVED,"hardware":"illustrative",
        "osm":site["id"],"attribution":"© OpenStreetMap contributors, ODbL 1.0","review":[]});
    let trace = note.as_ref().map(|n| &n["trace"]).filter(|t| !t.is_null());
    let partial = audit.and_then(|row| hardware::partial_mesh(row, posts.len(), count));
    if partial.is_some() && image["visualOnly"] != true && image["sha256"].is_string() {
        result["canReplaceIncomplete"] = json!(true);
    }
    let replace_partial = partial.is_some_and(|mesh| {
        result["canReplaceIncomplete"] == true
            && result["reported"] == count
            && result["note"]
                .as_str()
                .is_some_and(|s| !s.trim().is_empty())
            && trace.is_some_and(|t| t["replaceIncomplete"] == true && t["model"] == mesh)
    });
    let mut hold = conflict;
    let today = time::OffsetDateTime::now_utc().date();
    let retrace = hardware::retrace_model(site, &result, audit, sources, today);
    if let Some(mesh) = retrace {
        result["canReplaceMapped"] = json!(mesh);
    }
    let dispute = trace.and_then(|t| t.get("replaceMapped"));
    if trace.is_some() && !posts.is_empty() && !replace_partial && dispute.is_none() {
        // Never fall back to the disputed mapped layout when an attempted
        // replacement lacks its confirmation or supporting evidence.
        flags.push("confirm the separate trace before replacing mapped posts".into());
        hold = true;
    }
    if let Some(reason) = dispute
        && !(reason.as_str().is_some_and(|s| !s.trim().is_empty())
            && retrace.is_some_and(|mesh| {
                trace.is_some_and(|t| t["model"] == mesh && t.get("replaceIncomplete").is_none())
            }))
    {
        flags.push("check mapped layout dispute, full aerial and dated hardware review".into());
        hold = true;
    }
    if hardware::closed(site) {
        flags.push("OSM marks site closed".into());
        hold = true;
    } else if let Some(row) = audit {
        if hardware::conflict(row) {
            flags.push(format!("inventory review: {}", row["issues"]));
            hold |= !replace_partial && recount.is_none();
        } else if count == posts.len()
            && let Some((name, mesh)) = hardware::model(row, count)
        {
            model = mesh;
            evidence["hardware"] = json!(format!("Supercharge.info {name}, count matched only"));
            evidence["inventory"] = json!({"source":"Supercharge.info allSites","type":name,
                "feedSha256":row["feedSha256"],"inventoryId":row["candidates"][0],
                "status":"count matched, not photographically verified"});
        }
    }
    if !hold && let Some(photo) = result.get("photoHardware") {
        if let Some(mesh) = hardware::photo_mesh(site, &result, audit, sources, today) {
            model = mesh;
            evidence["photoHardware"] = photo.clone();
            evidence["hardware"] = json!(format!(
                "{} · ground photos published {}",
                photo["type"].as_str().unwrap(),
                photo["published"].as_str().unwrap()
            ));
        } else {
            flags.push("check photo source, date, count, hardware and inventory audit".into());
            hold = true;
        }
    }
    let mut directions = None;
    if !hold && let Some(photo) = result.get("photoFacing") {
        if let Some(bearings) = hardware::photo_bearings(site, &result, audit, sources, today) {
            evidence["photoFacing"] = photo.clone();
            evidence["positions"] =
                json!("OSM posts, estimated headings from photos where specified");
            directions = Some(bearings);
        } else {
            flags.push("check photo bearings, date, count, source and hardware".into());
            hold = true;
        }
    }
    if !hold
        && let Some((key, from)) = [("aisleReversals", "aisle"), ("shadowFacing", "shadows")]
            .into_iter()
            .find(|(key, _)| result.get(key).is_some())
    {
        if let Some(bearings) = hardware::aerial_bearings(site, &result, audit) {
            evidence[key] = result[key].clone();
            evidence["positions"] = json!(format!(
                "OSM posts, hoop headings estimated from {from} in the aerial"
            ));
            evidence["attribution"] = image["attribution"].clone();
            flags.push(format!("hoop headings estimated from {from} · local only"));
            directions = Some(bearings);
        } else {
            flags.push("check aerial headings, post order, count and hoop hardware".into());
            hold = true;
        }
    }
    let poses = if hold {
        flags.push("scene withheld pending review".into());
        None
    } else if !posts.is_empty() && !replace_partial && dispute.is_none() {
        mapped(posts, count)
            .map_err(|_| flags.push("post count or position conflict".into()))
            .ok()
    } else if let Some(t) = trace {
        let layout = (image["visualOnly"] != true && image["sha256"].is_string())
            .then(|| trace::compile(t, count, view.metres / SIZE as f64))
            .flatten();
        if layout.as_ref().is_some_and(|l| {
            audit.is_some_and(|row| !hardware::split_agrees(row, l.models.iter().sum(), count))
        }) {
            flags.push("traced models differ from the inventory split".into());
            None
        } else if let Some(layout) = layout {
            if let Some(reason) = dispute {
                flags.push(format!("Separate trace · {}", reason.as_str().unwrap()));
                evidence["osmLayoutDispute"] = reason.clone();
            } else if replace_partial {
                flags.push(format!(
                    "Separate trace of all {count} posts · {} mapped in OSM",
                    posts.len()
                ));
                evidence["incompleteOsmPosts"] = json!(posts.len());
            }
            if let Some((_, reason)) = &recount {
                evidence["osmCountDispute"] = json!(reason);
            }
            result["trace"] = t.clone();
            flags.push("Approximate aerial trace · local only".into());
            if t["posts"].is_array() {
                flags.push("individual posts only · bay layout unresolved".into());
            }
            model = layout.models[0];
            if layout.models.iter().any(|m| *m != model) {
                evidence["models"] = layout.models.iter().map(|m| MESHES[*m]).collect();
                mixed = Some(layout.models);
            }
            evidence["positions"] = json!("Approximate aerial trace · local only");
            evidence["attribution"] = image["attribution"].clone();
            evidence["paint"] = layout.paint;
            Some(layout.poses)
        } else {
            flags.push("incomplete or invalid aerial trace".into());
            None
        }
    } else {
        flags.push("no mapped posts".into());
        None
    };
    if let Some(mut poses) = poses {
        if let Some(bearings) = directions {
            for (pose, bearing) in poses.iter_mut().zip(bearings) {
                if let Some(angle) = bearing {
                    pose.2 = angle;
                }
            }
        }
        if evidence["positions"] == DERIVED {
            if MESHES[model] == "slab" && site["pairs"].is_null() {
                face_bays(&mut poses);
            }
            flags.push("facing derived from the map · no photo".into());
        }
        evidence["model"] = json!(MESHES[model]);
        let file = format!("scenes/{key}.gltf");
        let scene = match mixed {
            Some(each) => models[0].with(&models[1]).place(&poses, &each, &evidence),
            None => models[model].render(&poses, &evidence),
        };
        fs::write(dir.join(&file), serde_json::to_vec(&scene)?)?;
        result["scene"] = json!(file);
        result["evidence"] = evidence;
    } else if let Some(t) = trace
        && result.get("note").is_some()
    {
        // Keep the original review intact on note-only edits. Unaccepted
        // measurements must never be read as renderable geometry.
        result["pendingTrace"] = t.clone();
    }
    result["flags"] = json!(flags);
    Ok(result)
}
fn coverage(digest: &str, field: &str) -> Result<V> {
    let mut states = json!({});
    for (country, suffix, layer) in [("Germany", "", "VG250_LAN"), ("Italy", "-it", "IT_UTS")] {
        let boundaries = Path::new("out/surveys/coverage").join(format!("{digest}{suffix}.json"));
        if !boundaries.try_exists()? {
            continue;
        }
        let mut coverage = read(&boundaries)?;
        if coverage[field] != digest
            || coverage["distribution"] != "local only"
            || coverage["source"]["regions"] != layer
            || coverage["source"]["coverage"] != country
            || !coverage["states"].is_object()
        {
            return Err("invalid aerial provider coverage index".into());
        }
        states[country] = coverage["states"].take();
    }
    Ok(states)
}

fn main() -> Result<()> {
    let args: Vec<_> = env::args().skip(1).collect();
    let usage = "usage: survey SITES.json BATCH pilot|all|CC,CC|node/ID,way/ID [--fetch N] [--context N] [--hardware-audit FILE] [--require-cm 1..100]\n       survey SITES.json BATCH all --hardware-only allSites.json [--conversions FILE]\n       survey SITES.json BATCH all|ID,ID --inventory-images allSites.json --hardware-audit FILE [--fetch N]";
    if args.len() < 3 || (args.len() - 3) % 2 != 0 {
        return Err(usage.into());
    }
    let mut inventory = None;
    let mut images = None;
    let mut audit = None;
    let mut history = None;
    let mut fetch = None;
    let mut neighbourhood = None;
    let mut strict = None;
    for pair in args[3..].as_chunks::<2>().0 {
        match pair[0].as_str() {
            "--hardware-only" if args[2] == "all" && inventory.is_none() => {
                inventory = Some(Path::new(&pair[1]))
            }
            "--hardware-audit" if audit.is_none() => audit = Some(Path::new(&pair[1])),
            "--inventory-images" if images.is_none() => images = Some(Path::new(&pair[1])),
            "--conversions" if history.is_none() => history = Some(Path::new(&pair[1])),
            "--fetch" if fetch.is_none() => fetch = Some(pair[1].parse()?),
            "--context" if neighbourhood.is_none() => {
                neighbourhood = Some(pair[1].parse::<usize>()?)
            }
            "--require-cm" if strict.is_none() => {
                let n = pair[1].parse::<u32>()?;
                if !(1..=100).contains(&n) {
                    return Err(usage.into());
                }
                strict = Some(n);
            }
            _ => return Err(usage.into()),
        }
    }
    let mut remaining = neighbourhood.unwrap_or(0);
    if remaining > 10 {
        return Err("use a small neighbourhood batch (up to 10)".into());
    }
    let mut budget = fetch.unwrap_or(0);
    let batch = &args[1];
    if batch.is_empty()
        || !batch
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b == b'-')
    {
        return Err("invalid batch name".into());
    }
    let dir = Path::new("out/surveys").join(batch);
    if let Some(feed) = images {
        if inventory.is_some() || history.is_some() || neighbourhood.is_some() || strict.is_some() {
            return Err(usage.into());
        }
        let report = hardware::report(audit.ok_or(usage)?, &fs::read(&args[0])?)?;
        return inventory::review(feed, &dir, &args[2], &report, &mut budget);
    }
    if let Some(feed) = inventory {
        if audit.is_some() || fetch.is_some() || neighbourhood.is_some() || strict.is_some() {
            return Err(usage.into());
        }
        return hardware::run(Path::new(&args[0]), feed, &dir, history);
    }
    if history.is_some() {
        return Err(usage.into());
    }
    // Invalidate the previous qualified export even on a failed rebuild.
    for file in ["qualified.geojson", "precision.json"] {
        let path = dir.join(file);
        if path.try_exists()? {
            fs::remove_file(path)?;
        }
    }
    let raw = fs::read(&args[0])?;
    let map_hash = hash(&raw);
    let states = coverage(&map_hash, "mapSha256")?;
    let doc: V = serde_json::from_slice(&raw)?;
    let audit = audit.map(|path| hardware::index(path, &raw)).transpose()?;
    let selection = select(&doc, &args[2])?;
    let sources: Vec<V> = serde_json::from_str(include_str!("../../../sources.json"))?;
    for sub in [
        "scenes", "images", "reviews", "checks", "forms", "osm", "frames",
    ] {
        fs::create_dir_all(dir.join(sub))?
    }
    let scenes = dir.join("scenes");
    if !Command::new("python3")
        .args(["scripts/chargers.py", "--output"])
        .arg(&scenes)
        .status()?
        .success()
    {
        return Err("could not build post meshes".into());
    }
    let models = [
        Template::load(&scenes, "hoop")?,
        Template::load(&scenes, "slab")?,
    ];
    // Clear only the generated per-site outputs, including previously
    // accepted sites now withheld due to a conflicting review.
    for entry in fs::read_dir(&scenes)? {
        let path = entry?.path();
        if path.extension().is_some_and(|e| e == "gltf")
            && path
                .file_stem()
                .and_then(|s| s.to_str())
                .is_some_and(|s| s.len() == 64 && s.bytes().all(|c| c.is_ascii_hexdigit()))
        {
            fs::remove_file(path)?;
        }
    }
    let mut rows = vec![];
    for site in selection {
        let row = audit
            .as_ref()
            .map(|rows| {
                rows.get(site["id"].as_str().unwrap())
                    .ok_or("incomplete hardware audit")
            })
            .transpose()?;
        let state =
            states[site["region"].as_str().unwrap_or("")][site["id"].as_str().unwrap()].as_str();
        let mut item = inspect(site, &sources, &dir, &mut budget, &models, row, state)?;
        context::add(&mut item, &dir, &mut remaining, &sources)?;
        eprintln!(
            "{} {} · {} posts · {} · {}",
            site["region"],
            item["name"],
            list(&item["posts"]).len(),
            if item["image"].is_null() {
                "no image"
            } else {
                "aerial"
            },
            item["flags"]
        );
        rows.push(item)
    }
    let index = json!({"version":1,"source":"OSM survey","distribution":"local only","mapSha256":map_hash,"attribution":doc["attribution"],"updated":doc["updated"],"sites":rows});
    fs::write(dir.join("index.json"), serde_json::to_vec_pretty(&index)?)?;
    let viewer = dir.join("review.html");
    if viewer.exists() {
        fs::remove_file(viewer)?;
    }
    if rows.iter().any(|r| r["scene"].is_string())
        && !Command::new("node")
            .arg("studio/findus.mjs")
            .arg(&dir)
            .status()?
            .success()
    {
        return Err("viewer build failed, run npm ci --prefix studio".into());
    }
    let data = index.to_string().replace('<', "\\u003c");
    fs::write(
        dir.join("index.html"),
        include_str!("../../../studio/survey.html").replace("__DATA__", &data),
    )?;
    println!(
        "{} sites · {} aerials · {} scenes · {}",
        rows.len(),
        rows.iter().filter(|s| !s["image"].is_null()).count(),
        rows.iter().filter(|s| s["scene"].is_string()).count(),
        dir.display()
    );
    let passed = precision::run(&rows, &dir, strict.unwrap_or(25))?;
    if strict.is_some() && passed != rows.len() {
        return Err("precision requirement unmet. See precision.json".into());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn unreviewed_v4_panels_face_the_bay() {
        let mut poses = [Pose(1., 2., 30.), Pose(0., 0., 90.)];
        face_bays(&mut poses);
        assert_eq!(
            poses.map(|p| (p.0, p.1, p.2)),
            [(1., 2., 300.), (0., 0., 0.)]
        );
    }

    #[test]
    fn aerial_frame_keeps_marker_and_reprojects_measurements() {
        let mut site = json!({"id":"node/1","at":[45., 5.]});
        let frame =
            json!({"id":"node/1","osmAt":site["at"],"centre":[45.001,5.],"source":"Parcel review"});
        let centre = frame_centre(&site, &frame).unwrap();
        site["frame"] = frame.clone();
        let view = View::new(View::centre(&site).unwrap(), 120.);
        assert_eq!(centre, [45.001, 5.]);
        assert!(view.pixel(&site["at"]).unwrap()[1] > SIZE as f64);
        let p = view.lon_lat([SIZE as f64 / 2.; 2]);
        assert!(precision::cm(p, [5., 45.001]) < 0.001);
        for (key, value) in [
            ("id", json!("node/2")),
            ("osmAt", json!([45.0001, 5.])),
            ("centre", json!([45.1, 5.])),
            ("centre", json!([45., 5., 0])),
            ("source", json!(" ")),
        ] {
            let mut changed = frame.clone();
            changed[key] = value;
            assert!(frame_centre(&site, &changed).is_err());
        }
        site["posts"] = json!([[45., 5., 90]]);
        assert!(frame_centre(&site, &frame).is_err());
        // A newer edition keeps the view on the marker, mapped posts included.
        let mut newer = frame.clone();
        newer.as_object_mut().unwrap().remove("centre");
        assert!(frame_centre(&site, &newer).is_err());
        newer["edition"] = json!("2026");
        assert_eq!(frame_centre(&site, &newer).unwrap(), [45., 5.]);
        site["frame"] = newer;
        assert_eq!(View::centre(&site).unwrap(), [45., 5.]);
    }

    #[test]
    fn reviews_cannot_override_geometry_or_inject_links() {
        let mut row = json!({"id":"node/1","fingerprint":"a","count":2});
        let mut note = json!({"id":"node/1","fingerprint":"b","reported":3,"note":"pending","links":["javascript:void(0)","http://a.example/","https://tff-forum.de/t/a/1","https://b.example/2"]});
        let mut flags = vec![];
        let mut links = vec![];
        assert!(apply_review(&mut row, Some(&note), &mut flags, &mut links));
        assert!(row["note"].is_null());
        note["fingerprint"] = json!("a");
        assert!(apply_review(&mut row, Some(&note), &mut flags, &mut links));
        assert_eq!(row["count"], 2);
        assert_eq!(links, ["https://tff-forum.de/t/a/1", "https://b.example/2"]);
        note["reported"] = json!(2);
        assert!(!apply_review(&mut row, Some(&note), &mut flags, &mut links));
        note["layoutHold"] = json!("Rebuilt after acquisition");
        assert!(apply_review(&mut row, Some(&note), &mut flags, &mut links));
        assert_eq!(row["layoutHold"], "Rebuilt after acquisition");
        note["layoutHold"] = json!(false);
        assert!(apply_review(&mut row, Some(&note), &mut flags, &mut links));
        assert!(row["layoutHold"].as_str().unwrap().contains("invalid"));
    }
    #[test]
    fn ordered_subset_requires_attribution_and_unique_ids() {
        let mut doc = json!({"license":"ODbL-1.0","attribution":"OpenStreetMap contributors",
            "sites":[{"id":"node/1","region":"Italy"},{"id":"way/2","region":"Germany"}]});
        assert_eq!(select(&doc, "DE,IT").unwrap()[0]["id"], "way/2");
        assert!(select(&doc, "node/1,IT").is_err());
        assert!(select(&doc, "DE,missing").is_err());
        doc["attribution"] = V::Null;
        assert!(select(&doc, "all").is_err());
    }
}
