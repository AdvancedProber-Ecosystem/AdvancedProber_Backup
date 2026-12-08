#!/usr/bin/env bash
# Runs ON the database server. Prints "table|rows" for every table whose data
# is present in the public dump. Invoked over SSH with DB_NAME set.
set -euo pipefail

: "${DB_NAME:?DB_NAME is required}"

sudo -n -u postgres psql -d "$DB_NAME" -At -F '|' -c "
  SELECT c.relname,
         (xpath('/row/c/text()',
                query_to_xml(format('select count(*) as c from %I.%I', n.nspname, c.relname),
                             false, true, '')))[1]::text::bigint
  FROM pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE c.relkind = 'r' AND n.nspname = 'public'
  ORDER BY c.relname"
