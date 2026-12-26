#!/bin/sh
# Usage: sh backup/backup.sh     (set PGUSER / PGPASSWORD / PGHOST if needed)
set -e
cd "$(dirname "$0")"
pg_dumpall --roles-only --no-role-passwords > roles.sql
file="bookstore_$(date +%Y%m%d_%H%M%S).dump"
pg_dump -Fc -f "$file" bookstore
pg_restore --list "$file" > /dev/null
echo "Saved backup/$file"
