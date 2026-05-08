"""
whatsapp_approval/api/notifier.py

Called by hooks.py on_workflow_action for Sales Invoice, Quotation, Purchase Order.
Sends a WhatsApp template message to the approver with Approve/Reject buttons.
"""

import frappe
from whatsapp_approval.whatsapp_approval.utils.meta_client import send_approval_message
from whatsapp_approval.whatsapp_approval.utils.approver import get_approver_mobile


# Map doctype → settings field for template name
TEMPLATE_FIELD_MAP = {
    "Sales Invoice": "sales_invoice_template",
    "Quotation": "quotation_template",
    "Purchase Order": "purchase_order_template",
}

# Workflow states that should trigger a WhatsApp notification
# Edit these to match your exact workflow state names in ERPNext
TRIGGER_STATES = {
    "Sales Invoice": ["Pending Approval", "Under Review"],
    "Quotation": ["Pending Approval", "Under Review"],
    "Purchase Order": ["Pending Approval", "Under Review"],
}


def on_workflow_action(doc, method=None, *args, **kwargs):
    """
    Hook handler called after every workflow action.
    Only sends WhatsApp if the new state is in TRIGGER_STATES.
    """
    doctype = doc.doctype
    current_state = doc.get("workflow_state") or ""

    trigger_states = TRIGGER_STATES.get(doctype, [])
    if current_state not in trigger_states:
        return  # Not a state that needs approval notification

    settings = frappe.get_single("WhatsApp Approval Settings")
    template_field = TEMPLATE_FIELD_MAP.get(doctype)
    template_name = settings.get(template_field)

    if not template_name:
        frappe.log_error(
            title="WhatsApp Approval: Missing Template",
            message=f"No template configured for {doctype}. Set it in WhatsApp Approval Settings."
        )
        return

    try:
        approver_mobile = get_approver_mobile(doc)
    except Exception as e:
        frappe.log_error(title="WhatsApp Approval: Approver Not Found", message=str(e))
        return

    # Build template parameters
    # These map to {{1}} {{2}} {{3}} {{4}} in your Meta-approved template body
    parameters = _build_parameters(doc)

    log = frappe.get_doc({
        "doctype": "WhatsApp Approval Log",
        "reference_doctype": doctype,
        "reference_name": doc.name,
        "workflow_state": current_state,
        "approver_mobile": approver_mobile,
        "status": "Pending",
    })

    try:
        message_id = send_approval_message(
            to=approver_mobile,
            template_name=template_name,
            parameters=parameters,
            doc_name=doc.name,
            doctype=doctype,
        )
        log.wa_message_id = message_id
        log.status = "Pending"
    except Exception as e:
        log.status = "Failed"
        log.error_log = str(e)
        frappe.log_error(title="WhatsApp Approval: Send Failed", message=str(e))

    log.insert(ignore_permissions=True)
    frappe.db.commit()


def _build_parameters(doc) -> list:
    """
    Returns a list of strings used as template body parameters.
    Adjust these to match your Meta template's {{1}}...{{N}} variables.

    Default mapping:
      {{1}} = Document name  (e.g. SINV-2024-00001)
      {{2}} = Doctype label  (e.g. Sales Invoice)
      {{3}} = Grand Total    (formatted)
      {{4}} = Party name     (customer / supplier)
    """
    doctype = doc.doctype

    grand_total = ""
    if hasattr(doc, "grand_total"):
        currency = getattr(doc, "currency", "INR")
        grand_total = f"{currency} {doc.grand_total:,.2f}"
    elif hasattr(doc, "total"):
        grand_total = str(doc.total)

    party = (
        getattr(doc, "customer", None)
        or getattr(doc, "supplier", None)
        or getattr(doc, "party", None)
        or "N/A"
    )

    return [doc.name, doctype, grand_total, party]
