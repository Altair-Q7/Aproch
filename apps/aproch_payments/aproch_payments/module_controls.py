"""Apply NGS-managed module policy on Aproch's independent ERPNext site."""

from urllib.parse import unquote

import frappe
from frappe import _


CONTROL = "Aproch Module Controls"
MANUFACTURING = "Manufacturing"
NUTRITION = "Aproch Nutrition"
BUSINESS_MODULES = (
    "Accounts", "Assets", "Buying", "Maintenance", MANUFACTURING, "Projects",
    "Quality Management", "Selling", "Stock", "Subcontracting", "Support",
)
MODULE_RECORDS = frozenset({
    "Dashboard", "Dashboard Chart", "Module Onboarding", "Number Card", "Page",
    "Print Format", "Report", "Sidebar", "Workspace",
})
DOCTYPE_METHODS = frozenset({
    "frappe.client.delete", "frappe.client.get", "frappe.client.get_count", "frappe.client.get_list",
    "frappe.client.get_value", "frappe.client.insert", "frappe.client.save", "frappe.client.set_value",
    "frappe.desk.form.load.getdoc", "frappe.desk.form.load.getdoctype",
    "frappe.desk.reportview.export_query", "frappe.desk.reportview.get",
    "frappe.desk.reportview.get_count", "frappe.desk.reportview.get_list",
    "frappe.desk.search.search_link", "frappe.desk.search.search_widget",
})


def _require_controller():
    user = frappe.conf.get("aproch_ngs_module_controller")
    if not user or user in {"Administrator", "Guest"} or frappe.session.user != user:
        frappe.throw(_("NGS module controller access is required."), frappe.PermissionError)


def _disabled_business_modules(*, cache=True):
    if not frappe.conf.get("aproch_ngs_module_controller"):
        return set()
    stored = frappe.db.get_single_value(CONTROL, "disabled_modules", cache=cache)
    if stored:
        return set(frappe.parse_json(stored)).intersection(BUSINESS_MODULES)
    legacy_enabled = frappe.db.get_single_value(CONTROL, "manufacturing_enabled", cache=cache)
    return set() if legacy_enabled else {MANUFACTURING}


def module_status(*, cache=True):
    disabled = _disabled_business_modules(cache=cache)
    return {
        "CRM": True, "Aproch Payments": True,
        **{module: module not in disabled for module in BUSINESS_MODULES},
        NUTRITION: False,
    }


def _status():
    return {
        "organisation": "APROCH",
        "modules": module_status(cache=False),
        "configurable": list(BUSINESS_MODULES),
    }


@frappe.whitelist(methods=["GET"])
def get_policy():
    _require_controller()
    return _status()


@frappe.whitelist(methods=["POST"])
def save_policy(manufacturing_enabled: bool | None = None, modules=None):
    _require_controller()
    changes = frappe.parse_json(modules) if modules is not None else {}
    if not isinstance(changes, dict) or any(
        module not in BUSINESS_MODULES or type(enabled) is not bool for module, enabled in changes.items()
    ):
        frappe.throw(_("Only configurable Aproch modules accept a boolean setting."))
    if manufacturing_enabled is not None:
        changes[MANUFACTURING] = manufacturing_enabled
    if not changes:
        return _status()

    # Each request applies only the switches it changed, under a site-local database lock.
    frappe.db.get_value("DocType", CONTROL, "name", for_update=True)
    disabled = _disabled_business_modules(cache=False)
    for module, enabled in changes.items():
        if enabled:
            disabled.discard(module)
        else:
            disabled.add(module)
    frappe.db.set_single_value(CONTROL, {
        "disabled_modules": frappe.as_json(sorted(disabled)),
        "manufacturing_enabled": int(MANUFACTURING not in disabled),
    })
    return _status()


def blocked_modules():
    return _disabled_business_modules() | {NUTRITION}


def _doctype_module(doctype):
    return frappe.db.get_value("DocType", doctype, "module", cache=True) if doctype else None


def record_module(doctype, name):
    if not name:
        return None
    if doctype in MODULE_RECORDS:
        return frappe.db.get_value(doctype, name, "module", cache=True)
    return _doctype_module(name) if doctype == "DocType" else None


def has_permission(doc, **kwargs):
    module = doc.get("module") if doc.doctype in MODULE_RECORDS else None
    module = module or _doctype_module(doc.get("parenttype") or doc.doctype)
    return module not in blocked_modules()


def query_conditions(user=None, doctype=None, **kwargs):
    blocked = blocked_modules()
    if _doctype_module(doctype) in blocked:
        return "1=0"
    if doctype in MODULE_RECORDS:
        names = ", ".join(frappe.db.escape(module) for module in sorted(blocked))
        return f"ifnull(`tab{doctype}`.`module`, '') not in ({names})"
    return ""


def _deny(module):
    frappe.throw(
        _("{0} is disabled for Aproch.").format(_(module)),
        frappe.PermissionError,
        title=_("Module not enabled"),
    )


def route_module(parts, blocked):
    """Resolve the module from a Desk shell, entity or named report."""
    if not parts:
        return None
    for kind, record_type in (("query-report", "Report"), ("dashboard-view", "Dashboard")):
        if kind in parts and (index := parts.index(kind)) + 1 < len(parts):
            module = record_module(record_type, parts[index + 1])
            if module in blocked:
                return module
    for segment in parts[:2]:
        label = segment.replace("-", " ").casefold()
        if module := next((name for name in blocked if name.casefold() == label), None):
            return module
        if (module := _doctype_module(label)) in blocked:
            return module
        for doctype, name in (("Sidebar", label), ("Workspace", label), ("Page", segment)):
            if (module := record_module(doctype, name)) in blocked:
                return module
    return None


def guard_request():
    request = getattr(frappe.local, "request", None)
    if not request:
        return
    root, *parts = unquote(request.path).lstrip("/").split("/")
    blocked = blocked_modules()
    if root in {"app", "desk"}:
        if module := route_module(parts, blocked):
            _deny(module)
    if root != "api":
        return

    if parts and parts[0] in {"v1", "v2"}:
        parts = parts[1:]
    kind, target, name, *_ = parts + ["", "", ""]
    if kind in {"resource", "document", "doctype"}:
        if (module := record_module(target, name) or _doctype_module(target)) in blocked:
            _deny(module)
        return

    form = frappe.form_dict or {}
    method = target if kind == "method" else form.get("cmd") or ""
    for module in blocked:
        if method.startswith(f"erpnext.{frappe.scrub(module)}."):
            _deny(module)
    if method in DOCTYPE_METHODS:
        doctype = form.get("doctype")
        if not doctype and form.get("doc"):
            doc = frappe.parse_json(form["doc"])
            if isinstance(doc, dict):
                doctype = doc.get("doctype")
        if (module := _doctype_module(doctype)) in blocked:
            _deny(module)
    if method.startswith("frappe.desk.query_report.") and form.get("report_name"):
        report = frappe.db.get_value("Report", form["report_name"], ["module", "ref_doctype"], as_dict=True)
        if report:
            for module in (report.module, _doctype_module(report.ref_doctype)):
                if module in blocked:
                    _deny(module)
    if method == "frappe.desk.desk_page.getpage" and form.get("name"):
        if (module := frappe.db.get_value("Page", form["name"], "module")) in blocked:
            _deny(module)


