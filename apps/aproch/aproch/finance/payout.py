"""Per-session money and the Friday payout sheet.

For every session that was paid for:
    kept by Aproch     = (fee - refund) x commission %
    practitioner fee   = (fee - refund) - commission
    TDS withheld       = practitioner fee x TDS %
    paid to them       = practitioner fee - TDS
"""

from datetime import datetime, timedelta

import frappe
from frappe.utils import flt, getdate, now_datetime

from aproch.utils import settings

PAYABLE = ("Completed", "No-show", "Cancelled")


def session_money(fee, refund, commission_percent, tds_percent):
    kept = flt(fee) - flt(refund)
    commission = flt(kept * flt(commission_percent) / 100, 2)
    base = kept - commission
    tds = flt(base * flt(tds_percent) / 100, 2)
    return {"commission_amount": commission, "tds_amount": tds, "practitioner_share": flt(base - tds, 2)}


def apply_session_money(session):
    cfg = settings()
    percent = frappe.db.get_value("Practitioner", session.practitioner, "commission_percent")
    paid = session.payment_status in ("Paid", "Partly refunded", "Refunded")
    values = session_money(session.fee if paid else 0, session.refund_amount,
                           percent or cfg.commission_percent, cfg.tds_percent)
    session.db_set(values, update_modified=False)


def week_bounds(day):
    monday = getdate(day) - timedelta(days=getdate(day).weekday())
    return monday, monday + timedelta(days=6)


def collect(week_start):
    start, end = week_bounds(week_start)
    rows = frappe.get_all("Session", filters={
        "starts_at": ["between", [datetime.combine(start, datetime.min.time()),
                                  datetime.combine(end, datetime.max.time())]],
        "status": ["in", PAYABLE],
        "payment_status": ["in", ["Paid", "Partly refunded", "Refunded"]],
    }, fields=["name", "practitioner", "fee", "refund_amount", "commission_amount", "tds_amount",
               "practitioner_share"], order_by="practitioner, starts_at")
    lines = {}
    for r in rows:
        line = lines.setdefault(r.practitioner, {
            "practitioner": r.practitioner, "sessions": 0, "gross": 0, "refunds": 0,
            "commission": 0, "tds": 0, "payable": 0, "session_list": []})
        line["sessions"] += 1
        line["gross"] += flt(r.fee)
        line["refunds"] += flt(r.refund_amount)
        line["commission"] += flt(r.commission_amount)
        line["tds"] += flt(r.tds_amount)
        line["payable"] += flt(r.practitioner_share)
        line["session_list"].append(r.name)
    for line in lines.values():
        line["session_list"] = ", ".join(line["session_list"])
    return start, end, list(lines.values())


def week_label(day):
    year, week, _ = getdate(day).isocalendar()
    return f"PAYOUT-{year}-W{week:02d}"


def create_weekly_payout(today=None):
    """Friday job: build the sheet for last Monday to Sunday, for founders to approve."""
    today = getdate(today) if today else getdate()
    last_monday, _ = week_bounds(today - timedelta(days=7))
    name = week_label(last_monday)
    if frappe.db.exists("Payout Run", name):
        return frappe.get_doc("Payout Run", name)
    run = frappe.get_doc({"doctype": "Payout Run", "week_start": last_monday})
    run.insert(ignore_permissions=True)
    from aproch.care import messages
    messages.queue("Payout ready for approval", "Founders",
                   f"The payout sheet for {run.week_start:%d %b} to {run.week_end:%d %b} is ready: "
                   f"₹{run.total_payable:,.2f} to {len(run.lines)} practitioners. Please review and approve.",
                   run, channel="Desk alert", recipient="Founders")
    from aproch.bookings.lifecycle import notify_role
    notify_role("Founder", f"Payout sheet {run.name} is ready for approval", run)
    frappe.db.commit()
    return run
