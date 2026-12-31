#!/usr/bin/env bash
set -euo pipefail
f="$(realpath "${1:-/nonexistent}" 2>/dev/null || true)"
cd "$(dirname "$0")/../.."
[[ -f "$f" ]] || { echo "usage: restore.sh /full/path/backup.sql"; exit 1; }
docker compose exec -T mysql sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -u sentrix sentrix' < "$f"
