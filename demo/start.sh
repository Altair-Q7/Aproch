#!/usr/bin/env bash
set -euo pipefail

DEMO_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
source "$DEMO_DIR/lib.sh"

"$DEMO_DIR/00-ready.sh"

cat <<EOF

Customer-side presentation

Open this page in two Brave windows:
  $BASE_URL/book?v=2

In both windows, choose Therapy, English, and the same time at least 24 hours away.
Click Continue in both windows before either customer submits.

Demo details
  Client A   Asha   +91 00000 80101   asha-demo@example.invalid
  Client B   Maya   +91 00000 80102   maya-demo@example.invalid

Finish Client A's booking and approve the simulated UPI payment.
Then submit Client B's saved selection to show the slot conflict message.
Client B can choose another time with the Change time button.

If the client asks about the staff view:
  Desk: $BASE_URL/desk/aproch-operations
  Admin: admin@demo.in / admin
  Founder: founder@aproch.demo / admin

For a scripted terminal fallback, run ./demo/01-double-booking.sh
EOF
