#!/usr/bin/env bash
set -euo pipefail
superset db upgrade
superset fab create-admin --username admin --firstname Admin --lastname User \
  --email "$ADMIN_EMAIL" --password "$ADMIN_PASSWORD" || true
superset init
superset set-database-uri -d Sentrix -u "$SENTRIX_DB_URI"
exec /usr/bin/run-server.sh
