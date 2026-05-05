#!/bin/zsh
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8080}"
NODES="${NODES:-10}"
STRIPE_SIZE="${STRIPE_SIZE:-1048576}"
DATA_DIR="${DATA_DIR:-data/demo-cluster}"

CMD=(PYTHONPATH=src python3 -m litebft_rs_store.api.http
  --host "$HOST"
  --port "$PORT"
  --nodes "$NODES"
  --stripe-size "$STRIPE_SIZE"
  --data-dir "$DATA_DIR")

if [[ -n "${FAULT_TOLERANCE:-}" ]]; then
  CMD+=(--fault-tolerance "$FAULT_TOLERANCE")
fi

env "${CMD[@]}"
