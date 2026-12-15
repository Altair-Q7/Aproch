"""The founders' weekly numbers, this week next to last week."""

from datetime import datetime, timedelta

import frappe
from frappe import _
from frappe.utils import flt, getdate

from aproch.finance.payout import week_bounds

SOURCES = ["WhatsApp", "Website", "Instagram", "Campus referral", "Practitioner referral", "Feedback form"]


def execute(filters=None):
    day = getdate((filters or {}).get("week"))
    this_week, last_week = week_bounds(day), week_bounds(day - timedelta(days=7))
    now, before = numbers(*this_week), numbers(*last_week)

    columns = [
        {"fieldname": "measure", "label": _("Measure"), "fieldtype": "Data", "width": 380},
        {"fieldname": "this_week", "label": _("{0} to {1}").format(this_week[0].strftime("%d %b"),
                                                                  this_week[1].strftime("%d %b")),
         "fieldtype": "Data", "width": 160},
        {"fieldname": "last_week", "label": _("Week before"), "fieldtype": "Data", "width": 160},
    ]
    data = []
    for label, key, heading in ROWS:
        data.append({"measure": label, "this_week": fmt(now.get(key)), "last_week": fmt(before.get(key)),
                     "is_heading": heading, "indent": 0 if heading else 1})
    chart = {
        "data": {"labels": SOURCES, "datasets": [
            {"name": _("This week"), "values": [now[f"source:{s}"] for s in SOURCES]},
            {"name": _("Week before"), "values": [before[f"source:{s}"] for s in SOURCES]}]},
        "type": "bar", "title": _("Enquiries by source"), "colors": ["#0d9488", "#c7d2cf"],
    }
    summary = [
        {"label": _("Enquiries"), "value": now["enquiries"], "indicator": "Blue"},
        {"label": _("Sessions booked"), "value": now["booked"], "indicator": "Green"},
        {"label": _("Average rating"), "value": fmt(now["rating"]), "indicator": "Orange"},
        {"label": _("No-shows"), "value": now["no_shows"], "indicator": "Red" if now["no_shows"] else "Green"},
    ]
    return columns, data, None, chart, summary


ROWS = [
    ("Enquiries", "enquiries", True),
    *[(f"from {s}", f"source:{s}", False) for s in SOURCES],
    ("Sessions booked (paid)", "booked", True),
    ("Typical minutes from first message to booking", "minutes_to_book", False),
    ("Sessions held", "held", True),
    ("No-shows", "no_shows", False),
    ("Cancelled", "cancelled", False),
    ("Feedback received", "feedback", True),
    ("Average rating (out of 5)", "rating", False),
    ("Low ratings (2 or less)", "low", False),
    ("Repeat clients", "repeat", True),
    ("Nutrition interest", "nutrition", True),
    ("Fees kept after refunds (₹)", "kept", True),
    ("Aproch commission (₹)", "commission", False),
]


def fmt(value):
    if value is None:
        return "–"
    if isinstance(value, float):
        return f"{value:,.1f}" if value < 100 else f"{value:,.0f}"
    return f"{value:,}"


def numbers(start, end):
    lo = datetime.combine(start, datetime.min.time())
    hi = datetime.combine(end, datetime.max.time())
    between = ["between", [lo, hi]]
    out = {}

    enquiries = frappe.get_all("Enquiry", filters={"received_at": between}, fields=["channel", "interest"])
    out["enquiries"] = len(enquiries)
    for s in SOURCES:
        out[f"source:{s}"] = sum(1 for e in enquiries if e.channel == s)

    booked = frappe.get_all("Payment", filters={"captured_at": between, "status": "Captured"}, pluck="session")
    out["booked"] = len(booked)
    minutes = sorted(m for m in frappe.get_all("Enquiry", filters={"received_at": between, "status": "Booked"},
                                               pluck="minutes_to_book") if m is not None)
    out["minutes_to_book"] = minutes[len(minutes) // 2] if minutes else None

    sessions = frappe.get_all("Session", filters={"starts_at": between},
                              fields=["name", "client", "status", "fee", "refund_amount", "commission_amount",
                                      "payment_status"])
    out["held"] = sum(1 for s in sessions if s.status == "Completed")
    out["no_shows"] = sum(1 for s in sessions if s.status == "No-show")
    out["cancelled"] = sum(1 for s in sessions if s.status == "Cancelled")

    ratings = frappe.get_all("Session Feedback", filters={"submitted_at": between},
                             fields=["rating"])
    out["feedback"] = len(ratings)
    out["rating"] = round(sum(r.rating for r in ratings) / len(ratings), 1) if ratings else None
    out["low"] = sum(1 for r in ratings if r.rating <= 2)

    clients = {s.client for s in sessions if s.status in ("Completed", "Confirmed", "No-show")}
    out["repeat"] = sum(1 for c in clients if frappe.db.count("Session", {
        "client": c, "status": ["in", ["Completed", "No-show"]], "starts_at": ["<", lo]}) > 0)

    # Ticking "interested in nutrition" in feedback also creates an Enquiry, so this counts both sources.
    out["nutrition"] = sum(1 for e in enquiries if (e.interest or "").startswith("Nutrition"))
    paid = [s for s in sessions if s.payment_status in ("Paid", "Partly refunded", "Refunded")]
    out["kept"] = flt(sum(flt(s.fee) - flt(s.refund_amount) for s in paid))
    out["commission"] = flt(sum(flt(s.commission_amount) for s in paid))
    return out
