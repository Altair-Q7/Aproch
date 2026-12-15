"""Any mention of self-harm reaches a founder at once.

Enquiries, contact-form messages and feedback comments are scanned for the phrases
in Aproch Settings. A match raises a Safety Alert, a desk notification and a
pop-up for every founder who is signed in, and an urgent message to the founders.
"""

import re

import frappe
from frappe.utils import now_datetime

from aproch.care import messages
from aproch.utils import settings


def phrases():
    raw = settings().safety_phrases or ""
    return [line.strip().lower() for line in raw.splitlines() if line.strip()]


def matches(text):
    lowered = " ".join((text or "").lower().split())
    return [p for p in phrases() if re.search(r"(?<!\w)" + re.escape(p) + r"(?!\w)", lowered)]


def raise_alert(source, text, client=None):
    found = matches(text)
    if not found:
        return None
    alert = frappe.get_doc({
        "doctype": "Safety Alert", "raised_at": now_datetime(), "status": "Open",
        "client": client, "source_doctype": source.doctype, "source_name": source.name,
        "matched_phrases": ", ".join(found), "excerpt": (text or "")[:1000],
    })
    alert.insert(ignore_permissions=True)
    # A first name at most: a website message has no client record yet, only who signed it.
    label = alert.client_label or (source.get("contact_name") or "").split(" ")[0] or "A client"
    messages.queue("Safety alert", "Founders",
                   f"URGENT: {label} may be at risk ({source.doctype} {source.name}). "
                   "Please call them now and record what you did on the alert.",
                   alert, channel="WhatsApp", recipient="All founders")
    from aproch.bookings.lifecycle import notify_role
    founders = notify_role("Founder", f"Safety alert: {label} needs a call now", alert, alert_type="Alert")
    for user in founders:
        frappe.publish_realtime("aproch_safety_alert", {
            "alert": alert.name, "client": label, "source": f"{source.doctype} {source.name}",
            "phrases": alert.matched_phrases,
        }, user=user, after_commit=True)
    frappe.get_doc({
        "doctype": "Follow Up", "follow_up_type": "Safety check-in", "client": client,
        "due_at": now_datetime(), "assigned_to": founders[0] if founders else None,
        "details": "A founder calls the client now, checks they are safe and shares crisis "
                   "helplines (Tele-MANAS 14416). Record the outcome on the Safety Alert.",
    }).insert(ignore_permissions=True)
    return alert
