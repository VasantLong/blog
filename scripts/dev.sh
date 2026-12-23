#!/usr/bin/env bash
set -euo pipefail
HUGO_BIN="${HUGO:-hugo}"
exec "$HUGO_BIN" server -D --port "${PORT:-1313}" --bind "${BIND:-127.0.0.1}"
