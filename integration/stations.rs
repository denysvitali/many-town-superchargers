//! Reference overlay in map-builder. Local axes follow the bay divider (+Y
//! towards the aisle), +X along the roadside, +Z up. Dimensions in metres.
use super::{Id, Kind, Local, Material, Meshes, Model, P, Paint, Surface, V};
use map_core::Inputs;
use map_format::proto::Finish;
include!("posts.rs");

pub fn replaces(id: Id) -> bool {
    POSTS.iter().any(|p| id == Id::new(Kind::OsmNode, p.0))
}

fn metal(rgb: u32) -> Paint {
    (Material::Metal, rgb, Finish::Unspecified)
}
fn concrete(rgb: u32) -> Paint {
    (Material::Concrete, rgb, Finish::Unspecified)
}

fn v4(m: &mut Model<'_>) {
    let dark = metal(0x24262a);
    let shell = (Material::Wall, 0xe7e8e6, Finish::Frosted);
    m.block(concrete(0xa7a59d), [0., 0., -0.026], [0.58, 0.91, 0.12]);
    m.block(dark, [0., 0., 1.026], [0.195, 0.645, 1.99]);
    // Each porcelain-coloured panel wraps back around the spine.
    for sign in [-1., 1.] {
        let mut prev = None;
        for i in 0..=16 {
            let a = std::f64::consts::PI * (i as f64 / 16. - 0.5);
            let y = 0.328 * a.sin();
            let x = sign * (0.103 + 0.044 * a.cos());
            let lo = 0.553 - 0.32 * a.cos();
            let hi = 2.025 + 0.019 * a.cos();
            let ring = [
                V::new(x, y, lo),
                V::new(x, y, hi),
                V::new(sign * 0.088, y, hi),
                V::new(sign * 0.088, y, lo),
            ];
            if let Some(last) = prev {
                let last: [V; 4] = last;
                for j in 0..3 {
                    let mut f = [last[j], ring[j], ring[j + 1], last[j + 1]];
                    if sign < 0. {
                        f.reverse()
                    }
                    m.facet(shell, f, true, [[0; 2]; 4])
                }
            }
            prev = Some(ring)
        }
        // Subtle red inlay. No external logos or decals.
        for j in -2..=2 {
            let y = 0.081 * f64::from(j);
            m.block(
                metal(0xa23839),
                [sign * (0.147 - 0.22 * y * y), y, 1.727],
                [0.01, 0.053, 0.012],
            );
        }
    }
    m.block(dark, [0., 0.344, 1.16], [0.167, 0.052, 0.31]);
    m.block(
        (Material::Metal, 0x39464c, Finish::Glass),
        [0., 0.375, 1.208],
        [0.131, 0.012, 0.142],
    );
    m.block(metal(0x98afa4), [0., 0.378, 1.073], [0.074, 0.013, 0.012]);
    m.block(dark, [0., 0.343, 1.868], [0.128, 0.107, 0.133]);
    m.block(dark, [0., 0.395, 0.951], [0.113, 0.172, 0.104]);
}

pub fn draw(meshes: &mut Meshes, local: &Local, surface: &Surface, inputs: &Inputs) {
    let frame = &inputs.frame;
    paving(meshes, local, surface, frame);
    for &(_, lat, lon, heading) in POSTS {
        let centre = frame.project(lat, lon);
        if !local.owns(centre) {
            continue;
        }
        let (s, c) = heading.to_radians().sin_cos();
        let mut model = Model {
            meshes,
            local,
            centre,
            along: P::new(c, -s) * frame.metre(centre),
            foot: surface.at(centre) + 0.06,
            part: 0,
            height: None,
        };
        v4(&mut model);
    }
}

pub fn hotel(id: Id) -> bool {
    id == Id::new(Kind::OsmWay, 1323418860)
}

// The podium is dark glazing. Two light panelled storeys project above it.
// The fenestration rhythm is an estimate, tied to each actual footprint edge.
pub fn front(meshes: &mut Meshes, local: &Local, surface: &Surface, b: &map_core::Building) {
    let ring = &b.polygon.rings[0];
    let foot = ring
        .iter()
        .map(|&p| surface.at(p))
        .fold(f64::INFINITY, f64::min);
    let frame = metal(0x323a40);
    let glass = (Material::Metal, 0x516370, Finish::Glass);
    for i in 0..ring.len() {
        let a = ring[i];
        let d = ring[(i + 1) % ring.len()] - a;
        let len = d.length();
        if len < 2. {
            continue;
        }
        let mut m = Model {
            meshes,
            local,
            centre: a,
            along: d / len,
            foot,
            part: 0,
            height: None,
        };
        m.block(frame, [len / 2., -0.046, 3.38], [len, 0.09, 7.36]);
        m.block(
            concrete(0xc9c9c1),
            [len / 2., -0.31, 7.15],
            [len, 0.62, 0.34],
        );
        let n = (len / 3.5).round().max(1.) as usize;
        let step = len / n as f64;
        for j in 0..n {
            let x = (j as f64 + 0.5) * step;
            for z in [2.0, 5.44] {
                m.block(glass, [x, -0.106, z], [step - 0.21, 0.04, 2.61]);
                for u in [-0.22, 0.22] {
                    m.block(frame, [x + step * u, -0.15, z], [0.055, 0.073, 2.63]);
                }
            }
            m.block(frame, [x - step / 2., -0.19, 3.45], [0.21, 0.31, 7.18]);
            for z in [8.92, 12.06] {
                let width = step * 0.66;
                m.block(frame, [x, -0.051, z], [width, 0.09, 1.98]);
                m.block(glass, [x, -0.112, z], [width - 0.13, 0.04, 1.84]);
                m.block(frame, [x, -0.15, z], [0.072, 0.045, 1.89]);
                m.block(
                    concrete(0xbebbb3),
                    [x, -0.15, z - 1.],
                    [width + 0.08, 0.30, 0.083],
                );
                m.block(
                    concrete(0xd9d7cd),
                    [x - step / 2., -0.1, z],
                    [step - width - 0.02, 0.19, 1.99],
                );
                m.block(
                    concrete(0xe0ded5),
                    [x, -0.1, z + 1.54],
                    [step - 0.018, 0.19, 1.08],
                );
            }
        }
    }
}

// Drape the permeable grid over the same ground as the existing service lane.
fn paving(meshes: &mut Meshes, local: &Local, surface: &Surface, frame: &map_core::Frame) {
    let (_, a, b, _) = POSTS[0];
    let centre = frame.project(a, b);
    if !local.owns(centre) {
        return;
    }
    let (_, a, b, _) = POSTS[6];
    let delta = frame.project(a, b) - centre;
    let along = delta.normalize() * frame.metre(centre);
    let mut m = Model {
        meshes,
        local,
        centre,
        along,
        foot: surface.at(centre),
        part: 0,
        height: None,
    };
    let at = |x: f64, y: f64| centre + along * x + along.perp() * y;
    let len = delta.length() / along.length() + 5.2;
    let cols = (len / 0.197).round() as i32;
    let step = len / f64::from(cols);
    for i in 0..cols {
        let x = f64::from(i) * step - 0.72;
        m.foot = surface.at(at(x, -0.53));
        if i % 5 == 0 {
            let w = step * f64::from((cols - i).min(5));
            m.block(
                concrete(0x9e9c94),
                [x + w / 2., -1.00, -0.055],
                [w - 0.006, 0.99, 0.19],
            );
            m.block(
                concrete(0xbcbcb4),
                [x + w / 2., -0.53, 0.086],
                [w - 0.009, 0.19, 0.49],
            );
        }
        for j in 0..26 {
            let y = f64::from(j) * 0.194 - 0.445;
            let foot = m.foot;
            let point = |u: f64, v: f64, h: f64| {
                V::new(x + u, y + v, surface.at(at(x + u, y + v)) - foot + h)
            };
            let quad = |d, h| {
                [
                    point(d, d, h),
                    point(step - d, d, h),
                    point(step - d, 0.194 - d, h),
                    point(d, 0.194 - d, h),
                ]
            };
            let noise = ((i * 137 + j * 71 + i * j * 13) % 17) as u32;
            m.face(concrete(0xb1ada2 + noise * 0x010101), quad(0., 0.057));
            let stripe = POSTS.iter().any(|&(_, lat, lon, _)| {
                ((frame.project(lat, lon) - centre).dot(along.normalize()) - x - 0.1).abs() < 0.098
            });
            let rgb = if stripe {
                0xb76c52
            } else {
                0x666450 + noise * 0x020202
            };
            m.face(concrete(rgb), quad(0.033, 0.063));
        }
    }
}
