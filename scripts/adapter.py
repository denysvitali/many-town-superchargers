"""Install the reference renderer in a disposable many-town source archive."""

import json
import math
import shutil
import sys
from pathlib import Path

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
shutil.copyfile(
    Path(__file__).resolve().parents[1] / "integration/stations.rs",
    folder / "stations.rs",
)
posts = [(p["node"], *p["lat_lon"], p["heading"]) for p in layout["posts"]]
if len(posts) != 7 or any(
    type(i) != int or not all(type(v) == float and math.isfinite(v) for v in xyz)
    for i, *xyz in posts
):
    raise ValueError("invalid posts")
hotel = json.loads(
    (Path(__file__).resolve().parents[1] / "overrides/hotel.json").read_text()
)
apron = hotel["parking_strip"]["ends_m"]
tiers = [
    (*t["origin"], *t["edge"], t["depth_m"], t["roof_ln02"]) for t in hotel["tiers"]
]
if (
    any(type(v) != float or not math.isfinite(v) for row in tiers for v in row)
    or len(apron) != 4
    or not all(type(v) == float and math.isfinite(v) and abs(v) <= 60 for v in apron)
    or type(hotel["street_roof_ln02"]) != float
):
    raise ValueError("invalid roof data")
(folder / "posts.rs").write_text(f"""const POSTS: &[(u64,f64,f64,f64)] = &{posts};
const APRON: [f64; 4] = {apron};
pub const STREET_ROOF: f64 = {hotel["street_roof_ln02"]};
const TIERS: &[(f64,f64,f64,f64,f64,f64)] = &{tiers};
""")


def insert(path, anchor, extra, occurrences=1):
    text = path.read_text()
    if anchor + extra in text:
        return
    if text.count(anchor) != occurrences:
        raise ValueError(f"upstream changed at {anchor}")
    path.write_text(text.replace(anchor, anchor + extra, 1))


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

# Coated sheet metal gets a broad, low gloss highlight. Leave translucent
# acoustic screens (frosted wall) and bare brushed metal on their own paths.
insert(
    root.parents[1] / "map-render/src/shaders/tile.wgsl",
    "gloss = 0.07 + 0.025 * streak;",
    """
    } else if (finish == FROSTED && in.kind.x == METAL) {
        let grain = finish_at(uv, 2.2).g;
        relief = 0.015 * grain;
        out.albedo = tint(in, vec3f(0.7)) * (0.925 + 0.038 * streak + 0.10 * grain);
        gloss = 0.054;""",
)
insert(
    root.parents[1] / "map-render/src/shaders/tile.wgsl",
    "in.kind.x == METAL && finish != RIBBED",
    " && finish != FROSTED",
)
