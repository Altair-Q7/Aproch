"""Endpoints the public website calls. Guests may call them; each one is rate-limited.

Anything a client does after booking (pay, join, give feedback) is authorised by the
private token in their link, never by the session number alone.
"""

import functools
import re

import frappe
from frappe.rate_limiter import rate_limit
from frappe.utils import get_datetime, getdate, now_datetime

from aproch.bookings import holding, lifecycle
from aproch.bookings.doctype.client.client import find_or_create
from aproch.payments import checkout, gateway
from aproch.practice import availability
from aproch.utils import settings, token_matches, when

SERVICES = {
    "therapy": "Therapy",
    "nutrition": "Nutrition consultation",
    "package": "Nutrition package",
}
PHONE = re.compile(r"^\+?[\d\s()-]{7,24}$")
EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def public(fn):
    """Return {'error': ...} with a proper status code instead of a stack trace."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except (gateway.PaymentError, holding.SlotTaken, frappe.ValidationError) as error:
            frappe.db.rollback()
            frappe.clear_messages()
            frappe.local.response["http_status_code"] = getattr(error, "http_status_code", 400) or 400
            return {"error": str(error) or "Something went wrong. Please try again."}
    return wrapper


def text(value, limit):
    value = value.strip() if isinstance(value, str) else ""
    return value if len(value) <= limit else ""


def bad(message, status=400):
    raise gateway.PaymentError(message, status)


# ---------------------------------------------------------------- booking

@frappe.whitelist(allow_guest=True, methods=["GET"])
@rate_limit(limit=120, seconds=60)
def booking_options():
    cfg = settings()
    practitioners = frappe.get_all("Practitioner", filters={"active": 1},
                                   fields=["name", "slug", "practitioner_type", "fee", "photo", "job_title"],
                                   order_by="practitioner_name")
    return {
        "languages": frappe.get_all("Spoken Language", pluck="name", order_by="name"),
        "topics": frappe.get_all("Support Topic", fields=["name", "service"], order_by="name"),
        "practitioners": practitioners,
        "fees": {"consultation": cfg.consultation_fee, "package": cfg.package_fee,
                 "therapy_from": min((p.fee for p in practitioners if p.practitioner_type == "Psychologist"),
                                     default=0)},
        "hold_minutes": cfg.hold_minutes,
        "horizon_days": cfg.booking_horizon_days,
    }


def _practitioner_from_slug(slug):
    if not slug:
        return None
    return frappe.db.get_value("Practitioner", {"slug": text(slug, 80), "active": 1}, "name")


@frappe.whitelist(allow_guest=True, methods=["GET"])
@rate_limit(limit=120, seconds=60)
@public
def slots(date, service="therapy", language=None, topic=None, practitioner=None):
    if service not in SERVICES:
        bad("Choose a service.")
    try:
        day = getdate(date)
    except Exception:
        bad("Choose a valid date.")
    if day < getdate():
        bad("Choose today or a later date.")
    language = language if language and frappe.db.exists("Spoken Language", language) else None
    topic = topic if topic and frappe.db.exists("Support Topic", topic) else None
    found = availability.free_slots(day, SERVICES[service], language, topic, _practitioner_from_slug(practitioner))
    if service == "package":
        for slot in found:
            slot["fee"] = settings().package_fee
    return {"date": str(day), "slots": found}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=60)
@public
def hold(service, practitioner, starts_at, first_name, phone, email, consent=None, topic=None,
         language=None):
    first = text(first_name, 80)
    phone = text(phone, 25)
    email = text(email, 140)
    if service not in SERVICES or not first or not PHONE.match(phone or "") or not EMAIL.match(email or ""):
        bad("Please complete your name, WhatsApp number and email.")
    if consent not in ("on", "1", 1, True, "true"):
        bad("Please agree to the booking terms.")
    if not frappe.db.exists("Practitioner", {"name": practitioner, "active": 1}):
        bad("Choose a practitioner.")
    language = language if language and frappe.db.exists("Spoken Language", language) else None
    topic = topic if topic and frappe.db.exists("Support Topic", topic) else None
    package = service == "package"

    client = find_or_create(first, phone=phone, email=email, language=language, consent=1)
    enquiry = frappe.get_doc({
        "doctype": "Enquiry", "channel": "Website", "client": client, "contact_name": first,
        "contact_phone": phone, "contact_email": email, "received_at": now_datetime(),
        "interest": "Nutrition package" if package else SERVICES[service],
        "language": language, "topic": topic, "message": "Booked online.",
    })
    enquiry.flags.self_booked = True
    enquiry.insert(ignore_permissions=True)

    session, token = holding.hold(
        practitioner, starts_at, client,
        service="Nutrition consultation" if package else SERVICES[service],
        topic=topic, language=language, enquiry=enquiry.name, booked_via="Website",
        starts_package=package)
    return {"session": session.name, "token": token, "pay_url": f"/pay?s={session.name}&t={token}"}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=5, seconds=60)
@public
def contact(name, email, message, phone=None):
    name, email, message = text(name, 140), text(email, 140), text(message, 2000)
    if not name or not EMAIL.match(email or "") or not message:
        bad("Please complete all contact fields.")
    enquiry = frappe.get_doc({
        "doctype": "Enquiry", "channel": "Website", "contact_name": name, "contact_email": email,
        "contact_phone": text(phone, 25), "message": message, "received_at": now_datetime(),
        "interest": "Not sure yet",
    }).insert(ignore_permissions=True)
    return {"reference": enquiry.name}


# ---------------------------------------------------------------- after booking

def _session(session, token):
    checkout.authorise(session, token)
    return frappe.get_doc("Session", session)


@frappe.whitelist(allow_guest=True, methods=["GET"])
@rate_limit(limit=60, seconds=60)
@public
def session_details(session, token):
    doc = _session(session, token)
    payment = frappe.get_doc("Payment", doc.payment) if doc.payment else None
    reminders = frappe.get_all("Message Log", filters={
        "reference_doctype": "Session", "reference_name": doc.name, "template": ["like", "Reminder%"],
        "status": ["!=", "Cancelled"]}, fields=["template", "scheduled_for", "status"], order_by="scheduled_for")
    photo, title = frappe.db.get_value("Practitioner", doc.practitioner, ["photo", "job_title"])
    plan = None
    if doc.nutrition_plan:
        plan = frappe.get_all("Plan Milestone", filters={"parent": doc.nutrition_plan},
                              fields=["day", "due_date", "step", "kind"], order_by="idx")
    return {
        **checkout.status(doc, payment),
        "first_name": frappe.db.get_value("Client", doc.client, "first_name"),
        "service": doc.service, "package": bool(doc.starts_package), "when": when(doc.starts_at),
        "minutes": int((get_datetime(doc.ends_at) - get_datetime(doc.starts_at)).total_seconds() // 60),
        "practitioner_photo": photo, "practitioner_title": title,
        "provider": gateway.mode() if doc.status == "Held" else None,
        "reminders": [{"label": r.template.replace("Reminder ", "") + " before", "at": when(r.scheduled_for),
                       "status": r.status} for r in reminders],
        "plan": [{"day": m.day, "date": str(m.due_date), "step": m.step, "kind": m.kind} for m in plan or []],
        "feedback_given": bool(doc.feedback),
    }


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=20, seconds=60)
@public
def pay(session, token):
    return checkout.start(session, token)


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=20, seconds=60)
@public
def simulate_payment(session, token):
    return checkout.simulate(session, token)


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=20, seconds=60)
@public
def verify_payment(session, token, order_id, payment_id, signature):
    return checkout.verify(session, token, order_id, payment_id, signature)


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=20, seconds=60)
@public
def check_payment(session, token):
    return checkout.check(session, token)


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=20, seconds=60)
@public
def join(session, token):
    """Record who joined. Each person's link carries their own token."""
    if not isinstance(session, str) or not frappe.db.exists("Session", session):
        bad("This link is invalid.", 404)
    doc = frappe.get_doc("Session", session)
    if token_matches(doc.client_token_hash, token):
        who = "client"
    elif token_matches(doc.practitioner_token_hash, token):
        who = "practitioner"
    else:
        bad("This link is invalid.", 404)
    if doc.status != "Confirmed":
        bad("This session is not open for joining." if doc.status != "Completed"
            else "This session has finished. Thank you for joining.", 409)
    opens = frappe.utils.add_to_date(doc.starts_at, minutes=-15)
    early = now_datetime() < get_datetime(opens)
    if not early:
        lifecycle.record_join(doc, who)
    return {"who": who, "meet_code": doc.meet_code, "when": when(doc.starts_at), "early": early,
            "practitioner": doc.practitioner,
            "with": doc.practitioner if who == "client" else doc.client_label}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=60)
@public
def feedback(session, token, rating, comment=None, nutrition_interest=None):
    doc = _session(session, token)
    if doc.status != "Completed":
        bad("Feedback opens after your session.", 409)
    if doc.feedback:
        return {"ok": True, "already": True}
    try:
        rating = int(rating)
    except (TypeError, ValueError):
        bad("Choose a rating from 1 to 5.")
    frappe.get_doc({
        "doctype": "Session Feedback", "session": doc.name, "rating": rating,
        "comment": text(comment, 2000), "nutrition_interest": 1 if nutrition_interest in ("on", "1", 1, True, "true") else 0,
        "submitted_at": now_datetime(),
    }).insert(ignore_permissions=True)
    return {"ok": True}
