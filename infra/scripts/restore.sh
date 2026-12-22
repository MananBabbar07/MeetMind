#!/usr/bin/env sh
set -eu

DUMP_FILE=${1:?Usage: restore.sh <dump.sql.gz> <target_pg_url>}
TARGET_URL=${2:?Usage: restore.sh <dump.sql.gz> <target_pg_url>}

gunzip -c "$DUMP_FILE" | psql "$TARGET_URL" -v ON_ERROR_STOP=1
echo "Restored $DUMP_FILE into target database"
