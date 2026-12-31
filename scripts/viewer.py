"""Wire an offscreen capture binary into an unpacked fsdviz archive only."""

import re
import sys
from pathlib import Path

from staging import install_copy, install_text

root = Path(sys.argv[1]) / "viewer"
town = Path(sys.argv[2]).resolve()
adapter = Path(__file__).resolve().parents[1] / "integration"
if (root.parent / ".git").exists():
    raise ValueError("use a disposable source archive")


def edit(file, before, after):
    path = root / file
    data = path.read_text()
    if after in data:
        return
    if data.count(before) != 1:
        raise ValueError(f"upstream change in {file}: {before}")
    path.write_text(data.replace(before, after))


manifest = root / "Cargo.toml"
data = re.sub(
    r'^(map-[a-z]+) = \{ (?:git = "[^"]+", rev = "[^"]+"|path = "[^"]+")',
    lambda m: f'{m[1]} = {{ path = "{town}/crates/{m[1]}"',
    manifest.read_text(),
    flags=re.MULTILINE,
)
install_text(manifest, data.replace('["std", "gles", "wgsl"', '["std", "vulkan", "gles", "wgsl"'))
# Read the standard scalar clearcoat strength on painted panels. Keep the
# renderer's existing lighting model and its overrides for stock vehicles.
edit(
    "Cargo.toml",
    'features = ["names", "extras", "KHR_materials_unlit"]',
    'features = ["names", "extras", "extensions", "KHR_materials_unlit"]',
)
edit(
    "src/render/glb.rs",
    "materials.push(params.restyle(ego));",
    """let mut material = params.restyle(ego);
        if let Some(coat) = m.extension_value("KHR_materials_clearcoat")
            .and_then(|ext| ext.get("clearcoatFactor")).and_then(|f| f.as_f64()) {
            material.clearcoat = coat.clamp(0., 1.) as f32;
        }
        materials.push(material);""",
)
# A constant emission term for the new glTF light guides. Leave the
# renderer's texture atlases and runtime brake/indicator masks alone.
# One extra vec4 in the material uniform serves both lighting paths.
material = "src/render/material.rs"
edit(
    material,
    "pub clearcoat: f32,",
    "pub clearcoat: f32,\n    pub optics: [f32; 4],",
)
edit(material, "clearcoat: 0.0,", "clearcoat: 0.0,\n            optics: [0.; 4],")
edit(material, "lamp: self.lamp,", "lamp: self.lamp,\n            optics: self.optics,")
edit(
    material,
    "pub flags: [f32; 4],\n    pub lamp: Lamp,",
    "pub flags: [f32; 4],\n    pub lamp: Lamp,\n    pub optics: [f32; 4],",
)
edit(
    "src/render/glb.rs",
    "let params = MaterialParams {",
    """let strength = m.extension_value("KHR_materials_emissive_strength")
            .and_then(|e| e.get("emissiveStrength")?.as_f64())
            .filter(|_| m.emissive_texture().is_none())
            .unwrap_or(0.).clamp(0., 16.) as f32;
        let [r, g, b] = m.emissive_factor().map(|v| v * strength);
        let spread = m.extension_value("KHR_materials_clearcoat")
            .and_then(|e| e.get("clearcoatRoughnessFactor")?.as_f64())
            .unwrap_or(0.).clamp(0., 1.) as f32;
        let params = MaterialParams {
            optics: [r, g, b, spread * spread],""",
)
model_shader = "src/render/shaders/model.wgsl"
edit(model_shader, "    lamp: Lamp,", "    lamp: Lamp,\n    optics: vec4f,")
edit(
    model_shader,
    "mix(roughness * roughness, 0.002, coat)",
    "mix(roughness * roughness, max(0.002, material.optics.w), coat)",
)
for lighting in (
    "body * base.a * contact + shine",
    "((direct + ambient) * base.a + reflection + coat) * contact",
):
    edit(
        model_shader,
        f"var lit = {lighting};",
        f"var lit = {lighting} + base.a * material.optics.rgb;",
    )
edit(
    model_shader,
    "+ probe * 0.065;",
    "+ probe * 0.065 + material.optics.rgb * 0.48;",
)
gpu = "src/render/gpu.rs"
edit(
    gpu,
    '#[cfg(all(test, feature = "native"))]\n    pub fn dummy',
    '#[cfg(feature = "native")]\n    pub fn dummy',
)
edit(
    gpu,
    "desc.backends = wgpu::Backends::NOOP;\n        desc.backend_options.noop.enable = true;",
    "desc.backends = wgpu::Backends::VULKAN;",
)
edit(
    gpu,
    "size, self.config.format, wgpu::TextureUsages::RENDER_ATTACHMENT)",
    "size, self.config.format, wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::COPY_SRC)",
)
edit(
    gpu,
    "if let Some(surface) = frame.surface { self.queue.present(surface); }",
    "if let Some(surface) = frame.surface { self.queue.present(surface); } else { save(self, &frame.texture); }",
)
edit(gpu, "impl Gpu {", 'include!("pixels.rs");\nimpl Gpu {')
assets = "src/render/assets.rs"
edit(
    assets,
    "    let ours = match asset {",
    """    let ours = match asset {
        Asset::Generic => model!("car"),
        Asset::Pedestrian => model!("pedestrian"),""",
)
edit(
    assets,
    "if cfg!(not(test)) && Asset::VEHICLES[..5].contains(&asset)",
    "if false && Asset::VEHICLES[..5].contains(&asset)",
)
edit("src/ui/mod.rs", "mod scene;", "pub mod scene;")
edit(
    "src/ui/scene.rs",
    "mod charging;",
    'mod charging;\ninclude!("scene/station_capture.rs");',
)
for name, dest in [
    ("pixels", "render/pixels"),
    ("capture", "ui/scene/station_capture"),
]:
    install_copy(adapter / (name + ".rs"), root / "src" / (dest + ".rs"))
bin_dir = root / "src/bin"
bin_dir.mkdir(exist_ok=True)
install_text(bin_dir / "station.rs", "fn main(){fsd_viewer::ui::scene::capture()}\n")

edit(
    "src/render/world.rs",
    "impl World {",
    """impl World {
    pub fn station(&self, pos:[f64;2], heading:f64)->Option<(Vec3,Vec3)>{
        let place=self.place?;
        let [lat,lon]=pos.map(f64::to_radians);
        let h=self.height((lat,lon))?;
        let point=place.scene.transform_point3(place.pose.relative(geo::ecef(lat,lon,h)));
        let (s,c)=(heading as f32).to_radians().sin_cos();
        Some((point,place.scene.transform_vector3(Vec3::new(s,0.,-c)).normalize()))
    }
""",
)
charging = "src/ui/scene/charging.rs"
install_copy(adapter / "mapped.rs", root / "src/ui/scene/charging/mapped.rs")
selection = root / "src/ui/scene/charging/mapped/selection.rs"
selection.parent.mkdir(exist_ok=True)
install_copy(adapter.parent / "src/selection.rs", selection)
edit(charging, "mod bay;", "mod bay;\nmod mapped;")
edit(
    charging,
    "pub(super) struct Charging {",
    "pub(super) struct Charging {\n    pub mapped:mapped::Match,\n    cached:Option<Vec3>,",
)
edit(
    charging,
    "fn equipment(kind: Charger)",
    "fn equipment(kind: Charger, start:Option<Vec3>)",
)
edit(
    charging,
    "if kind == Charger::Supercharger {\n        v4(&mut body, &mut lights);\n    } else {\n        pedestal(kind, &mut body, &mut lights);\n    }",
    """if start.is_none(){
        if kind == Charger::Supercharger {v4(&mut body,&mut lights)}else{pedestal(kind,&mut body,&mut lights)}
    }""",
)
edit(
    charging,
    "(cable(kind, i as f32 / 80.), 0.023)",
    "(sample(kind,start,i as f32/80.),0.023)",
)
edit(
    charging,
    "    let grip = Ink::Gloss(0x232932);",
    """    if start.is_some() {
        mapped::connector(&mut body, &mut lights);
        return (body, lights);
    }
    let grip = Ink::Gloss(0x232932);""",
)
edit(
    charging,
    "impl Charging {",
    """fn sample(kind:Charger,start:Option<Vec3>,t:f32)->Vec3{
    start.map_or_else(||cable(kind,t),|v|mapped::cable(v,t))
}
impl Charging {""",
)
edit(
    charging,
    "let layout = connection.zip(port);",
    """let nearby=self.mapped.update(r,connection,port);
        self.mapped.holsters(r);
        let start=self.mapped.start;
        let moved=match (self.cached,start){
            (Some(a),Some(b))=>a.distance(b)>0.01,
            (a,b)=>a!=b,
        };
        let layout = connection.zip(port).filter(|_|!nearby||start.is_some());""",
)
edit(
    charging,
    "Some((old, ids)) if old == kind => ids,",
    "Some((old, ids)) if old == kind && !moved => ids,",
)
edit(
    charging,
    "= equipment(kind);",
    "= equipment(kind,start);\n                self.cached=start;",
)
edit(
    charging,
    "basis.transform_point3(cable(kind, u.clamp(0., 1.)))",
    "basis.transform_point3(sample(kind,self.cached,u.clamp(0., 1.)))",
)
edit(
    charging,
    "if !changed { return; }",
    """if start.is_some(){
            if changed || moved {
                r.charging_bays=None;
                if let Some(row)=&self.row{row.place(r,&[],&[]);}
                set_instances(r,ids[3],&[]);
            }
            return
        }
        if !changed && !moved { return; }""",
)
scene = "src/ui/scene.rs"
call = "self.charging.place(&mut r, connection, placed.port, seconds);"
edit(scene, call, "// Connect after the current map transform is available.")
edit(
    scene,
    "if self.fps_meter.is_none() {",
    call
    + """
        let mapped = self.charging.mapped.start.is_some();
        if let Some(world) = &mut r.world { world.mapped_post = mapped; }
        r.camera.frame_post(connection.is_some(), mapped);
        if self.fps_meter.is_none() {""",
)
edit(
    "src/render/camera.rs",
    "impl CameraRig {",
    """impl CameraRig {
    pub fn station_shot(&mut self, eye: [f32;3], target: [f32;3]) {
        let relative = |[x,y,z]:[f32;3]| [x,y,z-self.center_z];
        self.fixed = Some(Shot::new(relative(eye),relative(target)));
    }
""",
)

edit(
    "src/render/camera.rs",
    "    pub fn new(view: View, aspect: f32) -> CameraRig {",
    """    pub fn station_lens(&mut self, degrees:f32) {
        assert!((8.0..100.).contains(&degrees));
        let lens = &mut self.orbit.lens;
        lens.zoom = (Lens::base_fov(lens.aspect).to_radians()*0.5).tan()
            / (degrees.to_radians()*0.5).tan();
    }

    pub fn new(view: View, aspect: f32) -> CameraRig {""",
)
# Photo calibration is opt-in for the offscreen rig. Apply sensor roll
# before projection and the principal point in normalized device coordinates.
camera = "src/render/camera.rs"
edit(
    camera,
    "    fixed: Option<Shot>,",
    "    fixed: Option<Shot>,\n    pub station_optics: [f32; 3],",
)
edit(
    camera,
    "    fixed: (view == View::Driver).then_some(shot),",
    "    fixed: (view == View::Driver).then_some(shot),\n            station_optics: [0.; 3],",
)
edit(
    camera,
    "glam::camera::rh::view::look_at_mat4(self.eye(), self.target(), Vec3::Y)",
    """let m = glam::camera::rh::view::look_at_mat4(self.eye(), self.target(), Vec3::Y);
        let [roll, _, _] = self.station_optics;
        if roll == 0. { m } else { Mat4::from_rotation_z(-roll) * m }""",
)
edit(
    camera,
    "self.lens().reaching(self.far) * self.view_matrix()",
    """let m = self.lens().reaching(self.far) * self.view_matrix();
        let [_, x, y] = self.station_optics;
        if x == 0. && y == 0. { m } else { Mat4::from_translation(Vec3::new(x,y,0.)) * m }""",
)
# When a fine tile replaces distant terrain under a stationary vehicle,
# resample the centre too. Keep the selected deck in a multi-storey site.
edit(
    "src/render/world.rs",
    "let wall = (h - near).abs() > most;",
    """let wall = (h - near).abs() > most && !(r == 0 && (h - near).abs() < 2.2);""",
)
edit(
    "src/render/world.rs",
    "self.field = self.laying.take();",
    "self.field = self.laying.take(); self.revision = self.revision.wrapping_add(1);",
)
edit("src/render/world.rs", "pub struct World {", "pub struct World {\n    revision:u64,")
edit(
    "src/render/world.rs",
    "field.of(), &field.heights",
    "(field.of().0 ^ self.revision, field.of().1), &field.heights",
)
edit(
    "src/render/world.rs",
    "map, renderer, ground: Ground::default()",
    "revision:0, map, renderer, ground: Ground::default()",
)

# At this exposed, mapped installation the stock cutaway eats both the paving
# and the next post. Look from the aisle on connection, preserve user orbits.
camera = "src/render/camera.rs"
world = "src/render/world.rs"
edit(camera, "    charging: bool,", "    charging: bool,\n    mapped_post: bool,")
edit(
    camera,
    "    charging: false,",
    "    charging: false,\n            mapped_post: false,",
)
edit(
    camera,
    "if self.charging != connected {",
    """self.frame_post(connected, connected && self.mapped_post);
    }
    pub fn frame_post(&mut self, connected: bool, mapped: bool) {
        if self.charging != connected || self.mapped_post != mapped {
            self.mapped_post = mapped;""",
)
edit(
    camera,
    "let eye = target + Vec3::new(-1., 0.77, 0.78).normalize() * distance;",
    """let direction = if self.mapped_post { Vec3::new(-1., 0.38, -0.32) }
                else { Vec3::new(-1., 0.77, 0.78) };
            let eye = target + direction.normalize() * distance;""",
)
edit(world, "    revision:u64,", "    revision:u64,\n    pub mapped_post:bool,")
edit(world, "revision:0, map,", "mapped_post:false, revision:0, map,")
edit(
    world,
    "sight: scene.focus.map_or",
    "sight: scene.focus.filter(|_| !self.mapped_post).map_or",
)

# The native generic car uses Shell for the painted body. Honour the
# requested finish in the photo harness just as a detailed asset would.
edit(
    "src/render/material.rs",
    "let rgb = if m.role == Role::Paint {",
    'let rgb = if m.role == Role::Paint || (m.role == Role::Shell && std::env::var_os("STATION_CAMERA").is_some()) {',
)

# Load generated, rigged cars only in the disposable native capture build.
edit(
    assets,
    "    // No controller: ours stand in for the car's.",
    """    if asset == Asset::Custom {
        let path = std::env::var_os("STATION_GLB").ok_or("missing STATION_GLB")?;
        return std::fs::read(path).map_err(|e| e.to_string());
    }
    // No controller: ours stand in for the car's.""",
)
