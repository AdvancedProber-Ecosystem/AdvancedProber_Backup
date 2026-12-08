<div align="center">

# AdvancedProber Backup

Hourly, non-sensitive research-data snapshots of the AdvancedProber PostgreSQL database.

[![backup workflow](https://img.shields.io/github/actions/workflow/status/AdvancedProber-Ecosystem/AdvancedProber_Backup/backup.yml?style=for-the-badge&label=backup&logo=githubactions&logoColor=white)](https://github.com/AdvancedProber-Ecosystem/AdvancedProber_Backup/actions/workflows/backup.yml)
[![latest snapshot](https://img.shields.io/endpoint?style=for-the-badge&label=latest%20snapshot&logo=clockify&logoColor=white&cacheSeconds=60&url=https://raw.githubusercontent.com/AdvancedProber-Ecosystem/AdvancedProber_Backup/main/badges/latest.json)](https://github.com/AdvancedProber-Ecosystem/AdvancedProber_Backup/tree/main/dumps)
[![snapshots](https://img.shields.io/endpoint?style=for-the-badge&label=snapshots%20kept&logo=postgresql&logoColor=white&cacheSeconds=60&url=https://raw.githubusercontent.com/AdvancedProber-Ecosystem/AdvancedProber_Backup/main/badges/dumps.json)](https://github.com/AdvancedProber-Ecosystem/AdvancedProber_Backup/tree/main/dumps)
[![total size](https://img.shields.io/endpoint?style=for-the-badge&label=archive%20size&logo=files&logoColor=white&cacheSeconds=60&url=https://raw.githubusercontent.com/AdvancedProber-Ecosystem/AdvancedProber_Backup/main/badges/size.json)](https://github.com/AdvancedProber-Ecosystem/AdvancedProber_Backup/tree/main/dumps)
[![format](https://img.shields.io/badge/format-pg__dump%20%2B%20zstd-336791?style=for-the-badge&logo=postgresql&logoColor=white)](#restore)
[![retention](https://img.shields.io/badge/retention-48%20snapshots-8A2BE2?style=for-the-badge&logo=databricks&logoColor=white)](#how-it-works)
[![scope](https://img.shields.io/badge/scope-non--sensitive%20research%20data-2EA043?style=for-the-badge&logo=opensourceinitiative&logoColor=white)](#what-is-in-a-snapshot)

</div>

Each snapshot is a self-contained `pg_dump` archive, so this repo works as a
research dataset as well as disaster recovery. It intentionally contains **only
non-sensitive research data**: `tokens`, `operator_login_challenges`, and
`upload_30s_logs` are excluded at dump time and never leave the server.

<!-- STATS:START -->
**5 hourly snapshots · 6.7 MB**

| Metric | Value |
| --- | --- |
| Latest snapshot | `2026-12-08T12:40Z` |
| Oldest retained | `2026-12-08T12:22Z` |
| Snapshots retained | **5** |
| Total size | **6.7 MB** |
| Last 24h | 5 snapshots · 6.7 MB |
| Last 24h coverage | **1/24 hours** |
| Average snapshot | 1.3 MB |
| Last 7 days (old → new) | `······█` |

#### Latest snapshot contents — `2026-12-08T12:40Z`

| Table | Rows |
| --- | ---: |
| `acknowledged_probes` | 25 |
| `device_activity` | 11,765 |
| `device_boots` | 531 |
| `device_metadata` | 1 |
| `error_logs` | 208 |
| `events` | 0 |
| `groups` | 6 |
| `hourly_diagnostics` | 189 |
| `ph_calibrations` | 6 |
| `probes` | 25 |
| `probes_activity` | 71,637 |
| `raw_ph_readings` | 38,460 |
| `schema_migrations` | 42 |
| `temperature_readings` | 68,294 |
| `warning_logs` | 86 |
| **Total** | **191,275** |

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
snapshot=$(ls -1t dumps/advancedprober-*.dump | head -n1)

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

This page only shows aggregate stats plus the contents of the newest snapshot.
The timestamp/size/row-count list of every retained snapshot lives in
[SNAPSHOTS.md](SNAPSHOTS.md), so this README does not grow as the archive fills
up. Raw files are in [`dumps/`](dumps) and their row counts in
[`manifests/`](manifests).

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
  `.github/workflows/backup.yml` **before** the next run.
