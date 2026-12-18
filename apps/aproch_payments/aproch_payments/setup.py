import json
from pathlib import Path
import frappe

BOOKING = "Aproch Booking"
PAYMENT = "Aproch UPI Payment"
SLOT = "Aproch Slot Hold"
PAID = "UPI Confirmed"
REFUNDED = "UPI Refunded"
WORKFLOW = "Aproch Demo Payment Verification"
AUTHORITY = "Aproch Gateway Authority"
OPERATOR = "Aproch Operator"
REFUND_MANAGER = "Aproch Refund Manager"
PAY_ACTION = "Confirm Captured UPI Payment"
REFUND_ACTION = "Close Refunded UPI Booking"

DENY = {key: 0 for key in (
    "read", "write", "create", "delete", "submit", "cancel", "amend",
    "report", "export", "import", "share", "print", "email", "select",
)}


def field(name, label, fieldtype="Data", **properties):
    return {"fieldname": name, "label": label, "fieldtype": fieldtype, **properties}


def ensure_doctype(name, fields, autoname, readers):
    if frappe.db.exists("DocType", name):
        return
    frappe.get_doc({
        "doctype": "DocType",
        "name": name,
        "module": "Aproch Payments",
        "custom": 1,
        "track_changes": 1,
        "autoname": autoname,
        "permissions": [
            {"role": role, **DENY, "read": 1, "report": 1} for role in readers
        ],
        "fields": fields,
    }).insert()


def configure():
    defaults = json.loads(Path(__file__).with_name("site_defaults.json").read_text())
    for role, desk in ((OPERATOR, 1), ("Aproch Demo API", 0), (AUTHORITY, 0), (REFUND_MANAGER, 1)):
        if not frappe.db.exists("Role", role):
            frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": desk}).insert()

    for definition in defaults["doctypes"]:
        if not frappe.db.exists("DocType", definition["name"]):
            frappe.get_doc(definition).insert()

    ensure_doctype(SLOT, [
        field("slot_key", "Slot Key", reqd=1),
        field("session_date", "Session Date", "Date", reqd=1, search_index=1),
        field("service", "Service", reqd=1),
        field("booking", "Current Booking", "Link", options=BOOKING),
        field("expires_at", "Hold Expires", "Datetime"),
        field("is_confirmed", "Confirmed", "Check"),
    ], "field:slot_key", ["System Manager"])

    ensure_doctype(PAYMENT, [
        field("booking", "Booking", "Link", options=BOOKING, reqd=1, unique=1, in_list_view=1),
        field("provider", "Provider", reqd=1),
        field("order_id", "Order ID", unique=1),
        field("payment_id", "Transaction ID", unique=1),
        field("amount_paise", "Amount (paise)", "Int", reqd=1),
        field("state", "Payment Status", "Select",
              options="Pending\nCaptured\nCaptured - Review", in_list_view=1, reqd=1),
        field("captured_at", "Captured At", "Datetime"),
        field("refund_state", "Refund Status", "Select",
              options="\nRequested\nPending\nProcessed\nFailed", in_list_view=1),
        field("refund_id", "Refund ID", unique=1),
        field("refund_amount_paise", "Refund Amount (paise)", "Int"),
        field("refund_reason", "Refund Reason", "Small Text"),
        field("refund_requested_by", "Refund Requested By", "Link", options="User"),
    ], "field:booking", ["System Manager", OPERATOR, REFUND_MANAGER])

    booking = frappe.get_doc("DocType", BOOKING)
    fields = {row.fieldname: row for row in booking.fields}
    changed = False
    for spec in (
        field("aproch_checkout_hash", "Checkout Token Hash", hidden=1, no_copy=1, permlevel=1),
        field("aproch_slot_key", "Slot Key", hidden=1, no_copy=1, search_index=1),
    ):
        if spec["fieldname"] not in fields:
            booking.append("fields", spec)
            changed = True
    statuses = fields["status"]
    for state in (PAID, REFUNDED):
        if state not in statuses.options.splitlines():
            statuses.options += "\n" + state
            changed = True
    if not statuses.allow_on_submit:
        statuses.allow_on_submit = 1
        changed = True
    if changed:
        booking.save()

    for state, style in (
        ("Payment Pending", "Warning"), ("Aproch Demo Confirmed", "Success"),
        (PAID, "Success"), (REFUNDED, "Info"),
    ):
        if not frappe.db.exists("Workflow State", state):
            frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": state, "style": style}).insert()
    for name in ("Verify Demo Payment", PAY_ACTION, REFUND_ACTION):
        if not frappe.db.exists("Workflow Action Master", name):
            frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": name}).insert()

    workflow = (
        frappe.get_doc("Workflow", WORKFLOW)
        if frappe.db.exists("Workflow", WORKFLOW)
        else frappe.get_doc(defaults["workflow"])
    )
    states = {row.state for row in workflow.states}
    actions = {row.action for row in workflow.transitions}
    changed = workflow.is_new()
    for state in (PAID, REFUNDED):
        if state not in states:
            workflow.append("states", {"state": state, "doc_status": "1", "allow_edit": AUTHORITY})
            changed = True

    demo = next(row for row in workflow.transitions if row.action == "Verify Demo Payment")
    if "doc.aproch_checkout_hash" not in (demo.condition or ""):
        demo.condition = "not doc.aproch_checkout_hash and (" + demo.condition + ")"
        changed = True

    transitions = [
        (PAY_ACTION, "Payment Pending", PAID,
         'frappe.db.get_value("Aproch UPI Payment", doc.name, "state") == "Captured"'),
        (REFUND_ACTION, PAID, REFUNDED,
         'frappe.db.get_value("Aproch UPI Payment", doc.name, "refund_state") == "Processed"'),
    ]
    for action, state, next_state, condition in transitions:
        if action not in actions:
            workflow.append("transitions", {
                "state": state, "action": action, "next_state": next_state,
                "allowed": AUTHORITY, "allow_self_approval": 1, "condition": condition,
            })
            changed = True
    if changed:
        workflow.save()

    _client_script("Aproch UPI Payment actions", PAYMENT, "payment_desk.js")
    _client_script("Aproch Booking UPI shortcut", BOOKING, "booking_desk.js")

    from .theme import configure_administration, configure_theme, get_operations_workspace

    workspace = get_operations_workspace()
    label = "UPI payments and refunds"
    if not any(shortcut.label == label for shortcut in workspace.shortcuts):
        workspace.append("shortcuts", {
            "type": "DocType", "link_to": PAYMENT, "doc_view": "List",
            "label": label, "color": "blue", "format": "{}",
        })
        for shortcut in workspace.shortcuts:
            if shortcut.label == "Confirmed bookings":
                shortcut.stats_filter = json.dumps({"status": ["in", ["Aproch Demo Confirmed", PAID]]})
        layout = json.loads(workspace.content)
        layout.append({"id": "aproch-upi", "type": "shortcut", "data": {"shortcut_name": label, "col": 4}})
        workspace.content = json.dumps(layout)
        workspace.save()
    configure_theme(workspace)
    configure_administration()


def _client_script(name, doctype, filename):
    script = (Path(__file__).parent / filename).read_text()
    existing = frappe.db.exists("Client Script", name)
    if existing:
        doc = frappe.get_doc("Client Script", name)
        if doc.script != script:
            doc.script = script
            doc.save()
    else:
        frappe.get_doc({
            "doctype": "Client Script", "name": name, "dt": doctype,
            "view": "Form", "enabled": 1, "script": script,
        }).insert()
