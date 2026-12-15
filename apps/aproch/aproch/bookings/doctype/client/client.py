import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime

from aproch.utils import display_name


class Client(Document):
    def validate(self):
        self.first_name = (self.first_name or "").strip()
        self.display_name = display_name(self.first_name, self.last_name)
        if self.consent and not self.consent_at:
            self.consent_at = now_datetime()
        if self.phone:
            self.phone = " ".join(self.phone.split())


def find_or_create(first_name, phone=None, email=None, last_name=None, source="Website",
                   language=None, consent=0):
    """Reuse the client's record when the phone or email is already known."""
    for field, value in (("phone", phone), ("email", email)):
        if value:
            existing = frappe.db.get_value("Client", {field: " ".join(value.split())}, "name")
            if existing:
                return existing
    return frappe.get_doc({
        "doctype": "Client", "first_name": first_name, "last_name": last_name, "phone": phone,
        "email": email, "source": source, "preferred_language": language, "consent": consent,
    }).insert(ignore_permissions=True).name
