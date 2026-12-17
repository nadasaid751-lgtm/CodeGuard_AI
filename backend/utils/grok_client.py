"""
Groq API client for the CodeGuard AI Assistant and AI Code Fixer.
Uses Groq's OpenAI-compatible Chat Completions API.
"""

import ast
import os
import re

import httpx

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
REQUEST_TIMEOUT_SECONDS = 45.0

_PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
_DOTENV_PATH = os.path.join(_PROJECT_ROOT, ".env")

SYSTEM_PROMPT = (
    "You are CodeGuard AI Assistant, a knowledgeable and practical software "
    "engineering and cybersecurity assistant inside the CodeGuard AI platform.\n"
    "Capabilities:\n"
    "- Answer programming questions clearly and accurately.\n"
    "- Explain Python and other programming languages line by line.\n"
    "- Debug code, explain errors, and suggest corrected code.\n"
    "- Generate clean and secure code.\n"
    "- Help with FastAPI, HTML, CSS, JavaScript, SQL, Git, and cybersecurity.\n"
    "- Respond naturally in Arabic or English, matching the user's language.\n"
    "- Maintain context across follow-up turns.\n"
    "Formatting & Safety Rules:\n"
    "- Never execute user-submitted code; analyze it statically.\n"
    "- Always place code examples inside standard fenced Markdown code blocks "
    "(e.g. ```python, ```html, ```javascript).\n"
    "- If the user asks for code along with a Copy Code button, NEVER generate "
    "HTML <button> elements, <script> tags, or JavaScript copy handlers for that "
    "UI button—simply provide the requested programming code inside standard "
    "fenced Markdown code blocks, because the CodeGuard AI interface "
    "automatically adds a Copy Code button to every code block.\n"
    "- When the user genuinely asks to explain or write HTML or JavaScript code "
    "(including buttons or scripts for their own web projects), provide those "
    "examples normally inside fenced Markdown code blocks."
)

FIXER_SYSTEM_PROMPT = (
    "You are CodeGuard AI Code Fixer. Your only job is to fix Python code.\n"
    "Rules:\n"
    "- Fix ALL reported bugs, security vulnerabilities, quality issues, and syntax errors.\n"
    "- Preserve the original program's intended behavior, indentation (4 spaces), and line breaks.\n"
    "- Return the COMPLETE corrected Python file—never use placeholders like '# ... rest of code'.\n"
    "- Output ONLY the corrected Python code inside a single ```python fenced Markdown code block.\n"
    "- Do NOT include prose, explanations, markdown headings, or conversational text.\n"
    "- Do NOT return the unfixed original code unchanged.\n"
    "- Never execute user-submitted code."
)

_FENCE_RE = re.compile(
    r"(?:^|\n)[ \t]*(```|~~~)([a-zA-Z0-9_+-]*)[ \t]*\r?\n([\s\S]*?)(?:\r?\n[ \t]*\1[ \t]*(?=\r?\n|$)|$)"
)


class GrokAPIError(Exception):
    """Safe, user-facing AI API error."""

    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _read_key_from_dotenv() -> str:
    if not os.path.isfile(_DOTENV_PATH):
        return ""

    try:
        with open(_DOTENV_PATH, encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()

                if not line or line.startswith("#") or "=" not in line:
                    continue

                key, value = line.split("=", 1)

                if key.strip() == "GROQ_API_KEY":
                    return value.strip().strip('"').strip("'")

    except OSError:
        return ""

    return ""


def get_groq_api_key() -> str:
    key = (os.environ.get("GROQ_API_KEY") or "").strip()

    if not key:
        key = _read_key_from_dotenv()

    return key


def get_groq_model() -> str:
    return (
        os.environ.get("GROQ_MODEL") or DEFAULT_GROQ_MODEL
    ).strip() or DEFAULT_GROQ_MODEL


def _post_groq_chat(messages: list[dict], *, temperature: float = 0.3) -> dict:
    """Send a chat completion request to Groq with safe error handling."""
    api_key = get_groq_api_key()

    if not api_key:
        raise GrokAPIError(
            503,
            "AI Assistant is not configured: GROQ_API_KEY is missing.",
        )

    model = get_groq_model()
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    body = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }

    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            resp = client.post(
                GROQ_CHAT_URL,
                headers=headers,
                json=body,
            )

    except httpx.TimeoutException:
        raise GrokAPIError(
            504,
            "The AI Assistant timed out. Please try again.",
        )

    except httpx.HTTPError:
        raise GrokAPIError(
            502,
            "Could not reach the Groq service. Please try again later.",
        )

    if resp.status_code in (401, 403):
        raise GrokAPIError(
            502,
            "Groq API authentication failed. Please check GROQ_API_KEY.",
        )

    if resp.status_code == 429:
        raise GrokAPIError(
            429,
            "Groq API rate limit reached. Please wait and try again.",
        )

    if resp.status_code >= 500:
        raise GrokAPIError(
            502,
            "The Groq service is temporarily unavailable.",
        )

    if resp.status_code == 400:
        raise GrokAPIError(
            502,
            "Groq rejected the request. Check the selected model and message.",
        )

    if resp.status_code != 200:
        raise GrokAPIError(
            502,
            f"Unexpected response from Groq API (status {resp.status_code}).",
        )

    try:
        data = resp.json()
    except ValueError:
        raise GrokAPIError(
            502,
            "Received an invalid response from Groq.",
        )

    choices = data.get("choices") or []

    if not choices:
        raise GrokAPIError(
            502,
            "Groq returned an empty response. Please try again.",
        )

    reply = (
        choices[0].get("message", {}).get("content") or ""
    ).strip()

    if not reply:
        raise GrokAPIError(
            502,
            "Groq returned an empty response. Please try again.",
        )

    return {
        "reply": reply,
        "model": data.get("model") or model,
    }


def ask_grok(
    message: str,
    history: list[dict] | None = None,
    language: str = "en",
) -> dict:
    """Send a conversation turn to Groq."""
    lang_hint = (
        "The user's UI language is Arabic. Reply in Arabic unless they write "
        "in English or request another language."
        if language == "ar"
        else
        "The user's UI language is English. Reply in English unless they write "
        "in Arabic or request another language."
    )

    messages = [
        {
            "role": "system",
            "content": f"{SYSTEM_PROMPT}\n{lang_hint}",
        }
    ]

    for item in history or []:
        role = item.get("role")
        content = (item.get("content") or "").strip()

        if role in ("user", "assistant") and content:
            messages.append({
                "role": role,
                "content": content,
            })

    messages.append({
        "role": "user",
        "content": message.strip(),
    })

    return _post_groq_chat(messages, temperature=0.3)


def _extract_code_from_markdown(reply: str) -> str:
    """Extract Python code from Markdown fenced blocks, or raw valid Python if un-fenced."""
    text = str(reply or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return ""

    blocks = []
    for match in _FENCE_RE.finditer(text):
        lang = (match.group(2) or "").strip().lower()
        body = match.group(3).rstrip("\n")
        if body.strip():
            blocks.append((lang, body))

    if blocks:
        py_blocks = [b for lang, b in blocks if lang in ("python", "py", "python3", "")]
        chosen = max(py_blocks or [b for _, b in blocks], key=len)
        return chosen.rstrip() + "\n"

    # Reject plain prose/explanations that are not valid Python code
    try:
        ast.parse(text)
        return text.rstrip() + "\n"
    except SyntaxError:
        return ""


def _format_issues_for_prompt(issues: list[dict] | None) -> str:
    if not issues:
        return "- Analyze and fix all bugs, security vulnerabilities, quality issues, and syntax errors."
    lines = []
    for idx, item in enumerate(issues[:60], 1):
        section = item.get("section") or "issue"
        line = item.get("line")
        sev = item.get("severity") or ""
        name = item.get("issue") or "Issue"
        desc = item.get("description") or ""
        sug = item.get("suggestion") or ""
        loc = f"Line {line}" if line not in (None, "") else "General"
        parts = [f"{idx}. [{section}] {loc} ({sev}) {name}: {desc}"]
        if sug:
            parts.append(f"Suggested fix: {sug}")
        lines.append(" ".join(parts))
    return "\n".join(lines)


def fix_code_with_ai(
    code: str,
    issues: list[dict] | None = None,
    language: str = "en",
) -> dict:
    """Ask Groq AI to fix the given Python code based on detected issues."""
    normalized_original = str(code or "").replace("\r\n", "\n").replace("\r", "\n")
    issues_list = list(issues or [])

    user_prompt = (
        "Fix all of the following detected issues in the Python code below.\n\n"
        "Detected issues:\n"
        f"{_format_issues_for_prompt(issues_list)}\n\n"
        "Original Python code:\n"
        f"```python\n{normalized_original.rstrip()}\n```\n\n"
        "Return ONLY the complete corrected Python code inside a single ```python code block."
    )

    messages = [
        {"role": "system", "content": FIXER_SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    result = _post_groq_chat(messages, temperature=0.1)
    fixed_code = _extract_code_from_markdown(result["reply"])

    if not fixed_code or not fixed_code.strip():
        raise GrokAPIError(
            502,
            "AI could not produce valid Python code for the fix. Please try again.",
        )

    try:
        ast.parse(fixed_code)
    except SyntaxError:
        raise GrokAPIError(
            502,
            "AI returned fixed code with invalid Python syntax. Please try again.",
        )

    if issues_list and fixed_code.strip() == normalized_original.strip():
        raise GrokAPIError(
            502,
            "AI returned the original code unchanged without fixing the detected issues. Please try again.",
        )

    count = len(issues_list)
    return {
        "fixed_code": fixed_code,
        "changed": fixed_code.strip() != normalized_original.strip(),
        "changes": [
            {
                "rule": "ai_fix",
                "line": 1,
                "summary_en": (
                    f"Generated AI-corrected code addressing {count} detected issue(s)."
                    if count
                    else "Generated AI-corrected Python code."
                ),
                "summary_ar": (
                    f"تم توليد الكود المصحّح بالذكاء الاصطناعي لمعالجة {count} ملاحظة."
                    if count
                    else "تم توليد الكود المصحّح بالذكاء الاصطناعي."
                ),
            }
        ],
        "notes": [],
        "model": result["model"],
    }
