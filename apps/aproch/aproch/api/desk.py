"""Actions behind the buttons in Desk. Each checks the caller's role first."""

import frappe
from frappe import _
from frappe.utils import add_to_date, getdate, now_datetime

from aproch.bookings import holding, lifecycle
from aproch.bookings.doctype.client.client import find_or_create
from aproch.payments import checkout, refunds
from aproch.practice.availability import free_slots
from aproch.utils import hash_token, new_token

STAFF = ("Aproch Admin", "Founder", "System Manager")
FOUNDERS = ("Founder", "System Manager")


@frappe.whitelist()
def find_slots(date, service="Therapy", language=None, topic=None, practitioner=None):
    frappe.only_for(STAFF)
    days = []
    start = getdate(date)
    for offset in range(3):
        day = frappe.utils.add_days(start, offset)
        days.append({"date": str(day), "label": frappe.utils.formatdate(day, "EEE d MMM"),
                     "slots": free_slots(day, service, language or None, topic or None, practitioner or None)})
    return days


@frappe.whitelist()
def hold_for_enquiry(enquiry, practitioner, starts_at, service="Therapy", package=0):
    """The admin's main action: hold a time for the person who enquired and send them the payment link."""
    frappe.only_for(STAFF)
    enq = frappe.get_doc("Enquiry", enquiry)
    if enq.status == "Booked":
        frappe.throw(_("This enquiry is already booked."))
    client = enq.client or find_or_create(enq.contact_name, phone=enq.contact_phone, email=enq.contact_email,
                                          source=enq.channel, language=enq.language)
    try:
        session, _token = holding.hold(practitioner, starts_at, client, service=service, topic=enq.topic,
                                       language=enq.language, enquiry=enq.name, booked_via="Admin",
                                       starts_package=frappe.utils.cint(package))
    except holding.SlotTaken as error:
        frappe.throw(str(error), title=_("Slot taken"))
    if not enq.assigned_to:
        frappe.db.set_value("Enquiry", enq.name, "assigned_to", frappe.session.user)
    return session.name


@frappe.whitelist()
def resend_payment_link(session):
    frappe.only_for(STAFF)
    doc = frappe.get_doc("Session", session)
    if doc.status != "Held":
        frappe.throw(_("Only a held session needs a payment link."))
    token = new_token()
    doc.db_set("client_token_hash", hash_token(token))
    from aproch.care import messages
    messages.payment_link(doc, token)
    return True


@frappe.whitelist()
def demo_client_pays(session):
    """Demo helper: play the client paying by UPI from their phone."""
    frappe.only_for(STAFF)
    doc = frappe.get_doc("Session", session)
    if doc.status != "Held":
        frappe.throw(_("Only a held session can be paid."))
    token = new_token()
    doc.db_set("client_token_hash", hash_token(token))
    checkout.start(session, token)
    return checkout.simulate(session, token)


@frappe.whitelist()
def demo_client_joins(session):
    frappe.only_for(STAFF)
    lifecycle.record_join(frappe.get_doc("Session", session), "client")
    return True


@frappe.whitelist()
def mark_completed(session):
    frappe.only_for(STAFF + ("Practitioner",))
    doc = frappe.get_doc("Session", session)
    doc.check_permission("read")
    if doc.status != "Confirmed":
        frappe.throw(_("Only a confirmed session can be completed."))
    lifecycle.complete(doc)
    return True


@frappe.whitelist()
def mark_no_show(session):
    frappe.only_for(STAFF + ("Practitioner",))
    doc = frappe.get_doc("Session", session)
    doc.check_permission("read")
    if doc.status != "Confirmed":
        frappe.throw(_("Only a confirmed session can be marked as missed."))
    lifecycle.mark_no_show(doc)
    return True


@frappe.whitelist()
def refund_preview(session):
    frappe.only_for(STAFF)
    return refunds.preview(session)


@frappe.whitelist()
def cancel_session(session, reason):
    frappe.only_for(STAFF)
    paid = frappe.db.get_value("Session", session, "payment_status") not in ("Not paid", None)
    if paid:
        frappe.only_for(FOUNDERS)  # refunds need a founder
    return refunds.cancel(session, reason)


@frappe.whitelist()
def simulate_burst():
    """Demo: the ten enquiries that arrive in ten minutes after an Instagram post."""
    frappe.only_for(FOUNDERS)
    from aproch.aproch_setup.demo import BURST
    created = []
    now = now_datetime()
    for i, (name, language, topic, message) in enumerate(BURST):
        doc = frappe.get_doc({
            "doctype": "Enquiry", "channel": "Instagram", "contact_name": name,
            "contact_phone": f"+91 00000 7{i:04d}", "language": language, "topic": topic,
            "interest": "Nutrition consultation" if topic == "Food and nutrition" else "Therapy",
            "message": message, "received_at": add_to_date(now, minutes=-(len(BURST) - i)),
        })
        doc.insert(ignore_permissions=True)
        created.append(doc.name)
    return created


@frappe.whitelist()
def average_rating(filters=None):
    """The workspace card: the mean rating over the feedback this user may read, as "4.5 / 5"."""
    ratings = [row.rating for row in frappe.get_list("Session Feedback", fields=["rating"], limit_page_length=0)]
    if not ratings:
        return _("No ratings yet")
    return f"{sum(ratings) / len(ratings):.1f} / 5"
