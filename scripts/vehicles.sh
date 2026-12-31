#!/usr/bin/env bash
# Run after scripts/reference.sh. Parked, disconnected synthetic vehicle poses.
set -euo pipefail
exec 9>out/reference.lock
flock 9
python3 scripts/vehicles.py
unset NIGHT STATION_CAMERA CONNECTED
export FSDVIZ_MAPS="$PWD/out/cache/maps" LAYOUT="$PWD/out/layout.json"
export LAT=46.2327272 LON=9.0399991 HEADING=63.585
export WIDTH=${WIDTH:-1600} HEIGHT=${HEIGHT:-900}
for car in model3 cybercab; do
    STATION_GLB="$PWD/out/vehicles/$car.glb" PICTURE="$PWD/out/vehicles/$car.png" \
        out/fsdviz/viewer/target/debug/station
done

# Catch cameras inside a wall and repeated captures with a stuck lens.
python3 - <<'PY'
import os
from pathlib import Path
from PIL import Image, ImageChops, ImageFilter, ImageStat

for car in ("model3", "cybercab"):
    shots = set()
    for i in range(3):
        path = Path(f"out/vehicles/{car}.{i}.png")
        with Image.open(path) as shot:
            if shot.size != (int(os.environ["WIDTH"]), int(os.environ["HEIGHT"])):
                raise ValueError(f"Unexpected frame dimensions in {path}")
            sample = shot.convert("L").resize((128, 72))
            detail = ImageChops.difference(sample, sample.filter(ImageFilter.GaussianBlur(2)))
            if ImageStat.Stat(detail).mean[0] < 5 or sample.tobytes() in shots:
                raise ValueError(f"Check camera position in {path}")
            shots.add(sample.tobytes())
PY
