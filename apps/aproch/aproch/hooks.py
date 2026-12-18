app_name = "aproch"
app_title = "Aproch"
app_publisher = "Aproch"
app_description = "Bookings, payments, care follow-up and payouts for Aproch"
app_email = "support@aprochhere.com"
app_license = "MIT"

# The public website lives in aproch/www. "/" serves www/index.html.
home_page = "index"

app_logo_url = "/assets/aproch/site/images/aproch-logo.svg"
app_include_css = ["/assets/aproch/desk/desk.css"]
app_include_js = ["/assets/aproch/desk/desk.js"]
web_include_css = ["/assets/aproch/desk/login.css"]
web_include_js = ["/assets/aproch/desk/login.js"]

add_to_apps_screen = [{
    "name": "aproch",
    "title": "Aproch",
    "logo": "/assets/aproch/site/favicon.svg",
    "route": "/desk/aproch-operations",
    "has_permission": "aproch.aproch_setup.install.can_open",
}]

after_install = "aproch.aproch_setup.install.after_install"
after_migrate = "aproch.aproch_setup.install.after_migrate"

scheduler_events = {
    "cron": {
        # Hold expiry, due reminders, no-join alerts and session close-out.
        "* * * * *": ["aproch.bookings.jobs.every_minute", "aproch.finance.ngs_booking.retry_pending"],
        # The payout sheet for last Monday to Sunday, every Friday at 10:00.
        "0 10 * * 5": ["aproch.finance.payout.create_weekly_payout"],
    },
    "daily": ["aproch.nutrition.plan.daily"],
}

# Practitioners see only their own records: each practitioner login carries a
# User Permission on its Practitioner record, which Frappe applies to every
# document that links to it (Session, Session Feedback, Nutrition Plan, Food Log).
