"""The Aproch Operations workspace: the one screen the admin and founders start from."""

import json
from pathlib import Path

import frappe

WORKSPACE = "Aproch Operations"
ASSETS = Path(__file__).resolve().parent.parent / "public" / "desk"
ROLES = ["Founder", "Aproch Admin", "Practitioner", "System Manager"]
TOUR = "Aproch tour"

# Queue shortcuts: label, doctype, filters, colour.
QUEUES = [
    ("Enquiries waiting", "Enquiry", {"status": ["in", ["New", "Acknowledged"]]}, "Orange"),
    ("Holds awaiting payment", "Session", {"status": "Held"}, "Yellow"),
    ("Upcoming sessions", "Session", {"status": "Confirmed"}, "Green"),
    ("Follow-ups due", "Follow Up", {"status": "Open"}, "Blue"),
    ("Safety alerts", "Safety Alert", {"status": "Open"}, "Red"),
    ("Payouts to approve", "Payout Run", {"docstatus": 0}, "Purple"),
]

# Number cards: name, doctype, function (or "Custom"), field (or method), filters.
CARDS = [
    ("Enquiries today", "Enquiry", "Count", None, [["Enquiry", "received_at", "Timespan", "today"]]),
    ("Sessions this week", "Session", "Count", None,
     [["Session", "starts_at", "Timespan", "this week"],
      ["Session", "status", "in", ["Confirmed", "Completed", "No-show"]]]),
    ("Average rating", "Session Feedback", "Custom", "aproch.api.desk.average_rating", []),
    ("Open follow-ups", "Follow Up", "Count", None, [["Follow Up", "status", "=", "Open"]]),
]
CHART = "Sessions per day"

LINKS = [
    ("Bookings", [("Find a slot", "Page", "find-a-slot"), ("Enquiry", "DocType", "Enquiry"),
                  ("Session", "DocType", "Session"), ("Client", "DocType", "Client")]),
    ("Care", [("Follow Up", "DocType", "Follow Up"), ("Session Feedback", "DocType", "Session Feedback"),
              ("Safety Alert", "DocType", "Safety Alert"), ("Message Log", "DocType", "Message Log")]),
    ("Money", [("Payment", "DocType", "Payment"), ("Payout Run", "DocType", "Payout Run"),
               ("Weekly Numbers", "Report", "Weekly Numbers")]),
    ("Nutrition", [("Nutrition Plan", "DocType", "Nutrition Plan"), ("Food Log", "DocType", "Food Log")]),
    ("Practice", [("Practitioner", "DocType", "Practitioner"), ("Aproch Settings", "DocType", "Aproch Settings")]),
]


def _upsert(doctype, name, values):
    doc = frappe.get_doc(doctype, name) if frappe.db.exists(doctype, name) else frappe.new_doc(doctype)
    doc.update(values)
    doc.flags.ignore_permissions = True
    doc.save() if not doc.is_new() else doc.insert()
    return doc


def configure_workspace():
    tour = _tour_block()
    for name, doctype, function, field, filters in CARDS:
        values = {"name": name, "label": name, "document_type": doctype, "filters_json": json.dumps(filters),
                  "is_public": 1, "is_standard": 0, "module": "Bookings", "show_percentage_stats": 0}
        if function == "Custom":
            values.update({"type": "Custom", "method": field})
        else:
            values.update({"type": "Document Type", "function": function, "aggregate_function_based_on": field})
        _upsert("Number Card", name, values)
        # A Link to Currency picks up the site default (INR), which would print counts as rupees.
        frappe.db.set_value("Number Card", name, "currency", None)
    _upsert("Dashboard Chart", CHART, {
        "chart_name": CHART, "chart_type": "Count", "document_type": "Session", "based_on": "starts_at",
        "timeseries": 1, "time_interval": "Daily", "timespan": "Last Month", "type": "Bar",
        "filters_json": json.dumps([["Session", "status", "in", ["Confirmed", "Completed", "No-show"]]]),
        "is_public": 1, "is_standard": 0, "module": "Bookings", "color": "#0d9488",
    })

    ws = frappe.get_doc("Workspace", WORKSPACE) if frappe.db.exists("Workspace", WORKSPACE) \
        else frappe.new_doc("Workspace")
    ws.update({"label": WORKSPACE, "title": WORKSPACE, "module": "Bookings", "public": 1, "icon": "calendar",
               "sequence_id": 0, "type": "Workspace", "is_hidden": 0})
    ws.set("roles", [{"role": r} for r in ROLES])
    ws.set("shortcuts", [])
    for label, target, filters, colour in QUEUES:
        ws.append("shortcuts", {"type": "DocType", "link_to": target, "doc_view": "List", "label": label,
                                "color": colour, "stats_filter": json.dumps(filters), "format": "{} waiting"})
    if frappe.db.exists("Page", "find-a-slot"):
        ws.append("shortcuts", {"type": "Page", "link_to": "find-a-slot", "label": "Find a slot", "color": "Pink"})
    ws.set("number_cards", [{"number_card_name": c[0], "label": c[0]} for c in CARDS])
    ws.set("charts", [{"chart_name": CHART, "label": CHART}])
    ws.set("custom_blocks", [{"custom_block_name": tour, "label": tour}] if tour else [])
    ws.set("links", [])
    for card, items in LINKS:
        ws.append("links", {"type": "Card Break", "label": card})
        for label, link_type, target in items:
            if frappe.db.exists(link_type, target):
                ws.append("links", {"type": "Link", "label": label, "link_type": link_type, "link_to": target})

    content = []
    if tour:
        content.append({"id": "tour", "type": "custom_block", "data": {"custom_block_name": tour, "col": 12}})
    content += [{"id": f"n{i}", "type": "number_card", "data": {"number_card_name": c[0], "col": 3}}
                for i, c in enumerate(CARDS)]
    content.append(_header("q", "Today's queues"))
    content += [{"id": f"s{i}", "type": "shortcut", "data": {"shortcut_name": row.label, "col": 4}}
                for i, row in enumerate(ws.shortcuts)]
    content.append({"id": "chart", "type": "chart", "data": {"chart_name": CHART, "col": 12}})
    content.append(_header("l", "Everything else"))
    content += [{"id": f"c{i}", "type": "card", "data": {"card_name": card, "col": 4}}
                for i, (card, _items) in enumerate(LINKS)]
    ws.content = json.dumps(content)
    ws.flags.ignore_permissions = True
    ws.save() if not ws.is_new() else ws.insert()


def _header(key, text):
    return {"id": f"h{key}", "type": "header",
            "data": {"text": f'<span class="h4"><b>{text}</b></span>', "col": 12}}


def _tour_block():
    html = ASSETS / "tour.html"
    if not html.exists():
        return None
    css = ASSETS / "tour.css"
    _upsert("Custom HTML Block", TOUR, {"name": TOUR, "html": html.read_text(),
                                        "style": css.read_text() if css.exists() else "", "private": 0})
    return TOUR
