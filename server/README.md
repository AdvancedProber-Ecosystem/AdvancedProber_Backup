# Server requirements

The GitHub Action is the entire schedule: every hour it SSHes to the database
host, streams `pg_dump` into `dumps/`, prunes retention, and commits. Nothing is
installed, scheduled, or written on the server.

## What the host must provide

| Requirement | Why |
| --- | --- |
| SSH on port 22 for `advancedprober-prod` with the deploy key | the workflow logs in as this user |
| Passwordless `sudo -n -u postgres` | runs `pg_dump` as the `postgres` superuser without a password |
| PostgreSQL 18 `pg_dump` on `PATH` | `--compress=zstd:9` and the `advancedprober` DB |
| Database `advancedprober` | overridable with the `DB_NAME` repository variable |

The provisioning playbook already creates that user, grants passwordless sudo,
and installs PostgreSQL 18, so no extra server setup is needed.

## Verify the exact command by hand

```bash
ssh -i ~/.ssh/id_ed25519 advancedprober-prod@<host> \
  'sudo -n -u postgres pg_dump --dbname=advancedprober --format=custom \
     --compress=zstd:9 --no-owner --no-privileges --exclude-table-data=tokens \
     --exclude-table-data=operator_login_challenges \
     --exclude-table-data=upload_30s_logs' > test.dump
pg_restore --list test.dump | head
```

## Repository secrets and variables

| Name | Kind | Value |
| --- | --- | --- |
| `DEPLOY_SSH_PRIVATE_KEY` | secret | private key of the deploy user (`~/.ssh/id_ed25519`) |
| `DEPLOY_HOST` | secret | database host, e.g. `139.190.105.188` |
| `DEPLOY_SSH_KNOWN_HOSTS` | secret | pinned `ssh-keyscan` output for that host |
| `DB_NAME` | variable | database name, default `advancedprober` |
| `RETAIN_SNAPSHOTS` | variable | snapshots kept in the repo, default `48` |

The same three secrets already exist in `AdvancedProber_Server`; keep them in
sync when the deploy key is rotated.

## Excluded tables

`tokens`, `operator_login_challenges`, and `upload_30s_logs` are excluded with
`--exclude-table-data`, so this public repository only ever receives
non-sensitive research data. Add any new credential- or personal-data-bearing
table to the `--exclude-table-data` list in `.github/workflows/backup.yml`
before it reaches the repository.
