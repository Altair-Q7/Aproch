"""Reproducible fictional records for the local Aproch presentation."""

from datetime import datetime, time, timedelta
import hashlib

import frappe
from frappe.model.workflow import apply_workflow
from frappe.utils import now_datetime

from .api import _key
from .gateway import SIMULATOR, mode
from .setup import BOOKING, PAYMENT, PAY_ACTION, REFUND_ACTION, SLOT

# The names and enquiries are fictional. Reserved addresses and invalid phone
# numbers keep these records incapable of contacting real people.
ENQUIRIES = [
    ("Aditi Menon", "Website", 0, "Open", "Are evening sessions available? I can usually join after 5 pm on weekdays."),
    ("Rohan Prakash", "WhatsApp", 0, "Open", "Can I do the introductory session in Malayalam? I'd prefer audio only."),
    ("Sneha Kannan", "Instagram", 0, "Open", "I saw the student wellness post. Could you share the fee and how to book?"),
    ("Ishaan Joseph", "Campus referral", 0, "Open", "Could I book a first conversation on Saturday? My college timetable is packed this week."),
    ("Nandita Pillai", "Practitioner referral", 1, "Open", "I'm interested in the nutrition consultation. Are early evening appointments available?"),
    ("Kiran Bala", "Website", 1, "Open", "What's the difference between the dietitian consultation and the month-long plan?"),
    ("Leena D'Souza", "WhatsApp", 1, "Open", "I need to check my work roster before picking a slot. Can I come back tomorrow?"),
    ("Farah Nair", "Website", 2, "Closed", "Could you confirm whether the session link will open in a phone browser?"),
    ("Dev Suresh", "Instagram", 2, "Closed", "Booked an evening session. Sharing that I prefer the audio option."),
    ("Tara Thomas", "Campus referral", 3, "Closed", "Can you send me the booking steps so I can share them with another student?"),
    ("Kabir Iyer", "WhatsApp", 4, "Closed", "Thanks for helping me reschedule around an exam. The new time works."),
    ("Megha Reddy", "Website", 6, "Closed", "I was able to open the session link. Thanks for showing me where to find it."),
    ("Vivaan Bhat", "Website", 7, "Closed", "I made a duplicate booking. Could someone check which reference I should keep?"),
    ("Sana Kurup", "Instagram", 9, "Closed", "Thanks for explaining the nutrition consultation. I'll book again when my schedule settles."),
]

# Dates are relative to setup day so the same dataset presents freshly on a new tenant.
# State values describe synthetic payment outcomes, not funds moved or ledger posts.
BOOKINGS = [
    ("Sana Kurup", -12, "12:30:00", "nutrition", "Food and nutrition", "Aproch Dietitian", 400, "captured"),
    ("Megha Reddy", -9, "17:30:00", "therapy", "General wellbeing", "Safiyath T S", 799, "captured"),
    ("Vivaan Bhat", -7, "12:30:00", "therapy", "Studies or work", "Swathija Das K V", 999, "refunded"),
    ("Kabir Iyer", -5, "10:00:00", "therapy", "General wellbeing", "Sneha S", 699, "captured"),
    ("Tara Thomas", -4, "17:30:00", "therapy", "Studies or work", "Safiyath T S", 799, "captured"),
    ("Farah Nair", -3, "10:00:00", "nutrition", "Food and nutrition", "Aproch Dietitian", 400, "captured"),
    ("Dev Suresh", -2, "17:30:00", "therapy", "General wellbeing", "Swathija Das K V", 999, "captured"),
    ("Nandita Pillai", 5, "17:30:00", "nutrition", "Food and nutrition", "Aproch Dietitian", 400, "captured"),
    ("Kiran Bala", 6, "10:00:00", "nutrition", "Food and nutrition", "Aproch Dietitian", 400, "refunded"),
    ("Leena D'Souza", 4, "12:30:00", "therapy", "Work-life balance", "Sneha S", 699, "captured"),
    ("Ishaan Joseph", 5, "10:00:00", "therapy", "Studies or work", "Safiyath T S", 799, "captured"),
    ("Aditi Menon", 3, "17:30:00", "therapy", "General wellbeing", "Swathija Das K V", 999, "awaiting payment"),
    ("Rohan Prakash", 3, "12:30:00", "therapy", "General wellbeing", "Safiyath T S", 799, "awaiting payment"),
    ("Sneha Kannan", 4, "17:30:00", "therapy", "Studies or work", "Sneha S", 699, "hold only"),
]


def _email(name):
    local = name.replace("'", "").lower().replace(" ", ".")
    return f"{local}@aproch-demo.example.invalid"


def _seed_enquiry(now, row, i):
    name, channel, days_ago, status, message = row
    source = f"Mock data · {channel}"
    email = _email(name)
    if frappe.db.exists("Aproch Enquiry", {"email": email, "source": source}):
        return False
    created = now - timedelta(days=days_ago, minutes=8 + i * 6)
    enquiry = frappe.get_doc({
        "doctype": "Aproch Enquiry", "full_name": name, "email": email,
        "status": status, "message": message, "source": source,
    }).insert()
    frappe.db.set_value(enquiry.doctype, enquiry.name, "creation", created, update_modified=False)
    return True


def _choose_slot(now, offset, clock, provider):
    # Avoid moving any bookings that were made independently of the fixture.
    for extra_days in range(8):
        session_date = now.date() + timedelta(days=offset + extra_days)
        if offset < 0 and session_date >= now.date():
            break
        slot_key = _key(session_date, provider, clock)
        if not frappe.db.exists(SLOT, slot_key) and not frappe.db.exists(BOOKING, {
            "session_date": session_date, "session_time": clock, "psychologist": provider,
        }):
            return session_date, slot_key
    raise RuntimeError(f"No empty fixture slot available for {provider}")


def _seed_booking(now, row, i):
    name, offset, clock, service, topic, provider, fee, state = row
    suffix = hashlib.sha256(f"aproch-showcase-v1:{i}".encode()).hexdigest()[:14].upper()
    reference = "APR-" + suffix
    if frappe.db.exists(BOOKING, reference):
        return False

    session_date, slot_key = _choose_slot(now, offset, clock, provider)
    if state in {"awaiting payment", "hold only"}:
        created = now - timedelta(minutes=3 + (i % 3) * 5)
    elif offset < 0:
        created = datetime.combine(session_date - timedelta(days=1), time(hour=16, minute=(i * 7) % 60))
    else:
        created = now - timedelta(days=i % 3 + 1, minutes=(i * 7) % 60)
    expires = created + timedelta(minutes=30)
    processed = state in {"captured", "refunded"}

    booking = frappe.get_doc({
        "doctype": BOOKING, "booking_reference": reference, "customer_name": name.split()[0],
        "phone": f"+9100000000{i + 1:02}", "email": _email(name),
        "service": service, "topic": topic, "psychologist": provider,
        "session_date": session_date, "session_time": clock, "fee": fee,
        "status": "Payment Pending", "hold_expires_at": expires, "consent": 1,
        "source": "Mock data · Website", "aproch_slot_key": slot_key,
    }).insert()

    frappe.get_doc({
        "doctype": SLOT, "slot_key": slot_key, "session_date": session_date,
        "service": service, "booking": reference, "is_confirmed": int(state == "captured"),
        "expires_at": None if state == "refunded" else expires,
    }).insert(ignore_permissions=True)

    if state != "hold only":
        payment = frappe.get_doc({
            "doctype": PAYMENT, "booking": reference, "provider": SIMULATOR,
            "order_id": f"simorder_{suffix}", "amount_paise": fee * 100,
            "state": "Captured" if processed else "Pending",
            "payment_id": f"simpay_{suffix}" if processed else None,
            "captured_at": created + timedelta(minutes=4 + i % 6) if processed else None,
        }).insert(ignore_permissions=True)
        frappe.db.set_value(PAYMENT, payment.name, "creation", created, update_modified=False)

        if processed:
            apply_workflow({"doctype": BOOKING, "name": reference}, PAY_ACTION)
        if state == "refunded":
            reason = "Duplicate booking requested by the client." if offset < 0 else "Client rescheduled and requested a refund."
            payment.db_set({
                "refund_state": "Processed", "refund_id": f"simrefund_{suffix}",
                "refund_amount_paise": fee * 100, "refund_reason": reason,
                "refund_requested_by": "Administrator",
            })
            apply_workflow({"doctype": BOOKING, "name": reference}, REFUND_ACTION)

    frappe.db.set_value(booking.doctype, booking.name, "creation", created, update_modified=False)
    return True


def seed():
    if frappe.local.site != "aproch.localhost" or mode() != SIMULATOR:
        raise RuntimeError("Mock data is restricted to the local Aproch simulator.")
    frappe.only_for("System Manager")
    now = now_datetime().replace(microsecond=0)
    enquiries = sum(_seed_enquiry(now, row, i) for i, row in enumerate(ENQUIRIES))
    bookings = sum(_seed_booking(now, row, i) for i, row in enumerate(BOOKINGS))
    return {"enquiries_added": enquiries, "bookings_added": bookings}
