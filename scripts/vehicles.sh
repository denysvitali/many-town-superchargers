#!/usr/bin/env bash
# Run after scripts/reference.sh. Every route, connection and camera is synthetic.
set -euo pipefail
exec 9>out/reference.lock
flock 9
dest=$(mktemp -d out/cars.XXXXXXXX)
trap 'rm -rf "$dest"' EXIT
python3 scripts/vehicles.py --output "$dest"
python3 scripts/vehicle_fit.py --models "$dest" --features --overlays "$dest/outlines" | tee "$dest/fit.txt"
unset NIGHT STATION_CAMERA CONNECTED STATION_FEATURE STATION_VIEWS NODE
export FSDVIZ_MAPS="$PWD/out/cache/maps" LAYOUT="$PWD/out/layout.json"
export LAT=46.2327272 LON=9.0399991 HEADING=63.585
export WIDTH=${WIDTH:-1600} HEIGHT=${HEIGHT:-900}

capture_car() {
    local glb=$1 name=$2 count=$3
    STATION_GLB="$PWD/$dest/$glb.glb" PICTURE="$PWD/$dest/$name.png" \
        out/fsdviz/viewer/target/debug/station
    # Catch cameras inside a wall and repeated captures with a stuck lens.
    python3 - "$dest/$name" "$count" <<'PY'
import os
import sys
from PIL import Image, ImageChops, ImageFilter, ImageStat

shots = set()
for i in range(int(sys.argv[2])):
    path = f"{sys.argv[1]}.{i}.png"
    with Image.open(path) as shot:
        if shot.size != (int(os.environ["WIDTH"]), int(os.environ["HEIGHT"])):
            raise ValueError(f"Unexpected frame dimensions in {path}")
        sample = shot.convert("L").resize((128, 72))
        detail = ImageChops.difference(sample, sample.filter(ImageFilter.GaussianBlur(2)))
        if ImageStat.Stat(detail).mean[0] < 3 or sample.tobytes() in shots:
            raise ValueError(f"Check camera position in {path}")
        shots.add(sample.tobytes())
PY
}

# Keep the original cameras for before/after comparisons.
capture_car model3 model3 3
capture_car cybercab cybercab 3
# Match the reference aspect ratios, camera poses, focal lengths and lens shifts.
WIDTH=1200 HEIGHT=720 STATION_VIEWS="$(python3 scripts/vehicle_fit.py --native model3)" \
    capture_car highland-white highland-white 3
WIDTH=1200 HEIGHT=675 STATION_VIEWS="$(python3 scripts/vehicle_fit.py --native cybercab)" \
    capture_car cybercab cybercab-study 2

# The host, not proximity, supplies both the connection and the physical post.
export LAT=46.2327246 LON=9.0399839 CONNECTED=1 NODE=12860636099
capture_car highland-white connected 3
# Look past the charger at the open door, then between the posts at the lamps.
NIGHT=1 STATION_VIEWS='[
    [[-2.68,1.14,1.142],[-0.8,0.898,0.62],23],
    [[-0.1,1.233,4.98],[0,0.8,0.6],25],
    [[-6.43,1.58,-4.40],[0,0.841,-0.82],31]
]' capture_car highland-white night 3
mkdir -p out/vehicles/outlines
mv "$dest"/outlines/*.png out/vehicles/outlines/
mv "$dest"/*.png "$dest"/*.glb "$dest/fit.txt" "$dest/SHA256SUMS" out/vehicles/
