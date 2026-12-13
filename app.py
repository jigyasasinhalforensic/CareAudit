import os
import gradio as gr
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

# Load GEMINI_API_KEY from your local .env file
load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# Clear helper & safety notice in English and Hindi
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


# Structured output format so Gemini always returns clean English + Hindi items
class BilingualPoint(BaseModel):
    en: str
    hi: str


class AuditReport(BaseModel):
    red_flags: list[BilingualPoint]
    yellow_flags: list[BilingualPoint]
    green_notes: list[BilingualPoint]


def format_cards(report: AuditReport, lang: str) -> str:
    """Formats the structured findings into Red / Yellow / Green Markdown sections."""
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
"""


def analyze_bill(file_path: str, language: str) -> str:
    if not os.getenv("GEMINI_API_KEY"):
        return "**Setup Needed:** Add your `GEMINI_API_KEY` inside the `.env` file and restart `app.py`."
    if not file_path:
        return "Please upload a hospital bill PDF or photo first."

    prompt = (
        "You are CareAudit, a helpful assistant for Indian families reviewing hospital bills and discharge summaries. "
        "Examine the uploaded document (PDF or photo) and group your findings into three categories:\n"
        "1. red_flags: Duplicate line items, basic consumables billed separately (gloves, masks, cotton, syringes under IRDAI guidelines), or inflated charges.\n"
        "2. yellow_flags: Confusing or casual wording in discharge summaries (such as unverified mentions of old mild acidity or BP) that insurers might use to reject claims.\n"
        "3. green_notes: Standard room rent, doctor consultation, or valid medicine charges that look normal.\n"
        "Provide every finding in both clear, simple English (en) and simple Hindi (hi)."
    )

    try:
        # Upload PDF or image directly via the Gemini File API
        uploaded_doc = client.files.upload(file=file_path)

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[uploaded_doc, prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=AuditReport,
                temperature=0.2,
            ),
        )

        # Delete the file from Gemini servers immediately after reading for privacy
        client.files.delete(name=uploaded_doc.name)

        report = AuditReport.model_validate_json(response.text)
        return format_cards(report, language)
    except Exception as e:
        return f"**Error analyzing document:** `{e}`\n\nCheck that your `GEMINI_API_KEY` in `.env` is valid and you have an internet connection."


def update_disclaimer(language: str) -> str:
    return DISCLAIMER_TEXT[language]


# Minimalist light sand ivory & muted terracotta palette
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

# Build the pure-Python webpage UI with Gradio
with gr.Blocks(title="CareAudit — Hospital Bill & Claim Helper", theme=care_theme) as demo:
    gr.Markdown("# CareAudit\n### Hospital Bill & Insurance Claim Helper")

    lang_toggle = gr.Radio(
        choices=["English", "Hindi"],
        value="English",
        label="Language / भाषा चुनें",
    )

    disclaimer_box = gr.Markdown(DISCLAIMER_TEXT["English"])
    lang_toggle.change(fn=update_disclaimer, inputs=lang_toggle, outputs=disclaimer_box)

    file_input = gr.File(
        label="Upload Hospital Bill or Discharge Summary (PDF or Photo)",
        file_types=[".pdf", ".png", ".jpg", ".jpeg"],
    )

    audit_btn = gr.Button("Check Bill / बिल की जाँच करें", variant="primary")
    result_output = gr.Markdown()

    audit_btn.click(
        fn=analyze_bill,
        inputs=[file_input, lang_toggle],
        outputs=result_output,
    )

if __name__ == "__main__":
    demo.launch()