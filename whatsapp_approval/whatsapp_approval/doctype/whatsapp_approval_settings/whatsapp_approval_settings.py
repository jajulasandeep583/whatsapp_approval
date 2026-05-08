import frappe
from frappe.model.document import Document


class WhatsAppApprovalSettings(Document):
    def validate(self):
        if not self.webhook_verify_token:
            frappe.throw("Webhook Verify Token is required.")
        if not self.access_token:
            frappe.throw("Access Token is required.")
