"""Install the reference renderer in a disposable many-town source archive."""

import json
import math
import sys
from pathlib import Path

from staging import install_copy, install_text

root = Path(sys.argv[1]) / "crates/map-builder/src"
if (Path(sys.argv[1]) / ".git").exists():
    raise ValueError("use a disposable source archive")
layout = json.loads(Path(sys.argv[2]).read_text())
if (
    layout["version"] != 1
    or layout["tesla"] != "286042"
    or layout["generation"] != "v4"
    or layout.get("building") != 1323418860
    or layout.get("reviewed_bearing") != 63.6
):
    raise ValueError("expected the reviewed Arbedo V4 layout")
folder = root / "solid/landmarks"
install_copy(
    Path(__file__).resolve().parents[1] / "integration/stations.rs",
    folder / "stations.rs",
)
posts = [(p["node"], *p["lat_lon"], p["heading"]) for p in layout["posts"]]
if len(posts) != 7 or any(
    type(i) != int or not all(type(v) == float and math.isfinite(v) for v in xyz)
    for i, *xyz in posts
):
    raise ValueError("invalid posts")
hotel = json.loads((Path(__file__).resolve().parents[1] / "overrides/hotel.json").read_text())
apron = hotel["parking_strip"]["ends_m"]
tiers = [(*t["origin"], *t["edge"], t["depth_m"], t["roof_ln02"]) for t in hotel["tiers"]]
if (
    any(type(v) != float or not math.isfinite(v) for row in tiers for v in row)
    or len(apron) != 4
    or not all(type(v) == float and math.isfinite(v) and abs(v) <= 60 for v in apron)
    or type(hotel["street_roof_ln02"]) != float
):
    raise ValueError("invalid roof data")
install_text(
    folder / "posts.rs",
    f"""const POSTS: &[(u64,f64,f64,f64)] = &{posts};
const APRON: [f64; 4] = {apron};
pub const STREET_ROOF: f64 = {hotel["street_roof_ln02"]};
const TIERS: &[(f64,f64,f64,f64,f64,f64)] = &{tiers};
""",
)


def insert(path, anchor, extra, occurrences=1):
    text = path.read_text()
    if anchor + extra in text:
        return
    if text.count(anchor) != occurrences:
        raise ValueError(f"upstream changed at {anchor}")
    path.write_text(text.replace(anchor, anchor + extra, 1))


# The reviewed paving already carries the dividers. Exclude just these
# mapped spaces from the upstream parking paint inference.
bays = sorted(p["bay"] for p in layout["posts"])
if len(set(bays)) != len(posts) or any(type(b) != int or b <= 0 for b in bays):
    raise ValueError("invalid reviewed bay IDs")
markings = root.parents[1] / "map-markings/src"
install_text(markings / "station_bays.rs", f"&{bays}\n")
insert(
    markings / "parking.rs",
    "fn surface(f: &Feature) -> bool {",
    """
    let bays: &[u64] = include!("station_bays.rs");
    if bays.iter().any(|&id| f.id == map_core::Id::new(map_core::Kind::OsmWay, id)) {
        return false;
    }""",
)
insert(folder.with_suffix(".rs"), "mod obj;", "\npub mod stations;")
insert(
    root / "tiles.rs",
    "self.pools.draw(&mut meshes, &local, self.environment);\n        self.canals.draw(&mut meshes, &local);",
    "\n        solid::landmarks::stations::draw(&mut meshes, &local, &surface, self.inputs);",
    occurrences=2,  # fine pass first, then the distant pass
)
insert(
    root / "tiles.rs",
    "for p in &self.environment.platforms {",
    "\n            if solid::landmarks::stations::replaces(p.id) { continue; }",
)
insert(
    root / "solid.rs",
    "if b.polygon.rings.first().is_none_or(|r| r.len() < 3) { return; }",
    """
    if landmarks::stations::hotel(b.id) {
        let mut site = b.clone();
        site.wall_rgb = 0xdddcd3;
        site.roof = map_core::Roof::Flat;
        site.roof_height = 0.;
        let foot = site.polygon.rings[0].iter().map(|&p|surface.at(p)).fold(f64::INFINITY,f64::min);
        site.height = landmarks::stations::STREET_ROOF - foot;
        assert!((12.0..16.5).contains(&site.height), "check vertical datum and hotel height");
        site.levels = 0;
        shell(meshes, local, surface, around, &site, part, false);
        if part == 0 { landmarks::stations::front(meshes, local, surface, &site); }
        return;
    }""",
)

# Use the existing signed metal UV pair for face-space panel coordinates.
insert(
    folder.with_suffix(".rs"),
    "let uv = match (material, self.height) {",
    "\n                (Material::Metal, _) if finish == proto::Finish::Frosted => texture[i],",
)
# Paving participates in the same height raster as road surfaces. Add an
# optional finish to the pinned schema, keeping ordinary paving as fallback.
insert(
    root.parents[2] / "proto/fsdviz/map/v1/map.proto",
    "FINISH_SETTS = 21;",
    "\n  FINISH_PERMEABLE_GRID = 22; // Paving UVs are 1/128 of a grid cell.",
)
insert(
    folder.with_suffix(".rs"),
    "(Material::Metal, _) if finish == proto::Finish::Frosted => texture[i],",
    "\n                (Material::Paving, _) if finish == proto::Finish::PermeableGrid => texture[i],",
)
renderer = root.parents[1] / "map-render/src"
insert(
    renderer / "pack.rs",
    "Ok(Finish::Herringbone | Finish::ExposedAggregate | Finish::Setts",
    " | Finish::PermeableGrid",
)
# map-export matches the complete finish enum. Carry both local UVs
# through the GLB export for offline close-ups, too.
exporter = root.parents[1] / "map-export/src"
materials = exporter / "materials.rs"
insert(
    materials,
    'Finish::Setts => "setts",',
    '\n        Finish::PermeableGrid => "permeable-grid",',
)
insert(
    materials,
    "Finish::Herringbone | Finish::ExposedAggregate | Finish::Setts",
    " | Finish::PermeableGrid",
)
insert(
    materials,
    "match finish {\n        Finish::Unspecified => {}",
    """
        Finish::Frosted if material == Material::Metal => {
            color = [0.73, 0.77, 0.79];
            alpha = 1.;
            roughness = 0.29;
            metallic = 0.;
        }""",
)
insert(
    exporter / "glb.rs",
    "buf.normals.push(smooth[idx].to_array());\n                    let uv = if ",
    """material == Material::Metal && finish == Finish::Frosted {
                        tris.vertices[idx].uv.map(|v| v as f32 / 8192.)
                    } else if material == Material::Paving && finish == Finish::PermeableGrid {
                        tris.vertices[idx].uv.map(|v| v as f32 / 128.)
                    } else if """,
)
shader = renderer / "shaders/tile.wgsl"
cover = (Path(__file__).resolve().parents[1] / "integration/cover.wgsl").read_text()


def shader_section(start, end, body):
    # Replace just our section, including the earlier plain enamel branch
    # in cached archives. Fail on unexpected edits to the pinned upstream.
    text = shader.read_text()
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError(f"upstream changed at {start}")
    a = text.index(start) + len(start)
    b = text.index(end, a)
    if text[a:b] != body:
        shader.write_text(text[:a] + body + text[b:])


insert(shader, "const SETTS = 21u;", "\nconst PERMEABLE_GRID = 22u;")
grid = (Path(__file__).resolve().parents[1] / "integration/paving.wgsl").read_text()
shader_section(
    "const PERMEABLE_GRID = 22u;",
    "\nconst LOCAL_GRID = 256u;",
    "\n" + grid + "\n// The first 256 values in kind.z on paving are street directions.",
)
insert(
    shader,
    "let stain = 0.26 * patches(p, 2.7, foot) + 0.14 * patches(p, 0.6, foot) + 0.18 * patches(p, 11.0, foot);",
    """
    if (in.kind.z == LOCAL_GRID + PERMEABLE_GRID) {
        return permeable(uv, in.rgb, detail, stain, foot);
    }""",
)
shader_section("const FROSTED = 4u;", "\nconst TIMBER = 5u;", "\n" + cover)
shader_section(
    "out.aside = f32(b >> 16u) * 0.01;",
    "\n    out.kind = vec3u(material,",
    """
    if (material == METAL && (a.w >> 24u) == FROSTED) {
        out.along = (along - 32768.0) / 8192.0;
        out.aside = (f32(b >> 16u) - 32768.0) / 8192.0;
        if ((a.w & 0xf8f8f8u) == 0xe0e0e8u) {
            let bits = ((a.w >> 10u) & 448u) | ((a.w >> 5u) & 56u) | (a.w & 7u);
            let angle = f32(bits) * PI / 256.0;
            let axis = vec2f(cos(angle), sin(angle));
            let s = out.along / 0.34;
            let slope = (0.110 * s + 0.248 * s * pow(abs(s), 6.0)) / 0.34;
            let dir = normalize(axis + slope * vec2f(axis.y, -axis.x));
            out.normal = vec3f(dir.x, 0., dir.y);
            out.rgb = linear(vec3f(0.88, 0.895, 0.91));
        }
    }""",
)
shader_section(
    "let finish = in.kind.z;\n    let upright_boards = finish == VERTICAL_TIMBER;",
    "\n    let uv = select(plane, plane.yx, upright_boards);",
    """
    let panel = vec2f(in.along, in.aside);
    let panel_dx = dpdx(panel);
    let panel_dy = dpdy(panel);""",
)
shader_section(
    "gloss = 0.07 + 0.025 * streak;",
    "\n    } else if (finish == FROSTED) {",
    """
    } else if (finish == FROSTED && in.kind.x == METAL) {
        let grain = finish_at(uv, 2.2).g;
        let lens = v4_lens(panel, panel_dx, panel_dy);
        let base = tint(in, vec3f(0.7));
        let dirt = exp(-max(panel.y, 0.0) * 4.2);
        relief = 0.012 * grain;
        open *= 1.0 - 0.15 * dirt;
        out.albedo = v4_diffuse(base, lens)
            * (0.94 + 0.04 * streak + 0.075 * grain - 0.12 * dirt);
        out.glow = v4_light(lens);
        gloss = 0.126 - 0.089 * lens.x;""",
)
insert(
    root.parents[1] / "map-render/src/shaders/tile.wgsl",
    "in.kind.x == METAL && finish != RIBBED",
    " && finish != FROSTED",
)

shader_section(
    "fn fs_reflected_tile(in: TileOut) -> @location(0) vec4f {",
    "\n    if (in.kind.x == WATER && frame.facing.w < 0.5)",
    """
    let face = vec2f(in.along, in.aside);
    let dx = dpdx(face);
    let dy = dpdy(face);
    if (in.kind.x == METAL && in.kind.z == FROSTED) {
        let lens = v4_lens(face, dx, dy);
        return reflected_colour(in.rel, upright(in), v4_diffuse(in.rgb, lens), v4_light(lens));
    }""",
)

# Opt-in optical finish for offline stills only. The normal pipeline has
# neither the extra taps nor an alpha change. Never enable in the car.
install_copy(
    Path(__file__).resolve().parents[1] / "integration/lens.wgsl",
    shader.with_name("lens.wgsl"),
)
insert(
    shader.parents[1] / "pipelines.rs",
    "let mut code = parts.concat();",
    r"""
    #[cfg(not(target_arch = "wasm32"))]
    if let Ok(value) = std::env::var("STATION_STILL_FOCUS_M") {
        let focus = value.parse::<f32>().expect("focus distance");
        assert!((0.2..100.).contains(&focus));
        let start = "return encoded(mix(c, haze_colour(ray), haze(ray, d)) + shafts(ray, d));";
        let end = format!("let depth = (frame.clip * vec4f(rel, 1.)).w;
            let coc = smoothstep(0.045, 0.92, abs(1. - {focus:.5} / max(0.01, depth)));
            return vec4f(encoded(mix(c, haze_colour(ray), haze(ray, d)) + shafts(ray, d)).rgb, coc);");
        code = code.replace(start, &end);
        if code.contains("fn fs_finish(") {
            code = code.replace("let c = tap(in.uv).rgb;", "let c = still(in.uv);");
            code.push_str(include_str!("shaders/lens.wgsl"));
        }
    }""",
)
insert(
    root.parents[1] / "map-explorer/src/camera.rs",
    "pub fn fov(&self) -> f64 {",
    """
        #[cfg(not(target_arch = "wasm32"))]
        if let Ok(value) = std::env::var("STATION_STILL_FOV") {
            let degrees = value.parse::<f64>().expect("vertical field of view");
            assert!((8.0..100.).contains(&degrees));
            return degrees.to_radians();
        }""",
)
# Low, warm key against cool fill. Use the same many-town light uniforms
# for the dome, specular response, lamp power and reflection caches.
insert(
    root.parents[1] / "map-explorer/src/bin/map-shot.rs",
    '"--night" => o.light = Light::NIGHT,',
    """
                "--twilight" => o.light = Light {
                    toward: glam::Vec3::new(-0.976, 0.15, -0.16),
                    sun: glam::Vec3::new(0.34, 0.21, 0.165),
                    sky: glam::Vec3::new(0.055, 0.090, 0.174),
                    ground: glam::Vec3::new(0.042, 0.043, 0.066),
                    bounce: glam::Vec3::new(0.045, 0.06, 0.09),
                    haze: glam::Vec3::new(0.066, 0.093, 0.16),
                    dome: glam::Vec3::new(0.18, 0.24, 0.4),
                    lamps: 0.52, dark: 0.61, adapt: false,
                    ..Light::NIGHT
                },""",
)
