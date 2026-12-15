"""UPI gateway: a local simulator, or Razorpay in Test Mode only. Live keys are refused.

Amounts are rupees everywhere in the app and converted to paise only here.
"""

import hashlib
import hmac
import os
import re

import frappe
import requests

SIMULATOR = "simulator"
RAZORPAY = "razorpay-test"


class PaymentError(frappe.ValidationError):
    def __init__(self, message, status):
        super().__init__(message)
        self.http_status_code = status


def fail(message, status=400):
    raise PaymentError(message, status)


def paise(rupees):
    return int(round(float(rupees) * 100))


def mode():
    value = os.environ.get("APROCH_PAYMENT_MODE", "")
    if value == SIMULATOR:
        return value
    if value == RAZORPAY:
        credentials()
        return value
    fail("UPI checkout is currently unavailable.", 503)


def credentials():
    key = os.environ.get("RAZORPAY_KEY_ID", "")
    secret = os.environ.get("RAZORPAY_KEY_SECRET", "")
    if not key.startswith("rzp_test_") or not secret:
        fail("Razorpay test credentials are missing.", 503)
    return key, secret


def request(endpoint, *, data=None, params=None, headers=None):
    auth = credentials()
    try:
        response = requests.request(
            "GET" if data is None else "POST",
            "https://api.razorpay.com/v1/" + endpoint,
            auth=auth, json=data, params=params, headers=headers,
            timeout=(3, 7), allow_redirects=False,
        )
        if not response.ok:
            fail("Razorpay did not complete the request. Check the gateway and retry.", 502)
        payload = response.json()
    except (requests.RequestException, ValueError):
        fail("Razorpay did not respond. Retry with the same booking.", 502)
    if not isinstance(payload, dict):
        fail("Razorpay returned an unexpected response.", 502)
    return payload


def identifier(value, prefix):
    if not isinstance(value, str) or not re.fullmatch(prefix + r"[A-Za-z0-9]{3,80}", value):
        fail("Invalid gateway reference.")
    return value


def create_order(booking, amount, provider):
    """`booking` is the receipt (a Payment name); `amount` is in paise."""
    if provider == SIMULATOR:
        return "simorder_" + booking.replace("-", "")
    existing = request("orders", params={"receipt": booking, "count": 10})
    matches = [order for order in existing.get("items", []) if order.get("receipt") == booking]
    if len(matches) > 1:
        fail("More than one order matches this booking. Staff review is required.", 409)
    order = matches[0] if matches else request("orders", data={
        "amount": amount, "currency": "INR", "receipt": booking, "partial_payment": False,
    })
    if order.get("amount") != amount or order.get("currency") != "INR" or order.get("receipt") != booking:
        fail("The Razorpay order does not match the booking.", 502)
    return identifier(order.get("id"), "order_")


def signature_matches(secret, payload, signature):
    if not isinstance(signature, str) or not re.fullmatch(r"[0-9a-f]{64}", signature):
        return False
    expected = hmac.digest(secret.encode(), payload, hashlib.sha256).hex()
    return hmac.compare_digest(expected, signature)


def verify_checkout(order, payment, signature):
    _, secret = credentials()
    payment_id = identifier(payment, "pay_")
    if not signature_matches(secret, f"{order}|{payment_id}".encode(), signature):
        fail("Payment confirmation signature is invalid.", 403)
    return fetch_payment(payment_id)


def fetch_payment(payment_id):
    return request("payments/" + identifier(payment_id, "pay_"))


def captured_for_order(order_id):
    result = request("orders/" + identifier(order_id, "order_") + "/payments")
    return next((item for item in result.get("items", []) if item.get("status") in {"captured", "refunded"}), None)


def refund_payment(payment, amount):
    """Refund `amount` rupees of a captured payment. Safe to call again for the same refund."""
    if payment.provider == SIMULATOR:
        return {"id": "simrefund_" + payment.name.replace("-", ""), "payment_id": payment.transaction_id,
                "amount": paise(amount), "currency": "INR", "status": "processed"}
    if mode() != RAZORPAY:
        fail("Enable Razorpay Test Mode to manage this refund.", 503)
    payment_id = identifier(payment.transaction_id, "pay_")
    if payment.refund_id:
        return request(f"payments/{payment_id}/refunds/" + identifier(payment.refund_id, "rfnd_"))
    receipt = "APROCH-" + payment.name
    return request(f"payments/{payment_id}/refund", data={
        "amount": paise(amount), "speed": "normal", "receipt": receipt,
    }, headers={"X-Refund-Idempotency": receipt})


def fetch_refund(payment_id, refund_id):
    return request("payments/" + identifier(payment_id, "pay_") +
                   "/refunds/" + identifier(refund_id, "rfnd_"))
