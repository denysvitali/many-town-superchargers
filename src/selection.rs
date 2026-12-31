//! One pass, no allocation. Inputs are per-post distances after pose and
//! connection checks. A lock is never switched silently across a GPS jump.
#[derive(Default)]
pub struct Selection {
    best: Option<(u64, f32, [f32; 3])>,
    second: Option<f32>,
}

impl Selection {
    pub fn offer(&mut self, node: u64, distance: f32, start: [f32; 3], required: f32) {
        // Conservative preview limits in metres. Never stretch a short
        // modelled cable to satisfy a host-provided ID.
        if !(0.0..=2.65).contains(&distance)
            || !(distance..=3.0).contains(&required)
            || !start.iter().all(|v| v.is_finite())
        {
            return;
        }
        if self.best.is_none_or(|(_, d, _)| distance < d) {
            self.second = self.best.map(|(_, d, _)| d);
            self.best = Some((node, distance, start));
        } else {
            self.second = Some(self.second.unwrap_or(f32::INFINITY).min(distance));
        }
    }

    pub fn finish(self) -> Option<(u64, [f32; 3])> {
        let (id, d, start) = self.best?;
        if self.second.is_some_and(|s| s - d < 0.75) {
            return None;
        }
        Some((id, start))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn ambiguity_is_order_independent() {
        for ds in [[2., 1.4, 1.5], [1.5, 2., 1.4], [1.4, 1.5, 2.]] {
            let mut s = Selection::default();
            for (i, d) in ds.into_iter().enumerate() {
                s.offer(i as u64, d, [0.; 3], 2.9);
            }
            assert!(s.finish().is_none());
        }
    }
    #[test]
    fn limit_chord_and_path() {
        let mut s = Selection::default();
        s.offer(1, 2.7, [0.; 3], 2.9);
        s.offer(2, 1.2, [0.; 3], 3.01);
        s.offer(3, 1., [f32::NAN; 3], 2.);
        s.offer(4, 1., [1.; 3], 2.8);
        assert_eq!(s.finish(), Some((4, [1.; 3])));
    }
}
