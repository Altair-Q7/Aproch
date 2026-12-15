import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime


class SafetyAlert(Document):
    def validate(self):
        if self.status != "Open" and not self.acknowledged_by:
            self.acknowledged_by = frappe.session.user
            self.acknowledged_at = now_datetime()
