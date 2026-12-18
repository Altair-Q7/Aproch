import json
from pathlib import Path

import frappe
from aproch_payments.module_controls import blocked_modules, record_module

ASSETS = Path(__file__).parent / "public"
BRAND = "/assets/aproch_brand"
HERO = "Aproch demo welcome"
HERO_ID = "aproch-demo-hero"
QUEUES = {"Open enquiries", "Payments to verify", "Confirmed bookings", "UPI payments and refunds"}
OPERATIONS = "Aproch Operations"
ADMINISTRATION = "Aproch Administration"
OPERATIONS_ROLES = ("Aproch Operator", "Aproch Refund Manager", "System Manager")
TODAY = "desk/aproch-payments/aproch-today"
ADMIN_PAGE = "desk/aproch-payments/aproch-admin"


def can_open_aproch(user=None):
    user = user or frappe.session.user
    return user == "Administrator" or bool(set(frappe.get_roles(user)).intersection(OPERATIONS_ROLES))


def get_home_page(user):
    return TODAY if can_open_aproch(user) else None


def can_administer_aproch():
    return frappe.session.user == "Administrator" or "System Manager" in frappe.get_roles()


def set_staff_home(login_manager):
    user = login_manager.user
    if login_manager.user_type != "System User" or not can_open_aproch(user):
        return
    workspace = frappe.get_cached_value("User", user, "default_workspace")
    if workspace == ADMINISTRATION and can_administer_aproch():
        frappe.flags.home_page = f"/{ADMIN_PAGE}"
    elif (
        not workspace
        or workspace in (OPERATIONS, ADMINISTRATION)
        or record_module("Workspace", workspace) in blocked_modules()
    ):
        frappe.flags.home_page = f"/{TODAY}"


def brand_sidebar(bootinfo):
    sidebar = bootinfo.get("module_sidebars", {}).get("Aproch Payments")
    if sidebar:
        sidebar["label"] = "Aproch Desk"


def get_operations_workspace():
    if frappe.db.exists("Workspace", OPERATIONS):
        return frappe.get_doc("Workspace", OPERATIONS)

    shortcuts = []
    layout = []
    for label, doctype, status in (
        ("Open enquiries", "Aproch Enquiry", "Open"),
        ("Payments to verify", "Aproch Booking", "Payment Pending"),
        ("Confirmed bookings", "Aproch Booking", ["in", ["Aproch Demo Confirmed", "UPI Confirmed"]]),
    ):
        shortcuts.append({
            "label": label, "type": "DocType", "link_to": doctype, "doc_view": "List",
            "stats_filter": json.dumps({"status": status}), "format": "{}",
        })
        layout.append({
            "id": frappe.scrub(label), "type": "shortcut", "data": {"shortcut_name": label, "col": 6},
        })
    return frappe.get_doc({
        "doctype": "Workspace",
        "label": OPERATIONS,
        "title": OPERATIONS,
        "module": "Aproch Payments",
        "public": 1,
        "type": "Workspace",
        "roles": [{"role": "Aproch Operator"}, {"role": "System Manager"}],
        "shortcuts": shortcuts,
        "content": json.dumps(layout),
    }).insert()


def configure_theme(workspace):
    website = frappe.get_single("Website Settings")
    brand = {
        "app_name": "Aproch ERP",
        "app_logo": f"{BRAND}/images/aproch-logo.svg",
        "favicon": f"{BRAND}/favicon.svg",
    }
    if any(website.get(key) != value for key, value in brand.items()):
        website.update(brand)
        website.save()

    block_style = (ASSETS / "css" / "welcome.css").read_text()
    block_html = (ASSETS / "welcome.html").read_text()
    if not frappe.db.exists("Custom HTML Block", HERO):
        frappe.get_doc({
            "doctype": "Custom HTML Block",
            "name": HERO,
            "html": block_html,
            "style": block_style,
            "private": 0,
        }).insert()
    else:
        block = frappe.get_doc("Custom HTML Block", HERO)
        if (block.html, block.style) != (block_html, block_style):
            block.update({"html": block_html, "style": block_style})
            block.save()

    layout = json.loads(workspace.content)
    update_workspace = False
    if workspace.module != "Aproch Payments":
        workspace.module = "Aproch Payments"
        update_workspace = True
    if not any(item["id"] == HERO_ID for item in layout):
        if not any(row.custom_block_name == HERO for row in workspace.custom_blocks):
            workspace.append("custom_blocks", {"custom_block_name": HERO, "label": HERO})
        layout = [item for item in layout if item["id"] != "aproch-title"]
        layout.insert(0, {"id": HERO_ID, "type": "custom_block", "data": {
            "custom_block_name": HERO, "col": 12,
        }})
        update_workspace = True
    for item in layout:
        data = item.get("data", {})
        if item["type"] == "shortcut" and data.get("shortcut_name") in QUEUES and data.get("col") != 6:
            data["col"] = 6
            update_workspace = True
    if update_workspace:
        workspace.content = json.dumps(layout)
        workspace.save()


def configure_administration():
    workspace = frappe.get_doc("Workspace", ADMINISTRATION) if frappe.db.exists(
        "Workspace", ADMINISTRATION
    ) else frappe.new_doc("Workspace")
    workspace.update({
        "label": ADMINISTRATION,
        "title": ADMINISTRATION,
        "module": "Aproch Payments",
        "public": 1,
        "icon": "settings",
        "sequence_id": 1,
        "type": "Workspace",
        "roles": [{"role": "System Manager"}],
    })
    shortcuts = []
    layout = [{
        "id": "aproch-admin-heading",
        "type": "header",
        "data": {"text": "Aproch Administration", "col": 12},
    }]
    for target, label, view, color in (
        ("User", "Users", "List", "Blue"),
        ("Role", "Roles", "List", "Blue"),
        ("Workflow", "Booking workflow", "List", "Green"),
        ("System Settings", "System settings", "", "Grey"),
    ):
        shortcuts.append({
            "type": "DocType", "link_to": target, "doc_view": view, "label": label, "color": color,
        })
        layout.append({
            "id": f"aproch-admin-{target.lower().replace(' ', '-')}",
            "type": "shortcut",
            "data": {"shortcut_name": label, "col": 6},
        })
    workspace.set("shortcuts", shortcuts)
    workspace.content = json.dumps(layout)
    workspace.save()
