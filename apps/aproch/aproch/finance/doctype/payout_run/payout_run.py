import frappe
from frappe.model.document import Document
from frappe.utils import flt, now_datetime

from aproch.finance.payout import collect, week_label


class PayoutRun(Document):
    def autoname(self):
        self.name = week_label(self.week_start)

    def validate(self):
        self.week_start, self.week_end, lines = collect(self.week_start)
        self.set("lines", lines)
        for total, field in (("total_sessions", "sessions"), ("total_gross", "gross"),
                             ("total_refunds", "refunds"), ("total_commission", "commission"),
                             ("total_tds", "tds"), ("total_payable", "payable")):
            self.set(total, sum(flt(line.get(field)) for line in self.lines))

    def on_submit(self):
        # Submitting is the founders' approval.
        self.db_set({"approved_by": frappe.session.user, "approved_at": now_datetime()})
        for line in self.lines:
            for session in (line.session_list or "").split(", "):
                if session:
                    frappe.db.set_value("Session", session, "payout_run", self.name, update_modified=False)

    def on_cancel(self):
        frappe.db.sql("UPDATE `tabSession` SET payout_run = NULL WHERE payout_run = %s", self.name)
