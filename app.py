import os
import re
import shutil
import socket
import tempfile
import threading
import time
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from google import genai
from google.genai import types
from pydantic import BaseModel
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
import uvicorn

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

MODEL_NAME = "gemini-3.5-flash-lite"
IS_CLOUD = bool(os.getenv("RENDER") or os.getenv("SPACE_ID") or os.getenv("VERCEL"))

app = FastAPI(title="CareAudit")


class BilingualPoint(BaseModel):
    en: str
    hi: str


class AuditReport(BaseModel):
    red_flags: list[BilingualPoint]
    yellow_flags: list[BilingualPoint]
    green_notes: list[BilingualPoint]
    questions_to_ask: list[BilingualPoint]


def build_pdf_report(report: AuditReport) -> str:
    tmp = tempfile.NamedTemporaryFile(delete=False, prefix="CareAudit_Report_", suffix=".pdf")
    tmp.close()

    doc = SimpleDocTemplate(
        tmp.name, pagesize=A4, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40
    )
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CareTitle", parent=styles["Heading1"], fontSize=18, textColor=HexColor("#a84d33"), spaceAfter=4
    )
    subtitle_style = ParagraphStyle(
        "CareSub", parent=styles["Normal"], fontSize=10, textColor=HexColor("#6e6452"), spaceAfter=14
    )
    section_style = ParagraphStyle(
        "CareSection", parent=styles["Heading2"], fontSize=12, textColor=HexColor("#3d372d"), spaceBefore=10, spaceAfter=6
    )
    item_style = ParagraphStyle(
        "CareItem", parent=styles["Normal"], fontSize=10, leading=14, leftIndent=12, spaceAfter=4
    )
    disclaimer_style = ParagraphStyle(
        "CareDisclaimer", parent=styles["Normal"], fontSize=8.5, leading=12, textColor=HexColor("#6e6452"), spaceBefore=16
    )

    def clean_xml(text: str) -> str:
        text = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", text)
        return (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("&lt;b&gt;", "<b>")
            .replace("&lt;/b&gt;", "</b>")
        )

    story = [
        Paragraph("CareAudit — Hospital Bill & Insurance Claim Summary", title_style),
        Paragraph("Prepared for Hospital Billing Desk & Insurance / TPA Review", subtitle_style),
    ]

    sections = [
        ("1. Red Flags (Potential Overcharges & Non-Payable Consumables)", report.red_flags, "No major overcharges detected."),
        ("2. Yellow Flags (Insurance Claim Risk Wording)", report.yellow_flags, "No risky discharge wording spotted."),
        ("3. Green Notes (Standard Valid Charges)", report.green_notes, "No standard items listed."),
        ("4. Polite Questions to Ask the Billing Desk or Insurer", report.questions_to_ask, "No specific questions needed."),
    ]

    for heading, items, empty_text in sections:
        story.append(Paragraph(heading, section_style))
        if not items:
            story.append(Paragraph(f"• <i>{empty_text}</i>", item_style))
        else:
            for item in items:
                story.append(Paragraph(f"• {clean_xml(item.en)}", item_style))
        story.append(Spacer(1, 4))

    story.append(
        Paragraph(
            "<b>Important Notice:</b> Guidance & helper tool only. AI can make mistakes—always verify "
            "figures and policy rules directly with your hospital billing desk, doctor, or insurer.",
            disclaimer_style,
        )
    )
    doc.build(story)
    return tmp.name


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>CareAudit — Hospital Bill & Insurance Claim Helper</title>
<style>
  :root {
    --bg: #fcfbf9; --card: #f7f4ee; --border: #dfd7c6;
    --text: #3d372d; --muted: #6e6452; --accent: #c26347; --accent-dark: #a84d33;
  }
  body { font-family: system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text); margin: 0; padding: 24px 16px; }
  .container { max-width: 780px; margin: 0 auto; }
  h1 { margin: 0 0 4px; color: var(--accent-dark); font-size: 28px; }
  .subtitle { color: var(--muted); margin: 0 0 18px; font-size: 15px; }
  .bar { display: flex; gap: 10px; align-items: center; margin-bottom: 14px; }
  .lang-btn { padding: 8px 16px; border: 1px solid var(--border); background: var(--card); border-radius: 8px; cursor: pointer; font-weight: 600; color: var(--text); }
  .lang-btn.active { background: var(--accent); color: #fff; border-color: var(--accent); }
  .notice { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; font-size: 13.5px; line-height: 1.5; margin-bottom: 16px; }
  .upload-box { background: #fff; border: 2px dashed var(--border); border-radius: 12px; padding: 20px; text-align: center; margin-bottom: 14px; }
  .primary-btn { width: 100%; padding: 13px; background: var(--accent); color: #fff; border: none; border-radius: 10px; font-size: 16px; font-weight: 600; cursor: pointer; }
  .primary-btn:hover { background: var(--accent-dark); }
  .primary-btn:disabled { opacity: 0.6; cursor: not-allowed; }
  .section { background: #fff; border: 1px solid var(--border); border-radius: 12px; padding: 16px 18px; margin-top: 14px; }
  .section h3 { margin: 0 0 10px; font-size: 16px; }
  ul { margin: 0; padding-left: 20px; line-height: 1.6; }
  li { margin-bottom: 6px; }
  .pdf-btn { display: inline-block; margin-top: 16px; padding: 11px 18px; background: var(--text); color: #fff; border: none; border-radius: 9px; font-size: 14px; font-weight: 600; cursor: pointer; text-decoration: none; }
  .status { margin-top: 10px; font-size: 13.5px; color: var(--accent-dark); font-weight: 500; }
</style>
</head>
<body>
<div class="container">
  <h1>CareAudit</h1>
  <p class="subtitle">Hospital Bill & Insurance Claim Helper for Everyday Families</p>

  <div class="bar">
    <button id="btn-en" class="lang-btn active" onclick="setLang('en')">English</button>
    <button id="btn-hi" class="lang-btn" onclick="setLang('hi')">हिंदी (Hindi)</button>
  </div>

  <div id="disclaimer" class="notice"></div>

  <div class="upload-box">
    <input type="file" id="billFile" accept=".pdf,.png,.jpg,.jpeg" />
  </div>

  <button id="checkBtn" class="primary-btn" onclick="checkBill()">Check Bill / बिल की जाँच करें</button>
  <div id="statusMsg" class="status"></div>
  <div id="results"></div>
</div>

<script>
let currentLang = 'en';
let latestReport = null;
let latestPdfToken = null;
const isCloud = __IS_CLOUD__;

const disclaimers = {
  en: "<strong>Helper & Guidance Only:</strong> CareAudit is an informational tool to help you spot potential billing errors and prepare questions. AI can make mistakes—always verify figures with your hospital billing desk, doctor, or insurance provider before taking action.",
  hi: "<strong>केवल सहायता और मार्गदर्शन के लिए:</strong> CareAudit एक जानकारी देने वाला टूल है जो बिल की संभावित गलतियों को समझने में मदद करता है। AI से गलती हो सकती है—कोई भी कदम उठाने से पहले अस्पताल के बिलिंग डेस्क, डॉक्टर या बीमा कंपनी से पुष्टि जरूर करें।"
};

function setLang(lang) {
  currentLang = lang;
  document.getElementById('btn-en').classList.toggle('active', lang === 'en');
  document.getElementById('btn-hi').classList.toggle('active', lang === 'hi');
  document.getElementById('disclaimer').innerHTML = disclaimers[lang];
  if (latestReport) renderReport();
}

function renderList(items, emptyMsg) {
  if (!items || items.length === 0) return `<li><em>${emptyMsg}</em></li>`;
  return items.map(i => `<li>${currentLang === 'hi' ? i.hi : i.en}</li>`).join('');
}

function renderReport() {
  const r = latestReport;
  const labels = currentLang === 'hi' ? {
    red: '🔴 लाल संकेत (संभावित अतिरिक्त शुल्क / गलतियाँ)',
    yellow: '🟡 पीले संकेत (बीमा क्लेम में जोखिम वाले शब्द)',
    green: '🟢 सामान्य मदें (जो सही लग रही हैं)',
    q: '💬 बिलिंग डेस्क या बीमा कंपनी से पूछने के लिए सवाल',
    empty: 'कोई मद नहीं मिली।',
    pdf: 'पीडीएफ रिपोर्ट डाउनलोड करें (Download PDF Report)'
  } : {
    red: '🔴 Red Flags (Potential Overcharges & Traps)',
    yellow: '🟡 Yellow Flags (Insurance Claim Risks)',
    green: '🟢 Green Notes (Looks Normal)',
    q: '💬 Questions to Ask the Billing Desk or Insurer',
    empty: 'No items detected.',
    pdf: 'Download PDF Report / पीडीएफ रिपोर्ट डाउनलोड करें'
  };

  let pdfAction = '';
  if (latestPdfToken) {
    if (isCloud) {
      pdfAction = `<a class="pdf-btn" href="/download/${latestPdfToken}" download="CareAudit_Report.pdf">${labels.pdf}</a>`;
    } else {
      pdfAction = `<button class="pdf-btn" onclick="saveDesktopPdf()">${labels.pdf}</button>`;
    }
  }

  document.getElementById('results').innerHTML = `
    <div class="section"><h3>${labels.red}</h3><ul>${renderList(r.red_flags, labels.empty)}</ul></div>
    <div class="section"><h3>${labels.yellow}</h3><ul>${renderList(r.yellow_flags, labels.empty)}</ul></div>
    <div class="section"><h3>${labels.green}</h3><ul>${renderList(r.green_notes, labels.empty)}</ul></div>
    <div class="section"><h3>${labels.q}</h3><ul>${renderList(r.questions_to_ask, labels.empty)}</ul></div>
    ${pdfAction}
    <div id="pdfStatus" class="status"></div>
  `;
}

async function checkBill() {
  const fileInput = document.getElementById('billFile');
  const status = document.getElementById('statusMsg');
  const btn = document.getElementById('checkBtn');

  if (!fileInput.files.length) {
    status.textContent = "Please upload a hospital bill PDF or photo first.";
    return;
  }

  btn.disabled = true;
  status.textContent = "Analyzing document... please wait a few seconds.";
  document.getElementById('results').innerHTML = "";

  const formData = new FormData();
  formData.append("file", fileInput.files[0]);

  try {
    const res = await fetch("/analyze", { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok) {
      status.textContent = data.error || "Error analyzing document.";
    } else {
      status.textContent = "";
      latestReport = data.report;
      latestPdfToken = data.pdf_token;
      renderReport();
    }
  } catch (err) {
    status.textContent = "Network or server error: " + err.message;
  } finally {
    btn.disabled = false;
  }
}

async function saveDesktopPdf() {
  const res = await fetch(`/save-desktop/${latestPdfToken}`, { method: "POST" });
  const data = await res.json();
  document.getElementById('pdfStatus').textContent = data.message;
}

setLang('en');
</script>
</body>
</html>
"""

PDF_REGISTRY: dict[str, str] = {}


@app.get("/", response_class=HTMLResponse)
async def home():
    return HTML_PAGE.replace("__IS_CLOUD__", "true" if IS_CLOUD else "false")


@app.post("/analyze")
async def analyze(file: UploadFile = File(...)):
    if not os.getenv("GEMINI_API_KEY"):
        return JSONResponse(status_code=500, content={"error": "Missing GEMINI_API_KEY in environment."})

    suffix = os.path.splitext(file.filename or "upload.pdf")[1] or ".pdf"
    tmp_upload = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    tmp_upload.write(await file.read())
    tmp_upload.close()

    prompt = (
        "You are CareAudit, a helpful assistant for Indian families reviewing hospital bills and discharge summaries. "
        "Examine the uploaded document (PDF or photo) and group your findings into four categories:\n"
        "1. red_flags: Duplicate line items, basic consumables billed separately (gloves, masks, cotton, syringes under IRDAI guidelines), or inflated charges.\n"
        "2. yellow_flags: Confusing or casual wording in discharge summaries (such as unverified mentions of old mild acidity or BP) that insurers might use to reject claims.\n"
        "3. green_notes: Standard room rent, doctor consultation, or valid medicine charges that look normal.\n"
        "4. questions_to_ask: Short, polite, practical questions the family can ask the hospital billing desk or TPA to clarify any red or yellow flags.\n"
        "Provide every point in both clear, simple English (en) and simple Hindi (hi)."
    )

    try:
        uploaded_doc = client.files.upload(file=tmp_upload.name)
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=[uploaded_doc, prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=AuditReport,
                temperature=0.2,
            ),
        )
        client.files.delete(name=uploaded_doc.name)

        report = AuditReport.model_validate_json(response.text)
        pdf_path = build_pdf_report(report)
        token = os.path.basename(pdf_path)
        PDF_REGISTRY[token] = pdf_path

        return {"report": report.model_dump(), "pdf_token": token}
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": f"Analysis failed: {e}"})
    finally:
        if os.path.exists(tmp_upload.name):
            os.remove(tmp_upload.name)


@app.get("/download/{token}")
async def download_pdf(token: str):
    pdf_path = PDF_REGISTRY.get(token)
    if not pdf_path or not os.path.exists(pdf_path):
        return JSONResponse(status_code=404, content={"error": "Report not found."})
    return FileResponse(pdf_path, media_type="application/pdf", filename="CareAudit_Report.pdf")


@app.post("/save-desktop/{token}")
async def save_desktop(token: str):
    pdf_path = PDF_REGISTRY.get(token)
    if not pdf_path or not os.path.exists(pdf_path):
        return {"message": "Report not found."}

    default_dir = os.path.join(os.path.expanduser("~"), "Downloads")
    if not os.path.isdir(default_dir):
        default_dir = os.path.expanduser("~")

    try:
        import webview
        if webview.windows:
            save_target = webview.windows[0].create_file_dialog(
                webview.SAVE_DIALOG,
                directory=default_dir,
                save_filename="CareAudit_Report.pdf",
                file_types=("PDF Documents (*.pdf)",),
            )
            if not save_target:
                return {"message": "Save cancelled."}
            dest_path = save_target[0] if isinstance(save_target, (list, tuple)) else save_target
            if not dest_path.lower().endswith(".pdf"):
                dest_path += ".pdf"
            shutil.copyfile(pdf_path, dest_path)
            return {"message": f"Saved PDF Report to: {dest_path}"}
    except Exception:
        pass

    fallback = os.path.join(default_dir, "CareAudit_Report.pdf")
    shutil.copyfile(pdf_path, fallback)
    return {"message": f"Saved PDF Report to: {fallback}"}


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


if __name__ == "__main__":
    if IS_CLOUD:
        uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
    else:
        import webview
        port = find_free_port()
        server_thread = threading.Thread(
            target=lambda: uvicorn.run(app, host="127.0.0.1", port=port, log_level="error"),
            daemon=True,
        )
        server_thread.start()
        time.sleep(1.0)
        webview.create_window(
            title="CareAudit — Hospital Bill & Insurance Claim Helper",
            url=f"http://127.0.0.1:{port}",
            width=920,
            height=800,
            min_size=(700, 580),
        )
        webview.start()