import os
import re
import shutil
import socket
import tempfile
import threading
import time
import gradio as gr
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

# Load GEMINI_API_KEY from local .env (on Windows) or Hugging Face Secrets (on cloud)
load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

MODEL_NAME = "gemini-3.5-flash-lite"
IS_CLOUD = bool(os.getenv("SPACE_ID"))  # Automatically True when running on Hugging Face Spaces

DISCLAIMER_TEXT = {
    "English": (
        "**Helper & Guidance Only:** CareAudit is an informational tool to help you spot "
        "potential billing errors and prepare questions. AI can make mistakes—always verify "
        "figures with your hospital billing desk, doctor, or insurance provider before taking action."
    ),
    "Hindi": (
        "**केवल सहायता और मार्गदर्शन के लिए:** CareAudit एक जानकारी देने वाला टूल है जो बिल की "
        "संभावित गलतियों को समझने में मदद करता है। AI से गलती हो सकती है—कोई भी कदम उठाने से पहले "
        "अस्पताल के बिलिंग डेस्क, डॉक्टर या बीमा कंपनी से पुष्टि जरूर करें।"
    ),
}


class BilingualPoint(BaseModel):
    en: str
    hi: str


class AuditReport(BaseModel):
    red_flags: list[BilingualPoint]
    yellow_flags: list[BilingualPoint]
    green_notes: list[BilingualPoint]
    questions_to_ask: list[BilingualPoint]


def format_cards(report: AuditReport | None, lang: str) -> str:
    if report is None:
        return ""

    def render_list(items: list[BilingualPoint], empty_msg: str) -> str:
        if not items:
            return f"- *{empty_msg}*"
        return "\n".join(f"- {item.hi if lang == 'Hindi' else item.en}" for item in items)

    if lang == "Hindi":
        return f"""
### 🔴 लाल संकेत (संभावित अतिरिक्त शुल्क / गलतियाँ)
{render_list(report.red_flags, "कोई बड़ा अतिरिक्त शुल्क नहीं मिला।")}

---

### 🟡 पीले संकेत (बीमा क्लेम में जोखिम वाले शब्द)
{render_list(report.yellow_flags, "डिस्चार्ज सारांश में कोई जोखिम भरा शब्द नहीं दिखा।")}

---

### 🟢 सामान्य मदें (जो सही लग रही हैं)
{render_list(report.green_notes, "कोई सामान्य मद दर्ज नहीं की गई।")}

---

### 💬 बिलिंग डेस्क या बीमा कंपनी से पूछने के लिए सवाल
{render_list(report.questions_to_ask, "अभी कोई विशेष प्रश्न आवश्यक नहीं है।")}
"""
    return f"""
### 🔴 Red Flags (Potential Overcharges & Traps)
{render_list(report.red_flags, "No major overcharges or duplicate items detected.")}

---

### 🟡 Yellow Flags (Insurance Claim Risks)
{render_list(report.yellow_flags, "No risky wording spotted in the summary.")}

---

### 🟢 Green Notes (Looks Normal)
{render_list(report.green_notes, "No standard items listed.")}

---

### 💬 Questions to Ask the Billing Desk or Insurer
{render_list(report.questions_to_ask, "No specific questions needed right now.")}
"""


def build_pdf_report(report: AuditReport | None) -> str | None:
    if report is None:
        return None

    tmp = tempfile.NamedTemporaryFile(
        delete=False, prefix="CareAudit_Report_", suffix=".pdf"
    )
    tmp.close()

    doc = SimpleDocTemplate(
        tmp.name, pagesize=A4, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40
    )
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CareTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=HexColor("#a84d33"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "CareSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=HexColor("#6e6452"),
        spaceAfter=14,
    )
    section_style = ParagraphStyle(
        "CareSection",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=HexColor("#3d372d"),
        spaceBefore=10,
        spaceAfter=6,
    )
    item_style = ParagraphStyle(
        "CareItem",
        parent=styles["Normal"],
        fontSize=10,
        leading=14,
        leftIndent=12,
        spaceAfter=4,
    )
    disclaimer_style = ParagraphStyle(
        "CareDisclaimer",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=12,
        textColor=HexColor("#6e6452"),
        spaceBefore=16,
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


def save_pdf_native(pdf_path: str | None) -> str:
    if not pdf_path or not os.path.exists(pdf_path):
        return "⚠️ Please check a bill first to generate a report."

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
                return "Save cancelled."
            dest_path = save_target[0] if isinstance(save_target, (list, tuple)) else save_target
            if not dest_path.lower().endswith(".pdf"):
                dest_path += ".pdf"
            shutil.copyfile(pdf_path, dest_path)
            return f"✅ **Saved PDF Report to:** `{dest_path}`"
    except Exception:
        pass

    fallback_path = os.path.join(default_dir, "CareAudit_Report.pdf")
    shutil.copyfile(pdf_path, fallback_path)
    return f"✅ **Saved PDF Report to:** `{fallback_path}`"


def analyze_bill(file_path: str, language: str):
    if not os.getenv("GEMINI_API_KEY"):
        return (
            "**Setup Needed:** Add your `GEMINI_API_KEY` in Settings → Secrets (or `.env`) and restart CareAudit.",
            None,
            None,
            gr.update(visible=False),
            gr.update(visible=False, value=None),
            "",
        )
    if not file_path:
        return (
            "Please upload a hospital bill PDF or photo first.",
            None,
            None,
            gr.update(visible=False),
            gr.update(visible=False, value=None),
            "",
        )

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
        uploaded_doc = client.files.upload(file=file_path)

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
        formatted = format_cards(report, language)
        pdf_path = build_pdf_report(report)

        return (
            formatted,
            report,
            pdf_path,
            gr.update(visible=bool(pdf_path) and not IS_CLOUD),
            gr.update(visible=bool(pdf_path) and IS_CLOUD, value=pdf_path),
            "",
        )
    except Exception as e:
        return (
            f"**Error analyzing document:** `{e}`\n\n"
            "Check that your `GEMINI_API_KEY` is valid and you have an internet connection.",
            None,
            None,
            gr.update(visible=False),
            gr.update(visible=False, value=None),
            "",
        )


def switch_language(language: str, stored_report: AuditReport | None):
    return DISCLAIMER_TEXT[language], format_cards(stored_report, language)


care_theme = gr.themes.Soft(
    primary_hue=gr.themes.Color(
        c50="#fdf8f6", c100="#f9ebe6", c200="#f2d5cb", c300="#e6b4a3",
        c400="#d68b72", c500="#c26347", c600="#a84d33", c700="#8c3d27",
        c800="#733322", c900="#5e2c1f", c950="#33140c",
    ),
    neutral_hue=gr.themes.Color(
        c50="#fcfbf9", c100="#f7f4ee", c200="#ede8dd", c300="#dfd7c6",
        c400="#c7bca6", c500="#aba088", c600="#8c816a", c700="#6e6452",
        c800="#544c3e", c900="#3d372d", c950="#211d18",
    ),
)

with gr.Blocks(title="CareAudit", theme=care_theme) as demo:
    report_state = gr.State(value=None)
    pdf_path_state = gr.State(value=None)

    gr.Markdown("# CareAudit\n### Hospital Bill & Insurance Claim Helper for Everyday Families")

    lang_toggle = gr.Radio(
        choices=["English", "Hindi"],
        value="English",
        label="Language / भाषा चुनें",
    )

    disclaimer_box = gr.Markdown(DISCLAIMER_TEXT["English"])

    file_input = gr.File(
        label="Upload Hospital Bill or Discharge Summary (PDF or Photo)",
        file_types=[".pdf", ".png", ".jpg", ".jpeg"],
    )

    audit_btn = gr.Button("Check Bill / बिल की जाँच करें", variant="primary")
    result_output = gr.Markdown()

    # Desktop native save button
    save_pdf_btn = gr.Button(
        "Save PDF Report / पीडीएफ रिपोर्ट सेव करें",
        variant="secondary",
        visible=False,
    )
    # Web/Cloud direct download button (used on Hugging Face Spaces)
    web_download_btn = gr.DownloadButton(
        label="Download PDF Report / पीडीएफ रिपोर्ट डाउनलोड करें",
        visible=False,
    )
    save_status = gr.Markdown()

    audit_btn.click(
        fn=analyze_bill,
        inputs=[file_input, lang_toggle],
        outputs=[result_output, report_state, pdf_path_state, save_pdf_btn, web_download_btn, save_status],
    )

    save_pdf_btn.click(
        fn=save_pdf_native,
        inputs=[pdf_path_state],
        outputs=[save_status],
    )

    lang_toggle.change(
        fn=switch_language,
        inputs=[lang_toggle, report_state],
        outputs=[disclaimer_box, result_output],
    )


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


if __name__ == "__main__":
    if IS_CLOUD:
        demo.launch()
    else:
        import webview
        port = find_free_port()
        server_thread = threading.Thread(
            target=lambda: demo.launch(
                server_name="127.0.0.1",
                server_port=port,
                inbrowser=False,
                quiet=True,
                prevent_thread_lock=True,
            ),
            daemon=True,
        )
        server_thread.start()
        time.sleep(1.5)
        webview.create_window(
            title="CareAudit — Hospital Bill & Insurance Claim Helper",
            url=f"http://127.0.0.1:{port}",
            width=980,
            height=820,
            min_size=(760, 620),
        )
        webview.start()