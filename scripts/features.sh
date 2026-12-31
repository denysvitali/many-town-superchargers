#!/usr/bin/env bash
# Native, opt-in product photography. Build the reference store first.
set -euo pipefail
unset STATION_GLB STATION_VIEWS STATION_CAMERA NIGHT CONNECTED NODE
exec 9>out/reference.lock
flock 9
dest=$(mktemp -d out/stills.XXXXXXXX)
trap 'rm -rf "$dest"' EXIT
shot=out/many-town/target/debug/map-shot
capture() {
    local name=$1 focus=$2 fov=$3
    shift 3
    STATION_STILL_FOCUS_M="$focus" STATION_STILL_FOV="$fov" \
        "$shot" --maps out/cache/maps --above-ground --size 1920x900 \
        "$@" --out "$dest/$name.png"
}
capture last-light 1.51 26 --twilight --at 46.232745221,9.039959948,1.45,185,8
capture after-dark 1.52 24 --night --at 46.232715875,9.039954380,1.56,357,5
capture enamel 1.18 17 --sunset --at 46.232742754,9.039955803,1.62,181,2
# Synthetic connection in the native viewer. Keep its normal camera finish.
python3 scripts/vehicles.py --output "$dest"
STATION_GLB="$PWD/$dest/highland-white.glb" \
    FSDVIZ_MAPS="$PWD/out/cache/maps" LAYOUT="$PWD/out/layout.json" \
    WIDTH=1920 HEIGHT=1080 LAT=46.2327246 LON=9.0399839 HEADING=63.585 \
    CONNECTED=1 NODE=12860636099 NIGHT=1 STATION_FEATURE=1 \
    PICTURE="$PWD/$dest/charging.png" out/fsdviz/viewer/target/debug/station
python3 scripts/check_views.py out/views "$dest"
mkdir -p out/features
mv "$dest"/*.png out/features/
