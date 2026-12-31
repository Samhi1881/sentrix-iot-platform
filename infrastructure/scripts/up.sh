#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ -f .env ]] || { echo "Copy .env.example to .env and fill it in."; exit 1; }
docker compose up --build -d
for _ in {1..60}; do
  curl -fs http://localhost:5000/health >/dev/null && { echo "Ready: http://localhost:5173"; exit 0; }
  sleep 3
done
echo "API did not start. Run: docker compose logs api"; exit 1
