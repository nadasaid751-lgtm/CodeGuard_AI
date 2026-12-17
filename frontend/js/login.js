if (session.token) location.href = "dashboard.html";

const { t, getTheme, toggleTheme, toggleLang } = window.cgI18n;
const tabs = document.querySelectorAll(".switch button");
const forms = { login: document.getElementById("login-form"), register: document.getElementById("register-form") };
const errorBox = document.getElementById("auth-error");
let activeForm = "login";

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
  document.getElementById("auth-theme-btn").textContent = isDark ? t("theme_to_light") : t("theme_to_dark");
  document.getElementById("auth-lang-btn").textContent = t("lang_btn");

  if (activeForm === "login") {
    document.getElementById("auth-title").textContent = t("auth_welcome_title");
    document.getElementById("auth-sub").textContent = t("auth_welcome_sub");
  } else {
    document.getElementById("auth-title").textContent = t("auth_register_title");
    document.getElementById("auth-sub").textContent = t("auth_register_sub");
  }
  bindPasswordToggles(document);
}

function showForm(name) {
  activeForm = name;
  tabs.forEach(tbtn => tbtn.setAttribute("aria-selected", tbtn.dataset.form === name));
  Object.entries(forms).forEach(([k, f]) => f.hidden = k !== name);
  errorBox.hidden = true;
  applyAuthTexts();
}

tabs.forEach(tbtn => tbtn.onclick = () => showForm(tbtn.dataset.form));
document.getElementById("auth-theme-btn").onclick = () => { toggleTheme(); applyAuthTexts(); };
document.getElementById("auth-lang-btn").onclick = () => toggleLang();

window.addEventListener("codeguard:lang", applyAuthTexts);
window.addEventListener("codeguard:theme", applyAuthTexts);

async function submit(form, path, body) {
  const btn = form.querySelector("button[type=submit]");
  btn.disabled = true; errorBox.hidden = true;
  try {
    session.save(await api(path, { method: "POST", body, auth: false }));
    location.href = "dashboard.html";
  } catch (e) {
    errorBox.textContent = e.message; errorBox.hidden = false; btn.disabled = false;
  }
}

forms.login.onsubmit = e => {
  e.preventDefault();
  submit(forms.login, "/auth/login", { identifier: login_id.value, password: login_pw.value });
};
forms.register.onsubmit = e => {
  e.preventDefault();
  if (reg_pw.value !== reg_pw2.value) { errorBox.textContent = t("auth_pw_mismatch"); errorBox.hidden = false; return; }
  submit(forms.register, "/auth/register", { username: reg_user.value, email: reg_email.value, password: reg_pw.value });
};

if (location.hash === "#register") activeForm = "register";
showForm(activeForm);
