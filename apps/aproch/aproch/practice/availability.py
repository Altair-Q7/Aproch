"""Which practitioners are free, and when.

Free times come from each practitioner's weekly windows, minus their time off,
minus sessions that are confirmed or still inside a payment hold. The website
and the admin's Find a slot page both call `free_slots`, so they always agree.
"""

from datetime import datetime, timedelta

import frappe
from frappe.utils import add_to_date, get_datetime, get_time, getdate, now_datetime

from aproch.utils import settings

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
SERVICE_TYPE = {
    "Therapy": "Psychologist",
    "Nutrition consultation": "Dietitian",
    "Nutrition package": "Dietitian",
    "Nutrition review": "Dietitian",
}
# A session blocks its time while it is in one of these states.
BLOCKING = ("Held", "Confirmed", "Completed", "No-show")


def practitioners_for(service, language=None, topic=None, practitioner=None):
    filters = {"active": 1, "practitioner_type": SERVICE_TYPE.get(service, "Psychologist")}
    if practitioner:
        filters["name"] = practitioner
    names = frappe.get_all("Practitioner", filters=filters, pluck="name", order_by="practitioner_name")
    if language:
        speaks = set(frappe.get_all("Practitioner Language", {"language": language, "parenttype": "Practitioner"},
                                    pluck="parent"))
        names = [n for n in names if n in speaks]
    if topic:
        helps = set(frappe.get_all("Practitioner Topic", {"topic": topic, "parenttype": "Practitioner"},
                                   pluck="parent"))
        names = [n for n in names if n in helps]
    return [frappe.get_cached_doc("Practitioner", n) for n in names]


def busy_periods(practitioner, day_start, day_end, ignore_session=None):
    """Start and end of every session that blocks the practitioner's time."""
    now = now_datetime()
    rows = frappe.get_all(
        "Session",
        filters={"practitioner": practitioner, "starts_at": ["<", day_end],
                 "ends_at": [">", day_start], "status": ["in", BLOCKING]},
        fields=["name", "starts_at", "ends_at", "status", "hold_expires_at"],
    )
    return [
        (get_datetime(r.starts_at), get_datetime(r.ends_at)) for r in rows
        if r.name != ignore_session and not (r.status == "Held" and get_datetime(r.hold_expires_at) <= now)
    ]


def window_starts(doc, day):
    """Every start time the practitioner offers on `day`, before removing busy times."""
    if any(getdate(off.from_date) <= day <= getdate(off.to_date) for off in doc.time_off):
        return []
    cfg = settings()
    length = timedelta(minutes=doc.session_minutes or 50)
    step = length + timedelta(minutes=cfg.buffer_minutes or 0)
    starts = []
    for window in doc.availability:
        if window.weekday != WEEKDAYS[day.weekday()]:
            continue
        if window.valid_from and day < getdate(window.valid_from):
            continue
        if window.valid_to and day > getdate(window.valid_to):
            continue
        cursor = datetime.combine(day, get_time(window.start_time))
        end = datetime.combine(day, get_time(window.end_time))
        while cursor + length <= end:
            starts.append(cursor)
            cursor += step
    return sorted(set(starts))


def free_slots(date, service="Therapy", language=None, topic=None, practitioner=None, within_horizon=True):
    day = getdate(date)
    cfg = settings()
    earliest = add_to_date(now_datetime(), minutes=cfg.minimum_notice_minutes or 0)
    last_day = getdate(add_to_date(now_datetime(), days=cfg.booking_horizon_days or 21))
    if within_horizon and day > last_day:
        return []
    day_start = datetime.combine(day, datetime.min.time())
    day_end = day_start + timedelta(days=1)

    slots = []
    for doc in practitioners_for(service, language, topic, practitioner):
        length = timedelta(minutes=doc.session_minutes or 50)
        busy = busy_periods(doc.name, day_start, day_end)
        for start in window_starts(doc, day):
            end = start + length
            if start < earliest or any(start < b_end and b_start < end for b_start, b_end in busy):
                continue
            slots.append({
                "practitioner": doc.name,
                "slug": doc.slug,
                "photo": doc.photo,
                "title": doc.job_title,
                "fee": doc.fee,
                "mode": doc.session_mode,
                "languages": [row.language for row in doc.languages],
                "starts_at": start.isoformat(timespec="minutes"),
                "label": start.strftime("%-I:%M %p"),
                "minutes": doc.session_minutes,
            })
    slots.sort(key=lambda s: (s["starts_at"], s["practitioner"]))
    return slots


def is_offered(practitioner, starts_at):
    """True when `starts_at` is one of the practitioner's window start times."""
    start = get_datetime(starts_at)
    doc = frappe.get_cached_doc("Practitioner", practitioner)
    return doc.active and start in window_starts(doc, start.date())


def next_free_slot(practitioner, service="Therapy", days=14):
    today = getdate()
    for offset in range(days):
        found = free_slots(today + timedelta(days=offset), service, practitioner=practitioner)
        if found:
            return found[0]
    return None
