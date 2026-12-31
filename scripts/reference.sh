#!/usr/bin/env bash
# Disposable source trees only. No credentials, upstream edits or installs.
set -euo pipefail
unset STATION_GLB STATION_CAMERA STATION_FEATURE STATION_VIEWS CONNECTED NODE NIGHT
root=$PWD/out
# The source adapters, map channel and preview directory share one cache.
exec 9>"$root/reference.lock"
flock 9
town=$root/many-town
viewer=$root/fsdviz
cache=$root/cache
export CARGO_PROFILE_DEV_DEBUG=0
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-3}
unpack() {
    local name=$1 revision=$2 path=$root/$1
    if [[ ! -f "$path/.reference-$revision" ]]; then
        mkdir "$path"
        curl -fsSL --retry 3 "https://codeload.github.com/denysvitali/$name/tar.gz/$revision" |
            tar xz --strip-components=1 -C "$path"
        touch "$path/.reference-$revision"
    fi
}
unpack many-town 62010922f2b7c840380406e143b4c9ee3c61d9e5
python3 scripts/region.py out/reference.osm "$cache"
python3 scripts/adapter.py "$town" out/layout.json
(
    cd "$town"
    mkdir -p assets/landmarks
    # Standalone store with no contributed packages.
    test -e assets/landmarks/catalog.textproto || touch assets/landmarks/catalog.textproto
    cargo build --locked -p map-builder -p map-explorer -p map-export
    target/debug/map-builder fetch "$cache/ch/arbedo.toml" --cache "$cache"
    target/debug/map-builder build "$cache/ch/arbedo.toml" --cache "$cache"
    target/debug/map-builder validate --cache "$cache"
    # Verify the compiled geometry, including the new finish, through the
    # standard exporter. This intermediate stays with the local cache.
    target/debug/many-town-export glb --store "$cache/maps" --radius 240 \
        --lat 46.2327246 --lon 9.0399839 --out "$cache/station"
)
python3 scripts/check_export.py out/layout.json "$cache/station/area.glb"
if [[ ${1:-} == --build-only ]]; then exit; fi
views=$(mktemp -d "$root/render.XXXXXXXX")
trap 'rm -rf "$views"' EXIT
scripts/views.sh "$town" "$cache/maps" "$views"
unpack fsdviz d3960cd6971848fa0cc5c40fe7d278043995adfb
python3 scripts/viewer.py "$viewer" "$town"
(cd "$viewer/viewer" && cargo build --features native --bin station)
export FSDVIZ_MAPS=$cache/maps LAYOUT=$root/layout.json WIDTH=896 HEIGHT=512
export LAT=46.2327246 LON=9.0399839 HEADING=63.585 CONNECTED=1 NODE=12860636099
PICTURE=$views/replay.png "$viewer/viewer/target/debug/station"
python3 scripts/check_views.py "$views"
mkdir -p "$root/views"
mv "$views"/*.png "$root/views/"
python3 scripts/gallery.py "$root/views"
