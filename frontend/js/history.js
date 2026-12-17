if (!requireAuth()) throw new Error("not signed in");

const { t } = window.cgI18n;
const list = document.getElementById("list");
const detail = document.getElementById("detail");
const clearBtn = document.getElementById("clear-all");
let currentId = null;
let cachedItems = [];
let currentDetail = null;
let currentFixed = null;

const params = new URLSearchParams(location.search);
const initialId = params.get("id") ? Number(params.get("id")) : null;
if (initialId) currentId = initialId;

renderNav("history");

const chip = (text, bad) => `<span class="chip${bad ? " bad" : ""}">${esc(text)}</span>`;

function itemHtml(it) {
  const s = it.summary;
  return `<div class="h-item-wrap">
    <button type="button" class="h-item" data-id="${it.id}" ${it.id === currentId ? 'aria-current="true"' : ""}>
      <div class="t"><span>${esc(it.filename || it.preview || t("hist_pasted"))}</span></div>
      <div class="d">${esc(formatDate(it.created_at))} &middot; ${it.lines} ${esc(t("sidebar_lines"))}</div>
      <div class="chips">
        ${chip((s.bugs_count ?? t("report_na")) + " " + t("chip_bugs"), s.bugs_count > 0)}
        ${chip((s.security_count ?? t("report_na")) + " " + t("chip_security"), s.security_count > 0)}
        ${chip(t("chip_quality") + " " + (s.quality_score ?? t("report_na")))}
        ${chip((s.optimization_count ?? t("report_na")) + " " + t("chip_ideas"))}
      </div>
    </button>
    <button type="button" class="h-del-btn" data-del="${it.id}" aria-label="${esc(t("btn_delete"))}" title="${esc(t("btn_delete"))}">&times;</button>
  </div>`;
}

function renderListDom() {
  if (!cachedItems.length) {
    list.innerHTML = `<div class="card placeholder">${esc(t("hist_empty"))}<br><a href="dashboard.html">${esc(t("hist_first_link"))}</a></div>`;
    detail.innerHTML = "";
    return;
  }
  list.innerHTML = cachedItems.map(itemHtml).join("");
  list.querySelectorAll(".h-item").forEach(b => b.onclick = () => openItem(Number(b.dataset.id)));
  list.querySelectorAll(".h-del-btn").forEach(b => {
    b.onclick = async (e) => {
      e.stopPropagation();
      const id = Number(b.dataset.del);
      if (!confirm(t("confirm_delete_one"))) return;
      await api("/history/" + id, { method: "DELETE" });
      if (currentId === id) {
        currentId = null;
        currentDetail = null;
        currentFixed = null;
      }
      await loadList();
    };
  });
  if (!currentId && !currentDetail) {
    detail.innerHTML = `<div class="card placeholder">${esc(t("hist_select_prompt"))}</div>`;
  }
}

function renderDetailDom() {
  if (!currentDetail) return;
  const d = currentDetail;
  const reportContainer = detail.querySelector("#report");
  const activeTab = reportContainer ? reportContainer.dataset.activeTab || "bugs" : "bugs";
  detail.innerHTML = `<div class="card hist-detail">
    <h2>${esc(d.filename || t("hist_pasted"))}</h2>
    <div class="meta">${esc(formatDate(d.created_at))}</div>
    <details class="codeview"><summary>${esc(t("hist_show_code"))}</summary><pre class="block" dir="ltr">${esc(d.code)}</pre></details>
    <div id="report"></div></div>`;
  const actions = renderReport(d.report, detail.querySelector("#report"), {
    activeTab,
    code: d.code,
    filename: d.filename,
    fixedData: currentFixed,
    onFixed: (res) => { currentFixed = res; },
  });
  actions.insertAdjacentHTML(
    "beforeend",
    `<button class="btn btn-ghost" id="dl" type="button">${esc(t("btn_download"))}</button>
    <button class="btn btn-ghost" id="reopen" type="button">${esc(t("btn_reopen"))}</button>
    <button class="btn btn-danger" id="del" type="button">${esc(t("btn_delete"))}</button>`
  );
  document.getElementById("dl").onclick = () => downloadText(d.report_text, `codeguard_report_${d.id}.txt`);
  document.getElementById("reopen").onclick = () => {
    sessionStorage.setItem("codeguard_reopen", JSON.stringify({ code: d.code, filename: d.filename }));
    location.href = "dashboard.html";
  };
  document.getElementById("del").onclick = async () => {
    if (!confirm(t("confirm_delete_one"))) return;
    await api("/history/" + d.id, { method: "DELETE" });
    currentId = null;
    currentDetail = null;
    currentFixed = null;
    await loadList();
  };
}

async function loadList() {
  const data = await api("/history");
  cachedItems = data.items || [];
  clearBtn.hidden = data.total === 0;
  renderListDom();
}

async function openItem(id) {
  currentId = id;
  currentFixed = null;
  list.querySelectorAll(".h-item").forEach(b => {
    if (Number(b.dataset.id) === id) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current");
  });
  detail.innerHTML = `<div class="card placeholder">${esc(t("hist_loading"))}</div>`;
  try {
    currentDetail = await api("/history/" + id);
    renderDetailDom();
  } catch (e) {
    currentDetail = null;
    detail.innerHTML = `<div class="msg msg-error">${esc(e.message)}</div>`;
  }
}

clearBtn.onclick = async () => {
  if (!confirm(t("confirm_delete_all"))) return;
  await api("/history", { method: "DELETE" });
  currentId = null;
  currentDetail = null;
  currentFixed = null;
  await loadList();
};

function applyHistoryTexts() {
  document.title = t("hist_page_title");
  document.getElementById("hist-title").textContent = t("hist_title");
  document.getElementById("hist-sub").textContent = t("hist_sub");
  clearBtn.textContent = t("btn_clear_all");
  renderListDom();
  renderDetailDom();
}

window.addEventListener("codeguard:lang", applyHistoryTexts);
applyHistoryTexts();

loadList()
  .then(() => {
    if (initialId) return openItem(initialId);
  })
  .catch(e => { list.innerHTML = `<div class="msg msg-error">${esc(e.message)}</div>`; });
