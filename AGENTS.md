Work on main. Keep generated data, real-world fixtures, model binaries and secrets out of Git. Do not add a site coordinate to the render path. Keep provider restrictions in sources.json and check the release allowlist when adding sources.

Run cargo fmt --check, cargo clippy --locked --all-targets -- -D warnings, cargo test --locked and python -m unittest discover -s scripts. For visual changes run scripts/reference.sh against disposable archives and inspect connected and disconnected captures.
