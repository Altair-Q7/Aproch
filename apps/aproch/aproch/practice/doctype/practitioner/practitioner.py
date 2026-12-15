import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_time, getdate


class Practitioner(Document):
    def validate(self):
        if not self.slug:
            self.slug = frappe.scrub(self.practitioner_name).replace("_", "-")
        for row in self.availability:
            if get_time(row.end_time) <= get_time(row.start_time):
                frappe.throw(_("Row {0}: the window must end after it starts.").format(row.idx))
            if row.valid_from and row.valid_to and getdate(row.valid_to) < getdate(row.valid_from):
                frappe.throw(_("Row {0}: 'Ending' is before 'Starting'.").format(row.idx))
        for row in self.time_off:
            if getdate(row.to_date) < getdate(row.from_date):
                frappe.throw(_("Time off row {0} ends before it starts.").format(row.idx))
