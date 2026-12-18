/* Shared helpers: API calls, sign-in state, collapsible sidebar shell, account modal. */
const API_URL = (window.API_BASE || "") + "/api";   // set window.API_BASE if the API is on another address
const TOKEN_KEY = "codeguard_token";
const USER_KEY = "codeguard_user";
const SIDEBAR_KEY = "codeguard_sidebar_collapsed";

const session = {
  get token() { return localStorage.getItem(TOKEN_KEY); },
  get user() { try { return JSON.parse(localStorage.getItem(USER_KEY)); } catch { return null; } },
  save(data) { localStorage.setItem(TOKEN_KEY, data.token); localStorage.setItem(USER_KEY, JSON.stringify(data.user)); },
  clear() { localStorage.removeItem(TOKEN_KEY); localStorage.removeItem(USER_KEY); },
};

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function api(path, { method = "GET", body, auth = true } = {}) {
  const { t, translateBackendError } = window.cgI18n;
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth && session.token) headers["Authorization"] = "Bearer " + session.token;
  let res;
  try {
    res = await fetch(API_URL + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new Error(t("err_network"));
  }
  if (res.status === 401 && auth) { session.clear(); location.href = "index.html"; throw new Error(t("err_relogin")); }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    let msg = data.detail;
    if (Array.isArray(msg)) msg = msg.map(e => String(e.msg).replace(/^Value error, /, "")).join(" ");
    if (res.status === 403 && auth && typeof msg === "string" && msg.toLowerCase().includes("verify your email")) {
      session.clear();
      location.href = "index.html";
    }
    const err = new Error(translateBackendError(msg) || `${t("err_generic")} (${res.status}).`);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

function requireAuth() {
  if (!session.token) { location.href = "index.html"; return false; }
  return true;
}

function formatDate(iso) {
  const d = new Date(iso);
  if (isNaN(d)) return iso;
  const locale = window.cgI18n.getLang() === "ar" ? "ar-EG" : [];
  return d.toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" });
}

function downloadText(text, filename) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: filename });
  document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
}

const LOGO = `<svg viewBox="0 0 40 40" aria-hidden="true"><path d="M20 2 35 8v11c0 9.2-6.3 16.2-15 19C11.3 35.2 5 28.2 5 19V8z" fill="#4A2088" stroke="#FFFFFF" stroke-width="2.5"/><path d="m13 20.5 5 5 9-11" fill="none" stroke="#FFFFFF" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/></svg>`;

const ICON_MOON = `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>`;
const ICON_SUN = `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>`;
const ICON_LANG = `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>`;
const ICON_MENU = `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16"/></svg>`;
const ICON_EYE = `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>`;
const ICON_EYE_OFF = `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>`;

function bindPasswordToggles(root = document) {
  const { t } = window.cgI18n;
  root.querySelectorAll(".pw-toggle").forEach(btn => {
    const input = btn.closest(".pw-wrap")?.querySelector("input");
    if (!input) return;
    const sync = () => {
      const visible = input.type === "text";
      btn.innerHTML = visible ? ICON_EYE_OFF : ICON_EYE;
      btn.setAttribute("aria-label", visible ? t("pw_hide") : t("pw_show"));
      btn.setAttribute("title", visible ? t("pw_hide") : t("pw_show"));
      btn.setAttribute("aria-pressed", String(visible));
    };
    btn.onclick = () => {
      input.type = input.type === "password" ? "text" : "password";
      sync();
      input.focus();
    };
    sync();
  });
}

let _sidebarActive = "analyze";

function _isMobile() {
  return window.matchMedia("(max-width: 900px)").matches;
}

function _applySavedSidebarState() {
  if (_isMobile()) {
    document.body.classList.remove("sidebar-collapsed");
  } else {
    const collapsed = localStorage.getItem(SIDEBAR_KEY) === "1";
    document.body.classList.toggle("sidebar-collapsed", collapsed);
  }
}

function _openSidebar() {
  if (_isMobile()) {
    document.body.classList.add("sidebar-open");
  } else {
    localStorage.setItem(SIDEBAR_KEY, "0");
    document.body.classList.remove("sidebar-collapsed");
  }
}

function _closeSidebar() {
  if (_isMobile()) {
    document.body.classList.remove("sidebar-open");
  } else {
    localStorage.setItem(SIDEBAR_KEY, "1");
    document.body.classList.add("sidebar-collapsed");
  }
}

function _ensureAccountModal() {
  if (document.getElementById("account-modal")) return;
  const modal = document.createElement("div");
  modal.id = "account-modal";
  modal.className = "modal-backdrop";
  modal.hidden = true;
  document.body.appendChild(modal);
  modal.addEventListener("click", e => {
    if (e.target === modal) modal.hidden = true;
  });
}

function openAccountModal(initialTab = "profile") {
  _ensureAccountModal();
  const { t } = window.cgI18n;
  const user = session.user || {};
  const modal = document.getElementById("account-modal");
  modal.hidden = false;
  let savedCount = "...";

  const renderModal = (tab) => {
    modal.innerHTML = `
      <div class="modal-card" role="dialog" aria-modal="true" aria-labelledby="acc-modal-title">
        <div class="modal-head">
          <h2 id="acc-modal-title">${esc(t("account_manage"))}</h2>
          <button type="button" class="btn btn-ghost btn-sm" id="acc-close">${esc(t("account_close"))}</button>
        </div>
        <div class="switch" role="tablist">
          <button type="button" role="tab" data-acctab="profile" aria-selected="${tab === "profile"}">${esc(t("account_tab_profile"))}</button>
          <button type="button" role="tab" data-acctab="create" aria-selected="${tab === "create"}">${esc(t("account_tab_create"))}</button>
          <button type="button" role="tab" data-acctab="switch" aria-selected="${tab === "switch"}">${esc(t("account_tab_switch"))}</button>
        </div>
        <div class="msg msg-error" id="acc-msg" role="alert" hidden></div>

        <div data-accpanel="profile" ${tab !== "profile" ? "hidden" : ""}>
          <div class="acc-summary">
            <div class="acc-avatar lg">${esc((user.username || "?").slice(0, 1).toUpperCase())}</div>
            <div>
              <strong>${esc(user.username || "-")}</strong>
              <span class="acc-badge ${user.email_verified ? "verified" : "unverified"}">${esc(user.email_verified ? t("account_verified_badge") : t("account_unverified_badge"))}</span>
              <div class="muted-text">${esc(user.email || "-")}</div>
            </div>
          </div>
          <dl class="acc-dl">
            <div><dt>${esc(t("account_username"))}</dt><dd>${esc(user.username || "-")}</dd></div>
            <div><dt>${esc(t("account_email"))}</dt><dd>${esc(user.email || "-")}</dd></div>
            <div><dt>${esc(t("account_analyses"))}</dt><dd id="acc-saved-count">${esc(savedCount)}</dd></div>
          </dl>
          <div class="modal-actions">
            <button type="button" class="btn btn-danger" id="acc-signout">${esc(t("account_signout"))}</button>
          </div>
        </div>

        <form id="acc-create-form" ${tab !== "create" ? "hidden" : ""}>
          <label class="field"><span>${esc(t("account_username"))}</span><input id="acc-reg-user" required minlength="3" maxlength="30" autocomplete="username"><small>${esc(t("auth_user_hint"))}</small></label>
          <label class="field"><span>${esc(t("account_email"))}</span><input id="acc-reg-email" type="email" required autocomplete="email"></label>
          <label class="field"><span>${esc(t("auth_password"))}</span><div class="pw-wrap"><input id="acc-reg-pw" type="password" required minlength="8" autocomplete="new-password"><button type="button" class="pw-toggle"></button></div><small>${esc(t("auth_pw_hint"))}</small></label>
          <label class="field"><span>${esc(t("auth_confirm_pw"))}</span><div class="pw-wrap"><input id="acc-reg-pw2" type="password" required minlength="8" autocomplete="new-password"><button type="button" class="pw-toggle"></button></div></label>
          <button type="submit" class="btn btn-primary" style="width:100%">${esc(t("account_tab_create"))}</button>
        </form>

        <form id="acc-switch-form" ${tab !== "switch" ? "hidden" : ""}>
          <label class="field"><span>${esc(t("auth_user_or_email"))}</span><input id="acc-log-id" required autocomplete="username"></label>
          <label class="field"><span>${esc(t("auth_password"))}</span><div class="pw-wrap"><input id="acc-log-pw" type="password" required autocomplete="current-password"><button type="button" class="pw-toggle"></button></div></label>
          <button type="submit" class="btn btn-primary" style="width:100%">${esc(t("auth_tab_login"))}</button>
        </form>
      </div>`;

    bindPasswordToggles(modal);

    modal.querySelector("#acc-close").onclick = () => { modal.hidden = true; };
    modal.querySelectorAll("[data-acctab]").forEach(b => {
      b.onclick = () => renderModal(b.dataset.acctab);
    });
    const signoutBtn = modal.querySelector("#acc-signout");
    if (signoutBtn) {
      signoutBtn.onclick = () => { session.clear(); location.href = "index.html"; };
    }

    const msgBox = modal.querySelector("#acc-msg");
    const showErr = (m) => { msgBox.className = "msg msg-error"; msgBox.textContent = m; msgBox.hidden = false; };

    const createForm = modal.querySelector("#acc-create-form");
    createForm.onsubmit = async (e) => {
      e.preventDefault();
      const pw = modal.querySelector("#acc-reg-pw").value;
      const pw2 = modal.querySelector("#acc-reg-pw2").value;
      if (pw !== pw2) { showErr(t("auth_pw_mismatch")); return; }
      const btn = createForm.querySelector("button[type=submit]");
      btn.disabled = true; msgBox.hidden = true;
      try {
        const res = await api("/auth/register", {
          method: "POST",
          auth: false,
          body: {
            username: modal.querySelector("#acc-reg-user").value,
            email: modal.querySelector("#acc-reg-email").value,
            password: pw,
            language: window.cgI18n.getLang(),
          },
        });
        if (res.token) {
          session.save(res);
          location.reload();
        } else {
          msgBox.className = "msg msg-ok";
          msgBox.textContent = t("account_created_verify_msg");
          msgBox.hidden = false;
          createForm.reset();
          btn.disabled = false;
        }
      } catch (err) {
        showErr(err.message);
        btn.disabled = false;
      }
    };

    const switchForm = modal.querySelector("#acc-switch-form");
    switchForm.onsubmit = async (e) => {
      e.preventDefault();
      const btn = switchForm.querySelector("button[type=submit]");
      btn.disabled = true; msgBox.hidden = true;
      try {
        const res = await api("/auth/login", {
          method: "POST",
          auth: false,
          body: {
            identifier: modal.querySelector("#acc-log-id").value,
            password: modal.querySelector("#acc-log-pw").value,
          },
        });
        session.save(res);
        location.reload();
      } catch (err) {
        showErr(err.message);
        btn.disabled = false;
      }
    };
  };

  renderModal(initialTab);
  api("/history?limit=1").then(d => {
    savedCount = d.total ?? 0;
    const el = modal.querySelector("#acc-saved-count");
    if (el) el.textContent = savedCount;
  }).catch(() => {
    savedCount = "-";
    const el = modal.querySelector("#acc-saved-count");
    if (el) el.textContent = savedCount;
  });
}

function renderSidebarShell() {
  const { t, getTheme, toggleTheme, toggleLang } = window.cgI18n;
  const active = _sidebarActive;
  const user = session.user || {};
  const isDark = getTheme() === "dark";

  const mobileBar = document.getElementById("mobile-bar");
  if (mobileBar) {
    mobileBar.innerHTML = `
      <button type="button" class="sb-icon-btn" id="sb-open-btn" aria-label="${esc(t("sidebar_open"))}" title="${esc(t("sidebar_open"))}">${ICON_MENU}</button>
      <a class="brand" href="dashboard.html">${LOGO}<span>${esc(t("brand"))}</span></a>
      <div class="mobile-actions">
        <button type="button" class="sb-pill-btn" id="mob-theme-btn">${isDark ? ICON_SUN : ICON_MOON}</button>
        <button type="button" class="sb-pill-btn" id="mob-lang-btn">${esc(t("lang_label"))}</button>
      </div>`;
    mobileBar.querySelector("#sb-open-btn").onclick = _openSidebar;
    mobileBar.querySelector("#mob-theme-btn").onclick = () => { toggleTheme(); renderSidebarShell(); };
    mobileBar.querySelector("#mob-lang-btn").onclick = () => toggleLang();
  }

  let backdrop = document.getElementById("sidebar-backdrop");
  if (!backdrop) {
    backdrop = document.createElement("div");
    backdrop.id = "sidebar-backdrop";
    backdrop.className = "sidebar-backdrop";
    document.body.appendChild(backdrop);
    backdrop.onclick = _closeSidebar;
  }

  const sb = document.getElementById("sidebar");
  if (!sb) return;
  sb.innerHTML = `
    <div class="sb-top">
      <div class="sb-brand-row">
        <a class="brand" href="dashboard.html">${LOGO}<span>${esc(t("brand"))}</span></a>
        <button type="button" class="sb-icon-btn sb-close-btn" id="sb-close-btn" aria-label="${esc(t("sidebar_close"))}" title="${esc(t("sidebar_close"))}">&times;</button>
      </div>
      <div class="sb-toggles">
        <button type="button" class="sb-toggle" id="sb-theme-btn" aria-pressed="${isDark}">
          ${isDark ? ICON_SUN : ICON_MOON}
          <span>${esc(isDark ? t("theme_to_light") : t("theme_to_dark"))}</span>
        </button>
        <button type="button" class="sb-toggle" id="sb-lang-btn">
          ${ICON_LANG}
          <span>${esc(t("lang_btn"))}</span>
        </button>
      </div>
      <nav class="sb-nav" aria-label="Main">
        <a href="dashboard.html" ${active === "analyze" ? 'aria-current="page"' : ""}>${esc(t("nav_analyze"))}</a>
        <a href="assistant.html" ${active === "assistant" ? 'aria-current="page"' : ""}>${esc(t("nav_assistant"))}</a>
        <a href="history.html" ${active === "history" ? 'aria-current="page"' : ""}>${esc(t("nav_history"))}</a>
      </nav>
    </div>

    <div class="sb-spacer"></div>

    <div class="sb-account">
      <button type="button" class="sb-acc-card" id="sb-acc-btn">
        <span class="acc-avatar">${esc((user.username || "?").slice(0, 1).toUpperCase())}</span>
        <span class="sb-acc-info">
          <strong>${esc(user.username || t("account_title"))}</strong>
          <small>${esc(user.email || t("account_manage"))}</small>
        </span>
      </button>
      <div class="sb-acc-actions">
        <button type="button" class="sb-mini-btn" id="sb-new-acc-btn">${esc(t("account_tab_create"))}</button>
        <button type="button" class="sb-mini-btn" id="sb-signout-btn">${esc(t("account_signout"))}</button>
      </div>
    </div>`;

  sb.querySelector("#sb-close-btn").onclick = _closeSidebar;
  sb.querySelector("#sb-theme-btn").onclick = () => { toggleTheme(); renderSidebarShell(); };
  sb.querySelector("#sb-lang-btn").onclick = () => toggleLang();
  sb.querySelector("#sb-acc-btn").onclick = () => { if (_isMobile()) _closeSidebar(); openAccountModal("profile"); };
  sb.querySelector("#sb-new-acc-btn").onclick = () => { if (_isMobile()) _closeSidebar(); openAccountModal("create"); };
  sb.querySelector("#sb-signout-btn").onclick = () => { session.clear(); location.href = "index.html"; };
}

function renderNav(active) {
  _sidebarActive = active;
  _applySavedSidebarState();
  renderSidebarShell();

  if (session.token && (!session.user || !session.user.email || session.user.email_verified === undefined)) {
    api("/auth/me").then(u => {
      localStorage.setItem(USER_KEY, JSON.stringify(u));
      renderSidebarShell();
    }).catch(() => {});
  }
}

window.addEventListener("resize", _applySavedSidebarState);
window.addEventListener("codeguard:lang", () => {
  if (document.getElementById("sidebar")) renderSidebarShell();
});
window.addEventListener("codeguard:theme", () => {
  if (document.getElementById("sidebar")) renderSidebarShell();
});
