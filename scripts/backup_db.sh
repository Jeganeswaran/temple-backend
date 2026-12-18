#!/bin/sh
# Dump the production database to ./backups (custom format, compressed) and prune old dumps.
# Requires the PostgreSQL client tools (pg_dump) and DATABASE_URL in the environment.
#   DATABASE_URL=postgres://user:pass@host:5432/db scripts/backup_db.sh            # keep 14 days
#   KEEP_DAYS=30 scripts/backup_db.sh
# Schedule daily via cron/systemd timer, and copy ./backups off the host (object storage).
set -eu
: "${DATABASE_URL:?DATABASE_URL must be set}"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p backups
pg_dump --format=custom --no-owner --dbname="$DATABASE_URL" > "backups/ourtemples-$STAMP.dump"
find backups -name 'ourtemples-*.dump' -mtime +"${KEEP_DAYS:-14}" -delete
echo "Backup written: backups/ourtemples-$STAMP.dump"
