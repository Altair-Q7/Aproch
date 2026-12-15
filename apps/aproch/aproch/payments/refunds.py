"""Refunds follow the policy in Aproch Settings. Only founders can issue them."""

import json
import os

import frappe
from frappe.utils import flt, get_datetime, now_datetime

from aproch.care import messages
from aproch.finance.payout import apply_session_money
from aproch.payments import gateway
from aproch.utils import settings

REFUNDERS = ("Founder", "System Manager")


def policy_amount(session, payment, at=None):
    """Return (amount, rule) for cancelling `session` at time `at`."""
    cfg = settings()
    at = at or now_datetime()
    hours_left = (get_datetime(session.starts_at) - at).total_seconds() / 3600
    if session.status in ("Completed", "No-show") or hours_left <= 0:
        return 0, "No refund once the session has started or was missed"
    if hours_left >= (cfg.full_refund_hours or 24):
        return flt(payment.amount), f"Full refund: cancelled {cfg.full_refund_hours} or more hours before"
    percent = flt(cfg.partial_refund_percent)
    return flt(payment.amount * percent / 100, 2), (
        f"{percent:g}% refund: cancelled less than {cfg.full_refund_hours} hours before")


def preview(session_name):
    session = frappe.get_doc("Session", session_name)
    payment = frappe.get_doc("Payment", session.payment) if session.payment else None
    if not payment:
        if session.status == "Held":
            return {"amount": 0, "rule": "Nothing was paid, so the hold is simply released."}
        return {"amount": 0, "rule": "This session was free (part of a paid package), so there is nothing to refund."}
    amount, rule = policy_amount(session, payment)
    return {"amount": amount, "rule": rule, "paid": payment.amount}


def cancel(session_name, reason):
    """Cancel a session and refund what the policy allows."""
    reason = (reason or "").strip()
    if not reason or len(reason) > 500:
        gateway.fail("Please give a reason (up to 500 characters).")
    frappe.db.sql("SELECT name FROM `tabSession` WHERE name = %s FOR UPDATE", session_name)
    session = frappe.get_doc("Session", session_name)
    if session.status in ("Cancelled", "Expired"):
        return preview(session_name)
    payment = frappe.get_doc("Payment", session.payment) if session.payment else None
    if payment and payment.status in ("Captured", "Captured - Review"):
        frappe.only_for(REFUNDERS)
        amount, rule = policy_amount(session, payment)
        if payment.status == "Captured - Review":
            amount, rule = flt(payment.amount), "Full refund: payment arrived after the hold ended"
        if amount > 0 and not payment.refund_status:
            payment.db_set({"refund_status": "Requested", "refund_amount": amount, "refund_rule": rule,
                            "refund_reason": reason, "refund_requested_by": frappe.session.user})
            frappe.db.commit()  # keep the approval even if the gateway call times out
            apply_refund(session, payment, gateway.refund_payment(payment, amount))
        elif amount == 0:
            payment.db_set({"refund_rule": rule, "refund_reason": reason})
        session.reload()
    session.db_set("status", "Cancelled")
    messages.cancel_pending(session)
    apply_session_money(session)
    if session.enquiry:
        frappe.db.set_value("Enquiry", session.enquiry, "status", "Acknowledged")
    return preview(session_name)


def apply_refund(session, payment, entity):
    states = {"pending": "Pending", "processed": "Processed", "failed": "Failed"}
    if (entity.get("payment_id") != payment.transaction_id or entity.get("currency") != "INR"
            or entity.get("amount") != gateway.paise(payment.refund_amount)):
        gateway.fail("The refund does not match the approved request.", 409)
    state = states.get(entity.get("status"))
    if not state:
        gateway.fail("The gateway returned an unknown refund status.", 502)
    if payment.refund_id and payment.refund_id != entity.get("id"):
        gateway.fail("A different refund is already recorded.", 409)
    if payment.refund_status == "Processed":
        return
    payment.db_set({"refund_status": state, "refund_id": entity["id"],
                    "refunded_at": now_datetime() if state == "Processed" else None})
    if state == "Processed":
        full = flt(payment.refund_amount) >= flt(payment.amount)
        session.db_set({"refund_amount": payment.refund_amount,
                        "payment_status": "Refunded" if full else "Partly refunded"})
        messages.queue("Refund processed", "Client",
                       f"We've refunded ₹{payment.refund_amount:,.0f} to your UPI account "
                       f"(reference {payment.refund_id}). It can take 3 to 5 working days to appear.",
                       session, recipient=messages.client_recipient(session.client))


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
    from aproch.payments.checkout import _locked, capture

    payload, name = event.get("payload", {}), event.get("event")
    if name == "payment.captured":
        ref = payload.get("payment", {}).get("entity", {})
        session = frappe.db.get_value("Payment", {"order_id": ref.get("order_id"),
                                                  "provider": gateway.RAZORPAY}, "session")
        if session:
            s, p = _locked(session)
            capture(s, p, gateway.fetch_payment(ref.get("id")))
    elif name in {"refund.created", "refund.processed", "refund.failed"}:
        ref = payload.get("refund", {}).get("entity", {})
        session = frappe.db.get_value("Payment", {"transaction_id": ref.get("payment_id"),
                                                  "provider": gateway.RAZORPAY}, "session")
        if session:
            s, p = _locked(session)
            if p.refund_status:
                apply_refund(s, p, gateway.fetch_refund(ref.get("payment_id"), ref.get("id")))
    return {"received": True}
