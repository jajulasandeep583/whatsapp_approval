"""
whatsapp_approval/utils/approver.py

Resolves which mobile number to send the approval request to.
Priority order:
  1. Users who have the configured Approver Role AND a mobile_no set
  2. Fallback mobile from Settings
"""

import frappe


def get_approver_mobile(doc) -> str:
    """
    Return a E.164-formatted mobile number (+91XXXXXXXXXX) for the approver.
    Raises frappe.ValidationError if none found.
    """
    settings = frappe.get_single("WhatsApp Approval Settings")
    approver_role = settings.approver_role

    mobile = None

    if approver_role:
        # Find users with this role who have a mobile number
        users = frappe.get_all(
            "Has Role",
            filters={"role": approver_role, "parenttype": "User"},
            fields=["parent"],
        )
        user_names = [u["parent"] for u in users]

        if user_names:
            user_record = frappe.get_all(
                "User",
                filters={"name": ["in", user_names], "enabled": 1},
                fields=["mobile_no", "name"],
                limit=1,
            )
            if user_record and user_record[0].get("mobile_no"):
                mobile = user_record[0]["mobile_no"]

    # Fallback to manually configured number
    if not mobile:
        mobile = settings.fallback_approver_mobile

    if not mobile:
        frappe.throw(
            "WhatsApp Approval: No approver mobile number found. "
            "Set a mobile on a user with the Approver Role, or set a Fallback Approver Mobile in settings."
        )

    # Ensure E.164 format
    mobile = mobile.strip().replace(" ", "").replace("-", "")
    if not mobile.startswith("+"):
        mobile = "+" + mobile

    return mobile
