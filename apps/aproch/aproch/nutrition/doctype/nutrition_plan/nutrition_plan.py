from datetime import timedelta

from frappe.model.document import Document
from frappe.utils import getdate


class NutritionPlan(Document):
    def validate(self):
        self.end_date = getdate(self.start_date) + timedelta(days=29)
        if self.milestones:
            done = sum(1 for row in self.milestones if row.status == "Done")
            self.progress = round(100 * done / len(self.milestones))
