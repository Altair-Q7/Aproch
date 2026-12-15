"""The every-minute job. Each step is idempotent, so a missed minute just catches up."""

import frappe

from aproch.bookings import holding, lifecycle
from aproch.care import messages


def every_minute():
    holding.release_expired()
    messages.send_due()
    lifecycle.check_not_joined()
    lifecycle.close_finished()
    frappe.db.commit()
