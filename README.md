# CareAudit

**CareAudit** is a 100% local, privacy-first hospital bill and insurance claim helper built for everyday families. Upload a hospital bill or discharge summary (PDF or photo), and CareAudit highlights potential overcharges, duplicate line items, non-payable consumables, and risky insurance phrasing in plain **English and Hindi**.

> **Important Notice — Guidance & Helper Tool Only**
> CareAudit is an informational tool designed to help families spot potential billing discrepancies and prepare informed questions. Local AI can make mistakes—always verify figures, medical notes, and policy terms directly with your hospital billing desk, doctor, or insurance provider before taking action.

---

## Key Features
- **100% Local & Private:** Powered by local Ollama models—no patient bills or medical records ever leave your computer.
- **PDF & Photo Support:** Reads digital hospital bill PDFs as well as camera photos of printed bills and discharge summaries.
- **Bilingual Output (English & Hindi):** Instant toggle between plain English and simple Hindi explanations.
- **Color-Coded Clarity:**
  - **Red Flags:** Duplicate charges, inflated rates, and basic consumables billed separately against IRDAI guidelines.
  - **Yellow Flags:** Discharge summary wording that could trigger insurance claim rejections.
  - **Green Notes:** Standard charges that look normal.

## Tech Stack
- **Language & UI:** Python, Gradio
- **Document Parsing:** PyMuPDF (`fitz`)
- **Local AI:** Ollama (`llama3.2-vision`)

## Quick Start
1. Install dependencies:
   ```bash
   pip install gradio pymupdf requests