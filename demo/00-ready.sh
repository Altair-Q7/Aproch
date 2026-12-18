#!/usr/bin/env bash
set -euo pipefail

source "$(dirname -- "${BASH_SOURCE[0]}")/lib.sh"
require_command curl
require_command jq

status="$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' "$BASE_URL/")"
[[ "$status" == 200 ]] || fail "Website returned HTTP $status at $BASE_URL"

options="$(curl --silent --show-error --fail "${API_URL}booking_options")"
practitioner_count="$(jq -r '.message.practitioners | length' <<<"$options")"
[[ "$practitioner_count" -gt 0 ]] || fail 'The booking API returned no practitioners.'

printf 'Aproch demo is ready.\n'
printf 'Website: %s/\n' "$BASE_URL"
printf 'Staff desk: %s/desk/aproch-operations\n' "$BASE_URL"
printf 'Available practitioners: %s\n' "$practitioner_count"
