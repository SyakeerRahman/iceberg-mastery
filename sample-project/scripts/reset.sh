#!/usr/bin/env bash
# Nuke and recreate the lakehouse stack. Loses all data.
set -euo pipefail

cd "$(dirname "$0")/.."

docker compose down -v
docker compose up -d

echo "waiting for iceberg-rest..."
for _ in $(seq 1 30); do
  if curl -sf http://localhost:8181/v1/config >/dev/null; then
    echo "ready."
    exit 0
  fi
  sleep 2
done

echo "iceberg-rest did not come up in time" >&2
exit 1
