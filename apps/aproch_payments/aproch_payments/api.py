import hashlib
import hmac
import json
import os
import re
import secrets
import time
from decimal import Decimal

import frappe
from frappe.model.workflow import apply_workflow
from frappe.utils import get_datetime, getdate, now_datetime

from . import gateway
from .setup import (
    BOOKING, PAID, PAYMENT, PAY_ACTION, REFUND_ACTION, REFUND_MANAGER, SLOT,
)

API_ROLE = "Aproch Demo API"
ACTIVE = "Payment Pending"
LEGACY_CONFIRMED = "Aproch Demo Confirmed"


def _website():
    frappe.only_for(API_ROLE)


def _key(date, provider, time):
    # A practitioner cannot take two services at the same date and hour.
    value = f"{date}|{provider}|{time}"
    return hashlib.sha256(value.encode()).hexdigest()[:40]


def _session_time(value):
    match = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d):([0-5]\d)", str(value))
    if match is None:
        gateway.fail("Invalid session time.")
    return f"{int(match[1]):02}:{match[2]}:{match[3]}"


def _legacy_rows(date):
    return frappe.get_all(
        BOOKING, filters={"session_date": date, "status": ["in", [ACTIVE, LEGACY_CONFIRMED]]},
        fields=["psychologist", "session_date", "session_time", "status",
                "hold_expires_at", "aproch_slot_key"],
    )


def _legacy_blocks(date):
    now = now_datetime()
    return {
        _key(row.session_date, row.psychologist, _session_time(row.session_time))
        for row in _legacy_rows(date)
        if not row.aproch_slot_key and (row.status == LEGACY_CONFIRMED or
           (row.hold_expires_at and get_datetime(row.hold_expires_at) > now))
    }


def _slot_query(date):
    # Return only slot identifiers. Names and payment details stay in Desk.
    slots = frappe.get_all(SLOT, filters={"session_date": date},
                           fields=["name", "is_confirmed", "expires_at"])
    now = now_datetime()
    return {slot.name for slot in slots if slot.is_confirmed or
            (slot.expires_at and get_datetime(slot.expires_at) > now)}


@frappe.whitelist(methods=["POST"])
def blocked_slots(date):
    _website()
    day = getdate(date)
    return sorted(_slot_query(day) | _legacy_blocks(day))


@frappe.whitelist(methods=["POST"])
def hold_booking(details):
    _website()
    for attempt in range(3):
        try:
            return _hold_booking(details)
        except frappe.QueryDeadlockError:
            frappe.db.rollback()
            if attempt == 2:
                gateway.fail("This slot is being reserved. Refresh the available times.", 409)
            time.sleep(0.025 * (attempt + 1))


def _hold_booking(details):
    info = frappe.parse_json(details)
    day = getdate(info["session_date"])
    clock = _session_time(info["session_time"])
    fee = Decimal(str(info["fee"]))
    if not fee.is_finite() or not Decimal("1") <= fee <= Decimal("100000") or fee * 100 % 1:
        gateway.fail("Invalid booking fee.")
    if get_datetime(f"{day} {clock}") <= now_datetime():
        gateway.fail("Choose a future session.", 409)

    provider = str(info["psychologist"])
    key = _key(day, provider, clock)
    if key in _legacy_blocks(day):
        gateway.fail("That slot is unavailable.", 409)

    # Create the mutex row separately. A duplicate insert can hold a shared lock,
    # so commit it before asking MariaDB for the exclusive booking lock.
    if not frappe.db.exists(SLOT, key):
        frappe.db.sql(
            """INSERT IGNORE INTO `tabAproch Slot Hold`
               (name, slot_key, session_date, service, is_confirmed, creation, modified, owner, modified_by)
               VALUES (%s, %s, %s, %s, 0, NOW(), NOW(), %s, %s)""",
            (key, key, day, info["service"], frappe.session.user, frappe.session.user),
        )
        frappe.db.commit()
    slot = frappe.get_doc(SLOT, key, for_update=True)
    now = now_datetime()
    if slot.is_confirmed or (slot.expires_at and get_datetime(slot.expires_at) > now):
        gateway.fail("That slot is unavailable.", 409)
    expires = frappe.utils.add_to_date(now, minutes=30)
    token = secrets.token_urlsafe(32)
    doc = frappe.get_doc({
        "doctype": BOOKING, "booking_reference": "APR-" + secrets.token_hex(7).upper(),
        "customer_name": info["customer_name"], "phone": info["phone"], "email": info["email"],
        "service": info["service"], "topic": info.get("topic"), "psychologist": provider,
        "session_date": day, "session_time": clock, "fee": str(fee), "status": ACTIVE,
        "hold_expires_at": expires, "consent": 1, "source": "Website Demo",
        "aproch_checkout_hash": _hash(token), "aproch_slot_key": key,
    }).insert(ignore_permissions=True)
    slot.db_set({"booking": doc.name, "service": info["service"], "expires_at": expires, "is_confirmed": 0})
    return {
        "id": doc.name, "checkout_token": token, "fee_paise": int(fee * 100),
        "expires_at": expires.isoformat(timespec="seconds") + "+05:30",
    }


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _receipt(booking, checkout_token):
    if not isinstance(booking, str) or not re.fullmatch(r"APR-[0-9A-F]{14}", booking):
        gateway.fail("Invalid checkout.", 404)
    if not isinstance(checkout_token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", checkout_token):
        gateway.fail("Invalid checkout.", 404)
    info = frappe.db.get_value(BOOKING, booking, ["aproch_checkout_hash", "aproch_slot_key"], as_dict=True)
    if not info or not hmac.compare_digest(info.aproch_checkout_hash or "", _hash(checkout_token)):
        gateway.fail("Invalid checkout.", 404)
    return info.aproch_slot_key


def _lock(booking, slot_key=None):
    slot_key = slot_key or frappe.db.get_value(BOOKING, booking, "aproch_slot_key")
    if not slot_key:
        gateway.fail("This booking has no UPI checkout.", 404)
    slot = frappe.get_doc(SLOT, slot_key, for_update=True)
    doc = frappe.get_doc(BOOKING, booking, for_update=True)
    payment_name = frappe.db.get_value(PAYMENT, {"booking": booking}, "name", for_update=True)
    payment = frappe.get_doc(PAYMENT, payment_name, for_update=True) if payment_name else None
    return slot, doc, payment


def _valid_hold(slot, doc):
    return (slot.booking == doc.name and not slot.is_confirmed and doc.status == ACTIVE and
            slot.expires_at and get_datetime(slot.expires_at) > now_datetime())


def _status(doc, payment=None):
    return {
        "booking_status": doc.status,
        "payment_state": payment.state if payment else "Pending",
        "refund_state": payment.refund_state if payment else None,
        "payment_reference": payment.payment_id if payment else None,
        "refund_reference": payment.refund_id if payment else None,
    }


@frappe.whitelist(methods=["POST"])
def checkout(booking, checkout_token):
    _website()
    slot, doc, payment = _lock(booking, _receipt(booking, checkout_token))
    if payment and payment.state != "Pending":
        return _status(doc, payment)
    if not _valid_hold(slot, doc):
        gateway.fail("This slot hold expired. Book an available slot.", 409)

    provider = gateway.mode()
    if payment and payment.provider != provider:
        gateway.fail("The gateway mode changed. Use a new booking.", 409)
    if not payment:
        amount = int(Decimal(str(doc.fee)) * 100)
        order_id = gateway.create_order(booking, amount, provider)
        payment = frappe.get_doc({
            "doctype": PAYMENT, "booking": booking, "provider": provider, "order_id": order_id,
            "amount_paise": amount, "state": "Pending",
        }).insert(ignore_permissions=True)

    return {
        **_status(doc, payment), "provider": provider, "order_id": payment.order_id,
        "amount_paise": payment.amount_paise,
        "key_id": gateway.credentials()[0] if provider == gateway.RAZORPAY else None,
    }


def _transition(booking, action):
    user = frappe.session.user
    try:
        # The verified provider data, rather than the website identity, authorizes the transition.
        frappe.set_user("Administrator")
        return apply_workflow({"doctype": BOOKING, "name": booking}, action)
    finally:
        frappe.set_user(user)


def _apply_capture(slot, booking, payment, entity):
    if not payment or entity.get("order_id") != payment.order_id:
        gateway.fail("This payment does not belong to the booking.", 409)
    if entity.get("amount") != payment.amount_paise or entity.get("currency") != "INR" or entity.get("method") != "upi":
        gateway.fail("The payment does not match the expected UPI amount and currency.", 409)
    if entity.get("status") not in {"captured", "refunded"}:
        return _status(booking, payment)
    if payment.payment_id:
        if payment.payment_id != entity.get("id"):
            gateway.fail("Another capture is already associated with the booking.", 409)
        return _status(booking, payment)
    capture_in_time = (_valid_hold(slot, booking) and entity["status"] == "captured" and
                       not entity.get("amount_refunded"))
    payment.db_set({
        "state": "Captured" if capture_in_time else "Captured - Review",
        "payment_id": entity["id"], "captured_at": now_datetime(),
    })
    if capture_in_time:
        booking = _transition(booking.name, PAY_ACTION)
        slot.db_set("is_confirmed", 1)
    return _status(booking, payment)


@frappe.whitelist(methods=["POST"])
def verify_checkout(booking, checkout_token, order_id, payment_id, signature):
    _website()
    slot, doc, payment = _lock(booking, _receipt(booking, checkout_token))
    if not payment or payment.provider != gateway.RAZORPAY or order_id != payment.order_id:
        gateway.fail("Invalid order for this checkout.", 409)
    entity = gateway.verify_checkout(payment.order_id, payment_id, signature)
    return _apply_capture(slot, doc, payment, entity)


@frappe.whitelist(methods=["POST"])
def simulate_capture(booking, checkout_token):
    _website()
    if gateway.mode() != gateway.SIMULATOR:
        gateway.fail("The local payment simulator is disabled.", 403)
    slot, doc, payment = _lock(booking, _receipt(booking, checkout_token))
    if not payment or payment.provider != gateway.SIMULATOR:
        gateway.fail("Start a simulated checkout first.", 409)
    return _apply_capture(slot, doc, payment, {
        "id": "simpay_" + doc.name[4:], "order_id": payment.order_id,
        "currency": "INR", "method": "upi", "amount": payment.amount_paise, "status": "captured",
    })


@frappe.whitelist(methods=["POST"])
def payment_status(booking, checkout_token):
    _website()
    slot, doc, payment = _lock(booking, _receipt(booking, checkout_token))
    if payment and payment.provider == gateway.RAZORPAY and payment.state == "Pending":
        if gateway.mode() != gateway.RAZORPAY:
            gateway.fail("Enable Razorpay Test Mode to check this payment.", 503)
        entity = gateway.captured_for_order(payment.order_id)
        if entity:
            return _apply_capture(slot, doc, payment, entity)
    return _status(doc, payment)


def _apply_refund(slot, doc, payment, entity):
    states = {"pending": "Pending", "processed": "Processed", "failed": "Failed"}
    if (not payment.refund_state or entity.get("payment_id") != payment.payment_id or
            entity.get("amount") != payment.amount_paise or entity.get("currency") != "INR"):
        gateway.fail("The refund does not match the approved request.", 409)
    status = states.get(entity.get("status"))
    if not status:
        gateway.fail("The gateway returned an unknown refund status.", 502)
    if payment.refund_id and payment.refund_id != entity.get("id"):
        gateway.fail("A different refund is already registered.", 409)
    if payment.refund_state == "Processed":
        return _status(doc, payment)
    payment.db_set({"refund_state": status, "refund_id": entity["id"]})
    if status == "Processed":
        if doc.status == PAID:
            doc = _transition(doc.name, REFUND_ACTION)
        if slot.booking == doc.name:
            slot.db_set({"is_confirmed": 0, "expires_at": None})
    return _status(doc, payment)


@frappe.whitelist(methods=["POST"])
def refund(booking, reason):
    frappe.only_for([REFUND_MANAGER, "System Manager"])
    reason = (reason or "").strip()
    if not reason or len(reason) > 500:
        gateway.fail("Enter a refund reason of up to 500 characters.")
    slot, doc, payment = _lock(booking)
    if not payment or payment.state not in {"Captured", "Captured - Review"}:
        gateway.fail("Only a captured UPI payment can be refunded.", 409)
    if payment.refund_state in {"Processed", "Failed"}:
        return _status(doc, payment)
    if not payment.refund_state:
        payment.db_set({
            "refund_state": "Requested", "refund_reason": reason,
            "refund_requested_by": frappe.session.user, "refund_amount_paise": payment.amount_paise,
        })
        # Persist the approval before the provider call, including if it times out.
        frappe.db.commit()
        slot, doc, payment = _lock(booking)
        if payment.refund_state in {"Processed", "Failed"}:
            return _status(doc, payment)
    entity = gateway.refund_payment(payment)
    return _apply_refund(slot, doc, payment, entity)


@frappe.whitelist(allow_guest=True, methods=["POST"])
def razorpay_webhook():
    if gateway.mode() != gateway.RAZORPAY:
        gateway.fail("Razorpay webhooks are disabled.", 403)
    raw = frappe.request.get_data()
    secret = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "")
    if (not secret or len(raw) > 128_000 or
            not gateway.signature_matches(secret, raw, frappe.get_request_header("X-Razorpay-Signature"))):
        gateway.fail("Invalid webhook signature.", 403)
    try:
        event = json.loads(raw)
    except ValueError:
        gateway.fail("Invalid webhook payload.")
    payload = event.get("payload", {})
    event_name = event.get("event")
    if event_name == "payment.captured":
        reference = payload.get("payment", {}).get("entity", {})
        booking = frappe.db.get_value(PAYMENT, {"order_id": reference.get("order_id"), "provider": gateway.RAZORPAY}, "booking")
        if booking:
            slot, doc, payment = _lock(booking)
            _apply_capture(slot, doc, payment, gateway.fetch_payment(reference.get("id")))
    elif event_name in {"refund.created", "refund.processed", "refund.failed"}:
        reference = payload.get("refund", {}).get("entity", {})
        booking = frappe.db.get_value(PAYMENT, {"payment_id": reference.get("payment_id"), "provider": gateway.RAZORPAY}, "booking")
        if booking:
            slot, doc, payment = _lock(booking)
            if payment.refund_state:
                entity = gateway.fetch_refund(reference.get("payment_id"), reference.get("id"))
                _apply_refund(slot, doc, payment, entity)
    return {"received": True}
