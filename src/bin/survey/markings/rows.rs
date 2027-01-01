//! Private, unverified parking evidence in survey pixels. No station inputs.
//! Endpoints describe visible support, with no assumed curb or aisle direction.
use super::{Line, Point, delta, dot, shift};
use crate::{V, json, profile};
use image::GrayImage;
use std::cmp::Reverse;

struct Divider {
    line: Line,
    axis: Point,
    samples: usize,
    span: usize,
    rms: f64,
}

fn unit([x, y]: Point) -> Point {
    let length = x.hypot(y);
    [x / length, y / length]
}

// Follow the seed in both directions until three consecutive missing
// cross-sections. Reject truncated observations and continuous lane paint.
fn fit(gray: &GrayImage, [a, b]: Line, ppm: f64) -> Option<Divider> {
    let axis = unit(delta(b, a));
    let normal = [-axis[1], axis[0]];
    // Candidate search uses integer pixel indices, survey uses pixel edges.
    let centre = [(a[0] + b[0] + 1.) / 2., (a[1] + b[1] + 1.) / 2.];
    let sample = |t: f64| {
        let p = shift(centre, axis, t);
        let margin = 7.;
        if p[0] < margin
            || p[1] < margin
            || p[0] >= gray.width() as f64 - margin
            || p[1] >= gray.height() as f64 - margin
        {
            return None;
        }
        Some(profile::ridge(gray, p, normal).map(f64::from))
    };
    let mut points = vec![(0., sample(0.)??)];
    let mut ends = [0.; 2];
    for (end, sign) in ends.iter_mut().zip([-1., 1.]) {
        let mut t = 0_f64;
        while (t - *end) * sign < 3. {
            t += sign;
            if t.abs() > 6.5 * ppm {
                return None;
            }
            if let Some(k) = sample(t)? {
                points.push((t, k));
                *end = t;
            }
        }
    }
    let span = (ends[1] - ends[0]) as usize + 1;
    if !(3.5..=6.).contains(&(span as f64 / ppm)) || points.len() * 5 < span * 4 {
        return None;
    }

    // Fit transverse displacement against distance along the seed. No
    // extrapolation beyond the first and last supported cross-sections.
    let n = points.len() as f64;
    let mt = points.iter().map(|p| p.0).sum::<f64>() / n;
    let mk = points.iter().map(|p| p.1).sum::<f64>() / n;
    let slope = points
        .iter()
        .map(|&(t, k)| (t - mt) * (k - mk))
        .sum::<f64>()
        / points.iter().map(|&(t, _)| (t - mt).powi(2)).sum::<f64>();
    let offset = |t: f64| mk + slope * (t - mt);
    let rms = (points
        .iter()
        .map(|&(t, k)| (k - offset(t)).powi(2))
        .sum::<f64>()
        / n)
        .sqrt();
    if rms > 0.9 || points.iter().any(|&(t, k)| (k - offset(t)).abs() > 2.) {
        return None;
    }
    let line = ends.map(|t| shift(shift(centre, axis, t), normal, offset(t)));
    Some(Divider {
        line,
        axis: unit(delta(line[1], line[0])),
        samples: points.len(),
        span,
        rms,
    })
}

impl Divider {
    // Align both ends to one reference to bound drift across the entire row.
    fn aligned(&self, other: &Self, ppm: f64) -> Option<Line> {
        let cosine = dot(self.axis, other.axis);
        if cosine.abs() < 5_f64.to_radians().cos() {
            return None;
        }
        let mut line = other.line;
        if cosine < 0. {
            line.reverse();
        }
        self.line
            .into_iter()
            .zip(line)
            .all(|(a, b)| dot(delta(a, b), self.axis).abs() <= 0.75 * ppm)
            .then_some(line)
    }
}

pub fn detect(gray: &GrayImage, seeds: &[Line], ppm: f64) -> Vec<V> {
    let dividers: Vec<_> = seeds.iter().filter_map(|&l| fit(gray, l, ppm)).collect();
    let mut runs = vec![];
    for (i, first) in dividers.iter().enumerate() {
        let normal = [-first.axis[1], first.axis[0]];
        let mut neighbours = vec![];
        for (j, d) in dividers.iter().enumerate() {
            if let Some(line) = first.aligned(d, ppm) {
                let distances = [0, 1].map(|k| dot(delta(line[k], first.line[k]), normal) / ppm);
                let x = (distances[0] + distances[1]) / 2.;
                if i != j {
                    neighbours.push((x, j, line));
                }
            }
        }
        neighbours.sort_by(|a, b| a.0.total_cmp(&b.0));
        // Seed directions wrap at 180 degrees. Try both sides so a
        // nearly horizontal row cannot disappear when a seed flips.
        for sign in [1., -1.] {
            let mut run = vec![(0., i, first.line)];
            let (mut low, mut high) = (f64::INFINITY, 0_f64);
            let mut previous = 0.;
            for &(x, j, line) in &neighbours {
                let distance = x * sign;
                if distance <= 0. {
                    continue;
                }
                let gap = distance - previous;
                low = low.min(gap);
                high = high.max(gap);
                if !(2.1..=3.6).contains(&gap) || high - low > 0.35 {
                    break;
                }
                previous = distance;
                run.push((distance, j, line));
            }
            // Require three successive intervals. Pairs of equal gaps
            // can also occur on structures such as glazed canopies.
            if run.len() >= 4 {
                runs.push(run);
            }
            neighbours.reverse();
        }
    }
    // Multiple anchors can explain the same sequence. Keep longest first.
    runs.sort_by_key(|run| Reverse(run.len()));
    let mut used = vec![false; dividers.len()];
    let mut rows = vec![];
    for run in runs {
        if run.iter().any(|&(_, i, _)| used[i]) {
            continue;
        }
        let spacing: Vec<_> = run.windows(2).map(|w| w[1].0 - w[0].0).collect();
        let lines: Vec<_> = run
            .into_iter()
            .map(|(_, i, line)| {
                used[i] = true;
                let d = &dividers[i];
                json!({"line":line,"ridgeSamples":d.samples,"samples":d.span,"rmsPixels":d.rms})
            })
            .collect();
        rows.push(json!({"dividers":lines,"spacingMetres":spacing}));
    }
    rows
}

#[cfg(test)]
mod tests {
    use super::*;
    use image::Luma;

    fn stripes(ys: &[u32], start: u32, end: u32) -> GrayImage {
        let mut img = GrayImage::from_pixel(160, 160, Luma([80]));
        for &y in ys {
            for x in start..=end {
                img.put_pixel(x, y, Luma([220]));
            }
        }
        img
    }

    fn rows(img: &GrayImage) -> Vec<V> {
        detect(img, &super::super::candidates(img, 8.), 8.)
    }

    #[test]
    fn measures_visible_shared_dividers_once() {
        let img = stripes(&[35, 55, 75, 95], 40, 80);
        let result = rows(&img);
        assert_eq!(result.len(), 1);
        assert_eq!(result[0]["spacingMetres"], json!([2.5, 2.5, 2.5]));
        let dividers = result[0]["dividers"].as_array().unwrap();
        assert_eq!(dividers.len(), 4);
        for d in dividers {
            assert_eq!(d["line"][0][0], 40.5);
            assert_eq!(d["line"][1][0], 80.5);
            assert_eq!(d["ridgeSamples"], 41);
            assert_eq!(d["rmsPixels"], 0.);
        }
    }

    #[test]
    fn rejects_pairs_gaps_lane_lines_and_clipped_edges() {
        for img in [
            stripes(&[40, 60], 40, 80),
            stripes(&[40, 60, 80], 40, 80),
            stripes(&[40, 60, 100, 120], 40, 80),
            stripes(&[40, 60, 86, 106], 40, 80),
            stripes(&[40, 60, 80, 100], 20, 130),
            stripes(&[40, 60, 80, 100], 0, 43),
        ] {
            assert!(rows(&img).is_empty());
        }
    }

    #[test]
    fn sparse_seed_support_does_not_invent_paint() {
        let mut img = stripes(&[40, 60, 80, 100], 40, 80);
        for x in 40..=80 {
            if x % 4 != 0 {
                img.put_pixel(x, 60, Luma([80]));
            }
        }
        let seeds = super::super::candidates(&img, 8.);
        assert_eq!(seeds.len(), 4);
        assert!(detect(&img, &seeds, 8.).is_empty());
    }

    #[test]
    fn rotated_row_survives_reversed_seed_and_small_occlusion() {
        let mut img = GrayImage::from_pixel(160, 160, Luma([80]));
        for (x, y, pixel) in img.enumerate_pixels_mut() {
            let (x, y) = (x as f64 - 80., y as f64 - 80.);
            let along = 0.8 * x + 0.6 * y;
            let across = 0.8 * y - 0.6 * x;
            if along.abs() <= 20.
                && (along - 9.).abs() > 0.6
                && [-33., -11., 11., 33.]
                    .iter()
                    .any(|v| (across - v).abs() < 0.9)
            {
                *pixel = Luma([230]);
            }
        }
        let mut seeds = super::super::candidates(&img, 8.);
        assert_eq!(seeds.len(), 4);
        seeds[0].reverse();
        let result = detect(&img, &seeds, 8.);
        assert_eq!(result.len(), 1);
        for gap in result[0]["spacingMetres"].as_array().unwrap() {
            assert!((gap.as_f64().unwrap() - 2.75).abs() < 0.1);
        }
    }
}
