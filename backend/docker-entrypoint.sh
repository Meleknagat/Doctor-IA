#!/bin/sh
set -e
# Synthetic demo accounts and records, only when explicitly requested and never with real data.
if [ "${SEED_DEMO:-false}" = "true" ]; then
  if [ "${DATA_MODE:-synthetic}" != "synthetic" ]; then
    echo "SEED_DEMO=true is refused when DATA_MODE is not 'synthetic'" >&2
    exit 1
  fi
  python -m app.seed
fi
exec "$@"
