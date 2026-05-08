"""
whatsapp_approval/utils/meta_client.py

Low-level wrapper around the Meta WhatsApp Cloud API.
Handles sending template messages with interactive buttons.
"""

import json
import frappe
import requests


def get_settings():
    return frappe.get_single("WhatsApp Approval Settings")


def send_approval_message(to: str, template_name: str, parameters: list, doc_name: str, doctype: str) -> str:
    """
    Send a WhatsApp template message with Approve / Reject / View PDF buttons.

    `parameters` is a list of strings that map to {{1}}, {{2}}, ... in your
    approved Meta template body.

    Returns the WhatsApp message_id on success, raises on failure.

    ── Meta template expected structure ──────────────────────────────────────
    Header : Document (PDF)  — optional, skip if not needed
    Body   : e.g. "Hi, {{1}} requires your approval.\nDocument: {{2}}\nAmount: {{3}}"
    Buttons:
        [0] Quick Reply  id="approve"   text="✅ Approve"
        [1] Quick Reply  id="reject"    text="❌ Reject"
        [2] URL button   url="https://yoursite.com/app/{{1}}/{{4}}"  text="📄 View PDF"
    ──────────────────────────────────────────────────────────────────────────
    """
    settings = get_settings()

    url = (
        f"https://graph.facebook.com/{settings.api_version}"
        f"/{settings.phone_number_id}/messages"
    )

    # Build body component parameters
    body_params = [{"type": "text", "text": str(p)} for p in parameters]

    # Button payloads — quick replies carry a payload string back via webhook
    # Format: "ACTION|DOCTYPE|DOCNAME"  so webhook can parse without DB lookup
    approve_payload = f"approve|{doctype}|{doc_name}"
    reject_payload = f"reject|{doctype}|{doc_name}"

    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": "en"},
            "components": [
                {
                    "type": "body",
                    "parameters": body_params,
                },
                {
                    "type": "button",
                    "sub_type": "quick_reply",
                    "index": "0",
                    "parameters": [{"type": "payload", "payload": approve_payload}],
                },
                {
                    "type": "button",
                    "sub_type": "quick_reply",
                    "index": "1",
                    "parameters": [{"type": "payload", "payload": reject_payload}],
                },
            ],
        },
    }

    headers = {
        "Authorization": f"Bearer {settings.get_password('access_token')}",
        "Content-Type": "application/json",
    }

    response = requests.post(url, headers=headers, data=json.dumps(payload), timeout=15)

    if response.status_code != 200:
        frappe.log_error(
            title="WhatsApp API Error",
            message=f"Status {response.status_code}: {response.text}\nPayload: {json.dumps(payload, indent=2)}"
        )
        frappe.throw(f"WhatsApp API Error: {response.status_code} — {response.text}")

    data = response.json()
    message_id = data.get("messages", [{}])[0].get("id", "")
    return message_id
