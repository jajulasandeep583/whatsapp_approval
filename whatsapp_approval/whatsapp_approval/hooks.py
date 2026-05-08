app_name = "whatsapp_approval"
app_title = "WhatsApp Approval"
app_publisher = "Your Company"
app_description = "WhatsApp-based workflow approvals for ERPNext using Meta Cloud API"
app_email = "admin@yourcompany.com"
app_license = "MIT"

# ─────────────────────────────────────────────
# Whitelisted API methods (accessible via REST)
# ─────────────────────────────────────────────
# exposed via /api/method/whatsapp_approval.api.webhook.handle
# No extra config needed — whitelisted in the method itself.

# ─────────────────────────────────────────────
# DocType events — fire on workflow state change
# ─────────────────────────────────────────────
doc_events = {
    "Sales Invoice": {
        "on_workflow_action": "whatsapp_approval.whatsapp_approval.api.notifier.on_workflow_action",
    },
    "Quotation": {
        "on_workflow_action": "whatsapp_approval.whatsapp_approval.api.notifier.on_workflow_action",
    },
    "Purchase Order": {
        "on_workflow_action": "whatsapp_approval.whatsapp_approval.api.notifier.on_workflow_action",
    },
}

# ─────────────────────────────────────────────
# Fixtures — export Settings doctype with app
# ─────────────────────────────────────────────
fixtures = [
    {
        "dt": "Custom Field",
        "filters": [["module", "=", "WhatsApp Approval"]]
    }
]
