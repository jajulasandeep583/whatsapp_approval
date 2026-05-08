"""
whatsapp_approval/api/webhook.py

Public webhook endpoint that Meta calls when:
  1. GET  — webhook verification handshake
  2. POST — incoming message (button tap from approver)

Endpoint URL to configure in Meta Developer Portal:
  https://yoursite.frappe.cloud/api/method/whatsapp_approval.whatsapp_approval.api.webhook.handle
"""

import json
import frappe
from frappe import _


@frappe.whitelist(allow_guest=True)
def handle():
    """Single entry point for both GET (verify) and POST (events)."""
    if frappe.request.method == "GET":
        return _verify_webhook()
    elif frappe.request.method == "POST":
        return _process_event()


# ─────────────────────────────────────────────────────────────────────────────
# Webhook verification (Meta calls this once when you save the webhook URL)
# ─────────────────────────────────────────────────────────────────────────────

def _verify_webhook():
    settings = frappe.get_single("WhatsApp Approval Settings")
    verify_token = settings.webhook_verify_token

    params = frappe.request.args
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    if mode == "subscribe" and token == verify_token:
        frappe.response["http_status_code"] = 200
        # Return challenge as plain text — Meta requires this exact format
        frappe.response["type"] = "text"
        frappe.response["result"] = challenge
        return

    frappe.response["http_status_code"] = 403
    frappe.response["type"] = "json"
    frappe.response["message"] = "Forbidden"


# ─────────────────────────────────────────────────────────────────────────────
# Incoming event processing
# ─────────────────────────────────────────────────────────────────────────────

def _process_event():
    try:
        body = json.loads(frappe.request.data)
    except Exception:
        frappe.response["http_status_code"] = 200  # Always 200 to stop retries
        return

    try:
        # Navigate Meta's nested webhook payload structure
        entry = body.get("entry", [{}])[0]
        changes = entry.get("changes", [{}])[0]
        value = changes.get("value", {})
        messages = value.get("messages", [])

        for message in messages:
            _handle_message(message)

    except Exception as e:
        frappe.log_error(title="WhatsApp Webhook Error", message=str(e))

    # Always respond 200 to Meta or it will retry indefinitely
    frappe.response["http_status_code"] = 200
    frappe.response["type"] = "json"
    frappe.response["message"] = "ok"


def _handle_message(message: dict):
    """
    Handle a single incoming message from the webhook payload.
    We only care about interactive button replies.
    """
    msg_type = message.get("type")

    if msg_type == "interactive":
        interactive = message.get("interactive", {})
        interactive_type = interactive.get("type")

        if interactive_type == "button_reply":
            payload = interactive.get("button_reply", {}).get("id", "")
            from_number = message.get("from", "")
            _process_button_reply(payload, from_number)

    elif msg_type == "button":
        # Older template button format
        payload = message.get("button", {}).get("payload", "")
        from_number = message.get("from", "")
        if payload:
            _process_button_reply(payload, from_number)


def _process_button_reply(payload: str, from_number: str):
    """
    Parse payload format: "action|doctype|docname"
    e.g. "approve|Sales Invoice|SINV-2024-00001"

    Then apply the workflow action and update the log.
    """
    parts = payload.split("|")
    if len(parts) != 3:
        frappe.log_error(
            title="WhatsApp Webhook: Bad Payload",
            message=f"Unexpected payload format: {payload}"
        )
        return

    action, doctype, doc_name = parts[0], parts[1], parts[2]

    if action not in ("approve", "reject"):
        return

    # Map action → workflow action name
    # These must match the workflow action names defined in your ERPNext workflow
    workflow_action_map = {
        "approve": "Approve",
        "reject": "Reject",
    }
    workflow_action = workflow_action_map[action]

    try:
        doc = frappe.get_doc(doctype, doc_name)

        # Apply the workflow action as Administrator
        # This triggers ERPNext's built-in workflow engine
        frappe.set_user("Administrator")
        frappe.model.workflow.apply_workflow(doc, workflow_action)
        doc.save(ignore_permissions=True)
        frappe.db.commit()

        # Update the approval log
        _update_log(doctype, doc_name, action, from_number)

        frappe.log_error(
            title=f"WhatsApp Approval: {action.upper()} applied",
            message=f"{doctype} {doc_name} was {action}d via WhatsApp by {from_number}"
        )  # Using log_error as an audit trail — change to frappe.logger() if preferred

    except Exception as e:
        frappe.log_error(
            title=f"WhatsApp Approval: Failed to apply {action}",
            message=f"{doctype} {doc_name}: {str(e)}"
        )


def _update_log(doctype: str, doc_name: str, action: str, from_number: str):
    """Update the most recent Pending log entry for this document."""
    import frappe.utils

    logs = frappe.get_all(
        "WhatsApp Approval Log",
        filters={
            "reference_doctype": doctype,
            "reference_name": doc_name,
            "status": "Pending",
        },
        fields=["name"],
        order_by="creation desc",
        limit=1,
    )

    status = "Approved" if action == "approve" else "Rejected"

    if logs:
        log = frappe.get_doc("WhatsApp Approval Log", logs[0]["name"])
        log.status = status
        log.action_taken = action.capitalize()
        log.action_taken_at = frappe.utils.now()
        log.action_taken_by = from_number
        log.save(ignore_permissions=True)
        frappe.db.commit()
