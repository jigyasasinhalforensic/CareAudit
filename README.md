# CareAudit

**CareAudit** is a native desktop hospital bill and insurance claim helper designed for everyday families. Upload a hospital bill or discharge summary (PDF or camera photo), and CareAudit translates complex medical billing into plain **English and Hindi**, highlighting potential overcharges, IRDAI non-payable consumables, risky insurance phrasing, and polite questions to ask the billing desk—complete with one-click printable PDF reports.

> **Important Notice — Guidance & Helper Tool Only**
> CareAudit is an informational tool designed to help families spot potential billing discrepancies and prepare informed questions. AI can make mistakes—always verify figures, medical notes, and policy terms directly with your hospital billing desk, doctor, or insurance provider before taking action.

---

## Key Features
- **Native Desktop Application:** Launches in its own standalone Windows desktop window with native file save dialogs.
- **Privacy-First File Handling:** Uploaded bills and discharge summaries are automatically deleted from API servers immediately after analysis.
- **PDF & Photo Support:** Reads digital hospital bill PDFs as well as mobile photos of printed bills.
- **Instant Bilingual Switch (English & Hindi):** Toggle between plain English and simple Hindi immediately without re-uploading.
- **Actionable Color-Coded Breakdown:**
  - **Red Flags:** Duplicate line items, inflated rates, and basic consumables billed separately against IRDAI guidelines.
  - **Yellow Flags:** Discharge summary wording that could trigger insurance claim rejections.
  - **Green Notes:** Standard charges that look normal.
  - **Billing Desk Questions:** Polite, practical questions families can ask the hospital counter or TPA.
- **One-Click Printable PDF Report:** Export a clean A4 PDF summary directly to your Downloads folder to carry to the hospital billing counter.

## Tech Stack
- **Desktop Shell & UI:** Python, PyWebView, Gradio
- **AI & Document Analysis:** Google Gemini API (`gemini-3.5-flash-lite`)
- **Structured Validation & PDF Export:** Pydantic, ReportLab

## Quick Start
1. Clone the repository:
   ```bash
   git clone [https://github.com/jigyasasinhalforensic/CareAudit.git](https://github.com/jigyasasinhalforensic/CareAudit.git)
   cd CareAudit