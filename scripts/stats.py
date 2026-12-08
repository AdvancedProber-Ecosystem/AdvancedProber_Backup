#!/usr/bin/env python3
"""Regenerate the README stats block and shields.io endpoint badges.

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
BADGES = ROOT / "badges"
README = ROOT / "README.md"

NAME_RE = re.compile(r"advancedprober-(\d{8}T\d{6}Z)\.dump$")
BLOCKS = "▁▂▃▄▅▆▇█"


def human_bytes(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def snapshot_time(path: Path) -> datetime | None:
    match = NAME_RE.search(path.name)
    if not match:
        return None
    return datetime.strptime(match.group(1), "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)


def write_badge(name: str, label: str, message: str, color: str) -> None:
    BADGES.mkdir(exist_ok=True)
    payload = {
        "schemaVersion": 1,
        "label": label,
        "message": message,
        "color": color,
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


def render_stats(snapshots: list[tuple[datetime, int]]) -> str:
    if not snapshots:
        return (
            "> No snapshots yet. The first successful workflow run will publish one.\n"
        )

    snapshots.sort()
    total = sum(size for _, size in snapshots)
    oldest, newest = snapshots[0][0], snapshots[-1][0]
    now = datetime.now(timezone.utc)
    day_ago = now - timedelta(hours=24)
    last_day = [(ts, size) for ts, size in snapshots if ts >= day_ago]
    hours = {ts.strftime("%Y%m%d%H") for ts, _ in last_day}
    coverage = len(hours)

    today = datetime.now(timezone.utc).date()
    daily = [0] * 7
    for ts, size in snapshots:
        offset = (today - ts.date()).days
        if 0 <= offset < 7:
            daily[6 - offset] += size

    count = len(snapshots)
    noun = "snapshot" if count == 1 else "snapshots"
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
    return "\n".join(lines) + "\n"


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
    snapshots: list[tuple[datetime, int]] = []
    if DUMPS.is_dir():
        for path in DUMPS.glob("*.dump"):
            ts = snapshot_time(path)
            if ts is not None:
                snapshots.append((ts, path.stat().st_size))
    snapshots.sort()

    update_readme(render_stats(snapshots))

    if snapshots:
        newest = snapshots[-1][0].strftime("%Y-%m-%dT%H:%MZ")
        total = sum(size for _, size in snapshots)
    else:
        newest, total = "none yet", 0

    write_badge("latest", "latest backup", newest, "brightgreen" if snapshots else "lightgrey")
    write_badge("dumps", "snapshots", f"{len(snapshots)}", "blue")
    write_badge("size", "total size", human_bytes(total), "blueviolet")


if __name__ == "__main__":
    main()
