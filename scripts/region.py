"""Stage a local OSM XML snapshot for map-ingest's existing PBF reader."""

import hashlib
import sys
from pathlib import Path

import osmium

source, cache = map(Path, sys.argv[1:])
pbf = cache / "osm/arbedo.osm.pbf"
pbf.parent.mkdir(exist_ok=True, parents=True)
with osmium.SimpleWriter(pbf, overwrite=True) as writer:
    for obj in osmium.FileProcessor(source):
        writer.add(obj)
region = cache / "ch/arbedo.toml"
region.parent.mkdir(exist_ok=True)
region.write_text(f'''id = "ch-arbedo"
country = "CH"
name = "Arbedo-Castione"
columns = [[8603,5813,5813]]
start = [46.23273,9.03995,60.0]
backdrop = 0.0
[osm]
url = "https://api.openstreetmap.org/api/0.6/map?bbox=9.025,46.222,9.057,46.244#/arbedo.osm.pbf"
md5 = "{hashlib.md5(pbf.read_bytes()).hexdigest()}"
''')
