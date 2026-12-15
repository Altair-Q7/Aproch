"""The outbox. Every WhatsApp or email the system would send is written to Message Log.

In this demo nothing leaves the server: a scheduled message is marked Sent when its
time comes. A production build would hand the same rows to a WhatsApp Business
provider at that point, so the screens and audit trail stay the same.
"""

import frappe
from frappe.utils import get_datetime, now_datetime

from aproch.utils import mask_phone, settings, site_url, when


def queue(template, audience, message, reference=None, scheduled_for=None, recipient="",
          channel="WhatsApp"):
    doc = frappe.get_doc({
        "doctype": "Message Log",
        "template": template,
        "audience": audience,
        "channel": channel,
        "recipient_label": recipient,
        "message": message,
        "reference_doctype": reference.doctype if reference else None,
        "reference_name": reference.name if reference else None,
        "scheduled_for": scheduled_for or now_datetime(),
        "status": "Scheduled",
    })
    doc.insert(ignore_permissions=True)
    if get_datetime(doc.scheduled_for) <= now_datetime():
        mark_sent(doc)
    return doc


def mark_sent(doc):
    doc.db_set({"status": "Sent", "sent_at": now_datetime()}, update_modified=False)


def send_due():
    due = frappe.get_all("Message Log", filters={"status": "Scheduled",
                                                  "scheduled_for": ["<=", now_datetime()]},
                         pluck="name", order_by="scheduled_for", limit=500)
    for name in due:
        mark_sent(frappe.get_doc("Message Log", name))
    return len(due)


def cancel_pending(reference, templates=None):
    filters = {"status": "Scheduled", "reference_doctype": reference.doctype,
               "reference_name": reference.name}
    if templates:
        filters["template"] = ["in", templates]
    for name in frappe.get_all("Message Log", filters=filters, pluck="name"):
        frappe.db.set_value("Message Log", name, "status", "Cancelled", update_modified=False)


def client_recipient(client):
    if not client:
        return ""
    row = frappe.db.get_value("Client", client, ["display_name", "phone"], as_dict=True)
    return f"{row.display_name} · {mask_phone(row.phone)}" if row else ""


# ---------------------------------------------------------------- message texts
# Kept short and warm. Clients only ever see their own first name.

def enquiry_acknowledgement(enquiry):
    first = (enquiry.contact_name or "there").split(" ")[0]
    text = (f"Hi {first}, thank you for reaching out to Aproch. We've received your message and "
            "someone from our team will reply within 15 minutes. If you are in crisis right now, "
            "please call Tele-MANAS on 14416 (free, 24x7).")
    return queue("Enquiry acknowledgement", "Client", text, enquiry,
                 recipient=client_recipient(enquiry.client) or enquiry.contact_name)


def payment_link(session, token):
    cfg = settings()
    link = site_url(f"/pay?s={session.name}&t={token}")
    text = (f"Your slot with {session.practitioner} on {when(session.starts_at)} is held for "
            f"{cfg.hold_minutes} minutes. Pay ₹{session.fee:,.0f} by UPI to confirm: {link}")
    return queue("Payment link", "Client", text, session, recipient=client_recipient(session.client))


def booking_confirmation(session, client_token, practitioner_token):
    client_link = site_url(f"/join?s={session.name}&t={client_token}")
    practitioner_link = site_url(f"/join?s={session.name}&t={practitioner_token}")
    queue("Booking confirmation", "Client",
          f"You're booked with {session.practitioner} on {when(session.starts_at)}. "
          f"Your private session link: {client_link} . We'll remind you before it starts.",
          session, recipient=client_recipient(session.client))
    queue("Practitioner booking notice", "Practitioner",
          f"New session: {session.client_label} on {when(session.starts_at)} "
          f"({session.service}). Your private link: {practitioner_link}",
          session, recipient=session.practitioner)


REMINDER_TEMPLATES = {1440: "Reminder 24 hours", 30: "Reminder 30 minutes", 10: "Reminder 10 minutes"}


def reminder_minutes():
    raw = settings().reminder_minutes or ""
    return [int(part) for part in raw.replace(" ", "").split(",") if part.isdigit()]


def schedule_reminders(session, client_token):
    link = site_url(f"/join?s={session.name}&t={client_token}")
    start = get_datetime(session.starts_at)
    for minutes in reminder_minutes():
        at = frappe.utils.add_to_date(start, minutes=-minutes)
        if at <= now_datetime():
            continue
        lead = "tomorrow" if minutes >= 1440 else f"in {minutes} minutes"
        template = REMINDER_TEMPLATES.get(minutes, "Reminder 30 minutes")
        queue(template, "Client",
              f"Reminder: your session with {session.practitioner} starts {lead} "
              f"({when(start)}). Join here: {link}",
              session, scheduled_for=at, recipient=client_recipient(session.client))
