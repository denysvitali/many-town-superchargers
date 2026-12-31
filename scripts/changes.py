"""Reject truncated imports and record changes locally between good snapshots."""

import json
import sys
from collections import Counter
from pathlib import Path


def read(path):
    return {r["id"]: r for r in json.loads(path.read_text())["stations"]}


directory = Path(sys.argv[1])
current = read(directory / "inventory.json")
previous = directory.parent / "inventory.json"
fields = ["status", "stalls", "capacity", "powerKilowatt", "lat_lon_e7"]
changes = {}
if previous.exists():
    old = read(previous)
    for key in sorted(current.keys() | old.keys()):
        if key not in old:
            changes[key] = "new"
        elif key not in current:
            changes[key] = "missing"
        else:
            changed = {
                k: [old[key].get(k), current[key].get(k)]
                for k in fields
                if old[key].get(k) != current[key].get(k)
            }
            if changed:
                changes[key] = changed
counts = Counter(r["country"] for r in current.values())
for row in Path("coverage.md").read_text().splitlines():
    cells = row.split("|")
    if len(cells) != 16 or not cells[1].isdigit() or cells[0] == "Total":
        continue
    code = next(
        k
        for k, v in json.loads(Path("countries.json").read_text()).items()
        if v == cells[0]
    )
    if counts[code] < 0.95 * int(cells[1]):
        raise ValueError(f"Review coverage loss in {code}")
(directory / "changes.json").write_text(json.dumps(changes, sort_keys=True) + "\n")
