"""Apply Aproch's module policy to the native Desk navigation and onboarding."""

from urllib.parse import unquote, urlsplit

import frappe

from aproch_payments.module_controls import (
    _doctype_module,
    blocked_modules,
    record_module,
    route_module,
)


def _url_module(url, blocked):
    if not url:
        return None
    path = urlsplit(url)
    if path.netloc or path.scheme:
        return None
    root, *parts = unquote(path.path).lstrip("/").split("/")
    return route_module(parts, blocked) if root in {"desk", "app"} else None


def _visible_link(item, blocked):
    target = item.get("link_to")
    if target in blocked or item.get("ref_doctype") and _doctype_module(item["ref_doctype"]) in blocked:
        return False
    kind = item.get("link_type") or item.get("type")
    if kind == "URL":
        return not _url_module(target or item.get("url"), blocked)
    return record_module(kind, target) not in blocked


def _sidebar_items(items, blocked):
    visible = []
    section = None
    for item in items:
        if item.get("type") == "Section Break":
            section = item
            continue
        if not item.get("child"):
            section = None
        if _visible_link(item, blocked):
            if section:
                visible.append(section)
                section = None
            visible.append(item)
    return visible


def filter_navigation(bootinfo):
    from frappe.boot import build_entity_module_map

    blocked = blocked_modules()
    sidebars = {
        name: {**sidebar, "items": _sidebar_items(sidebar["items"], blocked)}
        for name, sidebar in bootinfo.module_sidebars.items()
        if name not in blocked and sidebar.get("module") not in blocked
    }
    hidden_shells = blocked | (set(bootinfo.module_sidebars) - sidebars.keys())

    def filter_dock(items):
        return [item for item in items if item.get("link_to") not in hidden_shells and _visible_link(item, blocked)]

    bootinfo.module_sidebars = sidebars
    bootinfo.entity_module = build_entity_module_map(sidebars)
    if bootinfo.home_shell in hidden_shells:
        bootinfo.home_shell = "Aproch Payments" if "Aproch Payments" in sidebars else next(iter(sidebars), None)
    bootinfo.canonical_shell = {
        kind: {name: shell for name, shell in entries.items() if shell in sidebars}
        for kind, entries in bootinfo.canonical_shell.items()
    }
    bootinfo.dock = {app: filter_dock(items) for app, items in bootinfo.dock.items()}
    bootinfo.app_data = [{**app, "dock": filter_dock(app["dock"])} for app in bootinfo.app_data]
    bootinfo.workspaces["pages"] = [p for p in bootinfo.workspaces["pages"] if p.get("module") not in blocked]
    bootinfo.page_info = {name: p for name, p in bootinfo.page_info.items() if p.get("module") not in blocked}
    bootinfo.allowed_reports = {
        name: r for name, r in bootinfo.allowed_reports.items()
        if r.get("module") not in blocked and _doctype_module(r.get("ref_doctype")) not in blocked
    }
    bootinfo.dashboards = [d for d in bootinfo.dashboards if d.get("module") not in blocked]
    hidden_doctypes = set(frappe.get_all("DocType", filters={"module": ["in", list(blocked)]}, pluck="name"))
    for key in ("can_read", "can_create", "can_search"):
        bootinfo.user[key] = [doctype for doctype in bootinfo.user.get(key, []) if doctype not in hidden_doctypes]
    recent = frappe.parse_json(bootinfo.user.get("recent") or "[]") or []
    bootinfo.user["recent"] = frappe.as_json([item for item in recent if item[0] not in hidden_doctypes])
    if record_module("Workspace", (bootinfo.user.get("default_workspace") or {}).get("name")) in blocked:
        bootinfo.user["default_workspace"] = None


def _visible_step(step, blocked):
    return (
        step.get("module") not in blocked
        and _doctype_module(step.get("reference_document")) not in blocked
        and record_module("Report", step.get("reference_report")) not in blocked
        and not _url_module(step.get("path"), blocked)
    )


@frappe.whitelist()
def get_onboarding_steps(ob_steps):
    from frappe.desk.doctype.onboarding_step.onboarding_step import get_onboarding_steps

    blocked = blocked_modules()
    return [step for step in get_onboarding_steps(ob_steps) if _visible_step(step, blocked)]


@frappe.whitelist()
@frappe.read_only()
def get_desktop_page(page: str):
    from frappe.desk.desktop import get_desktop_page

    blocked = blocked_modules()
    if record_module("Workspace", frappe.parse_json(page).get("name")) in blocked:
        frappe.throw(frappe._("This workspace is disabled for Aproch."), frappe.PermissionError)
    data = get_desktop_page(page)
    if not data:
        return data
    onboardings = []
    for onboarding in data["onboardings"]["items"]:
        if record_module("Module Onboarding", onboarding["label"]) in blocked:
            continue
        items = [step for step in onboarding["items"] if _visible_step(step, blocked)]
        if items:
            onboardings.append({**onboarding, "items": items})
    data["onboardings"]["items"] = onboardings
    data["shortcuts"]["items"] = [item for item in data["shortcuts"]["items"] if _visible_link(item, blocked)]
    cards = []
    for card in data["cards"]["items"]:
        links = [item for item in card["links"] if _visible_link(item, blocked)]
        if links:
            cards.append({**card, "links": links})
    data["cards"]["items"] = cards
    data["quick_lists"]["items"] = [
        item for item in data["quick_lists"]["items"] if _doctype_module(item.get("document_type")) not in blocked
    ]
    for key, doctype, field in (
        ("charts", "Dashboard Chart", "chart_name"), ("number_cards", "Number Card", "number_card_name"),
    ):
        data[key]["items"] = [item for item in data[key]["items"] if record_module(doctype, item.get(field)) not in blocked]
    return data


@frappe.whitelist()
def global_search(text: str, start: int = 0, limit: int = 20, doctype: str = ""):
    from frappe.utils.global_search import search

    blocked = blocked_modules()
    if _doctype_module(doctype) in blocked:
        return []
    return [item for item in search(text, start, limit, doctype) if _doctype_module(item.doctype) not in blocked]
