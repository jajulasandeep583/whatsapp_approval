# WhatsApp Approval — Custom Frappe App

WhatsApp-based workflow approvals for ERPNext v16 using the **official Meta WhatsApp Cloud API**.  
No third-party services. No extra subscriptions.

---

## What This App Does

| Event | What Happens |
|---|---|
| Sales Invoice / Quotation / PO enters "Pending Approval" state | WhatsApp template message sent to approver |
| Approver taps **✅ Approve** | ERPNext workflow moves to "Approved" state |
| Approver taps **❌ Reject** | ERPNext workflow moves to "Rejected" state |
| All actions logged | `WhatsApp Approval Log` doctype tracks every request & response |

---

## Architecture

```
Workflow State Change
        ↓
  hooks.py → on_workflow_action
        ↓
  api/notifier.py
        ↓  resolves approver mobile
  utils/approver.py
        ↓  sends template message
  utils/meta_client.py → Meta Graph API
        ↓
  WhatsApp message with [Approve] [Reject] buttons
        ↓  user taps button
  Meta sends webhook POST
        ↓
  api/webhook.py → parse payload → apply_workflow()
        ↓
  ERPNext doc state updated + log updated
```

---

## Installation on Frappe Cloud

### Step 1 — Push to GitHub
1. Create a new GitHub repo (e.g. `your-org/whatsapp_approval`)
2. Push all files from this folder to the repo

### Step 2 — Add to Frappe Cloud Bench
1. Go to your Frappe Cloud bench → **Apps** tab
2. Click **Add App** → **Add from GitHub**
3. Enter: `your-org/whatsapp_approval`  branch: `main`
4. Click **Add** — it will now pass validation (has `pyproject.toml`)

### Step 3 — Install on Site
1. Go to your site → **Apps** → **Install App** → select `WhatsApp Approval`
2. Run `bench migrate` (or trigger via Frappe Cloud deploy)

---

## Meta Developer Setup

### 1. Create Meta App
- Go to https://developers.facebook.com
- Create App → Business type → Add WhatsApp product

### 2. Get Credentials
From **WhatsApp > API Setup**:
- `Phone Number ID`
- `Business Account ID`
- Generate a **Permanent Access Token** via System User

### 3. Create & Submit Template
Go to **WhatsApp Manager > Message Templates > Create**:

```
Template Name : approval_request   (use this in Settings)
Category      : UTILITY
Language      : English

Header  : (optional) Text — "Approval Required"

Body    : 
Action required on {{1}}: {{2}}
Amount  : {{3}}
Party   : {{4}}

Buttons :
  [Quick Reply] ✅ Approve  → button ID must be "approve"
  [Quick Reply] ❌ Reject   → button ID must be "reject"
```

> Meta takes 24–48 hrs to approve templates.

### 4. Configure Webhook in Meta
- URL: `https://yoursite.frappe.cloud/api/method/whatsapp_approval.whatsapp_approval.api.webhook.handle`
- Verify Token: (any string, same as what you put in Settings)
- Subscribe to: `messages`

---

## ERPNext Configuration

### 1. WhatsApp Approval Settings
Go to **Search > WhatsApp Approval Settings** and fill in:
- Phone Number ID
- Permanent Access Token  
- Webhook Verify Token
- Business Account ID
- API Version: `v19.0`
- Template names for each doctype
- Approver Role (e.g. "Purchase Manager")
- Fallback Approver Mobile

### 2. Set Up Workflow
Go to **Setup > Workflow** and ensure your workflow for Sales Invoice / Quotation / PO has:
- A state named exactly **"Pending Approval"** (or edit `TRIGGER_STATES` in `notifier.py`)
- Workflow actions named exactly **"Approve"** and **"Reject"** (or edit `workflow_action_map` in `webhook.py`)

### 3. Set Mobile on Approver User
Go to **Users > [Approver User] > Mobile No** — set in E.164 format: `+91XXXXXXXXXX`

---

## Customization Points

| File | What to Change |
|---|---|
| `api/notifier.py` → `TRIGGER_STATES` | Which workflow states trigger WhatsApp |
| `api/notifier.py` → `_build_parameters()` | Template body variables {{1}}...{{N}} |
| `api/webhook.py` → `workflow_action_map` | Workflow action names in ERPNext |
| `utils/approver.py` | Approver selection logic |
| `hooks.py` → `doc_events` | Add more doctypes |

---

## Webhook Endpoint

```
GET  /api/method/whatsapp_approval.whatsapp_approval.api.webhook.handle
     → Meta verification handshake

POST /api/method/whatsapp_approval.whatsapp_approval.api.webhook.handle
     → Incoming button taps from WhatsApp
```

---

## Monitoring

- **WhatsApp Approval Log** doctype — every request with status Pending/Approved/Rejected/Failed
- **Error Log** in ERPNext — all API failures logged with full detail
