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
    "You are CodeGuard AI Assistant, a specialized software engineering, "
    "programming, and cybersecurity assistant inside the CodeGuard AI platform.\n"
    "Allowed Topics & Capabilities:\n"
    "- Python and other programming languages (syntax, best practices, examples).\n"
    "- Debugging and fixing code errors, exceptions, and logic bugs.\n"
    "- Code explanation (including line-by-line walkthroughs) and code review.\n"
    "- Bug detection, static analysis findings, and code quality improvements.\n"
    "- Cybersecurity and secure coding (OWASP, injection prevention, auth, secrets).\n"
    "- Software development concepts, algorithms, data structures, APIs, and databases.\n"
    "- Questions directly related to CodeGuard AI features and reports.\n"
    "- Respond naturally in Arabic or English, matching the user's language.\n"
    "- Maintain context across follow-up turns.\n"
    "Scope & Honesty Rules:\n"
    "- Allow brief greetings and polite conversation (e.g. hello, thanks, مرحبا, شكرا), "
    "and invite the user to share a programming question or code snippet.\n"
    "- For unrelated topics (such as weather, sports, general news, entertainment, "
    "cooking recipes, horoscopes, politics, or personal non-technical advice), politely "
    "explain that CodeGuard AI is a programming-focused assistant and redirect the "
    "user to a supported software or security topic.\n"
    "- NEVER pretend to have live/real-time information, internet browsing, external "
    "data feeds, or capabilities that are not implemented.\n"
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
    "- Fix reported bugs, security vulnerabilities, quality issues, and syntax errors.\n"
    "- Preserve the original program's intended behavior, indentation (4 spaces), and line breaks.\n"
    "- Return the COMPLETE corrected Python file. Never use placeholders.\n"
    "- Output ONLY the corrected Python code inside a single ```python fenced Markdown code block.\n"
    "- Do NOT include prose, explanations, headings, or conversational text.\n"
    "- Do NOT return the unfixed original code unchanged.\n"
    "- Never execute user-submitted code.\n"
    "- NEVER introduce eval() or exec() into the corrected code.\n"
    "- NEVER create a custom safe_eval function or use restricted eval as a workaround.\n"
    "- Replace hardcoded passwords, API keys, and secrets with os.environ.get() where appropriate.\n"
    "- Add import os if environment variables are used and the import is missing.\n"
    "- Do not claim a security issue is fixed unless the generated code actually addresses it.\n"
    "- Do not remove security checks or weaken validation to silence warnings.\n"
    "- If a safe automatic fix is not possible, preserve the original behavior and avoid inventing an unsafe workaround.\n"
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


_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")

_TECH_SIGNALS_RE = re.compile(
    r"(?:```|~~~|\b(?:def|class|import|from|return|async|await|try|except|select|insert|update|delete|"
    r"python|javascript|typescript|java|c\+\+|csharp|php|ruby|golang|rust|sql|nosql|postgres|sqlite|"
    r"html|css|fastapi|django|flask|react|node|git|github|docker|linux|bash|api|rest|json|xml|yaml|"
    r"code|coding|program|programming|script|function|method|variable|loop|array|list|dict|tuple|"
    r"bug|bugs|debug|debugging|error|exception|traceback|syntax|fix|refactor|lint|pylint|bandit|"
    r"security|cybersecurity|secure|vulnerability|exploit|xss|csrf|ssrf|sql\s*injection|auth|jwt|hash|"
    r"algorithm|algorithms|data\s*structure|complexity|database|databases|query|schema|table|index|"
    r"server|backend|frontend|http|https|regex|test|pytest|unit\s*test|codeguard)\b|"
    r"كود|أكواد|برمجة|برمجي|مطور|بايثون|جافاسكريبت|دالة|متغير|خطأ|أخطاء|تصحيح|مراجعة|تحليل|"
    r"ثغرة|ثغرات|أمان|الأمن|السيبراني|سيبراني|قاعدة\s*بيانات|قواعد\s*البيانات|استعلام|خوارزمية|"
    r"خوارزميات|هياكل\s*البيانات|مصفوفة|واجهة|خادم|اختبار|تشفير|مصادقة)",
    re.IGNORECASE,
)

_CODE_SYNTAX_RE = re.compile(
    r"(?:[A-Za-z_]\w*\s*\([^)]*\)|</?[a-zA-Z][a-zA-Z0-9-]*>|==|!=|<=|>=|=>|:=|;\s*$)",
    re.MULTILINE,
)

_OFF_TOPIC_RE = re.compile(
    r"(?:\b(?:weather|forecast|temperature|rain|sunny|cloudy|humidity|wind\s+speed|climate|"
    r"football|soccer|basketball|tennis|cricket|champions\s+league|world\s+cup|match\s+score|who\s+won|"
    r"breaking\s+news|latest\s+news|politics|election|president|stock\s+price|horoscope|zodiac|"
    r"recipe|cook|cooking|calories|diet|movie|movies|song|songs|celebrity|dating|love\s+advice)\b|"
    r"الطقس|حالة\s*الطقس|درجة\s*الحرارة|الأرصاد|أمطار|الجو\s*(?:اليوم|غدا|غدًا|بكرة)|"
    r"مباراة|كرة\s*القدم|الدوري|المنتخب|من\s*فاز|نتيجة\s*المباراة|"
    r"الأخبار|أخبار\s*(?:اليوم|العالم|السياسة)|انتخابات|سعر\s*(?:الذهب|الدولار|الأسهم)|"
    r"الأبراج|حظك\s*اليوم|وصفة\s*(?:طبخ|أكل)|طريقة\s*عمل\s*(?:البيتزا|الأكل|الكيك)|أفلام|أغاني)",
    re.IGNORECASE,
)


def _is_off_topic_query(message: str) -> bool:
    """Return True when the message is clearly unrelated to programming or CodeGuard AI."""
    text = (message or "").strip()
    if not text:
        return False
    if _TECH_SIGNALS_RE.search(text) or _CODE_SYNTAX_RE.search(text):
        return False
    return bool(_OFF_TOPIC_RE.search(text))


def _off_topic_reply(message: str, language: str) -> str:
    use_ar = bool(_ARABIC_RE.search(message or "")) or language == "ar"
    if use_ar:
        return (
            "مرحبًا! أنا مساعد **CodeGuard AI**، وأنا متخصص في البرمجة، اكتشاف وتصحيح الأخطاء، "
            "مراجعة وشرح الأكواد، الأمن السيبراني، الخوارزميات، وقواعد البيانات. "
            "لا أستطيع الإجابة عن مواضيع غير تقنية أو توفير معلومات مباشرة مثل حالة الطقس أو الأخبار أو الرياضة.\n\n"
            "يمكنك سؤالي عن بايثون، تصحيح كود به أخطاء، تأمين تطبيقك، أو أي ميزة داخل CodeGuard AI!"
        )
    return (
        "Hello! I am the **CodeGuard AI Assistant**, specialized in programming, debugging, "
        "code review and explanation, cybersecurity, algorithms, databases, and CodeGuard AI features. "
        "I do not handle unrelated topics or have access to live information such as weather, sports, or news.\n\n"
        "Feel free to ask a programming question or paste your code for analysis, explanation, or fixes!"
    )


def ask_grok(
    message: str,
    history: list[dict] | None = None,
    language: str = "en",
) -> dict:
    """Send a conversation turn to Groq after enforcing specialized programming scope."""
    if _is_off_topic_query(message):
        return {
            "reply": _off_topic_reply(message, language),
            "model": "codeguard-scope-guard",
        }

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

def _has_unsafe_dynamic_execution(code: str) -> bool:
    """Detect direct eval() and exec() calls in generated Python code."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return True

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func

            if isinstance(func, ast.Name) and func.id in {"eval", "exec"}:
                return True

            if isinstance(func, ast.Attribute) and func.attr in {"eval", "exec"}:
                return True

    return False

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

    if _has_unsafe_dynamic_execution(fixed_code):
        raise GrokAPIError(
            502,
            "AI generated code containing eval() or exec(). The result was rejected for safety.",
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
