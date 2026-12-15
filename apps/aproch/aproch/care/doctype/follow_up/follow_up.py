from frappe.model.document import Document
from frappe.utils import now_datetime


class FollowUp(Document):
    def validate(self):
        if self.status == "Done" and not self.done_at:
            self.done_at = now_datetime()
