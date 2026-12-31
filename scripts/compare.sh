#!/usr/bin/env bash
# Run after scripts/reference.sh. Coordinates stay outside the viewer.
set -euo pipefail
exec 9>out/reference.lock
flock 9
dest=$(mktemp -d out/photos.XXXXXXXX)
trap 'rm -rf "$dest"' EXIT
unset NIGHT CONNECTED STATION_FEATURE STATION_STILL_FOCUS_M STATION_STILL_FOV
python3 scripts/vehicles.py
# The seven posts seen from the street. Height uses the draped road.
STATION_STILL_FOV=37.7821 out/many-town/target/debug/map-shot \
    --maps out/cache/maps --above-ground --at 46.23258842,9.0399845,0.507,354.3,9.735 \
    --size 1280x891 --out "$dest/road.png"
# NODE is only a camera anchor. The photo does not establish a connection.
# Eye in metres (vehicle right, up, rear) relative to the fourth post,
# then yaw from vehicle right toward the rear, pitch and vertical FOV in degrees.
FSDVIZ_MAPS="$PWD/out/cache/maps" LAYOUT="$PWD/out/layout.json" \
    LAT=46.23271757 LON=9.03997116 HEADING=63.585 NODE=12860636099 \
    WIDTH=1920 HEIGHT=1440 PICTURE="$PWD/$dest/parked.png" \
    STATION_GLB="$PWD/out/vehicles/model3.glb" \
    STATION_CAMERA='[-3.59432,1.749,-2.881,15.78,-12.68,50.28848]' \
    out/fsdviz/viewer/target/debug/station
mv "$dest/parked.0.png" "$dest/parked.png"
python3 scripts/compare.py "$dest"
mkdir -p out/comparison
mv "$dest"/* out/comparison/
