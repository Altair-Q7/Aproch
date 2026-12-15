"""What happens to a session after it is paid: links, joining, close-out, feedback."""

import secrets
import string

import frappe
from frappe.utils import add_to_date, get_datetime, now_datetime

from aproch.bookings.holding import new_practitioner_token
from aproch.care import messages
from aproch.finance.payout import apply_session_money
from aproch.utils import hash_token, new_token, settings, site_url


def meet_code():
    """A Google Meet style room code, unique per session: abc-defg-hij."""
    letters = string.ascii_lowercase
    parts = ["".join(secrets.choice(letters) for _ in range(n)) for n in (3, 4, 3)]
    return "-".join(parts)


def confirm(session, client_token=None):
    """Called once a payment is captured inside the hold."""
    client_token = client_token or new_token()
    session.db_set({
        "status": "Confirmed",
        "meet_code": meet_code(),
        "client_token_hash": hash_token(client_token),
    })
    practitioner_token = new_practitioner_token(session)
    session.reload()
    apply_session_money(session)
    messages.booking_confirmation(session, client_token, practitioner_token)
    messages.schedule_reminders(session, client_token)

    if session.enquiry:
        received = frappe.db.get_value("Enquiry", session.enquiry, "received_at")
        minutes = int((now_datetime() - get_datetime(received)).total_seconds() // 60) if received else None
        frappe.db.set_value("Enquiry", session.enquiry, {
            "status": "Booked", "closed_reason": "Booked", "minutes_to_book": minutes})
    return client_token


def record_join(session, who):
    field = "client_joined_at" if who == "client" else "practitioner_joined_at"
    if not session.get(field):
        session.db_set(field, now_datetime())


def complete(session):
    """Close a session that took place and ask for feedback."""
    session.db_set("status", "Completed")
    messages.cancel_pending(session, list(messages.REMINDER_TEMPLATES.values()))
    token = new_token()
    session.db_set("client_token_hash", hash_token(token), update_modified=False)
    link = site_url(f"/feedback?s={session.name}&t={token}")
    messages.queue("Feedback request", "Client",
                   f"Thank you for your session with {session.practitioner}. How did it go? "
                   f"It takes 30 seconds: {link}",
                   session, recipient=messages.client_recipient(session.client))
    cfg = settings()
    messages.queue("Follow-up offer", "Client",
                   f"Hi, it's been two days since your session with {session.practitioner}. Would you "
                   "like to book a follow-up at a time that suits you? Reply here and we'll hold one.",
                   session, scheduled_for=add_to_date(session.ends_at, hours=cfg.follow_up_offer_hours or 48),
                   recipient=messages.client_recipient(session.client))
    apply_session_money(session)


def mark_no_show(session):
    session.db_set("status", "No-show")
    messages.cancel_pending(session)
    apply_session_money(session)


def check_not_joined():
    """Alert the admin when a client hasn't joined a few minutes after the start."""
    cfg = settings()
    cutoff = add_to_date(now_datetime(), minutes=-(cfg.no_join_alert_minutes or 5))
    rows = frappe.get_all("Session", filters={
        "status": "Confirmed", "starts_at": ["<=", cutoff], "ends_at": [">", now_datetime()],
        "client_joined_at": ["is", "not set"],
    }, pluck="name")
    for name in rows:
        if frappe.db.exists("Follow Up", {"session": name, "follow_up_type": "Client not joined"}):
            continue
        session = frappe.get_doc("Session", name)
        frappe.get_doc({
            "doctype": "Follow Up", "follow_up_type": "Client not joined",
            "client": session.client, "session": name, "due_at": now_datetime(),
            "details": f"{session.client_label} hasn't joined their session with {session.practitioner}. "
                       "Message them on WhatsApp and check they have the link.",
        }).insert(ignore_permissions=True)
        messages.queue("Client not joined", "Admin",
                       f"{session.client_label} hasn't joined {session.name} with {session.practitioner}.",
                       session, channel="Desk alert", recipient="Admin")
        notify_role("Aproch Admin", f"{session.client_label} hasn't joined yet", session)
    return len(rows)


def close_finished():
    """Ten minutes after the end, mark sessions Completed (client joined) or No-show."""
    cutoff = add_to_date(now_datetime(), minutes=-10)
    for name in frappe.get_all("Session", filters={"status": "Confirmed", "ends_at": ["<=", cutoff]},
                               pluck="name"):
        session = frappe.get_doc("Session", name)
        complete(session) if session.client_joined_at else mark_no_show(session)


def notify_role(role, subject, doc, alert_type="Alert"):
    """Bell notification for every enabled user with `role`. Returns who was notified."""
    users = sorted(set(frappe.get_all("Has Role", filters={"role": role, "parenttype": "User"}, pluck="parent")))
    users = [u for u in users if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")]
    for user in users:
        frappe.get_doc({
            "doctype": "Notification Log", "for_user": user, "type": alert_type,
            "subject": subject, "document_type": doc.doctype, "document_name": doc.name,
        }).insert(ignore_permissions=True)
    return users
