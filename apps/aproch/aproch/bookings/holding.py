"""Holding a slot while the client pays.

Two people can never get the same time with the same practitioner:

1. Each hold first locks the practitioner's row (SELECT ... FOR UPDATE), so holds
   for one practitioner run one at a time, while holds for different
   practitioners still run in parallel.
2. Inside that lock it re-reads the practitioner's sessions with a locking read,
   which always sees the latest committed data, and refuses any overlap.
3. An unpaid hold stops blocking the time once `hold_expires_at` passes. The
   every-minute job then marks it Expired and tells the client.
"""

import time
from datetime import timedelta

import frappe
from frappe.utils import add_to_date, get_datetime, now_datetime

from aproch.care import messages
from aproch.practice.availability import BLOCKING, is_offered
from aproch.utils import hash_token, new_token, settings


class SlotTaken(frappe.ValidationError):
    http_status_code = 409


def hold(practitioner, starts_at, client, service="Therapy", topic=None, language=None,
         enquiry=None, booked_via="Admin", nutrition_plan=None, check_window=True, quiet=False,
         starts_package=False):
    """Hold a slot for `settings.hold_minutes`. Returns (session, client_token).

    `quiet` skips the payment-link message, for sessions that are already paid for.
    """
    for attempt in range(3):
        try:
            return _hold(practitioner, starts_at, client, service, topic, language, enquiry,
                         booked_via, nutrition_plan, check_window, quiet, starts_package)
        except frappe.QueryDeadlockError:
            frappe.db.rollback()
            if attempt == 2:
                raise SlotTaken("This time is being booked by someone else. Please pick another.")
            time.sleep(0.05 * (attempt + 1))


def _hold(practitioner, starts_at, client, service, topic, language, enquiry, booked_via,
          nutrition_plan, check_window, quiet, starts_package):
    start = get_datetime(starts_at).replace(second=0, microsecond=0)
    cfg = settings()
    if start <= add_to_date(now_datetime(), minutes=cfg.minimum_notice_minutes or 0):
        raise SlotTaken("That time is too soon to book. Please pick a later slot.")
    if check_window and not is_offered(practitioner, start):
        raise SlotTaken(f"{practitioner} is not available at that time.")

    # 1. Serialise holds for this practitioner.
    frappe.db.sql("SELECT name FROM `tabPractitioner` WHERE name = %s FOR UPDATE", practitioner)
    minutes = frappe.db.get_value("Practitioner", practitioner, "session_minutes") or 50
    end = start + timedelta(minutes=minutes)

    # 2. Locking read of anything that overlaps.
    clashes = frappe.db.sql(
        """SELECT name, status, hold_expires_at FROM `tabSession`
           WHERE practitioner = %s AND starts_at < %s AND ends_at > %s AND status IN %s
           FOR UPDATE""",
        (practitioner, end, start, BLOCKING), as_dict=True,
    )
    now = now_datetime()
    if any(c.status != "Held" or get_datetime(c.hold_expires_at) > now for c in clashes):
        raise SlotTaken("Sorry, that time was just taken. Please pick another slot.")

    token = new_token()
    session = frappe.get_doc({
        "doctype": "Session",
        "client": client,
        "practitioner": practitioner,
        "service": service,
        "topic": topic,
        "language": language,
        "starts_at": start,
        "ends_at": end,
        "status": "Held",
        "hold_expires_at": add_to_date(now, minutes=cfg.hold_minutes or 30),
        "booked_via": booked_via,
        "enquiry": enquiry,
        "nutrition_plan": nutrition_plan,
        "starts_package": 1 if starts_package else 0,
        "client_token_hash": hash_token(token),
    })
    session.flags.via_hold = True
    session.insert(ignore_permissions=True)

    if enquiry:
        frappe.db.set_value("Enquiry", enquiry, {"status": "Slot held", "session": session.name,
                                                 "client": client})
    if not quiet:
        messages.payment_link(session, token)
    return session, token


def release_expired():
    """Mark unpaid holds as Expired once their 30 minutes are up."""
    expired = frappe.get_all("Session", filters={"status": "Held", "hold_expires_at": ["<=", now_datetime()]},
                             pluck="name")
    for name in expired:
        session = frappe.get_doc("Session", name)
        session.db_set("status", "Expired")
        messages.cancel_pending(session)
        messages.queue("Hold expired", "Client",
                       f"Your held slot with {session.practitioner} has been released because payment "
                       "wasn't completed in time. Reply here and we'll find you another time.",
                       session, recipient=messages.client_recipient(session.client))
        if session.enquiry:
            frappe.db.set_value("Enquiry", session.enquiry, "status", "Acknowledged")
    return len(expired)


def new_practitioner_token(session):
    token = new_token()
    session.db_set("practitioner_token_hash", hash_token(token), update_modified=False)
    return token
