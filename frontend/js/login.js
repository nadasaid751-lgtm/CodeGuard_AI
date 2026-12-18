if (session.token) location.href = "dashboard.html";

const { t, getLang, getTheme, toggleTheme, toggleLang } = window.cgI18n;
const tabs = document.querySelectorAll(".switch button");
const authSwitch = document.getElementById("auth-switch");
const forms = {
  login: document.getElementById("login-form"),
  register: document.getElementById("register-form"),
  verify: document.getElementById("verify-panel"),
};
const errorBox = document.getElementById("auth-error");
const okBox = document.getElementById("auth-ok");
const verEmailInput = document.getElementById("ver_email");
const verOtpInput = document.getElementById("ver_otp");
const resendBtn = document.getElementById("btn-ver-resend");
const backBtn = document.getElementById("btn-ver-back");
let activeForm = "login";

function clearMessages() {
  errorBox.hidden = true;
  okBox.hidden = true;
}

function showError(msg) {
  okBox.hidden = true;
  errorBox.textContent = msg;
  errorBox.hidden = false;
}

function showOk(msg) {
  errorBox.hidden = true;
  okBox.textContent = msg;
  okBox.hidden = false;
}

function applyAuthTexts() {
  const isDark = getTheme() === "dark";
  document.title = t("auth_page_title");
  document.getElementById("hero-title").textContent = t("auth_hero_title");
  document.getElementById("hero-desc").textContent = t("auth_hero_desc");
  document.getElementById("snippet-note").textContent = t("auth_snippet_note");
  document.getElementById("tab-btn-login").textContent = t("auth_tab_login");
  document.getElementById("tab-btn-register").textContent = t("auth_tab_register");
  document.getElementById("lbl-login-id").textContent = t("auth_user_or_email");
  document.getElementById("lbl-login-pw").textContent = t("auth_password");
  document.getElementById("btn-login-submit").textContent = t("auth_tab_login");
  document.getElementById("lbl-reg-user").textContent = t("account_username");
  document.getElementById("hint-reg-user").textContent = t("auth_user_hint");
  document.getElementById("lbl-reg-email").textContent = t("account_email");
  document.getElementById("lbl-reg-pw").textContent = t("auth_password");
  document.getElementById("hint-reg-pw").textContent = t("auth_pw_hint");
  document.getElementById("lbl-reg-pw2").textContent = t("auth_confirm_pw");
  document.getElementById("btn-reg-submit").textContent = t("auth_tab_register");
  document.getElementById("lbl-ver-email").textContent = t("verify_email_label");
  document.getElementById("lbl-ver-otp").textContent = t("verify_otp_label");
  verOtpInput.placeholder = t("verify_otp_placeholder");
  document.getElementById("btn-ver-submit").textContent = t("verify_btn");
  resendBtn.textContent = t("verify_resend_btn");
  backBtn.textContent = t("verify_back_btn");
  document.getElementById("auth-theme-btn").textContent = isDark ? t("theme_to_light") : t("theme_to_dark");
  document.getElementById("auth-lang-btn").textContent = t("lang_btn");

  if (activeForm === "login") {
    document.getElementById("auth-title").textContent = t("auth_welcome_title");
    document.getElementById("auth-sub").textContent = t("auth_welcome_sub");
  } else if (activeForm === "register") {
    document.getElementById("auth-title").textContent = t("auth_register_title");
    document.getElementById("auth-sub").textContent = t("auth_register_sub");
  } else {
    document.getElementById("auth-title").textContent = t("verify_title");
    document.getElementById("auth-sub").textContent = t("verify_sub");
  }
  bindPasswordToggles(document);
}

function showForm(name, { keepMessages = false } = {}) {
  activeForm = name;
  authSwitch.hidden = name === "verify";
  tabs.forEach(tbtn => tbtn.setAttribute("aria-selected", tbtn.dataset.form === name));
  Object.entries(forms).forEach(([k, f]) => { f.hidden = k !== name; });
  if (!keepMessages) clearMessages();
  applyAuthTexts();
}

tabs.forEach(tbtn => tbtn.onclick = () => showForm(tbtn.dataset.form));
backBtn.onclick = () => showForm("login");
document.getElementById("auth-theme-btn").onclick = () => { toggleTheme(); applyAuthTexts(); };
document.getElementById("auth-lang-btn").onclick = () => toggleLang();

window.addEventListener("codeguard:lang", applyAuthTexts);
window.addEventListener("codeguard:theme", applyAuthTexts);

forms.login.onsubmit = async (e) => {
  e.preventDefault();
  const btn = forms.login.querySelector("button[type=submit]");
  btn.disabled = true;
  clearMessages();
  try {
    const res = await api("/auth/login", {
      method: "POST",
      auth: false,
      body: { identifier: login_id.value, password: login_pw.value },
    });
    session.save(res);
    location.href = "dashboard.html";
  } catch (err) {
    btn.disabled = false;
    if (err.status === 403 && err.data && err.data.code === "EMAIL_NOT_VERIFIED") {
      verEmailInput.value = err.data.email || (login_id.value.includes("@") ? login_id.value.trim() : "");
      showForm("verify", { keepMessages: true });
      showError(err.message);
      return;
    }
    showError(err.message);
  }
};

forms.register.onsubmit = async (e) => {
  e.preventDefault();
  if (reg_pw.value !== reg_pw2.value) {
    showError(t("auth_pw_mismatch"));
    return;
  }
  const btn = forms.register.querySelector("button[type=submit]");
  btn.disabled = true;
  clearMessages();
  try {
    const res = await api("/auth/register", {
      method: "POST",
      auth: false,
      body: {
        username: reg_user.value,
        email: reg_email.value,
        password: reg_pw.value,
        language: getLang(),
      },
    });
    if (res.token) {
      session.save(res);
      location.href = "dashboard.html";
      return;
    }
    verEmailInput.value = (res.user && res.user.email) || reg_email.value.trim();
    verOtpInput.value = "";
    showForm("verify", { keepMessages: true });
    showOk(t("account_created_verify_msg"));
    forms.register.reset();
  } catch (err) {
    showError(err.message);
  } finally {
    btn.disabled = false;
  }
};

document.getElementById("verify-form").onsubmit = async (e) => {
  e.preventDefault();
  const btn = document.getElementById("btn-ver-submit");
  btn.disabled = true;
  clearMessages();
  try {
    const res = await api("/auth/verify-email", {
      method: "POST",
      auth: false,
      body: { email: verEmailInput.value.trim(), otp: verOtpInput.value.trim() },
    });
    if (res.user && res.user.email) login_id.value = res.user.email;
    showForm("login", { keepMessages: true });
    showOk(t("verify_success_msg"));
  } catch (err) {
    showError(err.message);
  } finally {
    btn.disabled = false;
  }
};

resendBtn.onclick = async () => {
  const ident = verEmailInput.value.trim();
  if (!ident) {
    showError(t("verify_need_email"));
    return;
  }
  resendBtn.disabled = true;
  clearMessages();
  try {
    await api("/auth/resend-verification", {
      method: "POST",
      auth: false,
      body: { identifier: ident, language: getLang() },
    });
    showOk(t("verify_resend_ok"));
  } catch (err) {
    showError(err.message);
  } finally {
    resendBtn.disabled = false;
  }
};

async function handleUrlTokenVerification() {
  const params = new URLSearchParams(location.search);
  const token = params.get("verify_token");
  if (!token) return;
  history.replaceState(null, "", location.pathname + location.hash);
  showForm("login", { keepMessages: true });
  showOk(t("verify_checking_msg"));
  try {
    const res = await api("/auth/verify-email", {
      method: "POST",
      auth: false,
      body: { token },
    });
    if (res.user && res.user.email) login_id.value = res.user.email;
    showForm("login", { keepMessages: true });
    showOk(t("verify_success_msg"));
  } catch (err) {
    showForm("verify", { keepMessages: true });
    showError(err.message);
  }
}

if (location.hash === "#register") activeForm = "register";
showForm(activeForm);
handleUrlTokenVerification();
