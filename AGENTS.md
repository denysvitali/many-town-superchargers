Work on main. Keep generated data, real-world fixtures, model binaries and secrets out of Git. Do not add a site coordinate to the render path. Keep provider restrictions in sources.json and check the release allowlist when adding sources. The public explorer takes OSM data only. Show the map when post positions are missing. Keep out/surveys, Find Us snapshots, 3D reviews and Supercharge.info inventory local, outside out/site.

Run cargo fmt --check, cargo clippy --locked --all-targets -- -D warnings, cargo test --locked and python -m unittest discover -s scripts. For visual changes run scripts/reference.sh against disposable archives then run python scripts/check_views.py out/views and inspect the gallery from python scripts/gallery.py out/views.

Use scripts/compare.sh to check the two forum camera fits. Keep reference photographs external. For vehicle changes also run scripts/vehicles.sh and rebuild the offline studio as documented in README.md.
