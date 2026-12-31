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
            let mut line = vec![(Vec3::new(0., 1.92, -0.376), 0.021)];
            for i in 0..=16 {
                let t = std::f32::consts::PI * i as f32 / 16.;
                line.push((
                    Vec3::new(
                        -0.116 * t.sin(),
                        0.492 - 0.138 * t.sin(),
                        -0.483 + 0.10 * t.cos(),
                    ),
                    0.021,
                ));
            }
            line.extend([
                (Vec3::new(0., 0.878, -0.531), 0.029),
                (Vec3::new(0., 1.011, -0.451), 0.051),
            ]);
            mesh.tube(&line, 10, hex(0x181b1f));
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
            let exit = Vec3::new(foot.x, 1.92, foot.z) + forward * 0.376;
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

pub fn cable(start: Vec3, t: f32) -> Vec3 {
    // Two cubics with a shared low tangent. Route outside the left body panel.
    let low = Vec3::new(start.x.min(-0.45) - 0.12, 0.21, start.z * 0.37);
    let tangent = Vec3::new(0.07, 0., -0.19);
    let (a, b, c, d, u) = if t < 0.65 {
        (
            start,
            start - Vec3::Y * 1.1 - Vec3::Z * 0.12,
            low - tangent,
            low,
            t / 0.65,
        )
    } else {
        (
            low,
            low + tangent * (0.35 / 0.65),
            HANDLE - Vec3::new(0.14, 0.24, 0.),
            HANDLE,
            (t - 0.65) / 0.35,
        )
    };
    let v = 1. - u;
    a * v * v * v + 3. * b * v * v * u + 3. * c * v * u * u + d * u * u * u
}
