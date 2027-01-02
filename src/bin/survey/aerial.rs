//! Square Web Mercator views. All pixel coordinates use the upper left edge as zero.
use super::{Result, V, hash};
use image::{ImageFormat, RgbImage, codecs::jpeg::JpegEncoder};
use std::{borrow::Cow, f64::consts::PI, fs, path::Path, process::Command, time::Duration};

pub const SIZE: u32 = 960;
const FRESH: Duration = Duration::from_secs(7 * 86400);
const R: f64 = 6378137.;
const WORLD: f64 = 2. * PI * R;

pub fn coord(p: &V) -> Result<[f64; 2]> {
    let lat = p[0]
        .as_f64()
        .filter(|x| x.abs() <= 85.)
        .ok_or("invalid latitude")?;
    let lon = p[1]
        .as_f64()
        .filter(|x| x.abs() <= 180.)
        .ok_or("invalid longitude")?;
    Ok([lat, lon])
}
fn project([lat, lon]: [f64; 2]) -> [f64; 2] {
    [R * lon.to_radians(), R * lat.to_radians().tan().asinh()]
}
pub struct View {
    left: f64,
    top: f64,
    step: f64,
    pub metres: f64,
}
impl View {
    pub fn centre(row: &V) -> Result<[f64; 2]> {
        match row.get("frame").and_then(|frame| frame.get("centre")) {
            Some(centre) => coord(centre),
            None => coord(&row["at"]),
        }
    }

    pub fn new(at: [f64; 2], metres: f64) -> Self {
        let [x, y] = project(at);
        let d = metres / 2. / at[0].to_radians().cos();
        Self {
            left: x - d,
            top: y + d,
            step: 2. * d / SIZE as f64,
            metres,
        }
    }
    /// Keep existing surveys at their original scale unless a mapped feature
    /// would be clipped. Bound the imagery request even for bad geometry.
    pub fn fit<'a>(at: [f64; 2], points: impl Iterator<Item = &'a V>) -> Result<Self> {
        let base = Self::new(at, 120.);
        let mut radius: f64 = 0.;
        for point in points {
            for x in base.pixel(point)? {
                radius = radius.max((x / SIZE as f64 - 0.5).abs() * base.metres);
            }
        }
        if radius < base.metres / 2. {
            return Ok(base);
        }
        // Five metres beyond the farthest edge, rounded up to a ten metre span.
        let extent = ((radius + 5.) / 5.).ceil() * 10.;
        Ok(Self::new(at, extent.min(300.)))
    }

    pub fn pixel(&self, point: &V) -> Result<[f64; 2]> {
        let [x, y] = project(coord(point)?);
        Ok([(x - self.left) / self.step, (self.top - y) / self.step])
    }
    /// Return WGS84 coordinates in GeoJSON order.
    pub fn lon_lat(&self, [u, v]: [f64; 2]) -> [f64; 2] {
        [
            ((self.left + u * self.step) / R).to_degrees(),
            ((self.top - v * self.step) / R).sinh().atan().to_degrees(),
        ]
    }
    fn requests(&self, p: &V) -> Vec<(String, Option<(i32, i32)>)> {
        let base = p["url"].as_str().unwrap();
        let span = self.step * SIZE as f64;
        let bbox = format!(
            "{:.3},{:.3},{:.3},{:.3}",
            self.left,
            self.top - span,
            self.left + span,
            self.top
        );
        let s = &p["survey"];
        let url = match s["kind"].as_str().unwrap() {
            "export" => format!(
                "{base}/export?bbox={bbox}&bboxSR=3857&imageSR=3857&size={SIZE},{SIZE}&format=jpg&f=image"
            ),
            "wms" => {
                let modern = s["version"] == "1.3.0";
                let (version, parameter) = if modern {
                    ("1.3.0", "CRS")
                } else {
                    ("1.1.1", "SRS")
                };
                let crs = s["crs"].as_str().unwrap_or("EPSG:3857");
                // WMS 1.3.0 honours EPSG latitude-first ordering for 4326.
                // Web Mercator uses easting, northing in both versions.
                let bbox = if crs == "EPSG:4326" {
                    let [west, north] = self.lon_lat([0., 0.]);
                    let [east, south] = self.lon_lat([SIZE as f64; 2]);
                    if modern {
                        format!("{south:.10},{west:.10},{north:.10},{east:.10}")
                    } else {
                        format!("{west:.10},{south:.10},{east:.10},{north:.10}")
                    }
                } else {
                    bbox
                };
                format!(
                    "{base}?SERVICE=WMS&VERSION={version}&REQUEST=GetMap&LAYERS={}&STYLES=&{parameter}={crs}&BBOX={bbox}&WIDTH={SIZE}&HEIGHT={SIZE}&FORMAT=image/jpeg",
                    s["layer"].as_str().unwrap()
                )
            }
            "wmts" => {
                let suffix = s["tileSuffix"].as_str().unwrap_or(".jpeg");
                let zoom = zoom(p);
                let (u, v, scale) = self.tile(zoom);
                let mut urls = vec![];
                for j in v.floor() as i32..=(v + scale * SIZE as f64).floor() as i32 {
                    for i in u.floor() as i32..=(u + scale * SIZE as f64).floor() as i32 {
                        urls.push((format!("{base}/{zoom}/{j}/{i}{suffix}"), Some((i, j))));
                    }
                }
                return urls;
            }
            _ => unreachable!(),
        };
        vec![(url, None)]
    }
    // Resample geographic pixel centres onto the survey's Web Mercator
    // grid. Longitude is linear in both grids, only the row index differs.
    fn geographic_row(&self, y: u32) -> f64 {
        let north = self.lon_lat([0., 0.])[1];
        let south = self.lon_lat([0., SIZE as f64])[1];
        let latitude = self.lon_lat([0., y as f64 + 0.5])[1];
        ((north - latitude) * SIZE as f64 / (north - south) - 0.5).clamp(0., (SIZE - 1) as f64)
    }
    fn reproject(&self, source: &RgbImage) -> RgbImage {
        let mut image = RgbImage::new(SIZE, SIZE);
        for (y, row) in image.rows_mut().enumerate() {
            let v = self.geographic_row(y as u32);
            let i = v.floor() as u32;
            let j = (i + 1).min(SIZE - 1);
            for (x, pixel) in row.enumerate() {
                let a = source.get_pixel(x as u32, i);
                let b = source.get_pixel(x as u32, j);
                for k in 0..3 {
                    pixel[k] = (f64::from(a[k]) * (1. - v.fract()) + f64::from(b[k]) * v.fract())
                        .round() as u8;
                }
            }
        }
        image
    }
    fn tile(&self, zoom: u32) -> (f64, f64, f64) {
        let f = f64::from(1 << zoom) / WORLD;
        (
            (self.left + WORLD / 2.) * f,
            (WORLD / 2. - self.top) * f,
            self.step * f,
        )
    }
    /// Use the registered file download service for dated SWISSIMAGE crops.
    /// A stale or damaged crop must not trigger a replacement WMS request.
    pub fn downloaded(&self, p: &V, dir: &Path, id: &str, record: &V) -> Result<V> {
        const COLLECTION: &str = "ch.swisstopo.swissimage-dop10";
        let download = &p["download"];
        if download["collection"] != COLLECTION
            || record["collection"] != COLLECTION
            || record["id"] != id
            || record["size"] != SIZE
            || record["metres"].as_f64() != Some(self.metres)
            || self
                .pixel(&record["centre"])?
                .iter()
                .any(|x| (x - SIZE as f64 / 2.).abs() > 1e-5)
        {
            return Err("dated raster does not match the survey frame".into());
        }
        let year = record["year"]
            .as_u64()
            .filter(|y| (2017..=time::OffsetDateTime::now_utc().year() as u64).contains(y))
            .ok_or("missing acquisition year")?;
        let tiles = super::list(&record["tiles"]);
        if !(1..=4).contains(&tiles.len()) {
            return Err("invalid number of raster tiles".into());
        }
        let base = download["assets"]
            .as_str()
            .ok_or("missing download service")?;
        let mut urls = vec![];
        for tile in tiles {
            let code = tile
                .as_str()
                .filter(|s| {
                    s.len() == 9
                        && s.bytes().enumerate().all(|(i, b)| {
                            if i == 4 {
                                b == b'-'
                            } else {
                                b.is_ascii_digit()
                            }
                        })
                })
                .ok_or("invalid raster tile identifier")?;
            let item = format!("swissimage-dop10_{year}_{code}");
            let url = format!("{base}{COLLECTION}/{item}/{item}_0.1_2056.tif");
            if urls.contains(&url) {
                return Err("duplicate raster tile".into());
            }
            urls.push(url);
        }
        let sha = record["sha256"]
            .as_str()
            .filter(|s| s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit()))
            .ok_or("invalid raster checksum")?;
        let name = format!("images/{sha}.jpg");
        let bytes = fs::read(dir.join(&name))?;
        if hash(&bytes) != sha {
            return Err("dated raster has changed".into());
        }
        decode(&bytes, SIZE)?;
        Ok(serde_json::json!({"file":name, "sha256":sha,"urls":urls,
            "provider":p["provider"], "attribution":p["attribution"],"date":year.to_string()}))
    }
    pub fn obtain(&self, p: &V, dir: &Path, budget: &mut usize) -> Result<V> {
        if let Some(crs) = p["survey"].get("crs")
            && (p["survey"]["kind"] != "wms" || !(crs == "EPSG:4326" || crs == "EPSG:3857"))
        {
            return Err("unsupported aerial projection".into());
        }
        let requests = self.requests(p);
        let urls: Vec<_> = requests.iter().map(|r| &r.0).collect();
        let key = hash(format!(
            "v1:{}:{}:{}:{urls:?}",
            self.left, self.top, self.step
        ));
        let name = format!("images/{key}.jpg");
        let file = dir.join(&name);
        let bytes = if file.exists() {
            let bytes = fs::read(&file)?;
            decode(&bytes, SIZE)?;
            bytes
        } else {
            if *budget == 0 {
                return Err("aerial not cached".into());
            }
            *budget -= 1;
            let (u, v, k) = self.tile(zoom(p));
            let mut raster = RgbImage::new(SIZE, SIZE);
            for (url, tile) in &requests {
                let body = download(url, budget)?;
                if let Some((i, j)) = tile {
                    let t = decode(&body, 256)?;
                    for (x, y, pixel) in raster.enumerate_pixels_mut() {
                        let a = ((u - *i as f64 + (x as f64 + 0.5) * k) * 256.).floor() as i32;
                        let b = ((v - *j as f64 + (y as f64 + 0.5) * k) * 256.).floor() as i32;
                        if (0..256).contains(&a) && (0..256).contains(&b) {
                            *pixel = *t.get_pixel(a as u32, b as u32)
                        }
                    }
                } else {
                    raster = decode(&body, SIZE)?;
                    if p["survey"]["crs"] == "EPSG:4326" {
                        raster = self.reproject(&raster)
                    }
                }
            }
            let mut bytes = vec![];
            JpegEncoder::new_with_quality(&mut bytes, 95).encode_image(&raster)?;
            let tmp = file.with_extension("part");
            fs::write(&tmp, &bytes)?;
            fs::rename(tmp, &file)?;
            bytes
        };
        let sha = hash(bytes);
        let mut image = serde_json::json!({"file":name,"sha256":sha,"urls":urls,
            "provider":p["provider"],"attribution":p["attribution"],"date":p["frequency"]});
        if p["survey"]["visualOnly"] == true {
            image["visualOnly"] = V::Bool(true);
        }
        match self.captured(p, &file, &sha, budget) {
            Ok(Some(date)) => image["date"] = V::String(date),
            Ok(None) => {}
            Err(e) => eprintln!("{}: capture date unavailable: {e}", p["provider"]),
        }
        Ok(image)
    }
    /// Ask a rolling mosaic when it flew the centre of the frame. The answer
    /// describes today's mosaic, so an older cached frame stays undated.
    fn captured(
        &self,
        p: &V,
        file: &Path,
        sha: &str,
        budget: &mut usize,
    ) -> Result<Option<String>> {
        let query = &p["survey"]["captured"];
        if query.is_null() {
            return Ok(None);
        }
        let record = file.with_extension("json");
        if record.try_exists()? {
            let saved: V = serde_json::from_slice(&fs::read(&record)?)?;
            // A refreshed frame must not inherit the date of the old one.
            if saved["sha256"] == sha {
                return Ok(Some(
                    period(&saved["date"]).ok_or("invalid saved date")?.into(),
                ));
            }
        }
        let age = fs::metadata(file)?
            .modified()?
            .elapsed()
            .unwrap_or_default();
        if *budget == 0 || age > FRESH {
            return Ok(None);
        }
        *budget -= 1;
        let url = self.date_request(query)?;
        let answer = download(&url, budget)?;
        let date = if let Some(field) = query["field"].as_str() {
            listed(&String::from_utf8_lossy(&answer), field)
        } else {
            let answer: V = serde_json::from_slice(&answer)?;
            query["pointer"]
                .as_str()
                .and_then(|path| answer.pointer(path))
                .and_then(period)
                .map(String::from)
        };
        let date = date.ok_or("no date in the answer")?;
        fs::write(
            record,
            serde_json::json!({"date":date,"sha256":sha,"url":url}).to_string(),
        )?;
        Ok(Some(date))
    }
    fn date_request(&self, query: &V) -> Result<String> {
        let [lon, lat] = self.lon_lat([SIZE as f64 / 2.; 2]);
        let span = self.step * SIZE as f64;
        let (left, top) = (self.left, self.top);
        let bbox = format!("{left:.3},{:.3},{:.3},{top:.3}", top - span, left + span);
        Ok(query["url"]
            .as_str()
            .ok_or("missing date service")?
            .replace("{lon}", &format!("{lon:.7}"))
            .replace("{lat}", &format!("{lat:.7}"))
            .replace("{bbox}", &bbox))
    }
}
/// Swap the rolling mosaic for a dated edition when a frame asks for one.
/// Partial editions stay opt-in, so a new one never invalidates old reviews.
pub fn edition<'a>(p: &'a V, wanted: Option<&V>) -> Result<Cow<'a, V>> {
    let Some(wanted) = wanted else {
        return Ok(Cow::Borrowed(p));
    };
    let edition = wanted
        .as_str()
        .and_then(|name| p["survey"]["editions"].get(name))
        .ok_or("unregistered aerial edition")?;
    let mut dated = p.clone();
    dated["survey"]["layer"] = edition["layer"].clone();
    dated["survey"]["captured"] = edition["captured"].clone();
    for (key, value) in [
        ("url", &edition["url"]),
        ("attribution", &edition["attribution"]),
        ("frequency", &edition["date"]),
    ] {
        if value.is_string() {
            dated[key] = value.clone();
        }
    }
    Ok(Cow::Owned(dated))
}
/// Tile level of a WMTS source. Most stop at 18, about 0.4 m in Europe.
fn zoom(p: &V) -> u32 {
    let level = p["survey"]["zoom"].as_u64().unwrap_or(18);
    assert!((18..=20).contains(&level), "unsupported tile level");
    level as u32
}
/// A year, month or day in ISO form, as UTC where it says so. Descriptions
/// such as "rolling" fail.
fn period(date: &V) -> Option<&str> {
    let date = date.as_str()?;
    let date = date.strip_suffix('Z').unwrap_or(date);
    let digits = date.bytes().enumerate().all(|(i, b)| match i {
        4 | 7 => b == b'-',
        _ => b.is_ascii_digit(),
    });
    (digits && matches!(date.len(), 4 | 7 | 10)).then_some(date)
}
/// Read the date beside `field` in a text or HTML answer. Two flights under one
/// point leave the frame undated.
fn listed(answer: &str, field: &str) -> Option<String> {
    let text = if answer.contains("</tr>") {
        let rows = answer.replace(['\r', '\n'], " ").replace("</tr>", "\n");
        let mut tag = false;
        rows.chars()
            .filter_map(|c| match c {
                '<' => {
                    tag = true;
                    Some(' ')
                }
                '>' => {
                    tag = false;
                    None
                }
                _ => (!tag).then_some(c),
            })
            .collect()
    } else {
        answer.replace("$#$", "\n")
    };
    let mut values = text.split(['\n', '|']).filter_map(|entry| {
        let rest = entry.trim().strip_prefix(field)?;
        (!rest.starts_with(char::is_alphanumeric))
            .then(|| rest.trim_matches(|c: char| c.is_whitespace() || "=:'".contains(c)))
    });
    let value = values.next()?;
    if values.any(|other| other != value) {
        return None;
    }
    period(&V::String(iso(value))).map(String::from)
}
/// German services put the day first, drop the separators or list two days of
/// one season. Of those only the year is certain.
fn iso(value: &str) -> String {
    if let Some((_, last)) = value.split_once(" + ") {
        return last.rsplit('.').next().unwrap_or_default().into();
    }
    let parts: Vec<_> = value.split(['.', '-']).collect();
    match parts[..] {
        [day, month, year] if year.len() == 4 => format!("{year}-{month:0>2}-{day:0>2}"),
        [date] if date.len() == 8 && date.is_ascii() => {
            format!("{}-{}-{}", &date[..4], &date[4..6], &date[6..])
        }
        _ => value.into(),
    }
}
/// Flag a frame flown before the station opened. A flight in the opening
/// month or year is undecided, and construction can precede the opening.
pub fn predates(image: &V, opened: &V) -> Option<String> {
    let (flown, opened) = (period(&image["date"])?, period(opened)?);
    let n = flown.len().min(opened.len());
    (flown[..n] < opened[..n]).then(|| format!("aerial from {flown} predates the {opened} opening"))
}
fn download(url: &str, budget: &mut usize) -> Result<Vec<u8>> {
    let r = Command::new("curl")
        .args([
            "-fsS",
            "--proto",
            "=https",
            "--max-time",
            "30",
            "--max-filesize",
            "8000000",
            "-A",
            "local-map-review/1.0",
            url,
        ])
        .output()?;
    if !r.status.success() {
        let message = String::from_utf8_lossy(&r.stderr);
        if message.contains("429") || message.contains("403") {
            *budget = 0;
        }
        return Err(message.trim().to_string().into());
    }
    Ok(r.stdout)
}
fn decode(bytes: &[u8], size: u32) -> Result<RgbImage> {
    // Some municipal WMS servers return PNG even for image/jpeg. Reject
    // transparent gaps before compositing or caching any aerial tile.
    let format = image::guess_format(bytes)?;
    if !matches!(format, ImageFormat::Jpeg | ImageFormat::Png) {
        return Err("unsupported aerial image type".into());
    }
    let reader = image::ImageReader::with_format(std::io::Cursor::new(bytes), format);
    if reader.into_dimensions()? != (size, size) {
        return Err("unexpected raster size".into());
    }
    let source = image::load_from_memory_with_format(bytes, format)?;
    if source.color().has_alpha() && source.to_rgba8().pixels().any(|p| p[3] != 255) {
        return Err("incomplete aerial coverage".into());
    }
    let img = source.into_rgb8();
    if img.pixels().all(|p| p == img.get_pixel(0, 0)) {
        return Err("blank raster".into());
    }
    Ok(img)
}
pub fn provider<'a>(
    sources: &'a [V],
    country: &str,
    [y, x]: [f64; 2],
    state: Option<&str>,
) -> Option<&'a V> {
    sources.iter().find(|p| {
        let s = &p["survey"];
        if s["country"] != country {
            return false;
        }
        if let Some(state) = state {
            return super::list(&s["states"]).iter().any(|v| v == state);
        }
        // A region-only service must never spill across its bounding box
        // when the administrative index is unavailable or out of date.
        if s["bounds"].is_null() {
            return false;
        }
        let b = &s["bounds"];
        b[0].as_f64().unwrap() <= x
            && b[1].as_f64().unwrap() <= y
            && b[2].as_f64().unwrap() >= x
            && b[3].as_f64().unwrap() >= y
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn dated_crop_is_bound_to_the_station_frame_and_checked_image() {
        let view = View::new([47., 8.], 120.);
        let collection = "ch.swisstopo.swissimage-dop10";
        let provider = json!({"download":{"collection":collection,"assets":"https://example.org/"},
                              "attribution":"Source A"});
        let dir = std::env::temp_dir().join(format!("survey-crop-{}", std::process::id()));
        fs::create_dir_all(dir.join("images")).unwrap();
        let mut pixels = RgbImage::new(SIZE, SIZE);
        pixels.put_pixel(100, 100, image::Rgb([255, 0, 0]));
        let mut bytes = vec![];
        JpegEncoder::new_with_quality(&mut bytes, 95)
            .encode_image(&pixels)
            .unwrap();
        let sha = hash(&bytes);
        let path = dir.join(format!("images/{sha}.jpg"));
        fs::write(&path, bytes).unwrap();
        let meta = json!({"collection":collection,"centre":[47,8],"size":SIZE,"metres":120,
                          "id":"way/1","year":2024,"tiles":["2600-1200"],"sha256":sha});
        let load = |record: &V| view.downloaded(&provider, &dir, "way/1", record);
        let raster = load(&meta).unwrap();
        assert_eq!(raster["attribution"], "Source A");
        assert_eq!(raster["date"], "2024");
        assert_eq!(
            raster["urls"][0],
            "https://example.org/ch.swisstopo.swissimage-dop10/swissimage-dop10_2024_2600-1200/swissimage-dop10_2024_2600-1200_0.1_2056.tif"
        );
        for (key, value) in [
            ("centre", json!([47.0001, 8])),
            ("size", json!(480)),
            ("metres", json!(130)),
            ("year", json!(1900)),
            ("id", json!("node/1")),
            ("collection", json!("other")),
            ("tiles", json!(["2600-1200", "2600-1200"])),
            ("tiles", json!(["../file"])),
            ("sha256", json!("../bad")),
        ] {
            let mut changed = meta.clone();
            changed[key] = value;
            assert!(load(&changed).is_err(), "{key}");
        }
        fs::write(path, b"changed").unwrap();
        assert!(load(&meta).is_err());
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn capture_dates_belong_to_fresh_frames() {
        let view = View::new([40., -3.], 120.);
        let dir = std::env::temp_dir().join(format!("survey-date-{}", std::process::id()));
        fs::create_dir_all(&dir).unwrap();
        let file = dir.join("a.jpg");
        fs::write(&file, b"frame").unwrap();
        let p = json!({"survey":{"captured":{"pointer":"/date",
            "url":"https://example.org/?at={lon},{lat}&box={bbox}"}}});
        let url = view.date_request(&p["survey"]["captured"]).unwrap();
        assert!(url.starts_with("https://example.org/?at=-3.0000000,40.0000000&box=-3340"));
        // No budget, an old frame or a provider without dates never asks.
        assert_eq!(view.captured(&p, &file, "a", &mut 0).unwrap(), None);
        let old = std::time::SystemTime::now() - 2 * FRESH;
        fs::File::options()
            .write(true)
            .open(&file)
            .unwrap()
            .set_modified(old)
            .unwrap();
        let mut budget = 1;
        assert_eq!(view.captured(&p, &file, "a", &mut budget).unwrap(), None);
        assert_eq!(
            view.captured(&json!({}), &file, "a", &mut budget).unwrap(),
            None
        );
        assert_eq!(budget, 1);
        fs::write(dir.join("a.json"), r#"{"date":"2024-06","sha256":"a"}"#).unwrap();
        assert_eq!(
            view.captured(&p, &file, "a", &mut 0).unwrap().unwrap(),
            "2024-06"
        );
        assert_eq!(view.captured(&p, &file, "b", &mut 0).unwrap(), None);
        fs::write(dir.join("a.json"), r#"{"date":"rolling","sha256":"a"}"#).unwrap();
        assert!(view.captured(&p, &file, "a", &mut 0).is_err());
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn only_a_certain_earlier_flight_predates_the_opening() {
        let check = |date: &str, opened: V| predates(&json!({ "date": date }), &opened).is_some();
        assert!(check("2024", json!("2025-01-02")));
        assert!(check("2024-05", json!("2024-06-01")));
        assert!(!check("2024-06", json!("2024-06-30")));
        assert!(!check("2024", json!("2024-12-31")));
        assert!(!check("2025", json!("2024-12-31")));
        assert!(!check("rolling", json!("2024-12-31")));
        assert!(!check("2024", V::Null));
    }

    #[test]
    fn north_up_and_wms_axis_order() {
        let view = View::new([0., 0.], 120.);
        assert_eq!(view.pixel(&json!([0, 0])).unwrap(), [480., 480.]);
        let [x, y] = view.pixel(&json!([0.0001, 0.0001])).unwrap();
        assert!(x > 480. && y < 480.);
        let round_trip = View::new([45., 10.], 120.);
        let p = round_trip.pixel(&json!([45.00001, 10.00002])).unwrap();
        let [lon, lat] = round_trip.lon_lat(p);
        assert!((lon - 10.00002).abs() < 1e-10 && (lat - 45.00001).abs() < 1e-10);
        let p = json!({"url":"https://example.org","survey":{"layer":"a","kind":"wms"}});
        assert!(
            view.requests(&p)[0]
                .0
                .contains("BBOX=-60.000,-60.000,60.000,60.000")
        );
        let legacy = &view.requests(&p)[0].0;
        assert!(legacy.contains("VERSION=1.1.1") && legacy.contains("&SRS=EPSG:3857"));
        let mut modern = p;
        modern["survey"]["version"] = json!("1.3.0");
        assert_eq!(
            view.requests(&modern)[0].0,
            legacy.replace("1.1.1", "1.3.0").replace("&SRS=", "&CRS=")
        );
        assert!(coord(&json!([86, 10])).is_err());
    }

    #[test]
    fn geographic_wms_bounds_and_pixel_centres() {
        let view = View::new([45., 16.], 120.);
        let mut p = json!({"url":"https://example.org",
            "survey":{"layer":"a","kind":"wms","crs":"EPSG:4326"}});
        let bounds = |source: &V| {
            let url = &view.requests(source)[0].0;
            url.split("BBOX=")
                .nth(1)
                .unwrap()
                .split('&')
                .next()
                .unwrap()
                .split(',')
                .map(|s| s.parse::<f64>().unwrap())
                .collect::<Vec<_>>()
        };
        let b = bounds(&p);
        assert!(b[0] < 16. && b[2] > 16. && b[1] < 45. && b[3] > 45.);
        p["survey"]["version"] = json!("1.3.0");
        assert_eq!(bounds(&p), [b[1], b[0], b[3], b[2]]);
        for y in [0, 20, 480, 910, SIZE - 1] {
            let v = view.geographic_row(y);
            let lat = b[3] - (v + 0.5) * (b[3] - b[1]) / SIZE as f64;
            let pixel = view.pixel(&json!([lat, 16.])).unwrap();
            assert!((pixel[1] - y as f64 - 0.5).abs() < 0.001);
        }
        // A larger synthetic span makes the non-linear shift visible.
        let wide = View::new([70., 16.], 100_000.);
        let image = RgbImage::from_fn(SIZE, SIZE, |x, y| image::Rgb([x as u8, y as u8, 0]));
        let adjusted = wide.reproject(&image);
        assert_eq!(adjusted[(98, 480)][0], 98);
        assert!(adjusted[(98, 480)][1] < image[(98, 480)][1]);
    }

    #[test]
    fn clipped_geometry_expands_the_frame_without_moving_the_origin() {
        let at = [0., 0.];
        for (offset, expected) in [(0.0005, 120.), (0.0006, 150.), (1., 300.)] {
            let points = [json!([0, -offset]), json!([offset, 0])];
            let view = View::fit(at, points.iter()).unwrap();
            assert_eq!(view.metres, expected);
            assert_eq!(view.pixel(&json!(at)).unwrap(), [480., 480.]);
        }
    }

    #[test]
    fn png_requires_an_opaque_nonempty_frame() {
        let mut frame = image::RgbaImage::from_pixel(3, 3, image::Rgba([60, 70, 80, 255]));
        let encode = |frame: &image::RgbaImage| {
            let mut out = std::io::Cursor::new(Vec::new());
            frame.write_to(&mut out, ImageFormat::Png).unwrap();
            out.into_inner()
        };
        assert!(decode(&encode(&frame), 3).is_err());
        frame[(0, 0)][0] = 180;
        assert_eq!(decode(&encode(&frame), 3).unwrap()[(0, 0)][0], 180);
        assert!(decode(&encode(&frame), 4).is_err());
        frame[(2, 2)][3] = 0;
        assert!(decode(&encode(&frame), 3).is_err());
    }

    #[test]
    fn wmts_accepts_extensionless_resources_without_reordering_axes() {
        let view = View::new([0., 0.], 120.);
        let mut p = json!({"url":"https://example.org","survey":{"kind":"wmts"}});
        let legacy = view.requests(&p);
        assert_eq!(legacy.len(), 4);
        assert_eq!(legacy[0].0, "https://example.org/18/131071/131071.jpeg");
        p["survey"]["tileSuffix"] = json!("");
        let plain = view.requests(&p);
        assert_eq!(plain.len(), 4);
        assert_eq!(plain[0].0, "https://example.org/18/131071/131071");
        assert_eq!(plain[3].1, Some((131072, 131072)));
        p["survey"]["zoom"] = json!(19);
        let sharp = view.requests(&p);
        assert_eq!(sharp.len(), 4);
        assert_eq!(sharp[0].0, "https://example.org/19/262143/262143");
    }

    #[test]
    fn dated_edition_is_opt_in_and_registered() {
        let p = json!({"url":"https://example.org","frequency":"rolling",
            "survey":{"kind":"wms","layer":"mosaic","captured":{},"editions":{
                "2026":{"layer":"new","date":"2026"},
                "sharp":{"url":"https://b.example","attribution":"B","layer":"fine","captured":{"field":"ua"}}}}});
        let view = View::new([0., 0.], 120.);
        assert_eq!(*edition(&p, None).unwrap(), p);
        let dated = edition(&p, Some(&json!("2026"))).unwrap();
        assert!(view.requests(&dated)[0].0.contains("LAYERS=new&"));
        assert_eq!(dated["frequency"], "2026");
        assert!(dated["survey"]["captured"].is_null());
        let sharp = edition(&p, Some(&json!("sharp"))).unwrap();
        assert!(view.requests(&sharp)[0].0.starts_with("https://b.example?"));
        assert_eq!(sharp["survey"]["captured"]["field"], "ua");
        assert_eq!(sharp["frequency"], "rolling");
        assert_eq!(sharp["attribution"], "B");
        for wrong in [json!("2025"), json!(2026), json!("")] {
            assert!(edition(&p, Some(&wrong)).is_err());
        }
    }

    #[test]
    fn flight_dates_from_text_answers() {
        let text = "Feature 50:\n  nummer = '125015'\n  ua = '11.08.2025'\n";
        assert_eq!(listed(text, "ua").as_deref(), Some("2025-08-11"));
        assert_eq!(listed("YEAR = '2026'", "YEAR").as_deref(), Some("2026"));
        assert!(listed(text, "date").is_none());
        assert!(listed("ua = 'unknown'", "ua").is_none());
        for (answer, field, date) in [
            ("flug = '14-06-2025'", "flug", "2025-06-14"),
            ("zeit = '2024-03-19'", "zeit", "2024-03-19"),
            (
                "x$#$Stand=22.06.2025$#$Publikation=2026-03$#$",
                "Stand",
                "2025-06-22",
            ),
            ("Ort: A| Datum: 19.03. + 07.04.2024| B: C|", "Datum", "2024"),
            (
                "<tr><td>Flug</td><td>West</td></tr>\n<tr>\n<td><b>Flug am:</b></td>\n<td>20260502</td></tr>",
                "Flug am",
                "2026-05-02",
            ),
        ] {
            assert_eq!(listed(answer, field).as_deref(), Some(date), "{answer}");
        }
        let seam = format!("{text}Feature 51:\n  ua = '12.08.2025'\n");
        assert!(listed(&seam, "ua").is_none());
    }

    #[test]
    fn region_only_coverage_requires_a_matching_index() {
        let sources = [json!({"survey":{"country":"A","states":["A-1"]}})];
        assert!(provider(&sources, "A", [4., 3.], None).is_none());
        assert!(provider(&sources, "A", [4., 3.], Some("")).is_none());
        assert!(provider(&sources, "A", [4., 3.], Some("A-2")).is_none());
        assert!(provider(&sources, "A", [4., 3.], Some("A-1")).is_some());
    }

    #[test]
    fn bounded_by_region_and_country() {
        let sources = [json!({"survey":{"country":"A","states":["A-1"],"bounds":[2,3,4,5]}})];
        assert!(provider(&sources, "A", [4., 3.], None).is_some());
        assert!(provider(&sources, "B", [4., 3.], None).is_none());
        assert!(provider(&sources, "A", [4., 5.], None).is_none());
        assert!(provider(&sources, "A", [4., 5.], Some("A-1")).is_some());
        assert!(provider(&sources, "A", [4., 3.], Some("A-2")).is_none());
        assert!(provider(&sources, "A", [4., 3.], Some("")).is_none());
        assert!(provider(&sources, "B", [4., 3.], Some("A-1")).is_none());
        assert!(decode(b"service error", 256).is_err());
    }
}
