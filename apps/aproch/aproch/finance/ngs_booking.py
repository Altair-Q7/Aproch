"""Send confirmed test bookings to the separately hosted NGS ERP site."""

from functools import partial

import frappe
import requests
from frappe.utils import add_to_date, now_datetime

from aproch.payments import gateway


DELIVERY = "NGS Booking Delivery"
ENDPOINT = "/api/method/ngs_erp.api.aproch.receive_booking"


def queue_test_booking(session, payment):
    config = frappe.conf.get("aproch_ngs_test_booking") or {}
    if not config.get("url") or payment.provider not in {gateway.SIMULATOR, gateway.RAZORPAY}:
        return

    # Store the exact request with the booking transaction. A failed enqueue or
    # worker interruption can be picked up by the scheduled retry.
    frappe.get_doc({
        "doctype": DELIVERY,
        "booking": session.name,
        "amount_minor": gateway.paise(payment.amount),
        "currency": "INR",
        "next_attempt": now_datetime(),
    }).insert(ignore_permissions=True, ignore_if_duplicate=True)
    frappe.db.after_commit.add(partial(_enqueue_after_checkout, session.name))


def retry_pending():
    config = frappe.conf.get("aproch_ngs_test_booking") or {}
    if not config.get("url"):
        return
    for booking in frappe.get_all(
        DELIVERY,
        filters={"next_attempt": ["<=", now_datetime()]},
        pluck="name",
        order_by="next_attempt asc",
        limit=50,
    ):
        _enqueue(booking)


def _enqueue_after_checkout(booking):
    try:
        _enqueue(booking)
    except Exception:
        frappe.logger("aproch_ngs").warning("Could not enqueue booking sync; the scheduler will retry.", exc_info=True)


def _enqueue(booking):
    frappe.enqueue(
        deliver,
        job_id=f"aproch-ngs-booking-{booking}",
        deduplicate=True,
        booking=booking,
    )


def deliver(booking, *, replay=False):
    """Deliver a pending booking, or explicitly replay it for reconciliation."""
    config = frappe.conf.get("aproch_ngs_test_booking") or {}
    if not config.get("url"):
        return

    # Keep the audit fields consistent when a worker and an operator both retry.
    delivery = frappe.db.get_value(
        DELIVERY,
        booking,
        ["amount_minor", "currency", "attempts", "invoice", "next_attempt"],
        as_dict=True,
        for_update=True,
    )
    if not delivery:
        return
    if not replay and (delivery.invoice or not delivery.next_attempt or delivery.next_attempt > now_datetime()):
        return

    attempts = delivery.attempts + 1
    try:
        result = _send(config, booking, delivery)
        if delivery.invoice and result["invoice"] != delivery.invoice:
            raise ValueError("NGS ERP did not return the original invoice.")
    except (requests.RequestException, ValueError) as error:
        response = getattr(error, "response", None)
        message = f"HTTP {response.status_code}" if response is not None else type(error).__name__
        frappe.db.set_value(DELIVERY, booking, {
            "attempts": attempts,
            "next_attempt": None if delivery.invoice else add_to_date(now_datetime(), minutes=min(attempts, 30)),
            "last_error": message,
        })
        return {"error": message}

    frappe.db.set_value(DELIVERY, booking, {
        "invoice": result["invoice"],
        "attempts": attempts,
        "next_attempt": None,
        "last_error": "",
    })
    return result


def _send(config, booking, delivery):
    token = config.get("token")
    if not token:
        raise ValueError("Missing NGS integration token.")
    response = requests.post(
        config["url"].rstrip("/") + ENDPOINT,
        headers={"Authorization": f"token {token}", "Accept": "application/json"},
        json={"booking_id": booking, "amount_minor": delivery.amount_minor, "currency": delivery.currency},
        timeout=(3, 10),
        allow_redirects=False,
    )
    if response.status_code != 200:
        raise requests.HTTPError(response=response)
    payload = response.json()
    message = payload.get("message") if isinstance(payload, dict) else None
    if not isinstance(message, dict) or not isinstance(message.get("invoice"), str) or not message["invoice"]:
        raise ValueError("Invalid invoice response from NGS ERP.")
    if not isinstance(message.get("created"), bool):
        raise ValueError("Missing creation status from NGS ERP.")
    return message
