if (!requireAuth()) throw new Error("not signed in");
renderNav("assistant");

const { t, getLang } = window.cgI18n;
const messagesEl = document.getElementById("chat-messages");
const formEl = document.getElementById("chat-form");
const inputEl = document.getElementById("chat-input");
const sendBtn = document.getElementById("chat-send-btn");
const newBtn = document.getElementById("chat-new-btn");
const clearBtn = document.getElementById("chat-clear-btn");

const CHAT_STORAGE_KEY = "codeguard_chat_" + ((session.user && session.user.id) || "default");

let messages = [];
let isLoading = false;

function loadChat() {
  try {
    const raw = sessionStorage.getItem(CHAT_STORAGE_KEY);
    const parsed = JSON.parse(raw || "[]");
    if (Array.isArray(parsed)) {
      messages = parsed.filter(m => m && (m.role === "user" || m.role === "assistant") && typeof m.content === "string");
    }
  } catch {
    messages = [];
  }
}

function saveChat() {
  try {
    sessionStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify(messages.slice(-40)));
  } catch {
    // ignore storage quota errors
  }
}

function formatMessageHtml(text) {
  return window.cgMarkdown.renderMarkdown(text, { copyLabel: t("chat_copy") });
}

function scrollToBottom() {
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function renderMessages() {
  clearBtn.disabled = messages.length === 0 && !isLoading;

  if (!messages.length && !isLoading) {
    const prompts = [
      t("chat_prompt_1"),
      t("chat_prompt_2"),
      t("chat_prompt_3"),
      t("chat_prompt_4"),
    ];
    messagesEl.innerHTML = `
      <div class="chat-empty">
        <div class="chat-empty-badge">Groq</div>
        <h2>${esc(t("chat_empty_title"))}</h2>
        <p>${esc(t("chat_empty_sub"))}</p>
        <div class="chat-prompts">
          ${prompts.map(p => `<button type="button" class="chat-prompt-btn">${esc(p)}</button>`).join("")}
        </div>
      </div>`;
    messagesEl.querySelectorAll(".chat-prompt-btn").forEach(btn => {
      btn.onclick = () => {
        inputEl.value = btn.textContent;
        autoResizeInput();
        inputEl.focus();
      };
    });
    return;
  }

  const bubbles = messages.map(m => {
    const isUser = m.role === "user";
    const roleLabel = isUser ? t("chat_you") : t("chat_ai");
    const cls = isUser ? "chat-msg user" : (m.isError ? "chat-msg ai error" : "chat-msg ai");
    const bodyHtml = isUser
      ? `<div class="chat-text">${esc(m.content).replace(/\n/g, "<br>")}</div>`
      : formatMessageHtml(m.content);
    return `
      <div class="${cls}">
        <div class="chat-bubble">
          <div class="chat-role">${esc(roleLabel)}</div>
          ${bodyHtml}
        </div>
      </div>`;
  });

  if (isLoading) {
    bubbles.push(`
      <div class="chat-msg ai">
        <div class="chat-bubble chat-typing" role="status">
          <div class="chat-role">${esc(t("chat_ai"))}</div>
          <div class="typing-row">
            <span class="typing-dots" aria-hidden="true"><i></i><i></i><i></i></span>
            <span>${esc(t("chat_sending"))}</span>
          </div>
        </div>
      </div>`);
  }

  messagesEl.innerHTML = bubbles.join("");

  messagesEl.querySelectorAll(".chat-copy-btn").forEach(btn => {
    btn.onclick = async () => {
      const code = btn.closest(".chat-code-wrap")?.querySelector("code")?.textContent || "";
      let copied = false;
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(code);
          copied = true;
        }
      } catch {
        copied = false;
      }
      if (!copied) {
        const tmp = document.createElement("textarea");
        tmp.value = code;
        tmp.style.position = "fixed";
        tmp.style.opacity = "0";
        document.body.appendChild(tmp);
        tmp.select();
        try {
          copied = document.execCommand("copy");
        } catch {
          copied = false;
        }
        tmp.remove();
      }
      if (copied) {
        btn.textContent = t("chat_copied");
        setTimeout(() => { btn.textContent = t("chat_copy"); }, 1500);
      }
    };
  });

  scrollToBottom();
}

function autoResizeInput() {
  inputEl.style.height = "auto";
  inputEl.style.height = Math.min(inputEl.scrollHeight, 220) + "px";
}

function syncComposerState() {
  sendBtn.disabled = isLoading || !inputEl.value.trim();
  inputEl.disabled = isLoading;
  sendBtn.textContent = isLoading ? t("chat_sending") : t("chat_send");
}

async function sendMessage() {
  const text = inputEl.value.trim();
  if (!text || isLoading) return;

  const history = messages
    .filter(m => !m.isError)
    .slice(-24)
    .map(m => ({ role: m.role, content: m.content }));

  messages.push({ role: "user", content: text });
  saveChat();
  inputEl.value = "";
  autoResizeInput();
  isLoading = true;
  syncComposerState();
  renderMessages();

  try {
    const data = await api("/chat", {
      method: "POST",
      body: { message: text, history, language: getLang() },
    });
    messages.push({ role: "assistant", content: data.reply });
  } catch (err) {
    messages.push({ role: "assistant", content: err.message, isError: true });
  } finally {
    isLoading = false;
    saveChat();
    syncComposerState();
    renderMessages();
    inputEl.focus();
  }
}

function resetConversation() {
  if (isLoading) return;
  messages = [];
  saveChat();
  renderMessages();
  syncComposerState();
  inputEl.focus();
}

function applyAssistantTexts() {
  document.title = t("chat_page_title");
  document.getElementById("chat-title").textContent = t("chat_title");
  document.getElementById("chat-sub").textContent = t("chat_sub");
  newBtn.textContent = t("chat_new");
  clearBtn.textContent = t("chat_clear");
  inputEl.placeholder = t("chat_placeholder");
  document.getElementById("chat-hint").textContent = t("chat_hint");
  syncComposerState();
  renderMessages();
}

inputEl.addEventListener("input", () => {
  autoResizeInput();
  syncComposerState();
});

inputEl.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    sendMessage();
  }
});

formEl.addEventListener("submit", (e) => {
  e.preventDefault();
  sendMessage();
});

newBtn.onclick = resetConversation;
clearBtn.onclick = resetConversation;

window.addEventListener("codeguard:lang", applyAssistantTexts);

loadChat();
applyAssistantTexts();
autoResizeInput();
