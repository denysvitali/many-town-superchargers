//! Local annotations in the exact pixel frame of a reviewed orthophoto.
//! Each line is traced rear to aisle. Shared dividers occur only once.
use super::{SIZE, V, json, list};
use superchargers::scene::Pose;
type Point = [f64; 2];
type Line = [Point; 2];

fn point(v: &V) -> Option<Point> {
    let p: Point = serde_json::from_value(v.clone()).ok()?;
    p.iter()
        .all(|x| (0.0..SIZE as f64).contains(x))
        .then_some(p)
}

fn distance([x, y]: Point, [u, v]: Point) -> f64 {
    (x - u).hypot(y - v)
}

// A pedestal in a shared buffer can stand partway along either long edge.
// Project onto the measured segment, never its continuation into the aisle.
fn beside_edge([x, y]: Point, [[a, b], [c, d]]: Line, scale: f64) -> bool {
    let (dx, dy) = (c - a, d - b);
    let t = ((x - a) * dx + (y - b) * dy) / (dx * dx + dy * dy);
    (0.0..=1.0).contains(&t) && distance([x, y], [a + t * dx, b + t * dy]) * scale <= 0.75
}

pub struct Layout {
    pub poses: Vec<Pose>,
    pub paint: V,
    /// One mesh per post, 0 for a hoop and 1 for a V4 slab.
    pub models: Vec<usize>,
}

fn mesh(value: &V) -> Option<usize> {
    match value.as_str()? {
        "hoop" => Some(0),
        "slab" => Some(1),
        _ => None,
    }
}

/// A rebuilt station can keep older posts, so a row or a single post may
/// name its own model. Without one it takes the model of the trace.
fn own_mesh(part: &V, default: usize) -> Option<usize> {
    part.get("model").map_or(Some(default), mesh)
}

// Visible posts can outlast the paint or sit beside older unrelated spaces.
// Require a measured centre and a separate facing for every post.
fn individual(posts: &[V], model: usize, count: usize, scale: f64) -> Option<Layout> {
    if posts.len() != count {
        return None;
    }
    let [x, y] = point(&posts.first()?["point"])?;
    let mut measured = vec![];
    let mut poses = vec![];
    let mut models = vec![];
    for post in posts {
        let p = point(&post["point"])?;
        let bearing = post["bearing"].as_f64()?;
        if !(0.0..360.).contains(&bearing) || measured.iter().any(|q| distance(p, *q) * scale < 0.7)
        {
            return None;
        }
        poses.push(Pose((p[0] - x) * scale, (y - p[1]) * scale, bearing));
        models.push(own_mesh(post, model)?);
        measured.push(p);
    }
    Some(Layout {
        poses,
        paint: json!([]),
        models,
    })
}

pub fn compile(trace: &V, count: usize, scale: f64) -> Option<Layout> {
    let model = mesh(&trace["model"])?;
    if let Some(posts) = trace.get("posts") {
        if trace.get("rows").is_some() {
            return None;
        }
        return individual(posts.as_array()?, model, count, scale);
    }
    let mut posts = Vec::new();
    let mut lines = Vec::<(Line, bool, &str)>::new();
    let mut poses = vec![];
    let mut models = vec![];
    for row in list(&trace["rows"]) {
        let model = own_mesh(row, model)?;
        let style = match row.get("dividerStyle") {
            None => "paint",
            Some(value) => match value.as_str()? {
                "paint" => "paint",
                s @ ("greyPavers" | "redPavers" | "unpainted")
                    if row.get("capMetres").is_none() =>
                {
                    s
                }
                _ => return None,
            },
        };
        // A side-mounted pedestal may face along the curb. Keep its rotation
        // independent of the observed direction of the parking stripes.
        let facing = match row.get("facingOffsetDegrees") {
            None => 0,
            Some(v) => match v.as_i64()? {
                n @ (-90 | 0 | 90 | 180) => n,
                _ => return None,
            },
        };
        let mut side = None;
        let dots = list(&row["posts"]);
        let edges = list(&row["edges"]);
        if dots.is_empty() || edges.len() != dots.len() + 1 || posts.len() + dots.len() > count {
            return None;
        }
        let mut prev: Option<Line> = None;
        for (i, edge) in edges.iter().enumerate() {
            if list(edge).len() != 2 {
                return None;
            }
            let rear = point(&edge[0])?;
            let front = point(&edge[1])?;
            if !(2.5..=10.).contains(&(distance(rear, front) * scale)) {
                return None;
            }
            if let Some([a, b]) = prev {
                let p = point(&dots[i - 1])?;
                let width = distance(rear, a) * scale;
                let dx = (front[0] - rear[0] + b[0] - a[0]) / 2.;
                let dy = (front[1] - rear[1] + b[1] - a[1]) / 2.;
                let cross = (rear[0] - a[0]) * dy - (rear[1] - a[1]) * dx;
                let front_cross = (front[0] - b[0]) * dy - (front[1] - b[1]) * dx;
                let side_mount = facing.abs() == 90
                    && (beside_edge(p, [a, b], scale) || beside_edge(p, [rear, front], scale));
                if side.is_some_and(|s| s != cross.is_sign_positive())
                    || front_cross * cross <= 0.
                    || !(1.7..=6.).contains(&width)
                    || !(1.7..=6.).contains(&(distance(front, b) * scale))
                    || cross.abs() * scale * scale < 4.
                    || (!side_mount && distance(p, rear).max(distance(p, a)) * scale > width + 1.5)
                    || posts.iter().any(|q| distance(p, *q) * scale < 0.7)
                {
                    return None;
                }
                side = Some(cross.is_sign_positive());
                let [x, y] = *posts.first().unwrap_or(&p);
                poses.push(Pose(
                    (p[0] - x) * scale,
                    (y - p[1]) * scale,
                    dx.atan2(-dy).to_degrees() + facing as f64,
                ));
                posts.push(p);
                models.push(model);
            }
            let accessible = row["accessible"] == true;
            let line = [rear, front];
            if let Some((_, previous, material)) = lines.iter_mut().find(|(l, _, _)| *l == line) {
                if *material != style {
                    return None;
                }
                *previous |= accessible;
            } else {
                lines.push((line, accessible, style));
            }
            // Only add an aisle-end cap where the reviewer saw one.
            if let Some(cap) = row.get("capMetres") {
                let half = cap.as_f64()? / 2.;
                if !(0.1..=0.75).contains(&half) {
                    return None;
                }
                let f = half / (scale * distance(rear, front));
                let [x, y] = front;
                let (u, v) = ((front[1] - rear[1]) * f, (rear[0] - front[0]) * f);
                let cap = ([[x - u, y - v], [x + u, y + v]], accessible, style);
                if !lines.contains(&cap) {
                    lines.push(cap);
                }
            }
            prev = Some([rear, front]);
        }
    }
    if posts.len() != count {
        return None;
    }
    let [x, y] = *posts.first()?;
    let paint = lines
        .into_iter()
        .map(|(line, accessible, style)| {
            let local = line.map(|[u, v]| [(u - x) * scale, (v - y) * scale]);
            if style == "paint" {
                json!([local, accessible])
            } else {
                json!([local, accessible, style])
            }
        })
        .collect();
    Some(Layout {
        poses,
        paint: V::Array(paint),
        models,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn individual_posts_require_every_point_and_bearing_and_add_no_edges() {
        let mut t = json!({"model":"slab","posts":[
            {"point":[334,501],"bearing":180.5},{"point":[342,509],"bearing":0}
        ]});
        let l = compile(&t, 2, 0.125).unwrap();
        assert_eq!(l.poses[0].2, 180.5);
        assert_eq!((l.poses[1].0, l.poses[1].1), (1., -1.));
        assert_eq!(l.paint, json!([]));
        assert!(compile(&t, 3, 0.125).is_none());
        assert!(compile(&json!({"model":"hoop","posts":[]}), 0, 1.).is_none());
        t["rows"] = json!([]);
        assert!(compile(&t, 2, 0.125).is_none());
        t.as_object_mut().unwrap().remove("rows");
        for bad in [json!(-1), json!(360), json!("50"), V::Null] {
            t["posts"][1]["bearing"] = bad;
            assert!(compile(&t, 2, 0.125).is_none());
        }
        t["posts"][1]["bearing"] = json!(90);
        for bad in [[335, 501], [960, 800], [-1, 100]] {
            t["posts"][1]["point"] = json!(bad);
            assert!(compile(&t, 2, 0.125).is_none());
        }
    }

    #[test]
    fn rows_and_posts_can_name_their_own_model() {
        let mut t = json!({"model":"hoop","posts":[
            {"point":[334,501],"bearing":0},{"point":[342,509],"bearing":0,"model":"slab"}]});
        assert_eq!(compile(&t, 2, 0.125).unwrap().models, [0, 1]);
        t["posts"][0]["model"] = json!("v4");
        assert!(compile(&t, 2, 0.125).is_none());
        let mut t = json!({"model":"slab","rows":[
            {"posts":[[20,50]],"edges":[[[10,50],[10,10]],[[30,50],[30,10]]],"model":"hoop"},
            {"posts":[[60,50]],"edges":[[[50,50],[50,10]],[[70,50],[70,10]]]}]});
        assert_eq!(compile(&t, 2, 0.125).unwrap().models, [0, 1]);
        t["rows"][0]["model"] = V::Null;
        assert!(compile(&t, 2, 0.125).is_none());
    }

    #[test]
    fn side_mounts_must_be_beside_the_measured_segment() {
        let mut t = json!({"model":"slab","rows":[
            {"posts":[[34,20]],"edges":[[[10,50],[10,10]],[[30,50],[30,10]]],"facingOffsetDegrees":-90},
            {"posts":[[34,31]],"edges":[[[38,50],[38,10]],[[58,50],[58,10]]],"facingOffsetDegrees":90}
        ]});
        let result = compile(&t, 2, 0.125).unwrap();
        assert_eq!(result.poses[1].1, -1.375);
        t["rows"][0]["facingOffsetDegrees"] = json!(0);
        assert!(compile(&t, 2, 0.125).is_none());
        t["rows"][0]["facingOffsetDegrees"] = json!(-90);
        for outside in [[34, 8], [38, 20], [34, 31]] {
            t["rows"][0]["posts"][0] = json!(outside);
            assert!(compile(&t, 2, 0.125).is_none());
        }
    }
    #[test]
    fn observed_paving_preserves_geometry_and_never_adds_paint() {
        let mut t = json!({"model":"hoop","rows":[
            {"posts":[[12,50]],"edges":[[[10,50],[10,10]],[[30,50],[30,10]]]},
            {"posts":[[32,50]],"edges":[[[30,50],[30,10]],[[50,50],[50,10]]],"accessible":true}
        ]});
        let painted = compile(&t, 2, 0.125).unwrap();
        assert_eq!(list(&painted.paint).len(), 3);
        assert_eq!(painted.paint[1][1], true);
        for style in ["greyPavers", "redPavers", "unpainted"] {
            t["rows"][0]["dividerStyle"] = json!(style);
            assert!(compile(&t, 2, 0.125).is_none());
            t["rows"][1]["dividerStyle"] = json!(style);
            let result = compile(&t, 2, 0.125).unwrap();
            assert_eq!(result.paint[0][2], style);
            assert_eq!(result.paint[0][0], painted.paint[0][0]);
            assert_eq!(result.poses[1].0, painted.poses[1].0);
        }
        t["rows"][0]["capMetres"] = json!(0.5);
        assert!(compile(&t, 2, 0.125).is_none());
        t["rows"].as_array_mut().unwrap().pop();
        t["rows"][0]["dividerStyle"] = json!("guess");
        assert!(compile(&t, 1, 0.125).is_none());
    }

    #[test]
    fn observed_facing_rotates_only_the_posts() {
        let mut t = json!({"model":"hoop","rows":[
            {"posts":[[12,50]],"edges":[[[10,50],[10,10]],[[30,50],[30,10]]]},
            {"posts":[[32,50]],"edges":[[[30,50],[30,10]],[[50,50],[50,10]]]}
        ]});
        let plain = compile(&t, 2, 0.125).unwrap();
        assert_eq!(list(&plain.paint).len(), 3);
        for angle in [-90, 0, 90, 180] {
            t["rows"][0]["facingOffsetDegrees"] = json!(angle);
            let l = compile(&t, 2, 0.125).unwrap();
            assert_eq!(l.paint, plain.paint);
            assert_eq!(l.poses[0].2, angle as f64);
            assert_eq!(l.poses[1].2, 0.);
            assert_eq!(l.poses[1].0, 2.5);
        }
        for bad in [json!(45), json!(-90.5), json!("90"), V::Null] {
            t["rows"][0]["facingOffsetDegrees"] = bad;
            assert!(compile(&t, 2, 0.125).is_none());
        }
    }

    #[test]
    fn shares_edges_and_preserves_opposing_rows() {
        let mut t = json!({"model":"slab","rows":[
            {"posts":[[12,50],[32,50]],"edges":[[[10,50],[10,10]],[[30,50],[30,10]],[[50,50],[50,10]]]},
            {"posts":[[70,10]],"edges":[[[60,10],[60,50]],[[80,10],[80,50]]],"accessible":true}
        ]});
        let l = compile(&t, 3, 0.125).unwrap();
        assert_eq!(list(&l.paint).len(), 5);
        assert_eq!(l.poses[0].2, 0.);
        assert_eq!(l.poses[2].2, 180.);
        assert_eq!(l.poses[2].1, 5.);
        assert!(compile(&t, 4, 0.125).is_none());
        t["rows"][0]["posts"][1] = json!([12, 50]);
        assert!(compile(&t, 3, 0.125).is_none());
        t["rows"][0]["posts"][1] = json!([960, 50]);
        assert!(compile(&t, 3, 0.125).is_none());
    }
}
