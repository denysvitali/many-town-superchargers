#!/usr/bin/env bash
# Rebuild the private survey inputs in a fresh clone. Keeps existing snapshots.
# Hand-made reviews come from a bundle, see scripts/evidence.py.
set -euo pipefail
cd "$(dirname "$0")/.."
site=https://denysvitali.github.io/many-town-superchargers
get() {
    [[ -s $2 ]] && return
    mkdir -p "$(dirname "$2")"
    curl --fail --silent --show-error --location --retry 3 --max-time 180 "$1" -o "$2.part"
    mv "$2.part" "$2"
}
get https://supercharge.info/service/supercharge/allSites out/world-feed.json
get "$site/sites.json" out/site/sites.json
# Scenery belongs to the same published snapshot.
python - "$site" > out/scenery.curl <<'PY'
import json, pathlib, sys
for s in json.load(open("out/site/sites.json"))["sites"]:
    path = s.get("scenery")
    if path and not pathlib.Path("out/site", path).is_file():
        print(f'url = "{sys.argv[1]}/{path}"\noutput = "out/site/{path}"')
PY
if [[ -s out/scenery.curl ]]; then
    curl --fail --silent --show-error --retry 3 --create-dirs --parallel --parallel-max 8 \
        --no-progress-meter --config out/scenery.curl
fi
# Tesla's French operator register and its checksum record.
dataset=https://www.data.gouv.fr/api/1/datasets/62ea8cd6af9f2e745fa84023/
get "$dataset" out/irve/metadata.json
get "$(python -c 'import json; print(json.load(open("out/irve/metadata.json"))["resources"][0]["url"])')" out/irve/tesla.csv

# Official German, Dutch and Finnish registers, compared by scripts/registers.py.
if [[ ! -s out/registers/bnetza.csv ]]; then
    page=https://www.bundesnetzagentur.de/DE/Fachthemen/ElektrizitaetundGas/E-Mobilitaet/start.html
    file=$(curl --fail --silent --show-error --location --max-time 60 "$page" |
        grep -oE 'https://data\.bundesnetzagentur\.de/[^"]*/Ladesaeulenregister_BNetzA_[0-9-]+\.csv' | sort -u | tail -1)
    get "$file" out/registers/bnetza.csv
fi
get https://opendata.ndw.nu/charging_point_locations_ocpi.json.gz out/registers/ndw.json.gz
get https://afir.digitraffic.fi/api/charging-network/v1/locations/all out/registers/fintraffic.json

[[ -d studio/node_modules ]] || npm ci --prefix studio --ignore-scripts --no-audit --no-fund
if [[ ! -s out/site/scene.js ]]; then
    python scripts/chargers.py
    python scripts/vehicles.py
    npm run build --prefix studio
    npm run site --prefix studio
fi
cargo build --release --locked --bins
audit=out/surveys/worldwide/hardware.json
target/release/survey out/site/sites.json worldwide all --hardware-only out/world-feed.json
python scripts/conversions.py --fetch --station-refs --irve out/irve/tesla.csv --metadata out/irve/metadata.json
python scripts/atlas.py --conversions out/surveys/worldwide/conversions.json
python scripts/registers.py
for country in Germany Italy; do
    python scripts/aerial_regions.py out/site/sites.json --country "$country" --fetch
    python scripts/aerial_regions.py --inventory out/world-feed.json --country "$country"
done
test -s "$audit"
echo "ready. Fetch aerials with target/release/survey out/site/sites.json BATCH COUNTRIES --hardware-audit $audit --fetch N"
