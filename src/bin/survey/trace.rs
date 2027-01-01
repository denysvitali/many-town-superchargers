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

pub struct Layout {
    pub poses: Vec<Pose>,
    pub paint: V,
    pub model: usize,
}

pub fn compile(trace: &V, count: usize, scale: f64) -> Option<Layout> {
    let model = match trace["model"].as_str()? {
        "hoop" => 0,
        "slab" => 1,
        _ => return None,
    };
    let mut posts = Vec::new();
    let mut lines = Vec::<(Line, bool)>::new();
    let mut poses = vec![];
    for row in list(&trace["rows"]) {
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
                if side.is_some_and(|s| s != cross.is_sign_positive())
                    || front_cross * cross <= 0.
                    || !(1.7..=6.).contains(&width)
                    || !(1.7..=6.).contains(&(distance(front, b) * scale))
                    || cross.abs() * scale * scale < 4.
                    || distance(p, rear).max(distance(p, a)) * scale > width + 1.5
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
            }
            let accessible = row["accessible"] == true;
            let divider = ([rear, front], accessible);
            if !lines.contains(&divider) {
                lines.push(divider);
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
                let cap = ([[x - u, y - v], [x + u, y + v]], accessible);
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
        .map(|(line, accessible)| {
            let local = line.map(|[u, v]| [(u - x) * scale, (v - y) * scale]);
            json!([local, accessible])
        })
        .collect();
    Some(Layout {
        poses,
        paint: V::Array(paint),
        model,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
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
