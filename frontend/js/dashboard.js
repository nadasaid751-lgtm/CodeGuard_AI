if (!requireAuth()) throw new Error("not signed in");
renderNav("analyze");

const { t } = window.cgI18n;
const codeBox = document.getElementById("code");
const fileInput = document.getElementById("file");
const runBtn = document.getElementById("run");
const saveHistoryBox = document.getElementById("save-history");
const statusBox = document.getElementById("status");
const results = document.getElementById("results");
let filename = null;
let lastData = null;
let lastFixed = null;
let lastStatus = null; // { key, suffix, kind }

const SAMPLE = `import subprocess

def run_backup(path):
    unused = 50
    subprocess.call("tar czf backup.tgz " + path, shell=True)
    return True
`;

function updateCount() {
  const n = codeBox.value ? codeBox.value.split("\n").length : 0;
  document.getElementById("count").textContent = n + " " + (n === 1 ? t("line_single") : t("line_plural"));
}

function setStatus(text, kind, meta = null) {
  lastStatus = text ? meta : null;
  statusBox.hidden = !text;
  statusBox.className = "msg msg-" + (kind || "warn");
  statusBox.textContent = text || "";
}

function renderGuide() {
  document.getElementById("guide-toggle").textContent = t("dash_guide_toggle");
  document.getElementById("guide-intro").textContent = t("dash_guide_intro");
  const agents = [
    ["agent_bugs_name", "agent_bugs_desc"],
    ["agent_security_name", "agent_security_desc"],
    ["agent_quality_name", "agent_quality_desc"],
    ["agent_opt_name", "agent_opt_desc"],
  ];
  document.getElementById("guide-grid").innerHTML = agents.map(([titleKey, descKey]) => `
    <div class="guide-item">
      <strong>${esc(t(titleKey))}</strong>
      <p>${esc(t(descKey))}</p>
    </div>`).join("");
}

function renderDashboardReport() {
  if (!lastData) return;
  const activeTab = results.dataset.activeTab || "bugs";
  const actions = renderReport(lastData.report, results, {
    activeTab,
    code: lastData.code,
    filename: lastData.filename,
    fixedData: lastFixed,
    onFixed: (res) => { lastFixed = res; },
  });
  actions.insertAdjacentHTML(
    "beforeend",
    `<button class="btn btn-ghost" id="dl" type="button">${esc(t("btn_download"))}</button> <a class="btn btn-ghost" href="history.html">${esc(t("btn_open_history"))}</a>`
  );
  document.getElementById("dl").onclick = () => downloadText(lastData.report_text, "codeguard_report.txt");
}

function applyDashboardTexts() {
  document.title = t("dash_page_title");
  document.getElementById("dash-title").textContent = t("dash_title");
  document.getElementById("dash-sub").textContent = t("dash_sub");
  document.getElementById("pick").textContent = t("btn_upload");
  document.getElementById("sample").textContent = t("btn_sample");
  document.getElementById("clear").textContent = t("btn_clear");
  document.getElementById("code-lbl").textContent = t("code_label");
  document.getElementById("save-history-lbl").textContent = t("save_history_label");
  codeBox.placeholder = t("code_placeholder");
  if (!runBtn.disabled) runBtn.textContent = t("btn_start");
  renderGuide();
  updateCount();
  if (lastStatus && lastStatus.key) {
    setStatus(t(lastStatus.key) + (lastStatus.suffix || ""), lastStatus.kind, lastStatus);
  }
  renderDashboardReport();
}

codeBox.addEventListener("input", () => { filename = null; updateCount(); });
codeBox.addEventListener("keydown", e => {            // Tab inserts spaces instead of leaving the box
  if (e.key !== "Tab") return;
  e.preventDefault();
  document.execCommand("insertText", false, "    ");
});
document.getElementById("pick").onclick = () => fileInput.click();
fileInput.onchange = async () => {
  const f = fileInput.files[0];
  if (!f) return;
  if (!f.name.endsWith(".py")) { setStatus(t("err_py_only"), "error", { key: "err_py_only", kind: "error" }); return; }
  if (f.size > 200000) { setStatus(t("err_file_size"), "error", { key: "err_file_size", kind: "error" }); return; }
  codeBox.value = await f.text(); filename = f.name; setStatus(""); updateCount();
  fileInput.value = "";
};
document.getElementById("sample").onclick = () => { codeBox.value = SAMPLE; filename = "sample.py"; updateCount(); setStatus(""); };
document.getElementById("clear").onclick = () => { codeBox.value = ""; filename = null; lastData = null; lastFixed = null; results.innerHTML = ""; setStatus(""); updateCount(); };

runBtn.onclick = async () => {
  if (!codeBox.value.trim()) { setStatus(t("err_empty_code"), "warn", { key: "err_empty_code", kind: "warn" }); return; }
  runBtn.disabled = true; runBtn.innerHTML = `<span class="spin"></span>${esc(t("btn_analyzing"))}`; setStatus("");
  lastFixed = null;
  try {
    const saveToHistory = saveHistoryBox ? saveHistoryBox.checked : true;
    const data = await api("/analyze", {
      method: "POST",
      body: { code: codeBox.value, filename, save_to_history: saveToHistory },
    });
    lastData = data;
    if (data.status === "partial") setStatus(t("status_partial") + data.message, "warn", { key: "status_partial", suffix: data.message, kind: "warn" });
    else if (data.status === "failed") setStatus(data.message, "error");
    else if (data.saved === false) setStatus(t("status_not_saved"), "ok", { key: "status_not_saved", kind: "ok" });
    else setStatus(t("status_saved"), "ok", { key: "status_saved", kind: "ok" });
    renderDashboardReport();
    results.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) {
    setStatus(e.message, "error");
  } finally {
    runBtn.disabled = false; runBtn.textContent = t("btn_start");
  }
};

// "Open in editor" from the history page
const reopen = sessionStorage.getItem("codeguard_reopen");
if (reopen) {
  const r = JSON.parse(reopen); sessionStorage.removeItem("codeguard_reopen");
  codeBox.value = r.code; filename = r.filename;
}

window.addEventListener("codeguard:lang", applyDashboardTexts);
applyDashboardTexts();
