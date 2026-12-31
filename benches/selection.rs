use std::{hint::black_box, time::Instant};
use superchargers::selection::Selection;
fn main() {
    for n in [4, 12, 32, 64, 128] {
        let start = Instant::now();
        for _ in 0..50_000 {
            let mut s = Selection::default();
            for i in 0..n {
                let d = black_box(if i == n - 1 { 1.3 } else { 2.4 });
                s.offer(i, d, [0.; 3], 2.9);
            }
            assert_eq!(black_box(s.finish()).unwrap().0, n - 1);
        }
        println!(
            "{n} posts · {} ns per selection",
            start.elapsed().as_nanos() / 50_000
        );
    }
}
