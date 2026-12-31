#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
docker compose exec -T etl python -c 'from db import make_engine; from etl import run_once; print(run_once(make_engine()))'
