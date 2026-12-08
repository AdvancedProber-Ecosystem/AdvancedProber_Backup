#!/usr/bin/env python3
"""Write manifests/advancedprober-<snapshot>.json from /tmp/row-counts.txt.

The counts come from scripts/remote-row-counts.sh; excluded tables are dropped
defensively even though the SQL already filters nothing out.
"""

from __future__ import annotations

import json
import pathlib
import sys

EXCLUDED = {"tokens", "operator_login_challenges", "upload_30s_logs"}
COUNTS = pathlib.Path("/tmp/row-counts.txt")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: record-manifest.py <snapshot timestamp>")
    snapshot = sys.argv[1]

    tables: list[dict] = []
    for line in COUNTS.read_text().splitlines():
        if "|" not in line:
            continue
        name, rows = line.split("|", 1)
        name, rows = name.strip(), rows.strip()
        if not name or name in EXCLUDED:
            continue
        try:
            tables.append({"name": name, "rows": int(rows)})
        except ValueError:
            continue

    manifest = {"snapshot": snapshot, "tables": tables}
    pathlib.Path("manifests").mkdir(exist_ok=True)
    pathlib.Path(f"manifests/advancedprober-{snapshot}.json").write_text(
        json.dumps(manifest, indent=2) + "\n"
    )
    print(f"manifest: {len(tables)} tables, {sum(t['rows'] for t in tables)} rows")


if __name__ == "__main__":
    main()
