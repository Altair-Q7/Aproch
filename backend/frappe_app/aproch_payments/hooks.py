app_name = "aproch_payments"
app_title = "Aproch Payments"
app_publisher = "Aproch"
app_description = "UPI booking payments and refunds"
app_email = "support@aprochhere.com"
app_license = "MIT"
required_apps = ["erpnext"]

app_logo_url = "/assets/aproch_brand/images/aproch-logo.svg"
app_include_css = ["/assets/aproch_payments/css/desk.css"]
web_include_css = ["/assets/aproch_payments/css/login.css"]
web_include_js = ["/assets/aproch_payments/js/login.js"]
add_to_apps_screen = [{
    "name": "aproch_payments",
    "title": "Aproch",
    "logo": "/assets/aproch_brand/favicon.svg",
    "route": "/desk/aproch-operations",
    "has_permission": "aproch_payments.theme.can_open_aproch",
    "sequence_id": 5,
}]

after_install = "aproch_payments.setup.configure"
after_migrate = "aproch_payments.setup.configure"
