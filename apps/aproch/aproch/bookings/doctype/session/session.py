from datetime import timedelta

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime


class Session(Document):
    def validate(self):
        if self.is_new() and not self.flags.via_hold:
            frappe.throw(_("Book sessions with Find a slot, so the time is checked and held properly."))
        practitioner = frappe.get_cached_doc("Practitioner", self.practitioner)
        start = get_datetime(self.starts_at)
        self.ends_at = start + timedelta(minutes=practitioner.session_minutes or 50)
        if self.is_new() and not self.fee:
            self.fee = (frappe.get_cached_doc("Aproch Settings").package_fee if self.starts_package
                        else practitioner.fee)
        label = self.client_label or frappe.db.get_value("Client", self.client, "display_name")
        self.title = f"{label} with {self.practitioner} · {start.strftime('%a %-d %b, %-I:%M %p')}"
