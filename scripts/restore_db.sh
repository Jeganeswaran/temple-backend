#!/bin/sh
# Restore a dump made by backup_db.sh. DESTRUCTIVE: replaces the current database contents.
# Requires the PostgreSQL client tools (pg_restore) and DATABASE_URL in the environment.
#   scripts/restore_db.sh backups/ourtemples-20260101T000000Z.dump
set -eu
[ $# -eq 1 ] || { echo "usage: $0 <dump-file>" >&2; exit 2; }
: "${DATABASE_URL:?DATABASE_URL must be set}"
pg_restore --clean --if-exists --no-owner --dbname="$DATABASE_URL" "$1"
# The search index is derived data — rebuild it from the restored database.
python manage.py search_index rebuild
