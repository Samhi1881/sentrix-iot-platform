#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
curl -fsS http://localhost:5000/health; echo; docker compose ps
