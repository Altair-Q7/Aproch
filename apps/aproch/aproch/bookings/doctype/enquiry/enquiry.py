from frappe.model.document import Document
from frappe.utils import now_datetime

from aproch.care import messages, safety


class Enquiry(Document):
    def after_insert(self):
        # Every enquiry is acknowledged at once, even in a burst after a post.
        # Clients who booked online are already on the payment page, so they skip the
        # "we'll reply in 15 minutes" message.
        if not self.flags.self_booked:
            messages.enquiry_acknowledgement(self)
        self.db_set({"status": "Acknowledged", "acknowledged_at": now_datetime()}, update_modified=False)
        if safety.raise_alert(self, self.message, self.client):
            self.db_set("safety_flag", 1, update_modified=False)
