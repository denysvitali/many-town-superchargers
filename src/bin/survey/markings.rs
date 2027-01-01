//! Flag parallel light ridges on pavement for human inspection. Never turn
//! image features into charger positions, capacity or a public paint layer.
pub mod rows;
use image::GrayImage;
use std::cmp::Reverse;

pub type Point = [f64; 2];
pub type Line = [Point; 2];

fn shift([x, y]: Point, [u, v]: Point, d: f64) -> Point {
    [x + u * d, y + v * d]
}
fn dot([x, y]: Point, [u, v]: Point) -> f64 {
    x * u + y * v
}
fn delta([x, y]: Point, [u, v]: Point) -> Point {
    [x - u, y - v]
}

// A bright centre with darker samples on BOTH sides rejects most roof edges.
// Sample nine cross-sections along a 4 m segment. Skip the outer 3 m of the image.
pub fn candidates(gray: &GrayImage, ppm: f64) -> Vec<Line> {
    let mut hits = vec![];
    let directions: Vec<_> = (0..36)
        .map(|i| {
            let (s, c) = (i as f64 * 5.).to_radians().sin_cos();
            ([c, s], [-s, c])
        })
        .collect();
    let margin = (3. * ppm).ceil() as u32;
    let sample = |[x, y]: Point| gray.get_pixel(x.round() as u32, y.round() as u32)[0] as i16;
    for y in margin..gray.height().saturating_sub(margin) {
        for x in margin..gray.width().saturating_sub(margin) {
            let p = [x as f64, y as f64];
            let centre = sample(p);
            if centre < 145 {
                continue;
            }
            for &(axis, normal) in &directions {
                let contrast = |q| {
                    sample(q)
                        - sample(shift(q, normal, 0.4 * ppm)).max(sample(shift(
                            q,
                            normal,
                            -0.4 * ppm,
                        )))
                };
                if contrast(p) < 30 {
                    continue;
                }
                let mut score = 0;
                let mut good = 0;
                for t in [-1., 1., -1.5, 1.5, -0.5, 0.5, -2., 2.] {
                    let v = contrast(shift(p, axis, t * ppm));
                    if v >= 25 {
                        score += v.min(90);
                        good += 1;
                    }
                }
                if good >= 6 {
                    hits.push((score, p, axis, normal))
                }
            }
        }
    }
    hits.sort_by_key(|h| Reverse(h.0));
    let mut keep: Vec<(Point, Point, Point)> = vec![];
    for (_, p, a, n) in hits {
        if keep.iter().any(|&(q, b, _)| {
            dot(a, b).abs() > 0.9
                && dot(delta(q, p), n).abs() < ppm
                && dot(delta(q, p), a).abs() < 4.5 * ppm
        }) {
            continue;
        }
        keep.push((p, a, n));
        if keep.len() == 300 {
            break;
        }
    }
    keep.iter()
        .filter(|&&(p, a, n)| {
            keep.iter().any(|&(q, b, _)| {
                let d = delta(q, p);
                dot(a, b).abs() > 0.98
                    && dot(d, a).abs() < 1.6 * ppm
                    && (2.1..3.9).contains(&(dot(d, n).abs() / ppm))
            })
        })
        .map(|&(p, a, _)| [shift(p, a, -2. * ppm), shift(p, a, 2. * ppm)])
        .collect()
}

// Require both ends of the detected segment to be near a long bay edge.
// A match is only a review aid: painted stripes may be shared, worn or covered.
pub fn near_edge([a, b]: Line, bays: &[Vec<Point>], ppm: f64) -> bool {
    bays.iter().any(|bay| {
        bay.iter()
            .zip(bay.iter().cycle().skip(1))
            .any(|(&start, &end)| {
                let [x, y] = delta(end, start);
                let len = x.hypot(y);
                if len < 3.5 * ppm {
                    return false;
                }
                let axis = [x / len, y / len];
                let normal = [-axis[1], axis[0]];
                let tolerance = 0.65 * ppm;
                dot(delta(b, a), normal).abs() < 0.7 * ppm
                    && [a, b].into_iter().all(|p| {
                        let d = delta(p, start);
                        dot(d, normal).abs() <= tolerance
                            && (-tolerance..=len + tolerance).contains(&dot(d, axis))
                    })
            })
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use image::Luma;
    #[test]
    fn matches_finite_edges_in_either_direction() {
        let bays = [vec![[0., 0.], [5., 0.], [5., 3.], [0., 3.]]];
        assert!(near_edge([[4., 0.2], [0., 0.2]], &bays, 1.));
        assert!(!near_edge([[0., 1.], [4., 1.]], &bays, 1.));
        assert!(!near_edge([[1., 0.], [5., 1.]], &bays, 1.));
        assert!(!near_edge([[6., 0.], [10., 0.]], &bays, 1.));
    }
    #[test]
    fn requires_parallel_ridges() {
        let mut image = GrayImage::from_pixel(112, 112, Luma([70]));
        for x in 30..=80 {
            image.put_pixel(x, 40, Luma([225]))
        }
        assert!(candidates(&image, 8.).is_empty());
        for x in 30..=80 {
            image.put_pixel(x, 64, Luma([225]))
        }
        assert_eq!(candidates(&image, 8.).len(), 2);
    }
}
