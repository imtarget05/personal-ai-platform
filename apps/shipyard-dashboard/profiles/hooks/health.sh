#!/usr/bin/env bash
# health — check if lane services are up
set -euo pipefail
API_URL="http://localhost:8000"
curl -sf "${API_URL}/health" >/dev/null && echo "healthy" || echo "dead"