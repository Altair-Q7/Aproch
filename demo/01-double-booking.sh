#!/usr/bin/env bash
set -euo pipefail

source "$(dirname -- "${BASH_SOURCE[0]}")/lib.sh"
require_command curl
require_command jq
require_command date

export TZ=Asia/Kolkata

printf 'Finding an available English-language therapy slot...\n'
slot_json=''
slot_day=''
for ((offset = 1; offset <= 14; offset++)); do
  day="$(date --date="$offset days" +%F)"
  response="$(get_slots "$day")"
  if [[ "$(jq -r '.message.slots | length' <<<"$response")" -gt 0 ]]; then
    slot_json="$(jq -c '.message.slots[0]' <<<"$response")"
    slot_day="$day"
    break
  fi
done
[[ -n "$slot_json" ]] || fail 'No free therapy slots found in the next two weeks.'

practitioner="$(jq -r '.practitioner' <<<"$slot_json")"
slug="$(jq -r '.slug' <<<"$slot_json")"
starts_at="$(jq -r '.starts_at' <<<"$slot_json")"
label="$(jq -r '.label' <<<"$slot_json")"
fee="$(jq -r '.fee' <<<"$slot_json")"
suffix="$(date +%s | tail -c 7)"

printf '\nClient A is booking %s with %s on %s for ₹%s.\n' "$label" "$practitioner" "$slot_day" "$fee"
client_a="$(jq -cn \
  --arg practitioner "$practitioner" \
  --arg starts_at "$starts_at" \
  --arg first_name "Demo A $suffix" \
  --arg phone "+91 00000 8$suffix" \
  --arg email "demo-a-$suffix@example.invalid" \
  '{service:"therapy", practitioner:$practitioner, starts_at:$starts_at, first_name:$first_name,
    phone:$phone, email:$email, consent:"on", language:"English"}')"
post_json hold "$client_a"
[[ "$LAST_HTTP_STATUS" == 200 ]] || fail "Client A could not hold the slot (HTTP $LAST_HTTP_STATUS). Try again to pick a fresh time."

session="$(jq -r '.message.session // empty' <<<"$LAST_RESPONSE")"
token="$(jq -r '.message.token // empty' <<<"$LAST_RESPONSE")"
[[ -n "$session" && -n "$token" ]] || fail 'The first booking did not return a session and private token.'
printf 'Client A hold created: %s\n' "$session"

payment_request="$(jq -cn --arg session "$session" --arg token "$token" '{session:$session,token:$token}')"
post_json pay "$payment_request"
[[ "$LAST_HTTP_STATUS" == 200 ]] || fail "The payment simulator could not start (HTTP $LAST_HTTP_STATUS)."
provider="$(jq -r '.message.provider // empty' <<<"$LAST_RESPONSE")"
[[ "$provider" == simulator ]] || fail 'Switch this local demo to simulator payment mode before presenting.'

post_json simulate_payment "$payment_request"
[[ "$LAST_HTTP_STATUS" == 200 ]] || fail "The demo payment could not be approved (HTTP $LAST_HTTP_STATUS)."
status="$(jq -r '.message.session_status // empty' <<<"$LAST_RESPONSE")"
payment="$(jq -r '.message.payment_state // empty' <<<"$LAST_RESPONSE")"
[[ "$status" == Confirmed && "$payment" == Captured ]] || fail 'Client A did not reach Confirmed and Captured status.'
printf 'Client A payment confirmed: %s · %s\n' "$status" "$payment"

remaining="$(curl --silent --show-error --fail --get "${API_URL}slots" \
  --data-urlencode "date=$slot_day" \
  --data-urlencode 'service=therapy' \
  --data-urlencode 'language=English' \
  --data-urlencode "practitioner=$slug")"
if jq -e --arg starts_at "$starts_at" '.message.slots | any(.starts_at == $starts_at)' <<<"$remaining" >/dev/null; then
  fail 'The confirmed time still appears in public availability.'
fi
printf 'The same time has disappeared from the website availability list.\n'

printf '\nClient B tries to book that exact time...\n'
client_b="$(jq -cn \
  --arg practitioner "$practitioner" \
  --arg starts_at "$starts_at" \
  --arg first_name "Demo B $suffix" \
  --arg phone "+91 00000 9$suffix" \
  --arg email "demo-b-$suffix@example.invalid" \
  '{service:"therapy", practitioner:$practitioner, starts_at:$starts_at, first_name:$first_name,
    phone:$phone, email:$email, consent:"on", language:"English"}')"
post_json hold "$client_b"

[[ "$LAST_HTTP_STATUS" == 409 ]] || fail "Expected HTTP 409 for the occupied time, received HTTP $LAST_HTTP_STATUS."
error="$(jq -r '.message.error // .message // "Slot unavailable"' <<<"$LAST_RESPONSE")"
printf 'Client B rejected: HTTP %s · %s\n' "$LAST_HTTP_STATUS" "$error"
printf '\nResult: one confirmed booking for %s. Client B cannot book the occupied slot.\n' "$session"
printf 'Show the new session in Staff Desk → Sessions.\n'
