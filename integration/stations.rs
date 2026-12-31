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

// V4 technical sheet, metres. The shell is 680 mm across. The wider
// envelope includes the stowed cable, which belongs to the live scene.
fn cover(m: &mut Model<'_>, side: f64) {
    // Carry the face bearing in the low three bits of each tint channel.
    // This keeps the fallback white and lets the shader recover smooth
    // normals despite the millimetre quantisation of the narrow facets.
    let normal = m.along * side;
    let a = (-normal.y)
        .atan2(normal.x)
        .rem_euclid(std::f64::consts::TAU);
    let angle = (a * 512. / std::f64::consts::TAU).round() as u32 & 511;
    let face = 0xe0e0e8 | ((angle & 448) << 10) | ((angle & 56) << 5) | (angle & 7);
    let mut prev: Option<[V; 6]> = None;
    for i in 0..=32 {
        let a = std::f64::consts::PI * (i as f64 / 32. - 0.5);
        let (s, c) = a.sin_cos();
        let y = 0.340 * s;
        let x = 0.167 - 0.055 * s * s - 0.031 * s.powi(8);
        let lo = 0.526 - 0.341 * c;
        let hi = 1.946 - 0.027 * s * s;
        // Continuous rolled returns at both ends of the enamel face.
        let ring = [
            V::new(side * 0.070, y, lo),
            V::new(side * (x - 0.012), y, lo),
            V::new(side * x, y, lo + 0.022),
            V::new(side * x, y, hi - 0.012),
            V::new(side * (x - 0.009), y, hi),
            V::new(side * 0.070, y, hi),
        ];
        if let Some(last) = prev {
            for j in 0..ring.len() - 1 {
                let mut quad = [last[j], ring[j], ring[j + 1], last[j + 1]];
                if side < 0. {
                    quad.reverse();
                }
                // Face space is independent of tile origin, station bearing
                // and LOD. Reverse horizontal UV on the other side.
                let uv = quad.map(|p| {
                    [
                        (side * p.y * 8192.).round() as i32,
                        (p.z * 8192.).round() as i32,
                    ]
                });
                let tint = if j == 2 { face } else { 0xe0e4e0 };
                m.facet((Material::Metal, tint, Finish::Frosted), quad, true, uv);
            }
        }
        prev = Some(ring);
    }
}

fn v4(m: &mut Model<'_>) {
    let dark = metal(0x191a1e);
    let trim = metal(0x313236);
    m.block(concrete(0xa7a59d), [0., 0., -0.026], [0.58, 0.91, 0.12]);
    // The black service spine sits inside the two white covers. Leave an
    // actual recessed channel between the edge rails for the dock and boot.
    m.block(dark, [0., 0., 0.962], [0.153, 0.624, 1.924]);
    m.block(dark, [0., 0., 0.104], [0.216, 0.678, 0.208]);
    for side in [-1., 1.] {
        cover(m, side);
        for end in [-1., 1.] {
            m.block(
                trim,
                [side * 0.073, end * 0.325, 1.058],
                [0.017, 0.03, 1.733],
            );
        }
        m.block(dark, [0., side * 0.321, 1.912], [0.146, 0.038, 0.03]);
        m.block(dark, [0., side * 0.316, 0.609], [0.134, 0.016, 0.798]);
        for j in -5..=5 {
            m.block(
                trim,
                [f64::from(j) * 0.011, side * 0.325, 0.57],
                [0.005, 0.009, 0.70],
            );
        }
    }
    // Cable outlet on the road side, CCS cradle on the aisle side.
    m.block(dark, [0., -0.343, 1.75], [0.112, 0.066, 0.144]);
    m.block(trim, [0., -0.369, 1.748], [0.101, 0.024, 0.131]);
    m.block(dark, [0., -0.361, 1.676], [0.08, 0.055, 0.023]);
    m.block(dark, [0., 0.329, 1.092], [0.137, 0.029, 0.245]);
    m.block(metal(0x0c1016), [0., 0.350, 1.026], [0.097, 0.014, 0.083]);
    m.block(trim, [0., 0.356, 1.137], [0.114, 0.061, 0.115]);
    m.block(metal(0x08090b), [0., 0.389, 1.137], [0.086, 0.012, 0.088]);
    // The small restriction plate sits below the handle on the aisle side.
    m.block(
        concrete(0xd3d0c6),
        [0., 0.332, 0.312],
        [0.174, 0.018, 0.314],
    );
    for z in [0.202, 0.239] {
        m.block(dark, [0., 0.348, z], [0.105, 0.012, 0.014]);
    }
    for i in 0..12 {
        let point = |j: i32| {
            let a = f64::from(j) * std::f64::consts::PI / 6.;
            V::new(0.058 * a.cos(), 0.348, 0.374 + 0.058 * a.sin())
        };
        m.beam(metal(0x9e3234), point(i), point(i + 1), 0.014, 0.014);
    }
    m.beam(
        metal(0x9e3234),
        V::new(-0.04, 0.35, 0.334),
        V::new(0.04, 0.35, 0.414),
        0.014,
        0.014,
    );
    for side in [-1., 1.] {
        for y in [-0.368, 0.368] {
            m.block(
                metal(0x767872),
                [side * 0.198, y, 0.041],
                [0.036, 0.036, 0.02],
            );
        }
    }
}

pub fn draw(meshes: &mut Meshes, local: &Local, surface: &Surface, inputs: &Inputs) {
    let frame = &inputs.frame;
    paving(meshes, local, surface, frame);
    upper_floors(meshes, local, frame);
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

// Source: Federal Office of Topography swisstopo, swissBUILDINGS3D.
// Rectangles inscribed in the mapped rear wing. Heights use the Swiss
// height datum. The observed roof steps do not locate individual windows.
fn upper_floors(meshes: &mut Meshes, local: &Local, frame: &map_core::Frame) {
    let mut bottom = STREET_ROOF;
    for &(a, b, c, d, depth, top) in TIERS {
        let centre = frame.project(a, b);
        let edge = frame.project(c, d) - centre;
        let scale = frame.metre(centre);
        let width = edge.length() / scale;
        let height = top - bottom;
        if local.owns(centre) {
            let mut m = Model {
                meshes,
                local,
                centre,
                along: edge.normalize() * scale,
                foot: bottom,
                part: 0,
                height: None,
            };
            m.block(
                concrete(0xcac6bc),
                [width / 2., depth / 2., height / 2. - 0.04],
                [width, depth, height + 0.08],
            );
            m.block(
                concrete(0x8e9084),
                [width / 2., depth / 2., height - 0.035],
                [width + 0.18, depth + 0.18, 0.07],
            );
            let levels = (height / 3.3).round() as usize;
            let count = (depth / 3.4).round() as usize;
            let span = depth / count as f64;
            for level in 0..levels {
                for i in 0..count {
                    let y = (i as f64 + 0.5) * span;
                    let z = (level as f64 + 0.5) * height / levels as f64;
                    for (x, side) in [(0., -1.), (width, 1.)] {
                        m.block(
                            metal(0x383934),
                            [x + side * 0.035, y, z],
                            [0.08, span * 0.72, 1.96],
                        );
                        m.block(
                            (Material::Metal, 0x56626c, Finish::Glass),
                            [x + side * 0.09, y, z],
                            [0.04, span * 0.68, 1.82],
                        );
                    }
                }
            }
        }
        bottom = top;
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
    // SWISSIMAGE shows the parking strip continuing at both ends. Only
    // surface extent is supported here. Do not invent extra posts or bays.
    let end = len - 0.72;
    for (from, to, shift0, shift1) in [
        (APRON[0], -0.72, APRON[1], 0.),
        (end, APRON[2], 0., APRON[3]),
    ] {
        let steps = ((to - from) / 0.8).ceil() as i32;
        let foot = m.foot;
        let vertex = |i: i32, y: f64| {
            let t = f64::from(i) / f64::from(steps);
            let x = from + (to - from) * t;
            let y = y + shift0 + (shift1 - shift0) * t;
            V::new(x, y, surface.at(at(x, y)) - foot + 0.057)
        };
        for i in 0..steps {
            for j in 0..6 {
                let y = |j: i32| -0.445 + 0.84 * f64::from(j);
                let tint = ((i * 41 + j * 13) % 6) as u32;
                m.face(
                    concrete(0xa6a29a + tint * 0x010101),
                    [
                        vertex(i, y(j)),
                        vertex(i + 1, y(j)),
                        vertex(i + 1, y(j + 1)),
                        vertex(i, y(j + 1)),
                    ],
                );
            }
        }
    }
    let cols = (len / 0.273).round() as i32;
    let step = len / f64::from(cols);
    for i in 0..cols {
        let x = f64::from(i) * step - 0.72;
        m.foot = surface.at(at(x, -0.53));
        if i % 4 == 0 {
            let w = step * f64::from((cols - i).min(4));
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
        // Rotate the infill by 45 degrees. Stagger alternate columns and
        // vary the grass/soil mix without changing geometry on refresh.
        let foot = m.foot;
        let point = |u: f64, v: f64, h: f64| V::new(x + u, v, surface.at(at(x + u, v)) - foot + h);
        let stripe = POSTS.iter().any(|&(_, lat, lon, _)| {
            ((frame.project(lat, lon) - centre).dot(along.normalize()) - x - 0.5 * step).abs()
                < 0.5 * step
        });
        for j in 0..18 {
            let y = f64::from(j) * 0.28 - 0.445;
            let seed = (i * 137 + j * 71 + i * j * 13) as u32;
            let tone = seed % 12;
            m.face(
                concrete(0xa7a399 + tone * 0x010101),
                [
                    point(0., y, 0.057),
                    point(step, y, 0.057),
                    point(step, y + 0.28, 0.057),
                    point(0., y + 0.28, 0.057),
                ],
            );
            for k in 0..2 {
                if (k == 1 && i == 0) || (k == 1 && j == 0) {
                    continue;
                }
                let u = if k == 0 { step * 0.5 } else { 0. };
                let v = if k == 0 { y + 0.14 } else { y };
                let noise = seed.wrapping_mul(2654435761u32).rotate_left(k * 11) % 28;
                let rgb = if stripe && k == 0 {
                    0xb66753 + tone * 0x010101
                } else {
                    0x565338 + noise * 0x010101
                };
                let h = 0.069;
                m.face(
                    concrete(rgb),
                    [
                        point(u - 0.094, v, h),
                        point(u, v - 0.095, h),
                        point(u + 0.094, v, h),
                        point(u, v + 0.095, h),
                    ],
                );
            }
        }
    }
}
