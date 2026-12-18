"""Record a booking request from Aproch's original website in its ERP Desk."""

from datetime import datetime
import re
from uuid import UUID

import frappe
from frappe.rate_limiter import rate_limit

from aproch_payments import gateway


ENQUIRY = "Aproch Enquiry"


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=30, seconds=60)
def submit_booking_request(request_id: str, service: str, full_name: str, email: str,
                           phone: str, practitioner: str, date: str, time: str, mode: str, consent: bool):
    user = frappe.conf.get("aproch_website_booking_user")
    if not user or user in {"Administrator", "Guest"} or frappe.session.user != user:
        frappe.throw("Aproch website access is required.", frappe.PermissionError)
    if service != "therapy" or not consent or mode not in {"audio", "video"}:
        gateway.fail("Choose an available service and accept the booking terms.")

    try:
        identifier = UUID(request_id)
        if identifier.version != 4:
            raise ValueError("Invalid request ID")
        reference = "WEB-" + identifier.hex.upper()
        requested = datetime.fromisoformat(f"{date}T{time}+05:30")
    except ValueError:
        gateway.fail("Choose a valid date and time.")

    full_name = " ".join(full_name.split())
    practitioner = " ".join(practitioner.split())
    email = email.strip().lower()
    if (
        not 2 <= len(full_name) <= 100 or not 2 <= len(practitioner) <= 100
        or len(email) > 140 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email)
        or not re.fullmatch(r"\+[0-9]{8,15}", phone)
    ):
        gateway.fail("Please check your contact and booking details.")

    details = {
        "full_name": full_name,
        "email": email,
        "message": (
            f"Therapy booking request\nPractitioner: {practitioner}\n"
            f"Preferred time: {requested:%Y-%m-%d %H:%M} IST\n"
            f"Session mode: {mode}\nWhatsApp: {phone}"
        ),
    }
    existing = frappe.db.get_value(ENQUIRY, reference, list(details), as_dict=True)
    if existing:
        return _replay(reference, existing, details)
    if requested <= datetime.now(requested.tzinfo):
        gateway.fail("Choose a future time.", 409)

    frappe.db.savepoint("website_enquiry")
    try:
        frappe.get_doc({
            "doctype": ENQUIRY, **details, "status": "Open", "source": "Aproch website",
        }).insert(ignore_permissions=True, set_name=reference)
    except frappe.DuplicateEntryError:
        frappe.db.rollback(save_point="website_enquiry")
        existing = frappe.db.get_value(ENQUIRY, reference, list(details), as_dict=True, for_update=True)
        if not existing:
            raise
        return _replay(reference, existing, details)
    return {"reference": reference}


def _replay(reference, existing, details):
    if any(existing[key] != value for key, value in details.items()):
        gateway.fail("This request already exists with different details.", 409)
    return {"reference": reference}
