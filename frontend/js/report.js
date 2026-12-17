/* Draws a report (the object returned by the API) into a container with AR/EN explanations and Generate Fixed Code. */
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
      ${withCode && item.optimized_code ? `<pre class="block" dir="ltr">${esc(item.optimized_code)}</pre>` : ""}</div>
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

function _fixedFilename(originalName) {
  if (!originalName) return "fixed_code.py";
  const base = String(originalName).replace(/\.py$/i, "");
  return `${base}_fixed.py`;
}

function _collectReportIssues(report) {
  const list = [];
  if (!report) return list;
  for (const [secKey] of SECTIONS) {
    const sec = report[secKey];
    if (!sec || !Array.isArray(sec.issues)) continue;
    for (const item of sec.issues) {
      if (!item || typeof item !== "object") continue;
      list.push({
        section: secKey,
        line: item.line ?? null,
        severity: item.severity ? String(item.severity) : null,
        issue: item.issue ? String(item.issue) : null,
        description: item.description ? String(item.description) : null,
        suggestion: item.suggestion ? String(item.suggestion) : null,
      });
    }
  }
  return list;
}

function renderFixedPanel(container, fixedRes, filename) {
  const { t, getLang } = window.cgI18n;
  if (!container || !fixedRes) return;
  const lang = getLang();
  const changes = fixedRes.changes || [];
  const notes = fixedRes.notes || [];
  const fixedCode = String(fixedRes.fixed_code ?? "").replace(/\r\n?/g, "\n");

  const notesHtml = notes.length
    ? `<div class="msg msg-warn">${notes.map(n => `<div>${esc(lang === "ar" ? n.ar : n.en)}</div>`).join("")}</div>`
    : "";

  // Never display unchanged/original or empty code as Fixed Code
  if (!fixedRes.changed || !fixedCode.trim()) {
    container.innerHTML = notesHtml
      || `<div class="msg msg-error" style="margin-top:1rem">${esc(t("fix_failed_no_changes"))}</div>`;
    return;
  }

  const changesHtml = changes.length
    ? `<div class="fixed-changes"><strong>${esc(t("fixed_changes_title"))}:</strong><ul>${changes.map(c =>
        `<li>${esc(lang === "ar" ? c.summary_ar : c.summary_en)}</li>`
      ).join("")}</ul></div>`
    : "";

  container.innerHTML = `
    <div class="card fixed-card">
      <div class="fixed-head">
        <h3>${esc(t("fixed_title"))}</h3>
        <div class="fixed-btns">
          <button type="button" class="btn btn-primary btn-sm" id="fix-dl-btn">${esc(t("btn_download_fixed"))}</button>
          <button type="button" class="btn btn-ghost btn-sm" id="fix-copy-btn">${esc(t("btn_copy_fixed"))}</button>
          <button type="button" class="btn btn-ghost btn-sm" id="fix-use-btn">${esc(t("btn_use_fixed"))}</button>
        </div>
      </div>
      ${notesHtml}
      ${changesHtml}
      <pre class="block fixed-code-block" dir="ltr" style="white-space:pre;tab-size:4;"><code id="fix-code-pre" style="display:block;white-space:pre;"></code></pre>
    </div>`;

  container.querySelector("#fix-code-pre").textContent = fixedCode;

  container.querySelector("#fix-dl-btn").onclick = () => {
    downloadText(fixedCode, _fixedFilename(filename));
  };
  const copyBtn = container.querySelector("#fix-copy-btn");
  copyBtn.onclick = async () => {
    try {
      await navigator.clipboard.writeText(fixedCode);
      copyBtn.textContent = t("fixed_copied");
      setTimeout(() => { copyBtn.textContent = t("btn_copy_fixed"); }, 1500);
    } catch {
      downloadText(fixedCode, _fixedFilename(filename));
    }
  };
  container.querySelector("#fix-use-btn").onclick = () => {
    const codeBox = document.getElementById("code");
    if (codeBox) {
      codeBox.value = fixedCode;
      codeBox.dispatchEvent(new Event("input"));
      codeBox.scrollIntoView({ behavior: "smooth", block: "center" });
    } else {
      sessionStorage.setItem("codeguard_reopen", JSON.stringify({
        code: fixedCode,
        filename: _fixedFilename(filename),
      }));
      location.href = "dashboard.html";
    }
  };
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
    <div class="report-actions"></div>
    <div class="fixed-slot" id="fixed-slot"></div>`;

  const panel = root.querySelector("#panel");
  const show = name => {
    root.dataset.activeTab = name;
    root.querySelectorAll(".tabs button").forEach(b => b.setAttribute("aria-selected", b.dataset.tab === name));
    panel.setAttribute("aria-labelledby", "tab-" + name);
    panel.innerHTML = sectionHtml(name, report[name]);
  };
  root.querySelectorAll(".tabs button").forEach(b => b.onclick = () => show(b.dataset.tab));
  show(initialTab);

  const actions = root.querySelector(".report-actions");
  const fixedSlot = root.querySelector("#fixed-slot");

  if (opts.code) {
    const fixBtn = document.createElement("button");
    fixBtn.type = "button";
    fixBtn.className = "btn btn-primary";
    fixBtn.id = "gen-fix-btn";
    fixBtn.textContent = t("btn_generate_fix");
    fixBtn.onclick = async () => {
      fixBtn.disabled = true;
      fixBtn.innerHTML = `<span class="spin"></span>${esc(t("btn_generating_fix"))}`;
      fixedSlot.innerHTML = "";
      try {
        const res = await api("/fix", {
          method: "POST",
          body: {
            code: opts.code,
            issues: _collectReportIssues(report),
            language: window.cgI18n.getLang(),
          },
        });
        if (!res || !res.changed || !res.fixed_code || !String(res.fixed_code).trim()) {
          if (typeof opts.onFixed === "function") opts.onFixed(null);
          renderFixedPanel(fixedSlot, res || { changed: false, fixed_code: "", notes: [] }, opts.filename);
        } else {
          if (typeof opts.onFixed === "function") opts.onFixed(res);
          renderFixedPanel(fixedSlot, res, opts.filename);
        }
        fixedSlot.scrollIntoView({ behavior: "smooth", block: "nearest" });
      } catch (err) {
        if (typeof opts.onFixed === "function") opts.onFixed(null);
        fixedSlot.innerHTML = `<div class="msg msg-error" style="margin-top:1rem">${esc(err.message)}</div>`;
      } finally {
        fixBtn.disabled = false;
        fixBtn.textContent = t("btn_generate_fix");
      }
    };
    actions.appendChild(fixBtn);
  }

  if (opts.fixedData) {
    renderFixedPanel(fixedSlot, opts.fixedData, opts.filename);
  }

  return actions;
}
