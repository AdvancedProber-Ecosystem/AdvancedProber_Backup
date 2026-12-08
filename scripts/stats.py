#!/usr/bin/env python3
"""Regenerate the README stats block, SNAPSHOTS.md and shields.io endpoint badges.

Runs in the backup workflow after new snapshots are fetched. Pure stdlib so the
runner needs no extra dependencies.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DUMPS = ROOT / "dumps"
MANIFESTS = ROOT / "manifests"
BADGES = ROOT / "badges"
README = ROOT / "README.md"
SNAPSHOTS = ROOT / "SNAPSHOTS.md"

NAME_RE = re.compile(r"advancedprober-(\d{8}T\d{6}Z)\.dump$")
BLOCKS = "▁▂▃▄▅▆▇█"
EXCLUDED_TABLES = {"tokens", "operator_login_challenges", "upload_30s_logs"}


def human_bytes(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def human_rows(rows: int) -> str:
    return f"{rows:,}"


def snapshot_time(path: Path) -> datetime | None:
    match = NAME_RE.search(path.name)
    if not match:
        return None
    return datetime.strptime(match.group(1), "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)


def load_manifest(snapshot: str) -> list[dict] | None:
    path = MANIFESTS / f"advancedprober-{snapshot}.json"
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    tables = [
        table
        for table in payload.get("tables", [])
        if isinstance(table, dict)
        and isinstance(table.get("name"), str)
        and isinstance(table.get("rows"), int)
        and table["name"] not in EXCLUDED_TABLES
    ]
    return tables or None


def write_badge(name: str, label: str, message: str, color: str) -> None:
    BADGES.mkdir(exist_ok=True)
    payload = {
        "schemaVersion": 2,
        "label": label,
        "message": message,
        "color": color,
        # GitHub's camo proxy caches badge images; keep the window short so a
        # new snapshot shows up quickly.
        "cacheSeconds": 60,
    }
    (BADGES / f"{name}.json").write_text(json.dumps(payload, indent=2) + "\n")


def sparkline(daily_sizes: list[int]) -> str:
    peak = max(daily_sizes) or 1
    cells = []
    for size in daily_sizes:
        if size == 0:
            cells.append("·")
        else:
            index = max(0, min(len(BLOCKS) - 1, round(size / peak * (len(BLOCKS) - 1))))
            cells.append(BLOCKS[index])
    return "".join(cells)


def render_stats(snapshots: list[tuple[datetime, str, int]]) -> str:
    if not snapshots:
        return "> No snapshots yet. The first successful workflow run will publish one.\n"

    snapshots.sort()
    total = sum(size for _, _, size in snapshots)
    oldest, newest = snapshots[0][0], snapshots[-1][0]
    now = datetime.now(timezone.utc)
    last_day = [(ts, size) for ts, _, size in snapshots if ts >= now - timedelta(hours=24)]
    coverage = len({ts.strftime("%Y%m%d%H") for ts, _ in last_day})
    count = len(snapshots)
    noun = "snapshot" if count == 1 else "snapshots"

    today = now.date()
    daily = [0] * 7
    for ts, _, size in snapshots:
        offset = (today - ts.date()).days
        if 0 <= offset < 7:
            daily[6 - offset] += size

    lines = [
        f"**{count} hourly {noun} · {human_bytes(total)}**",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Latest snapshot | `{newest.strftime('%Y-%m-%dT%H:%MZ')}` |",
        f"| Oldest retained | `{oldest.strftime('%Y-%m-%dT%H:%MZ')}` |",
        f"| Snapshots retained | **{count}** |",
        f"| Total size | **{human_bytes(total)}** |",
        f"| Last 24h | {len(last_day)} {noun} · {human_bytes(sum(s for _, s in last_day))} |",
        f"| Last 24h coverage | **{coverage}/24 hours** |",
        f"| Average snapshot | {human_bytes(total // count)} |",
        f"| Last 7 days (old → new) | `{sparkline(daily)}` |",
    ]

    latest_stamp = snapshots[-1][1]
    tables = load_manifest(latest_stamp)
    if tables:
        total_rows = sum(table["rows"] for table in tables)
        lines += [
            "",
            f"#### Latest snapshot contents — `{newest.strftime('%Y-%m-%dT%H:%MZ')}`",
            "",
            "| Table | Rows |",
            "| --- | ---: |",
        ]
        lines += [
            f"| `{table['name']}` | {human_rows(table['rows'])} |"
            for table in sorted(tables, key=lambda t: t["name"])
        ]
        lines += [f"| **Total** | **{human_rows(total_rows)}** |"]
    else:
        lines += [
            "",
            "_Table counts are collected from the next snapshot onward; "
            "older dumps keep their size and timestamp only._",
        ]

    return "\n".join(lines) + "\n"


def render_snapshots(snapshots: list[tuple[datetime, str, int]]) -> str:
    header = [
        "# Snapshot archive",
        "",
        "Auto-generated by the hourly workflow. Every file is a standalone "
        "`pg_dump` archive of non-sensitive research data; authentication and "
        "operator tables are excluded.",
        "",
        "| # | Snapshot (UTC) | Size | Tables | Rows | Dump |",
        "| ---: | --- | ---: | ---: | ---: | --- |",
    ]
    if not snapshots:
        return "\n".join(header + ["| — | _no snapshots yet_ | — | — | — | — |"]) + "\n"

    rows = []
    for index, (ts, stamp, size) in enumerate(sorted(snapshots, reverse=True), start=1):
        tables = load_manifest(stamp)
        if tables:
            table_count = str(len(tables))
            row_count = human_rows(sum(table["rows"] for table in tables))
        else:
            table_count = "—"
            row_count = "—"
        rows.append(
            f"| {index} | `{ts.strftime('%Y-%m-%dT%H:%MZ')}` | {human_bytes(size)} "
            f"| {table_count} | {row_count} | [download](dumps/advancedprober-{stamp}.dump) |"
        )

    return "\n".join(header + rows) + "\n"


def update_readme(stats: str) -> None:
    text = README.read_text()
    updated = re.sub(
        r"<!-- STATS:START -->.*?<!-- STATS:END -->",
        f"<!-- STATS:START -->\n{stats}\n<!-- STATS:END -->",
        text,
        flags=re.DOTALL,
    )
    if updated != text:
        README.write_text(updated)


def main() -> None:
    snapshots: list[tuple[datetime, str, int]] = []
    if DUMPS.is_dir():
        for path in DUMPS.glob("*.dump"):
            ts = snapshot_time(path)
            if ts is not None:
                snapshots.append((ts, ts.strftime("%Y%m%dT%H%M%SZ"), path.stat().st_size))
    snapshots.sort()

    update_readme(render_stats(snapshots))
    SNAPSHOTS.write_text(render_snapshots(snapshots))

    if snapshots:
        newest = snapshots[-1][0].strftime("%Y-%m-%dT%H:%MZ")
        total = sum(size for _, _, size in snapshots)
    else:
        newest, total = "none yet", 0

    write_badge("latest", "latest backup", newest, "brightgreen" if snapshots else "lightgrey")
    write_badge("dumps", "snapshots", f"{len(snapshots)}", "blue")
    write_badge("size", "total size", human_bytes(total), "blueviolet")


if __name__ == "__main__":
    main()
