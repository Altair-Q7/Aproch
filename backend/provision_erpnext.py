import json
import os
from pathlib import Path
import secrets
import subprocess
import sys


CONTAINER = "erpnext-backend-1"
SITE = "localhost"
APROCH_SITE = "aproch.localhost"
API_USER = "aproch-demo-api@example.invalid"
API_ROLE = "Aproch Demo API"
OPS_ROLE = "Aproch Operator"
OPS_USER = "operations@aproch.example.invalid"
OPS_WORKSPACE = "Aproch Operations"
PERMISSION_ACTIONS = (
    "read", "write", "create", "delete", "submit", "cancel", "amend", "report",
    "export", "import", "share", "print", "email", "select",
)
API_PERMISSIONS = {action: int(action == "create") for action in PERMISSION_ACTIONS}
DESK_PERMISSIONS = {action: int(action in {"read", "write", "create"}) for action in PERMISSION_ACTIONS}
PAYMENT_STATE = "Aproch Demo Confirmed"
PAYMENT_ACTION = "Verify Demo Payment"
PAYMENT_WORKFLOW = "Aproch Demo Payment Verification"


def field(name, label, fieldtype="Data", *, required=True, **options):
    return {
        "fieldname": name,
        "label": label,
        "fieldtype": fieldtype,
        "reqd": int(required),
        **options,
    }


BOOKING_FIELDS = [
    field("booking_reference", "Booking Reference", unique=1, read_only=1, in_standard_filter=1),
    field("customer_name", "First Name"),
    field("phone", "WhatsApp Number"),
    field("email", "Email"),
    field("service", "Service", "Select", options="therapy\nnutrition", in_list_view=1),
    field("topic", "Topic", required=False),
    field("psychologist", "Practitioner", in_list_view=1),
    field("session_date", "Session Date", "Date", in_list_view=1),
    field("session_time", "Session Time (IST)", "Time"),
    field("fee", "Fee (INR)", "Currency", read_only=1),
    field("status", "Status", "Select", options=f"Payment Pending\n{PAYMENT_STATE}", in_list_view=1, read_only=1),
    field("hold_expires_at", "Hold Expires (IST)", "Datetime", read_only=1),
    field("consent", "Booking Consent", "Check"),
    field("source", "Source"),
    field("demo_payment_section", "Demo Payment Verification", "Section Break", required=False),
    field("demo_payment_reference", "Demo Payment Reference", required=False, unique=1,
          description="Use a unique reference starting with DEMO-."),
    field("demo_amount_received", "Demo Amount Received (INR)", "Currency", required=False),
    field("demo_payment_verified_at", "Demo Payment Verified At", "Datetime", required=False, read_only=1),
]
ENQUIRY_FIELDS = [
    field("full_name", "Full Name"),
    field("email", "Email"),
    field("message", "Message", "Small Text"),
    field("status", "Status", "Select", options="Open\nClosed", in_list_view=1),
    field("source", "Source"),
]


def configure_payment_workflow(frappe, approval_role):
    active = frappe.db.get_value("Workflow", {"document_type": "Aproch Booking", "is_active": 1}, "name")
    if active and active != PAYMENT_WORKFLOW:
        raise RuntimeError(f"Aproch Booking already uses the workflow {active}.")

    for state, style in (("Payment Pending", "Warning"), (PAYMENT_STATE, "Success")):
        if not frappe.db.exists("Workflow State", state):
            frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": state, "style": style}).insert()
    if not frappe.db.exists("Workflow Action Master", PAYMENT_ACTION):
        frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": PAYMENT_ACTION}).insert()

    condition = (
        'doc.source == "Website Demo" and doc.demo_payment_reference '
        'and doc.demo_payment_reference.startswith("DEMO-") '
        'and doc.demo_payment_reference != "DEMO-" and doc.fee > 0 '
        'and doc.demo_amount_received == doc.fee and doc.hold_expires_at '
        'and frappe.utils.get_datetime(doc.hold_expires_at) > frappe.utils.now_datetime()'
    )
    if frappe.get_meta("Aproch Booking").has_field("aproch_checkout_hash"):
        condition = "not doc.aproch_checkout_hash and (" + condition + ")"
    if frappe.db.exists("Workflow", PAYMENT_WORKFLOW):
        workflow = frappe.get_doc("Workflow", PAYMENT_WORKFLOW)
        transition = next(row for row in workflow.transitions if row.action == PAYMENT_ACTION)
        if (not workflow.is_active or transition.condition != condition or
                transition.allowed != approval_role):
            workflow.is_active = 1
            transition.condition = condition
            transition.allowed = approval_role
            for row in workflow.states:
                if row.state in {"Payment Pending", PAYMENT_STATE}:
                    row.allow_edit = approval_role
            workflow.save()
    else:
        frappe.get_doc({
            "doctype": "Workflow",
            "workflow_name": PAYMENT_WORKFLOW,
            "document_type": "Aproch Booking",
            "workflow_state_field": "status",
            "is_active": 1,
            "override_status": 1,
            "send_email_alert": 0,
            "states": [
                {"state": "Payment Pending", "doc_status": "0", "allow_edit": approval_role},
                {
                    "state": PAYMENT_STATE, "doc_status": "1", "allow_edit": approval_role,
                    "update_field": "demo_payment_verified_at", "update_value": "frappe.utils.now()",
                    "evaluate_as_expression": 1,
                },
            ],
            "transitions": [{
                "state": "Payment Pending", "action": PAYMENT_ACTION, "next_state": PAYMENT_STATE,
                "allowed": approval_role, "allow_self_approval": 0,
                "condition": condition,
            }],
        }).insert()


def initialize_demo_erp(frappe):
    from datetime import date
    from erpnext.setup.setup_wizard.setup_wizard import setup_complete
    from frappe.desk.page.setup_wizard.setup_wizard import (
        disable_future_access,
        enable_setup_wizard_complete,
    )

    system = frappe.get_single("System Settings")
    if (system.time_zone, system.language, system.country, system.currency) != ("Asia/Calcutta", "en", "India", "INR"):
        system.time_zone = "Asia/Calcutta"
        system.language = "en"
        system.country = "India"
        system.currency = "INR"
        system.save()
    if frappe.is_setup_complete():
        return

    today = frappe.utils.getdate()
    year = today.year if today.month >= 4 else today.year - 1
    setup_complete(frappe._dict(
        country="India", currency="INR", company_name="Aproch Demo",
        company_abbr="APD", chart_of_accounts="Standard",
        fy_start_date=date(year, 4, 1), fy_end_date=date(year + 1, 3, 31),
    ))
    for app in ("frappe", "erpnext"):
        enable_setup_wizard_complete(app)
    disable_future_access()


def configure_workspace(frappe, operator_password):
    from frappe.utils.password import update_password

    if not frappe.db.exists("Workspace", OPS_WORKSPACE):
        links = [
            ("Open enquiries", "Aproch Enquiry", "Open", "light-blue"),
            ("Payments to verify", "Aproch Booking", "Payment Pending", "orange"),
            ("Confirmed bookings", "Aproch Booking", PAYMENT_STATE, "green"),
        ]
        layout = [{
            "id": "aproch-title",
            "type": "header",
            "data": {"text": "Aproch Operations", "col": 12},
        }]
        shortcuts = []
        for index, (label, doctype, status, color) in enumerate(links):
            shortcuts.append({
                "type": "DocType", "link_to": doctype, "doc_view": "List", "label": label,
                "color": color, "stats_filter": json.dumps({"status": status}), "format": "{}",
            })
            layout.append({
                "id": f"aproch-queue-{index}", "type": "shortcut",
                "data": {"shortcut_name": label, "col": 4},
            })
        frappe.get_doc({
            "doctype": "Workspace", "label": OPS_WORKSPACE, "title": OPS_WORKSPACE,
            "module": "CRM", "public": 1, "type": "Workspace", "icon": "calendar",
            "sequence_id": 0, "roles": [{"role": OPS_ROLE}, {"role": "System Manager"}],
            "shortcuts": shortcuts, "content": json.dumps(layout),
        }).insert()

    if not frappe.db.exists("User", OPS_USER):
        frappe.get_doc({
            "doctype": "User", "email": OPS_USER, "first_name": "Aproch Operations",
            "user_type": "System User", "send_welcome_email": 0,
            "default_workspace": OPS_WORKSPACE, "roles": [{"role": OPS_ROLE}],
        }).insert()
        update_password(OPS_USER, operator_password)

    website = frappe.get_single("Website Settings")
    if website.app_name != "Aproch Operations" or not website.disable_signup:
        website.app_name = "Aproch Operations"
        website.disable_signup = 1
        website.save()


def provision(site, operator_password):
    import frappe
    from frappe.core.doctype.user.user import generate_keys

    os.chdir("sites")
    frappe.init(site=site, sites_path=".")
    frappe.connect()
    frappe.set_user("Administrator")
    isolated = site == APROCH_SITE
    try:
        if not frappe.db.exists("Role", API_ROLE):
            frappe.get_doc({"doctype": "Role", "role_name": API_ROLE, "desk_access": 0}).insert()
        if isolated and not frappe.db.exists("Role", OPS_ROLE):
            frappe.get_doc({"doctype": "Role", "role_name": OPS_ROLE, "desk_access": 1}).insert()

        specs = [
            ("Aproch Booking", BOOKING_FIELDS, "field:booking_reference"),
            ("Aproch Enquiry", ENQUIRY_FIELDS, "hash"),
        ]
        for name, fields, autoname in specs:
            is_booking = name == "Aproch Booking"
            desk_permissions = {**DESK_PERMISSIONS, "submit": int(is_booking)}
            operator_permissions = {
                **desk_permissions, "create": 0, "report": 1,
            }
            if frappe.db.exists("DocType", name):
                existing = frappe.get_doc("DocType", name)
                actual = {item.fieldname: item for item in existing.fields}
                if existing.autoname != autoname:
                    raise RuntimeError(f"{name} has a different schema. Review it before reusing it.")
                permission_rows = [row for row in existing.permissions if row.role == API_ROLE]
                if len(permission_rows) != 1:
                    raise RuntimeError(f"{name} has unexpected API permissions.")
                changed = False
                if any(permission_rows[0].get(key) != value for key, value in API_PERMISSIONS.items()):
                    permission_rows[0].update(API_PERMISSIONS)
                    changed = True
                if is_booking:
                    for spec in fields:
                        key = spec["fieldname"]
                        if key not in actual and key.startswith("demo_"):
                            existing.append("fields", spec)
                            changed = True
                        elif key not in actual or actual[key].fieldtype != spec["fieldtype"]:
                            raise RuntimeError(f"{name}.{key} has an unexpected schema.")
                        elif key in {"fee", "hold_expires_at", "status"}:
                            for prop in ("options", "read_only"):
                                if prop in spec and actual[key].get(prop) != spec[prop]:
                                    actual[key].set(prop, spec[prop])
                                    changed = True
                    if not existing.is_submittable:
                        existing.is_submittable = 1
                        changed = True
                    desk = next(row for row in existing.permissions if row.role == "System Manager")
                    if not desk.submit:
                        desk.submit = 1
                        changed = True
                elif any(field["fieldname"] not in actual or
                         actual[field["fieldname"]].fieldtype != field["fieldtype"] for field in fields):
                    raise RuntimeError(f"{name} has an unexpected schema.")
                if isolated and not any(row.role == OPS_ROLE for row in existing.permissions):
                    existing.append("permissions", {"role": OPS_ROLE, **operator_permissions})
                    changed = True
                if changed:
                    existing.save()
            else:
                permissions = [
                    {"role": "System Manager", **desk_permissions},
                    {"role": API_ROLE, **API_PERMISSIONS},
                ]
                if isolated:
                    permissions.append({"role": OPS_ROLE, **operator_permissions})
                frappe.get_doc({
                    "doctype": "DocType",
                    "name": name,
                    "module": "CRM",
                    "custom": 1,
                    "autoname": autoname,
                    "track_changes": 1,
                    "is_submittable": int(is_booking),
                    "fields": fields,
                    "permissions": permissions,
                }).insert()

            effective = [
                row for row in frappe.get_meta(name, cached=False).permissions if row.role == API_ROLE
            ]
            if len(effective) != 1 or any(effective[0].get(key) != value for key, value in API_PERMISSIONS.items()):
                raise RuntimeError(f"{name} has unexpected effective API permissions.")

        configure_payment_workflow(frappe, OPS_ROLE if isolated else "System Manager")
        if isolated:
            initialize_demo_erp(frappe)
            configure_workspace(frappe, operator_password)

        if frappe.db.exists("User", API_USER):
            user = frappe.get_doc("User", API_USER)
            roles = {row.role for row in user.roles}
            if not user.enabled or roles != {API_ROLE} or user.user_type != "Website User":
                raise RuntimeError("The existing Aproch API user has unexpected settings.")
        else:
            user = frappe.get_doc({
                "doctype": "User",
                "email": API_USER,
                "first_name": "Aproch Demo Integration",
                "user_type": "Website User",
                "send_welcome_email": 0,
                "roles": [{"role": API_ROLE}],
            }).insert()

        secret = user.get_password("api_secret", raise_exception=False)
        keys = (
            {"api_key": user.api_key, "api_secret": secret}
            if user.api_key and secret else generate_keys(API_USER)
        )
        frappe.db.commit()
        print("APROCH_CREDENTIAL=" + json.dumps(keys))
    finally:
        frappe.destroy()


def private_text_file(path, value):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as handle:
        handle.write(value)


def setup(isolated):
    config = Path(__file__).with_name(".env.aproch.local" if isolated else ".env.local")
    password = None
    if isolated:
        operator_file = Path(__file__).with_name(".aproch-operator.local")
        if not operator_file.exists():
            private_text_file(operator_file, secrets.token_urlsafe(27) + "\n")
        if operator_file.stat().st_mode & 0o077:
            raise RuntimeError("Restrict the Aproch operator file to mode 0600.")
        password = operator_file.read_text().strip()
    launch = (
        "import json, sys; "
        "p=json.load(sys.stdin); ns={'__name__': '__container__'}; "
        "exec(p['source'], ns); ns['provision'](p['site'], p['operator_password'])"
    )
    # Capture the credentials privately and install them in the demo server's environment file.
    container = CONTAINER
    if isolated:
        running = subprocess.run(
            ["docker", "ps", "--filter", "name=^aproch-erpnext-backend$", "--format", "{{.Names}}"],
            text=True, capture_output=True, check=True,
        ).stdout.strip()
        if running:
            container = running
    result = subprocess.run(
        ["docker", "exec", "-i", container, "env/bin/python", "-c", launch],
        input=json.dumps({
            "source": Path(__file__).read_text(),
            "site": APROCH_SITE if isolated else SITE,
            "operator_password": password,
        }),
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    output = result.stdout.splitlines()
    marker = "APROCH_CREDENTIAL="
    data = next((line[len(marker):] for line in output if line.startswith(marker)), None)
    if not data:
        raise RuntimeError("ERPNext did not return credentials.")
    keys = json.loads(data)
    port = 8081 if isolated else 8080
    env = (
        f"FRAPPE_URL=http://127.0.0.1:{port}\n"
        f"FRAPPE_TOKEN={keys['api_key']}:{keys['api_secret']}\n"
        "FRAPPE_TIME_ZONE=Asia/Calcutta\n"
        "PORT=4174\n"
    )
    if isolated:
        env += f"FRAPPE_DESK_URL=http://{APROCH_SITE}:{port}\n"
    if not config.exists():
        private_text_file(config, env)
    elif config.read_text() != env:
        raise RuntimeError(f"The existing {config.name} differs from the provisioned configuration.")
    print(f"Aproch DocTypes, workflow and API user are ready. Configuration at {config.name}.")


if __name__ == "__main__":
    setup(isolated="--isolated" in sys.argv)
