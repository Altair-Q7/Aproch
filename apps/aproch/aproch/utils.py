"""Small helpers shared across the app."""

import hashlib
import hmac
import secrets

import frappe
from frappe.utils import get_datetime


def settings():
    return frappe.get_cached_doc("Aproch Settings")


def display_name(first_name, last_name=None):
    """'Aditi Menon' is shown as 'Aditi M.' on every shared screen."""
    first = (first_name or "").strip().split(" ")[0].title() or "Client"
    initial = (last_name or "").strip()[:1].upper()
    return f"{first} {initial}." if initial else first


def mask_phone(phone):
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    return f"+{digits[:2]} ••••• {digits[-2:]}" if len(digits) >= 6 else "•••"


def new_token():
    return secrets.token_urlsafe(24)


def hash_token(token):
    return hashlib.sha256((token or "").encode()).hexdigest()


def token_matches(token_hash, token):
    if not token_hash or not isinstance(token, str) or not 20 <= len(token) <= 64:
        return False
    return hmac.compare_digest(token_hash, hash_token(token))


def when(value):
    """Readable date and time for messages: 'Tue 16 Dec, 10:00 AM'."""
    dt = get_datetime(value)
    return dt.strftime("%a %-d %b, %-I:%M %p")


def site_url(path):
    return frappe.utils.get_url(path)
