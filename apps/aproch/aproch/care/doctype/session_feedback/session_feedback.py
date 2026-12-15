import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_to_date, now_datetime

from aproch.care import safety
from aproch.utils import settings


class SessionFeedback(Document):
    def validate(self):
        if not 1 <= int(self.rating or 0) <= 5:
            frappe.throw(_("Rating must be between 1 and 5."))
        session = frappe.db.get_value("Session", self.session, ["client_label", "practitioner"], as_dict=True)
        self.client_label, self.practitioner = session.client_label, session.practitioner

    def after_insert(self):
        session = frappe.get_doc("Session", self.session)
        session.db_set("feedback", self.name, update_modified=False)
        cfg = settings()
        if int(self.rating) <= (cfg.low_rating_threshold or 2):
            frappe.get_doc({
                "doctype": "Follow Up", "follow_up_type": "Low-rating call back",
                "client": session.client, "session": session.name,
                "due_at": add_to_date(now_datetime(), hours=cfg.callback_hours or 24),
                "details": f"{self.client_label} rated their session with {session.practitioner} "
                           f"{self.rating}/5. Call them within {cfg.callback_hours} hours, listen, and "
                           "offer a different practitioner or time if that would help.",
            }).insert(ignore_permissions=True)
        if self.nutrition_interest:
            frappe.get_doc({
                "doctype": "Enquiry", "channel": "Feedback form", "client": session.client,
                "contact_name": self.client_label, "interest": "Nutrition consultation",
                "received_at": self.submitted_at or now_datetime(),
                "message": "Ticked 'interested in nutrition support' in their session feedback.",
            }).insert(ignore_permissions=True)
        if safety.raise_alert(self, self.comment, session.client):
            self.db_set("safety_flag", 1, update_modified=False)
