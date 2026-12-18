"""UPI checkout for a held session. A session is confirmed only after the payment is verified."""

import frappe
from frappe.utils import get_datetime, now_datetime

from aproch.payments import gateway
from aproch.utils import token_matches


def _locked(session_name):
    """Lock the session and its payment so two checkouts can't race."""
    frappe.db.sql("SELECT name FROM `tabSession` WHERE name = %s FOR UPDATE", session_name)
    session = frappe.get_doc("Session", session_name)
    payment_name = frappe.db.get_value("Payment", {"session": session_name}, "name", for_update=True)
    payment = frappe.get_doc("Payment", payment_name) if payment_name else None
    return session, payment


def authorise(session_name, token):
    """The client proves they own the session with the token from their link."""
    if not isinstance(session_name, str) or not frappe.db.exists("Session", session_name):
        gateway.fail("This link is invalid or has expired.", 404)
    stored = frappe.db.get_value("Session", session_name, "client_token_hash")
    if not token_matches(stored, token):
        gateway.fail("This link is invalid or has expired.", 404)


def hold_is_live(session):
    return session.status == "Held" and get_datetime(session.hold_expires_at) > now_datetime()


def status(session, payment=None):
    return {
        "session": session.name,
        "session_status": session.status,
        "practitioner": session.practitioner,
        "starts_at": str(session.starts_at),
        "hold_expires_at": str(session.hold_expires_at) if session.hold_expires_at else None,
        "fee": session.fee,
        "payment_state": payment.status if payment else "Pending",
        "payment_reference": payment.transaction_id if payment else None,
        "refund_state": payment.refund_status if payment else None,
        "refund_amount": payment.refund_amount if payment else None,
        "meet_code": session.meet_code if session.status in ("Confirmed", "Completed") else None,
    }


def start(session_name, token):
    authorise(session_name, token)
    session, payment = _locked(session_name)
    if payment and payment.status != "Pending":
        return status(session, payment)
    if not hold_is_live(session):
        gateway.fail("This hold has expired. Please choose another time.", 409)
    provider = gateway.mode()
    if payment and payment.provider != provider:
        gateway.fail("The payment mode changed. Please book again.", 409)
    if not payment:
        purpose = "Nutrition package" if session.starts_package else "Session fee"
        amount = session.fee
        payment = frappe.get_doc({
            "doctype": "Payment", "session": session.name, "client_label": session.client_label,
            "purpose": purpose, "amount": amount, "provider": provider, "status": "Pending",
        })
        payment.insert(ignore_permissions=True)
        payment.db_set("order_id", gateway.create_order(payment.name, gateway.paise(amount), provider))
    return {**status(session, payment), "provider": payment.provider, "order_id": payment.order_id,
            "amount": payment.amount, "amount_paise": gateway.paise(payment.amount),
            "key_id": gateway.credentials()[0] if payment.provider == gateway.RAZORPAY else None}


def capture(session, payment, entity, client_token=None):
    """Apply a verified provider payment. Late payments go to staff review instead."""
    if not payment or entity.get("order_id") != payment.order_id:
        gateway.fail("This payment does not belong to the session.", 409)
    if (entity.get("amount") != gateway.paise(payment.amount) or entity.get("currency") != "INR"
            or entity.get("method") != "upi"):
        gateway.fail("The payment does not match the expected UPI amount.", 409)
    if entity.get("status") not in {"captured", "refunded"}:
        return status(session, payment)
    if payment.transaction_id:
        if payment.transaction_id != entity.get("id"):
            gateway.fail("Another payment is already recorded for this session.", 409)
        return status(session, payment)

    in_time = hold_is_live(session) and entity["status"] == "captured" and not entity.get("amount_refunded")
    payment.db_set({"status": "Captured" if in_time else "Captured - Review",
                    "transaction_id": entity["id"], "captured_at": now_datetime()})
    session.db_set({"payment": payment.name, "payment_status": "Paid" if in_time else "Needs review"})
    if in_time:
        from aproch.bookings.lifecycle import confirm
        from aproch.finance.ngs_booking import queue_test_booking

        confirm(session, client_token)
        if payment.purpose == "Nutrition package":
            from aproch.nutrition.plan import start_plan
            start_plan(session, payment)
        queue_test_booking(session, payment)
    else:
        frappe.get_doc({
            "doctype": "Follow Up", "follow_up_type": "Payment needs review", "client": session.client,
            "session": session.name, "due_at": now_datetime(),
            "details": "Payment arrived after the 30-minute hold ended. Offer a new time, or refund.",
        }).insert(ignore_permissions=True)
    session.reload()
    return status(session, payment)


def simulate(session_name, token):
    authorise(session_name, token)
    if gateway.mode() != gateway.SIMULATOR:
        gateway.fail("The payment simulator is switched off.", 403)
    session, payment = _locked(session_name)
    if not payment or payment.provider != gateway.SIMULATOR:
        gateway.fail("Start the payment first.", 409)
    return capture(session, payment, {
        "id": "simpay_" + payment.name.replace("-", "") + frappe.generate_hash(length=6),
        "order_id": payment.order_id, "currency": "INR", "method": "upi",
        "amount": gateway.paise(payment.amount), "status": "captured",
    }, client_token=token)


def verify(session_name, token, order_id, payment_id, signature):
    authorise(session_name, token)
    session, payment = _locked(session_name)
    if not payment or payment.provider != gateway.RAZORPAY or order_id != payment.order_id:
        gateway.fail("Invalid order for this session.", 409)
    entity = gateway.verify_checkout(payment.order_id, payment_id, signature)
    return capture(session, payment, entity, client_token=token)


def check(session_name, token):
    authorise(session_name, token)
    session, payment = _locked(session_name)
    if payment and payment.provider == gateway.RAZORPAY and payment.status == "Pending":
        entity = gateway.captured_for_order(payment.order_id)
        if entity:
            return capture(session, payment, entity, client_token=token)
    return status(session, payment)
