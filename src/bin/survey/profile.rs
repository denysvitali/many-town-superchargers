//! Same-image diagnostic only. Sample the stripe normal at regular intervals,
//! excluding the end caps, and retain isolated bright ridges on both flanks.
use super::{V, json, markings::Line};
use image::GrayImage;

pub fn ridge(image: &GrayImage, [x, y]: [f64; 2], [nx, ny]: [f64; 2]) -> Option<i32> {
    let sample = |k: i32| -> Option<i16> {
        let a = (x + nx * k as f64).floor();
        let b = (y + ny * k as f64).floor();
        if a < 0. || b < 0. {
            return None;
        }
        Some(image.get_pixel_checked(a as u32, b as u32)?[0] as i16)
    };
    // Search +/- 0.5 m in the 12.5 cm review grid. Avoid picking
    // arbitrarily between competing peaks on cars and other markings.
    let mut peaks = vec![];
    for k in -4i32..=4 {
        if let (Some(c), Some(l), Some(r)) = (sample(k), sample(k - 3), sample(k + 3)) {
            let contrast = c - l.max(r);
            if c >= 140 && contrast >= 25 {
                peaks.push((contrast, k))
            }
        }
    }
    if let Some(&(score, k)) = peaks.iter().max_by_key(|(s, k)| (*s, -k.abs()))
        && !peaks
            .iter()
            .any(|&(s, j)| (k - j).abs() >= 3 && s >= score - 10)
    {
        Some(k)
    } else {
        None
    }
}

pub fn measure(image: &GrayImage, [[x, y], [u, v]]: Line, metres_per_pixel: f64) -> V {
    let length = (x - u).hypot(y - v);
    let (nx, ny) = ((y - v) / length, (u - x) / length);
    let mut offsets = vec![];
    const N: usize = 21;
    for i in 0..N {
        let t = 0.1 + 0.8 * i as f64 / (N - 1) as f64;
        if let Some(k) = ridge(image, [x + (u - x) * t, y + (v - y) * t], [nx, ny]) {
            offsets.push(k);
        }
    }
    offsets.sort();
    let median = offsets
        .get(offsets.len() / 2)
        .map(|k| *k as f64 * metres_per_pixel * 100.);
    let supported = offsets.len() * 3 >= N * 2;
    json!({"samples":N,"ridgeSamples":offsets.len(),"supported":supported,
        "medianOffsetCm":if supported{median}else{None}})
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn distinguishes_offset_from_missing_paint() {
        let mut img = GrayImage::new(64, 64);
        let line = [[30., 10.], [30., 54.]];
        assert!(measure(&img, line, 0.125)["medianOffsetCm"].is_null());
        for y in 0..64 {
            img.put_pixel(32, y, image::Luma([255]));
        }
        assert_eq!(measure(&img, line, 0.125)["medianOffsetCm"], -25.);
        for y in 0..64 {
            img.put_pixel(28, y, image::Luma([255]));
        }
        assert_eq!(measure(&img, line, 0.125)["supported"], false);
    }
}
