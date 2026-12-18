app_name = "aproch_payments"
app_title = "Aproch Payments"
app_publisher = "Aproch"
app_description = "Aproch operations, booking payments and administration for ERPNext"
app_email = "support@aprochhere.com"
app_license = "MIT"
required_apps = ["erpnext"]

app_logo_url = "/assets/aproch_brand/images/aproch-logo.svg"
app_home = "/desk/aproch-payments/aproch-today"
get_website_user_home_page = "aproch_payments.theme.get_home_page"
on_session_creation = "aproch_payments.theme.set_staff_home"
app_include_css = ["/assets/aproch_payments/css/desk.css?v=6"]
app_include_js = ["/assets/aproch_payments/js/desk.js?v=5"]
web_include_css = ["/assets/aproch_payments/css/login.css?v=3"]
web_include_js = ["/assets/aproch_payments/js/login.js?v=3"]
add_to_apps_screen = [{
    "name": "aproch_payments",
    "title": "Aproch",
    "logo": "/assets/aproch_brand/favicon.svg",
    "route": app_home,
    "has_permission": "aproch_payments.theme.can_open_aproch",
    "sequence_id": 5,
}]

after_install = "aproch_payments.setup.configure"
after_migrate = "aproch_payments.setup.configure"

code_only_modules = {"Aproch Nutrition": []}
before_request = ["aproch_payments.module_controls.guard_request"]
extend_bootinfo = [
    "aproch_payments.module_navigation.filter_navigation",
    "aproch_payments.theme.brand_sidebar",
]
has_permission = {"*": "aproch_payments.module_controls.has_permission"}
permission_query_conditions = {"*": "aproch_payments.module_controls.query_conditions"}
override_whitelisted_methods = {
    "frappe.desk.desktop.get_desktop_page": "aproch_payments.module_navigation.get_desktop_page",
    "frappe.desk.doctype.onboarding_step.onboarding_step.get_onboarding_steps":
        "aproch_payments.module_navigation.get_onboarding_steps",
    "frappe.utils.global_search.search": "aproch_payments.module_navigation.global_search",
}
