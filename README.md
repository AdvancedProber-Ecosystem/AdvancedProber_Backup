# AdvancedProber Backup

[![backup](https://github.com/AdvancedProber-Ecosystem/AdvancedProber_Backup/actions/workflows/backup.yml/badge.svg)](https://github.com/AdvancedProber-Ecosystem/AdvancedProber_Backup/actions/workflows/backup.yml)
[![latest snapshot](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/AdvancedProber-Ecosystem/AdvancedProber_Backup/main/badges/latest.json)](https://github.com/AdvancedProber-Ecosystem/AdvancedProber_Backup/tree/main/dumps)
[![snapshots](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/AdvancedProber-Ecosystem/AdvancedProber_Backup/main/badges/dumps.json)](https://github.com/AdvancedProber-Ecosystem/AdvancedProber_Backup/tree/main/dumps)
[![total size](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/AdvancedProber-Ecosystem/AdvancedProber_Backup/main/badges/size.json)](https://github.com/AdvancedProber-Ecosystem/AdvancedProber_Backup/tree/main/dumps)

Hourly, **non-sensitive research data** backups of the AdvancedProber PostgreSQL
database. Each snapshot is a self-contained `pg_dump` archive, so this repo is
useful as data for research as well as disaster recovery.

This repository intentionally contains **only non-sensitive research data**.
Authentication and operator material is excluded at dump time: `tokens`,
`operator_login_challenges`, and `upload_30s_logs` never leave the server.

<!-- STATS:START -->
**1 hourly snapshots · 1.3 MB**

| Metric | Value |
| --- | --- |
| Latest snapshot | `2026-12-08T12:22Z` |
| Oldest retained | `2026-12-08T12:22Z` |
| Snapshots retained | **1** |
| Total size | **1.3 MB** |
| Last 24h | 1 snapshots · 1.3 MB |
| Average snapshot | 1.3 MB |
| Last 7 days (old → new) | `······█` |

<!-- STATS:END -->

## What is in a snapshot

| Included | Excluded at dump time |
| --- | --- |
| `temperature_readings` | `tokens` (device + operator bearer tokens) |
| `raw_ph_readings` | `operator_login_challenges` (login challenges, encrypted keys) |
| `ph_calibrations` | `upload_30s_logs` (raw device logs) |
| `probes`, `groups`, `acknowledged_probes` | |
| `device_boots`, `device_metadata`, `device_activity` | |
| `hourly_diagnostics`, `probes_activity`, `events`, `error_logs` | |

Dumps use `pg_dump --format=custom --compress=zstd`, `--no-owner`, and
`--no-privileges`, so they restore into any PostgreSQL 18 instance.

## Restore

```bash
# Latest snapshot in this repo
snapshot=$(ls -1t dumps/advancedprober-*.dump | head -n1)

# Into a fresh database
createdb -h localhost -U postgres advancedprober_restore
pg_restore --dbname=postgres://postgres@localhost/advancedprober_restore \
  --no-owner --no-privileges --clean --if-exists "$snapshot"
```

Verify:

```bash
psql -d advancedprober_restore -c "select count(*) from temperature_readings;"
```

## How it works

`backup.yml` runs hourly and is the only scheduler:

1. It SSHes to the database host as the deploy user and streams
   `pg_dump --format=custom --compress=zstd:9` straight into
   `dumps/advancedprober-<UTC timestamp>.dump`, running as the `postgres` user
   through `sudo -n`.
2. It drops snapshots above the 90 MB GitHub file limit, prunes to the newest
   48, and regenerates `badges/*.json` plus the stats block above.
3. It commits and pushes. Nothing is stored or scheduled on the server, so the
   only copy of a snapshot is the committed one.

Required host access and the repository secrets are documented in
[server/README.md](server/README.md).

## Notes

- GitHub limits individual files to 100 MB. The workflow refuses to commit a
  snapshot larger than 90 MB and warns in the run log instead, so the repo will
  not wedge if a dump grows unexpectedly.
- Scheduled workflows are paused by GitHub after 60 days without repository
  activity. The hourly backup commits count as activity, but run
  **Actions → db-backup → Run workflow** if a run has not appeared in a day.
- Danger of public exposure is limited to the excluded tables above; if a new
  table ever holds credentials or personal data, add it to the exclusion list in
  `server/advancedprober-backup.sh` **before** the next run.
