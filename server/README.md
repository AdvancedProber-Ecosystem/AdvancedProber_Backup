# Server-side snapshot job

Runs `pg_dump` hourly on the database host and keeps a short rolling window of
snapshots for the GitHub Actions workflow to pull.

## Layout

| Path | Purpose |
| --- | --- |
| `/usr/local/bin/advancedprober-backup.sh` | dump + prune script |
| `/etc/advancedprober/backup.env` | `DATABASE_URL`, `BACKUP_DIR`, `RETAIN_HOURS` |
| `/srv/advancedprober-backups/` | snapshots, owned by the `backup` user |
| `/etc/systemd/system/advancedprober-backup.{service,timer}` | hourly schedule |

## Install

```bash
# 1. Dedicated, unprivileged user that GitHub pulls from over SSH.
useradd --system --create-home --shell /bin/bash backup
install -d -o backup -g backup -m 0750 /srv/advancedprober-backups

# 2. Script + service units.
install -m 0755 advancedprober-backup.sh /usr/local/bin/advancedprober-backup.sh
install -m 0644 advancedprober-backup.service advancedprober-backup.timer /etc/systemd/system/

# 3. Connection string (read-only role is enough).
install -d -m 0750 /etc/advancedprober
cat >/etc/advancedprober/backup.env <<'ENV'
DATABASE_URL=postgres://backup:CHANGE-ME@127.0.0.1:5432/advancedprober?sslmode=disable
BACKUP_DIR=/srv/advancedprober-backups
RETAIN_HOURS=48
ENV
chown backup:backup /etc/advancedprober/backup.env
chmod 0640 /etc/advancedprober/backup.env

# 4. Run once now, then enable the timer.
sudo -u backup --preserve-env=DATABASE_URL,BACKUP_DIR,RETAIN_HOURS \
  /usr/local/bin/advancedprober-backup.sh   # or: systemctl start advancedprober-backup.service
systemctl daemon-reload
systemctl enable --now advancedprober-backup.timer
systemctl list-timers advancedprober-backup.timer
```

`pg_dump` needs `SELECT` on the included tables. A read-only role works:

```sql
CREATE ROLE backup LOGIN PASSWORD 'CHANGE-ME';
GRANT CONNECT ON DATABASE advancedprober TO backup;
GRANT USAGE ON SCHEMA public TO backup;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO backup;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO backup;
```

## Pull access for GitHub Actions

The workflow rsyncs from `BACKUP_USER@BACKUP_HOST:BACKUP_PATH`. Use a key that
can only read that directory:

```bash
sudo -u backup ssh-keygen -t ed25519 -N '' -f ~backup/.ssh/id_backup_ci
# Public key -> ~backup/.ssh/authorized_keys, restricted:
#   from="140.82.112.0/20,143.55.64.0/20,192.30.252.0/22",
#   no-agent-forwarding,no-port-forwarding,no-pty,no-user-rc,no-X11-forwarding
#   ssh-ed25519 AAAA...
```

GitHub Actions egress ranges are published at
<https://api.github.com/meta> (`actions`); pin them so a leaked key is not
useful from elsewhere.

## Secrets / variables for the repository

| Name | Kind | Value |
| --- | --- | --- |
| `BACKUP_SSH_KEY` | secret | private key of `backup@host` |
| `BACKUP_HOST` | secret | hostname/IP of the database server |
| `BACKUP_USER` | secret | `backup` |
| `BACKUP_PATH` | variable | `/srv/advancedprober-backups` (optional) |
| `RETAIN_SNAPSHOTS` | variable | snapshots kept in the repo (optional, default 48) |

Keep `RETAIN_SNAPSHOTS` at or below `RETAIN_HOURS`, otherwise newer snapshots
can be pruned on the server before the workflow ever pulls them.

## Excluded tables

`tokens`, `operator_login_challenges`, and `upload_30s_logs` are excluded with
`--exclude-table-data`. Add any new credential- or personal-data-bearing table
to `EXCLUDED_TABLES` in the script before it reaches the public repository.
