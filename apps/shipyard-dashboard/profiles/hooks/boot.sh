#!/usr/bin/env bash
# boot — start Personal AI services for this lane using docker-compose
set -euo pipefail
LANE_ID="${1:-1}"
cd "${LANE_DIR}"
docker compose up -d --build 2>/dev/null || docker compose up -d
echo "harness: Lane ${LANE_ID} booted"