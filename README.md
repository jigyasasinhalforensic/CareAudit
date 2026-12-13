# CareAudit

**CareAudit** is a privacy-conscious hospital bill and insurance claim helper built for everyday families. Upload a hospital bill or discharge summary (PDF or photo), and CareAudit highlights potential overcharges, duplicate line items, non-payable consumables, and risky insurance phrasing in plain **English and Hindi**.

> **Important Notice — Guidance & Helper Tool Only**
> CareAudit is an informational tool designed to help families spot potential billing discrepancies and prepare informed questions. AI can make mistakes—always verify figures, medical notes, and policy terms directly with your hospital billing desk, doctor, or insurance provider before taking action.

---

## Key Features
- **Privacy-First File Handling:** Uploaded documents are automatically deleted from API servers immediately after analysis.
- **PDF & Photo Support:** Reads digital hospital bill PDFs as well as camera photos of printed bills and discharge summaries.
- **Bilingual Output (English & Hindi):** Instant toggle between plain English and simple Hindi explanations.
- **Color-Coded Clarity:**
  - **Red Flags:** Duplicate charges, inflated rates, and basic consumables billed separately against IRDAI guidelines.
  - **Yellow Flags:** Discharge summary wording that could trigger insurance claim rejections.
  - **Green Notes:** Standard charges that look normal.

## Tech Stack
- **Language & UI:** Python, Gradio
- **AI & Document Analysis:** Google Gemini API (`gemini-2.5-flash`)
- **Validation:** Pydantic

## Quick Start
1. Install dependencies:
   ```bash
   pip install gradio google-genai python-dotenv pydantic