import json
from pathlib import Path

import frappe

ASSETS = Path(__file__).parent / "public"
BRAND = "/assets/aproch_brand"
HERO = "Aproch demo welcome"
HERO_ID = "aproch-demo-hero"
QUEUES = {"Open enquiries", "Payments to verify", "Confirmed bookings", "UPI payments and refunds"}


def can_open_aproch():
    return bool(set(frappe.get_roles()) & {"Aproch Operator", "System Manager"})


def configure_theme(workspace):
    website = frappe.get_single("Website Settings")
    brand = {
        "app_name": "Aproch Operations",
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
