## Goal

Build and maintain a photorealistic, geographically accurate 3D map of every Tesla Supercharger worldwide. Automate discovery, evidence collection, reconstruction and verification so new sites and upgrades can be mapped without hand-building each scene.

Europe is the first milestone. Prioritize every open or expanding European site before expanding the reconstruction campaign worldwide. Maintain the existing global map throughout.

Read PROGRESS.md at the start of each mapping session. Update it after each batch with the snapshot date, scope, verified counts, remaining gaps and next work. Keep partial coverage separate from completed sites.

A site is complete only when current evidence verifies charger count, models, positions, orientation and mounting, the full parking layout including ordinary rows, markings and access lanes, and the surrounding buildings, equipment and landscaping. Compare overhead and eye-level renders with dated aerial imagery and site photos. Use as-built plans where available.

Keep missing sites, map-only entries, approximate scenes and unresolved discrepancies in the work queue. Track verified sites against the worldwide inventory. A successful deployment or a coverage report does not complete this goal. Improve the pipeline and rerun it across affected sites.

## Working rules

Work on main. Keep generated data, real-world fixtures, model binaries and secrets out of Git. Do not add a site coordinate to the render path. Keep provider restrictions in sources.json and check the release allowlist when adding sources. The public explorer takes OSM data only. Show the map when post positions are missing. Keep out/surveys, Find Us snapshots, 3D reviews and Supercharge.info inventory local, outside out/site.

Run cargo fmt --check, cargo clippy --locked --all-targets -- -D warnings, cargo test --locked and python -m unittest discover -s scripts. For visual changes run scripts/reference.sh against disposable archives then run python scripts/check_views.py out/views and inspect the gallery from python scripts/gallery.py out/views.

Use scripts/compare.sh to check the two forum camera fits. Keep reference photographs external. For vehicle changes also run scripts/vehicles.sh and rebuild the offline studio as documented in README.md.
