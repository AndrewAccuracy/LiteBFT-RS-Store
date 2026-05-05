#!/bin/zsh
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

PORT="${PORT:-8080}"
BASE_URL="http://127.0.0.1:${PORT}"
PAYLOAD_TEXT="LiteBFT-RS Store course demo payload"
PAYLOAD_B64="$(printf '%s' "$PAYLOAD_TEXT" | base64)"

echo "POST /files"
curl -sS -X POST "${BASE_URL}/files" \
  -H "Content-Type: application/json" \
  -d "{\"owner\":\"demo-user\",\"encoding\":\"base64\",\"content\":\"${PAYLOAD_B64}\"}"

