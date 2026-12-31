#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
file="backup-$(date +%F-%H%M).sql"
docker compose exec -T mysql sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysqldump --no-tablespaces -u sentrix sentrix' > "$file"
echo "Saved $file"
