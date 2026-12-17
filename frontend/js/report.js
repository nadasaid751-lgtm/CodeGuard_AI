/* Draws a report (the object returned by the API) into a container with AR/EN explanations. */
const SECTIONS = [
  ["bugs", "tab_bugs"],
  ["security", "tab_security"],
  ["quality", "tab_quality"],
  ["optimization", "tab_optimization"],
];

function issueHtml(item, withCode) {
  const { t, translateIssue } = window.cgI18n;
  const sevClass = String(item.severity || "").toLowerCase();
  const tr = translateIssue(item);
  return `<details class="issue">
    <summary><span class="sev sev-${esc(sevClass)}">${esc(tr.severity)}</span>
      <span class="ln">${esc(t("report_line"))} ${esc(item.line)}</span><strong>${esc(tr.issue)}</strong></summary>
    <div class="body"><p>${esc(tr.description)}</p>
      <p><strong>${esc(t("report_suggestion"))}</strong> ${esc(tr.suggestion)}</p>
      ${withCode && item.optimized_code ? `<pre class="block">${esc(item.optimized_code)}</pre>` : ""}</div>
  </details>`;
}

function sectionHtml(name, sec) {
  const { t } = window.cgI18n;
  if (sec.error) return `<div class="empty fail">${esc(t("report_agent_failed"))} ${esc(sec.error)}</div>`;
  let html = "";
  if (name === "quality" && sec.score !== null) {
    const aria = t("report_score_aria").replace("{score}", esc(sec.score));
    html += `<div class="score"><strong>${esc(sec.score)}/10</strong>
      <div class="bar" role="img" aria-label="${esc(aria)}"><i style="width:${Math.max(0, Math.min(10, sec.score)) * 10}%"></i></div></div>`;
  }
  if (!sec.issues.length) return html + `<div class="empty">${esc(t("report_no_findings"))}</div>`;
  return html + sec.issues.map(i => issueHtml(i, name === "optimization")).join("");
}

function renderReport(report, root, opts = {}) {
  const { t, translateRecommendation } = window.cgI18n;
  const s = report.summary;
  const na = v => (v === null || v === undefined ? t("report_na") : v);
  const initialTab = opts.activeTab || "bugs";
  root.innerHTML = `
    <div class="stats">
      <div class="stat"><b>${esc(na(s.bugs_count))}</b><span>${esc(t("stat_bugs"))}</span></div>
      <div class="stat"><b>${esc(na(s.security_count))}</b><span>${esc(t("stat_security"))}</span></div>
      <div class="stat gold"><b>${s.quality_score === null ? esc(t("report_na")) : esc(s.quality_score) + "/10"}</b><span>${esc(t("stat_quality"))}</span></div>
      <div class="stat"><b>${esc(na(s.optimization_count))}</b><span>${esc(t("stat_optimization"))}</span></div>
    </div>
    <div class="tabs" role="tablist">${SECTIONS.map(([k, labelKey]) => {
      const c = report[k].count;
      return `<button role="tab" id="tab-${k}" data-tab="${k}" aria-selected="${k === initialTab}" aria-controls="panel">${esc(t(labelKey))}<span class="pill">${c === null ? "!" : c}</span></button>`;
    }).join("")}</div>
    <div class="tab-body" id="panel" role="tabpanel"></div>
    <div class="reco"><h3>${esc(t("reco_title"))}</h3><ul>${report.recommendation.map(n => `<li>${esc(translateRecommendation(n))}</li>`).join("")}</ul></div>
    <div class="report-actions"></div>`;

  const panel = root.querySelector("#panel");
  const show = name => {
    root.dataset.activeTab = name;
    root.querySelectorAll(".tabs button").forEach(b => b.setAttribute("aria-selected", b.dataset.tab === name));
    panel.setAttribute("aria-labelledby", "tab-" + name);
    panel.innerHTML = sectionHtml(name, report[name]);
  };
  root.querySelectorAll(".tabs button").forEach(b => b.onclick = () => show(b.dataset.tab));
  show(initialTab);
  return root.querySelector(".report-actions");
}
