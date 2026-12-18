"""Role-scoped data for Aproch's staff Desk pages."""

import frappe
from frappe import _
from frappe.model import get_permitted_fields
from frappe.permissions import has_permission
from frappe.utils import nowdate

from aproch_payments.module_controls import module_status
from aproch_payments.setup import BOOKING, PAID, PAYMENT, REFUNDED, WORKFLOW
from aproch_payments.theme import can_administer_aproch, can_open_aproch


ENQUIRY = "Aproch Enquiry"
CONFIRMED = ["in", [PAID, "Aproch Demo Confirmed"]]


def _readable(doctype, fields=()):
    return has_permission(doctype, "read", print_logs=False) and set(fields).issubset(
        get_permitted_fields(doctype)
    )


def _metric(key, doctype, filters):
    if not _readable(doctype, filters):
        return None
    counts = frappe.get_list(
        doctype, filters=filters, fields=[{"COUNT": "name", "as": "total"}], order_by=None,
    )
    return {"key": key, "count": counts[0].total if counts else 0, "filters": filters}


def _records(doctype, fields, *, order, filters=None):
    if not _readable(doctype, set(fields) | set(filters or {})):
        return None
    return frappe.get_list(doctype, fields=fields, filters=filters, order_by=order, limit_page_length=5)


@frappe.whitelist(methods=["GET"])
def get_today():
    if not can_open_aproch():
        frappe.throw(_("Aproch staff access is required."), frappe.PermissionError)
    today = nowdate()
    metrics = (
        _metric("enquiries", ENQUIRY, {"status": "Open"}),
        _metric("pending", BOOKING, {"status": "Payment Pending"}),
        _metric("today", BOOKING, {"session_date": today, "status": CONFIRMED}),
        _metric("reviews", PAYMENT, {"state": "Captured - Review"}),
    )
    return {
        "date": today,
        "metrics": [metric for metric in metrics if metric is not None],
        "enquiries": _records(ENQUIRY, ["name", "creation"], order="creation asc", filters={"status": "Open"}),
        "bookings": _records(
            BOOKING,
            ["name", "service", "session_date", "session_time", "status"],
            order="session_date asc, session_time asc",
            filters={"session_date": [">=", today], "status": ["!=", REFUNDED]},
        ),
        "can_open_queue": _readable(ENQUIRY, {"status"}),
    }


@frappe.whitelist(methods=["GET"])
def get_administration():
    if not can_administer_aproch():
        frappe.throw(_("Aproch administrator access is required."), frappe.PermissionError)

    return {
        "modules": module_status(),
        "access": {
            "users": _readable("User"),
            "roles": _readable("Role"),
            "workflow": has_permission("Workflow", "read", doc=WORKFLOW, print_logs=False),
            "settings": _readable("System Settings"),
        },
        "workflow": WORKFLOW,
    }
