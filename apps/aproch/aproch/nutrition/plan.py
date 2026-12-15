"""The 1-month nutrition package, scheduled from the moment it is paid.

The schedule follows the founders' brief day by day. Sessions (Day 1, 15 and 30)
are booked with the dietitian; the rest are messages and check-ins that appear
as dated milestones on the plan and as scheduled WhatsApp messages.
"""

from datetime import datetime, time, timedelta

import frappe
from frappe.utils import get_datetime, getdate, now_datetime

from aproch.care import messages

# (day, step, kind)
SCHEDULE = [
    (1, "Initial consultation on Google Meet", "Session"),
    (2, "Personalised plan shared on WhatsApp", "Message"),
    (4, "Light check-in: settling into the plan", "Check-in"),
    (6, "Light check-in: questions and swaps", "Check-in"),
    (8, "First progress check", "Review"),
    (9, "Start daily food logging", "Message"),
    (12, "Food log review and feedback", "Check-in"),
    (15, "Mid-month review", "Session"),
    (21, "Weekly check-in", "Check-in"),
    (28, "Weekly check-in", "Check-in"),
    (29, "Final review and next steps", "Session"),
]

STEP_MESSAGES = {
    2: "Your personalised nutrition plan is ready. Your dietitian has shared it here. Take a look and reply with any questions.",
    4: "Quick check-in from your dietitian: how are the first few days going? Anything feel hard to fit in?",
    6: "Checking in again. If any meal in the plan doesn't suit you, reply and we'll suggest a swap.",
    8: "Time for your first progress check. Reply with how you're feeling, your energy and sleep this week.",
    9: "From today, please log what you eat. A quick photo or a line per meal is enough.",
    12: "Thanks for logging! Your dietitian has added notes to your food log.",
    21: "Weekly check-in: what went well this week, and what was tricky?",
    28: "Last weekly check-in before your final review. Anything you'd like to focus on?",
}


def milestones(start_date):
    start = getdate(start_date)
    return [{"day": day, "due_date": start + timedelta(days=day - 1), "step": step, "kind": kind,
             "status": "Planned"} for day, step, kind in SCHEDULE]


def start_plan(first_session, payment):
    """Create the plan when the package is paid, and schedule every step."""
    if frappe.db.exists("Nutrition Plan", {"package_payment": payment.name}):
        return frappe.get_doc("Nutrition Plan", {"package_payment": payment.name})
    start = getdate(first_session.starts_at)
    plan = frappe.get_doc({
        "doctype": "Nutrition Plan", "client": first_session.client,
        "dietitian": first_session.practitioner, "package_payment": payment.name,
        "start_date": start, "status": "Active", "milestones": milestones(start),
    })
    plan.insert(ignore_permissions=True)
    plan.milestones[0].db_set("session", first_session.name)
    first_session.db_set("nutrition_plan", plan.name)
    for row in plan.milestones[1:]:
        if row.kind == "Session":
            book_review(plan, row, first_session)
    schedule_messages(plan)
    return plan


def book_review(plan, row, first_session):
    """Book a review session covered by the package, near the client's usual time."""
    from aproch.bookings.holding import SlotTaken, hold
    from aproch.bookings.lifecycle import confirm
    from aproch.practice.availability import free_slots

    usual_time = get_datetime(first_session.starts_at).strftime("%H:%M")
    for offset in range(3):
        day = getdate(row.due_date) + timedelta(days=offset)
        options = free_slots(day, "Nutrition review", practitioner=plan.dietitian, within_horizon=False)
        if not options:
            continue
        preferred = [o for o in options if o["starts_at"].endswith(usual_time)]
        choice = (preferred or options)[0]
        try:
            session, token = hold(plan.dietitian, choice["starts_at"], plan.client,
                                  service="Nutrition review", booked_via="Nutrition plan",
                                  nutrition_plan=plan.name, quiet=True)
        except SlotTaken:
            continue
        session.db_set({"fee": 0, "payment_status": "Paid"})
        confirm(session, token)
        row.db_set("session", session.name)
        return session
    return None


def schedule_messages(plan):
    recipient = messages.client_recipient(plan.client)
    for row in plan.milestones:
        text = STEP_MESSAGES.get(row.day)
        if not text:
            continue
        at = datetime.combine(getdate(row.due_date), time(10, 0))
        if at > now_datetime():
            messages.queue("Nutrition plan step", "Client", f"Day {row.day}: {text}", plan,
                           scheduled_for=at, recipient=recipient)


def daily():
    """Tick off message steps whose day has passed and keep progress current."""
    today = getdate()
    for name in frappe.get_all("Nutrition Plan", filters={"status": "Active"}, pluck="name"):
        plan = frappe.get_doc("Nutrition Plan", name)
        for row in plan.milestones:
            if row.status == "Planned" and row.kind == "Message" and getdate(row.due_date) <= today:
                row.status = "Done"
        if getdate(plan.end_date) < today:
            plan.status = "Completed"
        plan.flags.ignore_permissions = True
        plan.save()
    frappe.db.commit()
