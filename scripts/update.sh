#!/usr/bin/env bash
# Run from this repository. Only aggregates may leave the research directory.
set -euo pipefail
mkdir -p out
tmp=$(mktemp -d out/run.XXXXXXXX)
trap 'rm -rf "$tmp"' EXIT
get() {
    curl --fail --silent --show-error --retry 3 --retry-connrefused --max-time 180 \
        --user-agent 'many-town-superchargers/0.1 (+https://github.com/denysvitali/many-town-superchargers)' "$1" -o "$2"
}
if [[ -n ${SITES:-} ]]; then
    cp "$SITES" "$tmp/sites.json"
else
    get https://supercharge.info/service/supercharge/allSites "$tmp/sites.json"
fi
if [[ -n ${EXTRACT:-} ]]; then
    cp "$EXTRACT" "$tmp/reference.osm"
else
    get 'https://api.openstreetmap.org/api/0.6/map?bbox=9.025,46.222,9.057,46.244' "$tmp/reference.osm"
fi
python3 scripts/layout.py "$tmp/reference.osm" overrides/286042.json "$tmp/layout.json"
cargo run --locked -- "$tmp/sites.json" "$tmp" "$tmp/layout.json"
python3 scripts/changes.py "$tmp"
date -u '+%FT%TZ' > "$tmp/updated.txt"
mv "$tmp"/* out/
