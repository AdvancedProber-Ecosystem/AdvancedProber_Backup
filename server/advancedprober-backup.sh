#!/usr/bin/env bash
# Hourly PostgreSQL snapshot for AdvancedProber.
#
# Dumps only non-sensitive research data: authentication and operator material
# is excluded. Run from cron/systemd as a user that can read DATABASE_URL and
# write BACKUP_DIR.
set -euo pipefail

: "${DATABASE_URL:?DATABASE_URL must be set}"
BACKUP_DIR="${BACKUP_DIR:-/srv/advancedprober-backups}"
RETAIN_HOURS="${RETAIN_HOURS:-48}"

# Never let credentials or personal/operator material leave the server.
EXCLUDED_TABLES=(
  tokens
  operator_login_challenges
  upload_30s_logs
)

mkdir -p "$BACKUP_DIR"
timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
target="$BACKUP_DIR/advancedprober-$timestamp.dump"
tmp="$target.partial"

excludes=()
for table in "${EXCLUDED_TABLES[@]}"; do
  excludes+=("--exclude-table-data=$table")
done

pg_dump \
  --dbname="$DATABASE_URL" \
  --format=custom \
  --compress=zstd:9 \
  --no-owner \
  --no-privileges \
  "${excludes[@]}" \
  --file="$tmp"

mv "$tmp" "$target"

# Drop snapshots older than the retention window (atomic publish above means a
# partial dump is never visible to the fetcher).
find "$BACKUP_DIR" -maxdepth 1 -name 'advancedprober-*.dump' \
  -mmin "+$((RETAIN_HOURS * 60))" -delete

echo "snapshot: $target ($(du -h "$target" | cut -f1))"
echo "retained: $(find "$BACKUP_DIR" -maxdepth 1 -name 'advancedprober-*.dump' | wc -l)"
