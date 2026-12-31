"""Install the reference renderer in a disposable many-town source archive."""

import json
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
):
    raise ValueError("expected the reviewed Arbedo V4 layout")
folder = root / "solid/landmarks"
shutil.copyfile(
    Path(__file__).resolve().parents[1] / "integration/stations.rs",
    folder / "stations.rs",
)
posts = [(p["node"], *p["lat_lon"], p["heading"]) for p in layout["posts"]]
if len(posts) != 7 or any(
    type(i) != int or not all(type(v) == float for v in xyz) for i, *xyz in posts
):
    raise ValueError("invalid posts")
(folder / "posts.rs").write_text(f"const POSTS: &[(u64,f64,f64,f64)] = &{posts};\n")


def insert(path, anchor, extra):
    text = path.read_text()
    if extra in text:
        return
    if anchor not in text:
        raise ValueError(f"upstream changed at {anchor}")
    path.write_text(text.replace(anchor, anchor + extra, 1))


insert(folder.with_suffix(".rs"), "mod obj;", "\npub mod stations;")
insert(
    root / "tiles.rs",
    "self.pools.draw(&mut meshes, &local, self.environment);\n        self.canals.draw(&mut meshes, &local);",
    "\n        solid::landmarks::stations::draw(&mut meshes, &local, &surface, self.inputs);",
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
        site.height = 13.8;
        site.levels = 0;
        shell(meshes, local, surface, around, &site, part, false);
        if part == 0 { landmarks::stations::front(meshes, local, surface, &site); }
        return;
    }""",
)
