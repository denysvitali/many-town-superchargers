//! All poses in metres, east and north, clockwise heading from north.
//! The only geographic input here is an individual surveyed post.
use serde_json::{Value as V, json};
use std::{fs, path::Path};
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

#[derive(Debug, Clone, Copy)]
pub struct Pose(pub f64, pub f64, pub f64);

pub fn mapped(posts: &[V], count: usize) -> Result<Vec<Pose>> {
    if posts.len() != count || posts.is_empty() {
        return Err("post count mismatch".into());
    }
    let mut poses = Vec::new();
    for p in posts {
        let point = if p.is_array() { p } else { &p["lat_lon"] };
        let lat = point[0]
            .as_f64()
            .filter(|x| x.abs() <= 90.)
            .ok_or("invalid post latitude")?;
        let lon = point[1]
            .as_f64()
            .filter(|x| x.abs() <= 180.)
            .ok_or("invalid post longitude")?;
        let angle = point[2]
            .as_f64()
            .or_else(|| p["heading"].as_f64())
            .filter(|x| (0.0..=360.).contains(x))
            .ok_or("invalid heading")?;
        poses.push(Pose(lon, lat, angle));
    }
    let Pose(lon, lat, _) = poses[0];
    for i in 0..poses.len() {
        let Pose(x, y, a) = poses[i];
        let east = (x - lon) * 111_320. * lat.to_radians().cos();
        let north = (y - lat) * 111_320.;
        if east.hypot(north) > 1000.
            || poses[..i]
                .iter()
                .any(|Pose(u, v, _)| (east - u).hypot(north - v) < 0.7)
        {
            return Err("conflicting post positions".into());
        }
        poses[i] = Pose(east, north, a);
    }
    Ok(poses)
}

pub fn estimate(count: usize, pattern: Option<&str>, axis: Option<f64>) -> Vec<Pose> {
    let width = match pattern {
        Some("row") => count,
        Some("split") => count.div_ceil(2),
        _ => count.min(12),
    };
    (0..count)
        .map(|i| {
            let row = i / width;
            let x = (i % width) as f64 * 2.8;
            // Opposing bays with a six metre drive aisle between their noses.
            if row % 2 == 0 {
                Pose(x, (row / 2) as f64 * 18., 0.)
            } else {
                Pose(x, (row / 2) as f64 * 18. + 16., 180.)
            }
        })
        .map(|Pose(x, y, angle)| {
            let heading = axis.map_or(0., |a| a + 90.);
            let (s, c) = heading.to_radians().sin_cos();
            Pose(c * x + s * y, c * y - s * x, (angle + heading) % 360.)
        })
        .collect()
}

// Reuse the original procedural post meshes. Write the binary chunk once per
// model, so thousands of glTF documents can reference the same geometry.
pub struct Template(V);
impl Template {
    pub fn load(dir: &Path, model: &str) -> Result<Self> {
        let bytes = fs::read(dir.join(format!("{model}.glb")))?;
        let word = |i: usize| -> Result<usize> {
            Ok(u32::from_le_bytes(bytes.get(i..i + 4).ok_or("short GLB")?.try_into()?) as usize)
        };
        if word(0)? != 0x46546c67
            || word(4)? != 2
            || word(8)? != bytes.len()
            || word(16)? != 0x4e4f534a
        {
            return Err("invalid charger GLB".into());
        }
        let end = 20 + word(12)?;
        if word(end + 4)? != 0x004e4942 || end + 8 + word(end)? != bytes.len() {
            return Err("invalid binary chunk".into());
        }
        let mut doc: V = serde_json::from_slice(&bytes[20..end])?;
        if doc["nodes"].as_array().map(Vec::len) != Some(1) || doc["nodes"][0]["mesh"] != 0 {
            return Err("expected single post mesh".into());
        }
        let uri = format!("{model}.bin");
        fs::write(dir.join(&uri), &bytes[end + 8..])?;
        doc["buffers"][0]["uri"] = json!(uri);
        Ok(Self(doc))
    }

    /// Append the single mesh of another template as mesh 1.
    pub fn with(&self, other: &Self) -> Self {
        let mut doc = self.0.clone();
        let size = |key: &str| self.0[key].as_array().map_or(0, Vec::len);
        let (buffers, views) = (size("buffers"), size("bufferViews"));
        let (accessors, materials) = (size("accessors"), size("materials"));
        let shift = |v: &mut V, by: usize| {
            if let Some(n) = v.as_u64() {
                *v = json!(n as usize + by);
            }
        };
        for key in ["buffers", "bufferViews", "accessors", "materials", "meshes"] {
            for item in other.0[key].as_array().into_iter().flatten() {
                let mut item = item.clone();
                match key {
                    "bufferViews" => shift(&mut item["buffer"], buffers),
                    "accessors" => shift(&mut item["bufferView"], views),
                    "meshes" => {
                        for part in item["primitives"].as_array_mut().into_iter().flatten() {
                            shift(&mut part["indices"], accessors);
                            shift(&mut part["material"], materials);
                            for v in part["attributes"].as_object_mut().into_iter().flatten() {
                                shift(v.1, accessors);
                            }
                        }
                    }
                    _ => {}
                }
                doc[key].as_array_mut().expect("glTF array").push(item);
            }
        }
        Self(doc)
    }

    pub fn render(&self, poses: &[Pose], evidence: &V) -> V {
        self.place(poses, &vec![0; poses.len()], evidence)
    }

    /// Place each post with its own mesh index.
    pub fn place(&self, poses: &[Pose], meshes: &[usize], evidence: &V) -> V {
        let mut doc = self.0.clone();
        let nodes: Vec<_> = poses
            .iter()
            .zip(meshes)
            .enumerate()
            .map(|(i, (Pose(x, y, a), mesh))| {
                let half = -a.to_radians() / 2.;
                json!({
                    "name":format!("Post {}",i+1), "mesh":mesh,
                    "translation":[x,0.,-y], "rotation":[0.,half.sin(),0.,half.cos()]
                })
            })
            .collect();
        doc["scenes"][0]["nodes"] = json!((0..nodes.len()).collect::<Vec<_>>());
        doc["nodes"] = V::Array(nodes);
        doc["asset"]["extras"] = evidence.clone();
        doc
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn joined_templates_keep_their_own_buffers_and_materials() {
        let part = |name: &str| {
            Template(json!({"scenes":[{}],"asset":{},"buffers":[{"uri":name}],
            "bufferViews":[{"buffer":0}],"accessors":[{"bufferView":0},{"bufferView":0}],"materials":[{"name":name}],
            "meshes":[{"primitives":[{"attributes":{"POSITION":0},"indices":1,"material":0}]}]}))
        };
        let doc = part("a").with(&part("b")).place(
            &[Pose(0., 0., 0.), Pose(1., 0., 0.)],
            &[1, 0],
            &json!({}),
        );
        assert_eq!(doc["nodes"][0]["mesh"], 1);
        assert_eq!(doc["nodes"][1]["mesh"], 0);
        let second = &doc["meshes"][1]["primitives"][0];
        assert_eq!(
            *second,
            json!({"attributes":{"POSITION":2},"indices":3,"material":1})
        );
        assert_eq!(doc["accessors"][3]["bufferView"], 1);
        assert_eq!(doc["bufferViews"][1]["buffer"], 1);
        assert_eq!(doc["buffers"][1]["uri"], "b");
        assert_eq!(doc["meshes"][0], part("a").0["meshes"][0]);
    }

    #[test]
    fn instances_share_one_mesh_and_face_clockwise_from_north() {
        let template = Template(json!({"scenes":[{}],"asset":{}}));
        let doc = template.render(
            &[Pose(0., 0., 0.), Pose(1., 2., 90.)],
            &json!({"positions":"estimated"}),
        );
        assert_eq!(doc["scenes"][0]["nodes"], json!([0, 1]));
        assert_eq!(doc["nodes"][0]["mesh"], doc["nodes"][1]["mesh"]);
        assert_eq!(doc["nodes"][1]["translation"], json!([1., 0., -2.]));
        let q = &doc["nodes"][1]["rotation"];
        assert!((q[1].as_f64().unwrap() + std::f64::consts::FRAC_1_SQRT_2).abs() < 1e-8);
        assert_eq!(doc["asset"]["extras"]["positions"], "estimated");
    }
}
