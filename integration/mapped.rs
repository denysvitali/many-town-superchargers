//! Mapped V4 selection, in the vehicle's current map frame. The host can
//! supply an OSM post id. A row ordinal alone cannot name a physical node.
use super::*;
mod selection;

#[derive(serde::Deserialize)]
pub struct Layout {
    version: u32,
    generation: String,
    posts: Vec<Post>,
}
#[derive(serde::Deserialize)]
struct Post {
    node: u64,
    lat_lon: [f64; 2],
    heading: f64,
}

#[derive(Default)]
pub struct Match {
    pub site: Option<Layout>,
    pub host: Option<u64>,
    idle: Option<ModelId>,
    locked: Option<u64>,
    pub start: Option<Vec3>,
}

impl Match {
    // Reference camera anchor in the parked vehicle frame.
    pub fn anchor(&self, r: &Renderer) -> Vec3 {
        let node = self.host.expect("camera anchor");
        let p = self
            .site
            .as_ref()
            .unwrap()
            .posts
            .iter()
            .find(|p| p.node == node)
            .unwrap();
        let (pos, _) = r
            .world
            .as_ref()
            .unwrap()
            .station(p.lat_lon, p.heading)
            .unwrap();
        Vec3::new(pos.x, 0., pos.z)
    }

    // One reusable lead mesh for every unoccupied holster. The tile holds
    // only fixed equipment, so a live lead cannot double a baked cable.
    pub fn holsters(&mut self, r: &mut Renderer) {
        let mut copies = Vec::new();
        if let (Some(site), Some(world)) = (&self.site, r.world.as_ref().filter(|_| r.mapped())) {
            for p in &site.posts {
                if self.start.is_some() && self.locked == Some(p.node) {
                    continue;
                }
                if let Some((foot, f)) = world.station(p.lat_lon, p.heading) {
                    let yaw = (-f.x).atan2(-f.z);
                    copies.push(Instance::new(Mat4::from_rotation_translation(
                        Quat::from_rotation_y(yaw),
                        Vec3::new(foot.x, 0., foot.z),
                    )));
                }
            }
        }
        if copies.is_empty() && self.idle.is_none() {
            return;
        }
        let id = *self.idle.get_or_insert_with(|| {
            let mut mesh = Mesh::new();
            // Hang the lead from the rear gland around the lower return
            // and up to the handle on the opposite edge.
            let mut line = vec![
                (Vec3::new(0., 1.75, 0.373), 0.032),
                (Vec3::new(0., 1.67, 0.383), 0.027),
                (Vec3::new(-0.015, 1.61, 0.391), 0.021),
            ];
            for i in 0..=32 {
                let t = std::f32::consts::PI * i as f32 / 32.;
                line.push((
                    Vec3::new(
                        -0.10 - 0.062 * t.sin(),
                        0.60 - 0.397 * t.sin(),
                        0.402 * t.cos(),
                    ),
                    0.021,
                ));
            }
            line.extend([
                (Vec3::new(-0.021, 0.916, -0.448), 0.021),
                (Vec3::new(0., 0.972, -0.466), 0.027),
                (Vec3::new(0., 1.039, -0.487), 0.031),
                (Vec3::new(0., 1.143, -0.489), 0.039),
                (Vec3::new(0., 1.19, -0.462), 0.054),
                (Vec3::new(0., 1.197, -0.419), 0.053),
                (Vec3::new(0., 1.197, -0.38), 0.044),
            ]);
            mesh.tube(&line, 14, hex(0x181b1f));
            r.add_model(mesh.upload(&r.uploader(), matte(0.53), matte(0.53)))
        });
        set_instances(r, id, &copies);
    }

    pub fn update(&mut self, r: &Renderer, kind: Option<Charger>, port: Option<Vec3>) -> bool {
        self.start = None;
        if !matches!(
            kind,
            Some(Charger::Supercharger | Charger::SuperchargerRow { .. })
        ) {
            self.locked = None;
            return false;
        }
        let (Some(site), Some(port), Some(world)) =
            (&self.site, port, r.world.as_ref().filter(|_| r.mapped()))
        else {
            return false;
        };
        if site.version != 1 || site.generation != "v4" {
            return false;
        }
        let mut near = false;
        let mut options = selection::Selection::default();
        for p in &site.posts {
            let Some((foot, forward)) = world.station(p.lat_lon, p.heading) else {
                continue;
            };
            near |= foot.length() < 8.;
            if forward.z > -0.90 || foot.x > port.x + 0.12 || foot.z < port.z - 0.25 {
                continue;
            }
            // Scene vertices already follow Grade in the vertex shader.
            let exit = Vec3::new(foot.x, 1.75, foot.z) - forward * 0.373;
            let delta = exit - port;
            if delta.length() > 2.65 || delta.z < -0.4 {
                continue;
            }
            if self.host.is_some_and(|id| id != p.node)
                || self.locked.is_some_and(|id| id != p.node)
                || port.y <= 0.1
            {
                continue;
            }
            let scale = Vec3::new(1., port.y / 0.82, 1.);
            let start = Vec3::new(delta.x, exit.y / scale.y, delta.z);
            // Check the actual tessellated lead, including sag, in metres.
            let mut prev = start * scale;
            let mut length = 0.;
            for i in 1..=80 {
                let next = cable(start, i as f32 / 80.) * scale;
                length += next.distance(prev);
                prev = next;
            }
            options.offer(p.node, delta.length(), start.to_array(), length);
        }
        if let Some((id, start)) = options.finish() {
            self.locked = Some(id);
            self.start = Some(Vec3::from_array(start));
        }
        near
    }
}

// At a V4 the lead leaves the back of an almost horizontal grip. The
// existing scene basis places the inlet at [0, 0.82, 0] before scaling.
const BOOT: Vec3 = Vec3::new(-0.262, 0.839, 0.);

pub fn connector(body: &mut Mesh, lights: &mut Mesh) {
    let socket =
        Mat4::from_translation(Vec3::Y * 0.82) * Mat4::from_rotation_z(std::f32::consts::FRAC_PI_2);
    // Distance out, rise, lateral centre, vertical and lateral half sections.
    body.loft(
        socket,
        &[
            [-0.018, 0., 0., 0.050, 0.034],
            [0.012, 0., 0., 0.052, 0.038],
            [0.025, 0., 0., 0.054, 0.041],
            [0.061, 0., 0., 0.055, 0.041],
            [0.082, 0.004, 0., 0.053, 0.040],
            [0.096, 0.017, 0., 0.041, 0.036],
            [0.112, 0.028, 0., 0.030, 0.033],
            [0.136, 0.031, 0., 0.027, 0.030],
            [0.177, 0.031, 0., 0.027, 0.029],
            [0.210, 0.027, 0., 0.026, 0.028],
            [0.235, 0.023, 0., 0.026, 0.028],
        ],
        0.62,
        32,
        Ink::Gloss(0x171a20),
    );
    body.loft(
        socket,
        &[
            [0.230, 0.024, 0., 0.027, 0.029],
            [0.233, 0.024, 0., 0.028, 0.030],
            [0.252, 0.021, 0., 0.028, 0.030],
            [0.261, 0.019, 0., 0.024, 0.025],
            [0.266, 0.018, 0., 0.022, 0.024],
        ],
        0.81,
        24,
        hex(0x22252c),
    );

    grip_letters(body);
    // Small illuminated T on the inlet, inboard of the hinge.
    let mark = |u: f32, v: f32| Vec3::new(-0.017 + 0.28 * u, 0.835 + v, -0.082 + u);
    for k in [-1., 1.] {
        let mint = hex(0x3eff97);
        lights.limb(mark(0., 0.006), mark(k * 0.0065, 0.005), 0.0008, mint);
        lights.limb(mark(0., 0.003), mark(k * 0.005, 0.002), 0.001, mint);
    }
    lights.taper(
        mark(0., 0.003),
        mark(0., -0.006),
        [0.0017, 0.0003],
        hex(0x3eff97),
    );
}

// Silver lettering follows the crown of the plug. Each stroke is a
// sub-millimetre band, in the same material batch as the rest of the grip.
fn grip_letters(mesh: &mut Mesh) {
    let point = |i: i32, u: f32, v: f32| {
        // Between 112 and 177 mm the sections have a constant crown
        // (rise + radius = 58 mm). The last A is on the curved return.
        let d = 0.150 + i as f32 * 0.0145 + 0.0076 * u;
        let z = (v - 0.5) * 0.0068;
        let y = 0.8785 - (d - 0.177).max(0.) * (5. / 33.);
        Vec3::new(-d, y - z.abs() * 0.028, z)
    };
    let mut stroke = |i, x, y, w, h| {
        mesh.quad(
            point(i, x, y),
            point(i, x + w, y),
            point(i, x, y + h),
            point(i, x + w, y + h),
            Ink::Gloss(0xc1c3c6),
        );
    };
    for i in [-2, -1, 0, 2] {
        stroke(i, 0., 0.82, 1., 0.18);
    }
    stroke(-2, 0.41, 0., 0.18, 0.82);
    for i in [-1, 0] {
        stroke(i, 0., 0., 1., 0.18);
        stroke(i, 0., 0.41, 1., 0.18);
    }
    stroke(0, 0., 0.59, 0.18, 0.23);
    stroke(0, 0.82, 0.18, 0.18, 0.23);
    stroke(1, 0., 0.18, 0.18, 0.82);
    stroke(1, 0., 0., 1., 0.18);
    stroke(2, 0., 0.41, 1., 0.18);
    for x in [0., 0.82] {
        stroke(2, x, 0., 0.18, 0.41);
    }
}

pub fn cable(start: Vec3, t: f32) -> Vec3 {
    // Clear the rear edge before the lead swings towards the port.
    // Scale tangents by segment duration for a continuous derivative.
    let shoulder = start + Vec3::new(-0.255, -0.59, -0.122);
    let bend = Vec3::new(-0.091, -0.36, -0.25);
    let low = Vec3::new(start.x.min(-0.45) - 0.14, 0.32, start.z * 0.34);
    let tangent = Vec3::new(0.21, 0., -0.31);
    let (a, b, c, d, u) = if t < 0.23 {
        (
            start,
            start - Vec3::Y * 0.26 + Vec3::Z * 0.055,
            shoulder - bend * (0.23 / 0.47),
            shoulder,
            t / 0.23,
        )
    } else if t < 0.70 {
        (
            shoulder,
            shoulder + bend,
            low - tangent,
            low,
            (t - 0.23) / 0.47,
        )
    } else {
        (
            low,
            low + tangent * (0.30 / 0.47),
            BOOT - Vec3::new(0.248, 0.052, 0.),
            BOOT,
            (t - 0.70) / 0.30,
        )
    };
    let v = 1. - u;
    a * v * v * v + 3. * b * v * v * u + 3. * c * v * u * u + d * u * u * u
}
