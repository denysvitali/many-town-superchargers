#!/usr/bin/env bash
# Process one country at a time. Keep public data independent of the inventory.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for region in "$@"; do
    [[ "$region" =~ ^[a-z-]+$ ]]
    url="https://download.geofabrik.de/europe/$region-latest.osm.pbf"
    file="$tmp/$region.osm.pbf"
    curl -fsSL --retry 3 --retry-connrefused "$url.md5" -o "$tmp/checksum"
    read -r checksum _ < "$tmp/checksum"
    [[ "$checksum" =~ ^[0-9a-f]{32}$ ]]
    curl -fsSL --retry 3 --retry-connrefused "$url" -o "$file"
    printf '%s  %s\n' "$checksum" "$file" | md5sum -c -
    python3 scripts/regional.py --out out/osm-public "$file"
    rm "$file"
done
