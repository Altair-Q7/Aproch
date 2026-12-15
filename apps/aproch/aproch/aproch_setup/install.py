"""Install-time setup: roles, sensible defaults, the operations workspace and demo users."""

import frappe

ROLES = {
    "Founder": "Everything, including full client names, refunds, payouts and safety alerts.",
    "Aproch Admin": "Daily queues. Sees first names and an initial. Cannot export, print or share.",
    "Practitioner": "Their own sessions and availability only.",
}

LANGUAGES = ["English", "Malayalam", "Tamil", "Kannada", "Hindi", "Telugu"]
TOPICS = [
    ("General wellbeing", "Therapy"), ("Anxiety or stress", "Therapy"), ("Relationships", "Therapy"),
    ("Studies or work", "Therapy"), ("Low mood", "Therapy"), ("Sleep", "Therapy"),
    ("Food and nutrition", "Nutrition"), ("Weight and energy", "Nutrition"),
]
SAFETY_PHRASES = """suicide
suicidal
kill myself
end my life
want to die
self-harm
self harm
hurt myself
cutting myself
no reason to live
better off without me"""

DEMO_USERS = [
    ("founder@aproch.demo", "Meera", "Founder", ["Founder", "System Manager"], None),
    ("admin@aproch.demo", "Arun", "Admin", ["Aproch Admin"], None),
    ("safiyath@aproch.demo", "Safiyath", "T S", ["Practitioner"], "Safiyath T S"),
]


def after_install():
    configure()


def after_migrate():
    configure()


def configure():
    for role, description in ROLES.items():
        if not frappe.db.exists("Role", role):
            frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1,
                            "description": description}).insert(ignore_permissions=True)
    for name in LANGUAGES:
        if not frappe.db.exists("Spoken Language", name):
            frappe.get_doc({"doctype": "Spoken Language", "language_name": name}).insert(ignore_permissions=True)
    for name, service in TOPICS:
        if not frappe.db.exists("Support Topic", name):
            frappe.get_doc({"doctype": "Support Topic", "topic_name": name,
                            "service": service}).insert(ignore_permissions=True)

    cfg = frappe.get_single("Aproch Settings")
    if not cfg.safety_phrases:
        cfg.safety_phrases = SAFETY_PHRASES
    import os
    cfg.payment_mode = os.environ.get("APROCH_PAYMENT_MODE") or "simulator"
    cfg.flags.ignore_permissions = True
    cfg.save()

    system = frappe.get_single("System Settings")
    wanted = {"time_zone": "Asia/Kolkata", "country": "India", "currency": "INR",
              "date_format": "dd-mm-yyyy", "time_format": "HH:mm", "language": "en",
              "setup_complete": 1}
    if any(system.get(k) != v for k, v in wanted.items()):
        system.update(wanted)
        system.flags.ignore_mandatory = True
        system.save()
    frappe.db.set_default("currency", "INR")
    if not frappe.is_setup_complete():
        # Skip Frappe's setup wizard: everything it asks is configured above.
        from frappe.desk.page.setup_wizard.setup_wizard import (
            disable_future_access, enable_setup_wizard_complete)
        for app in frappe.get_installed_apps():
            enable_setup_wizard_complete(app)
        disable_future_access()

    website = frappe.get_single("Website Settings")
    brand = {"app_name": "Aproch", "app_logo": "/assets/aproch/site/images/aproch-logo.svg",
             "favicon": "/assets/aproch/site/favicon.svg", "disable_signup": 1,
             "home_page": "index"}
    if any(website.get(k) != v for k, v in brand.items()):
        website.update(brand)
        website.save()

    from aproch.aproch_setup.workspace import configure_workspace
    configure_workspace()
    frappe.clear_cache()


def ensure_demo_users(password):
    from frappe.utils.password import update_password

    for email, first, last, roles, practitioner in DEMO_USERS:
        if not frappe.db.exists("User", email):
            frappe.get_doc({
                "doctype": "User", "email": email, "first_name": first, "last_name": last,
                "user_type": "System User", "send_welcome_email": 0, "enabled": 1,
                "default_workspace": "Aproch Operations", "desk_theme": "Light",
                "roles": [{"role": r} for r in roles],
            }).insert(ignore_permissions=True)
        update_password(email, password, logout_all_sessions=False)
        if practitioner and frappe.db.exists("Practitioner", practitioner):
            frappe.db.set_value("Practitioner", practitioner, "user", email)
            if not frappe.db.exists("User Permission", {"user": email, "allow": "Practitioner"}):
                frappe.get_doc({
                    "doctype": "User Permission", "user": email, "allow": "Practitioner",
                    "for_value": practitioner, "apply_to_all_doctypes": 1,
                }).insert(ignore_permissions=True)


def prepare_demo(password, seed=1):
    """Called by docker/bootstrap.sh after every start. Safe to repeat."""
    if not password:
        raise ValueError("A demo password is required.")
    configure()
    from aproch.aproch_setup import demo
    demo.ensure_practitioners()
    ensure_demo_users(password)
    if int(seed):
        result = demo.seed()
        print(f"Demo data: {result}")
    frappe.db.commit()


def can_open():
    return bool(set(frappe.get_roles()) & {"Founder", "Aproch Admin", "Practitioner", "System Manager"})
