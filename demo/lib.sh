#!/usr/bin/env bash
set -euo pipefail

DEMO_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$DEMO_DIR/.." && pwd)"

if [[ -n "${APROCH_BASE_URL:-}" ]]; then
  BASE_URL="${APROCH_BASE_URL%/}"
else
  port="$(sed -n 's/^APROCH_PORT=//p' "$REPO_ROOT/.env" 2>/dev/null | tail -n 1)"
  BASE_URL="http://127.0.0.1:${port:-8080}"
fi

API_URL="$BASE_URL/api/method/aproch.api.public."

require_command() {
  command -v "$1" >/dev/null 2>&1 || {
    printf 'Required command is missing: %s\n' "$1" >&2
    exit 1
  }
}

get_slots() {
  local day="$1"
  curl --silent --show-error --fail --get "${API_URL}slots" \
    --data-urlencode "date=$day" \
    --data-urlencode 'service=therapy' \
    --data-urlencode 'language=English'
}

post_json() {
  local endpoint="$1"
  local body="$2"
  local response_file
  response_file="$(mktemp)"
  LAST_HTTP_STATUS="$(curl --silent --show-error --output "$response_file" \
    --write-out '%{http_code}' \
    --request POST \
    --header 'Content-Type: application/json' \
    --header 'Accept: application/json' \
    --data "$body" \
    "$API_URL$endpoint")"
  LAST_RESPONSE="$(cat "$response_file")"
  rm -f -- "$response_file"
}

fail() {
  printf 'Demo stopped: %s\n' "$1" >&2
  exit 1
}
