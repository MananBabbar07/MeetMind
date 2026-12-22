#!/usr/bin/env sh
set -eu

TIMESTAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUT_DIR=${BACKUP_DIR:-/tmp/meetmind-backups}
mkdir -p "$OUT_DIR"
DUMP_FILE="$OUT_DIR/meetmind-$TIMESTAMP.sql.gz"

pg_dump --no-owner --no-privileges "$PG_URL" | gzip -9 > "$DUMP_FILE"
echo "Created backup: $DUMP_FILE"
