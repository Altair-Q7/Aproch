import frappe
from frappe.model.document import Document


class AprochModuleControls(Document):
    def validate(self):
        frappe.throw("Manage the Aproch module policy from NGS ERP.", frappe.PermissionError)
