/* Safe Markdown renderer + single-pass syntax highlighter for CodeGuard AI Assistant.
   All untrusted HTML is escaped before formatting; zero raw HTML injection. */
(function (global) {
  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, c => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[c]));
  }

  const PY_JS_KEYWORDS = new Set([
    "False", "None", "True", "and", "as", "assert", "async", "await", "break",
    "class", "continue", "def", "del", "elif", "else", "except", "finally",
    "for", "from", "global", "if", "import", "in", "is", "lambda", "nonlocal",
    "not", "or", "pass", "raise", "return", "try", "while", "with", "yield",
    "const", "let", "var", "function", "export", "default", "new", "switch",
    "case", "throw", "catch", "typeof", "instanceof", "true", "false", "null",
    "undefined", "SELECT", "FROM", "WHERE", "INSERT", "INTO", "VALUES",
    "UPDATE", "SET", "DELETE", "CREATE", "TABLE", "JOIN", "ON", "ORDER",
    "BY", "GROUP", "LIMIT", "AND", "OR", "NOT", "NULL", "AS",
  ]);

  const BUILTINS = new Set([
    "print", "len", "range", "int", "str", "float", "bool", "list", "dict",
    "set", "tuple", "enumerate", "zip", "open", "isinstance", "type", "super",
    "console", "document", "window", "fetch", "Promise", "Array", "Object",
    "JSON", "Math", "Error", "HTTPException", "Depends", "FastAPI", "BaseModel",
  ]);

  function highlightCode(code, lang) {
    const src = String(code ?? "");
    const lowerLang = String(lang || "").toLowerCase();

    if (lowerLang === "html" || lowerLang === "xml" || lowerLang === "svg") {
      const htmlTokenRe = /(<!--[\s\S]*?-->|<\/?[a-zA-Z0-9-]+(?:\s+[^<>]*)?>)/g;
      let out = "";
      let last = 0;
      let m;
      while ((m = htmlTokenRe.exec(src)) !== null) {
        if (m.index > last) out += escapeHtml(src.slice(last, m.index));
        const tok = m[0];
        if (tok.startsWith("<!--")) {
          out += `<span class="tok-comment">${escapeHtml(tok)}</span>`;
        } else {
          out += `<span class="tok-tag">${escapeHtml(tok)}</span>`;
        }
        last = htmlTokenRe.lastIndex;
      }
      if (last < src.length) out += escapeHtml(src.slice(last));
      return out;
    }

    // Single-pass tokenizer: comments, triple/single/double strings, decorators, identifiers, numbers
    const tokenRe = /(#[^\n]*|\/\/[^\n]*|\/\*[\s\S]*?\*\/|"""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`|@[A-Za-z_][A-Za-z0-9_.]*|\b\d+(?:\.\d+)?\b|\b[A-Za-z_][A-Za-z0-9_]*\b)/g;
    let out = "";
    let last = 0;
    let m;

    while ((m = tokenRe.exec(src)) !== null) {
      if (m.index > last) out += escapeHtml(src.slice(last, m.index));
      const tok = m[0];
      let cls = "";

      if (tok.startsWith("#") || tok.startsWith("//") || tok.startsWith("/*")) {
        cls = "tok-comment";
      } else if (tok.startsWith('"') || tok.startsWith("'") || tok.startsWith("`")) {
        cls = "tok-str";
      } else if (tok.startsWith("@")) {
        cls = "tok-dec";
      } else if (/^\d/.test(tok)) {
        cls = "tok-num";
      } else if (PY_JS_KEYWORDS.has(tok) || PY_JS_KEYWORDS.has(tok.toUpperCase() === tok ? tok : "")) {
        cls = "tok-kw";
      } else if (BUILTINS.has(tok)) {
        cls = "tok-fn";
      }

      out += cls ? `<span class="${cls}">${escapeHtml(tok)}</span>` : escapeHtml(tok);
      last = tokenRe.lastIndex;
    }

    if (last < src.length) out += escapeHtml(src.slice(last));
    return out;
  }

  function renderInline(text, opts = {}) {
    const codeTokens = [];
    // Protect inline code spans first so formatting markers inside backticks stay literal
    const withPlaceholders = String(text ?? "").replace(/`([^`\n]+)`/g, (_, code) => {
      const idx = codeTokens.length;
      codeTokens.push(`<code class="inline-code" dir="ltr">${escapeHtml(code)}</code>`);
      return `\u0000CODE${idx}\u0000`;
    });

    let safe = escapeHtml(withPlaceholders);

    // Safe HTTP/HTTPS markdown links
    safe = safe.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, (_, label, url) => {
      return `<a href="${url}" target="_blank" rel="noopener noreferrer">${label}</a>`;
    });

    // Bold + italic, bold, italic, strikethrough
    safe = safe.replace(/\*\*\*([^*\n]+)\*\*\*/g, "<strong><em>$1</em></strong>");
    safe = safe.replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>");
    safe = safe.replace(/__([^_\n]+)__/g, "<strong>$1</strong>");
    safe = safe.replace(/(^|[^\w])\*([^*\n]+)\*(?=[^\w]|$)/g, "$1<em>$2</em>");
    safe = safe.replace(/~~([^~\n]+)~~/g, "<del>$1</del>");

    // Allow bare <br>, <br/>, <br /> line breaks inside Markdown table cells only
    if (opts.allowBr) {
      safe = safe.replace(/&lt;br\s*\/?&gt;/gi, "<br>");
    }

    // Restore inline code placeholders
    safe = safe.replace(/\u0000CODE(\d+)\u0000/g, (_, idx) => codeTokens[Number(idx)] || "");
    return safe;
  }

  function splitTableRow(line) {
    let trimmed = line.trim();
    if (trimmed.startsWith("|")) trimmed = trimmed.slice(1);
    if (trimmed.endsWith("|")) trimmed = trimmed.slice(0, -1);
    return trimmed.split("|").map(cell => cell.trim());
  }

  function isTableSeparator(line) {
    const cells = splitTableRow(line);
    return cells.length > 0 && cells.every(c => /^:?-{3,}:?$/.test(c));
  }

  function getTableAlignments(sepLine) {
    return splitTableRow(sepLine).map(c => {
      if (c.startsWith(":") && c.endsWith(":")) return "center";
      if (c.endsWith(":")) return "right";
      if (c.startsWith(":")) return "left";
      return "";
    });
  }

  function isBlockStart(lines, i) {
    const ln = lines[i];
    if (!ln || !ln.trim()) return true;
    if (/^\u0000BLOCK\d+\u0000$/.test(ln.trim())) return true;
    if (/^#{1,6}\s+/.test(ln)) return true;
    if (/^(?:---|\*\*\*|___)\s*$/.test(ln.trim())) return true;
    if (/^>\s?/.test(ln)) return true;
    if (/^\s*[-*+]\s+/.test(ln)) return true;
    if (/^\s*\d+[.)]\s+/.test(ln)) return true;
    if (i + 1 < lines.length && ln.includes("|") && isTableSeparator(lines[i + 1])) return true;
    return false;
  }

  function renderMarkdown(src, opts = {}) {
    const copyLabel = escapeHtml(opts.copyLabel || "Copy Code");
    const raw = String(src ?? "").replace(/\r\n/g, "\n");
    const codeBlocks = [];

    // Extract fenced code blocks (supports ```lang or ~~~lang, even unclosed at end)
    let withoutFences = raw.replace(
      /(^|\n)[ \t]*(```|~~~)([^\n]*)\n([\s\S]*?)(?:\n[ \t]*\2[ \t]*(?=\n|$)|$)/g,
      (_, lead, _fence, info, body) => {
        const lang = (info || "").trim().split(/\s+/)[0];
        const langLabel = lang ? escapeHtml(lang) : "code";
        const codeText = body.replace(/\n$/, "");
        const highlighted = highlightCode(codeText, lang);
        const idx = codeBlocks.length;
        codeBlocks.push(
          `<div class="chat-code-wrap" dir="ltr">` +
            `<div class="chat-code-bar">` +
              `<span>${langLabel}</span>` +
              `<button type="button" class="chat-copy-btn">${copyLabel}</button>` +
            `</div>` +
            `<pre class="block"><code${lang ? ` class="language-${escapeHtml(lang)}"` : ""}>${highlighted}</code></pre>` +
          `</div>`
        );
        return `${lead}\u0000BLOCK${idx}\u0000\n`;
      }
    );

    const lines = withoutFences.split("\n");
    const html = [];
    let i = 0;

    while (i < lines.length) {
      const line = lines[i];

      if (!line.trim()) {
        i++;
        continue;
      }

      // Fenced code block placeholder
      const blockMatch = line.trim().match(/^\u0000BLOCK(\d+)\u0000$/);
      if (blockMatch) {
        html.push(codeBlocks[Number(blockMatch[1])] || "");
        i++;
        continue;
      }

      // Heading (# .. ######)
      const hMatch = line.match(/^(#{1,6})\s+(.+?)\s*#*$/);
      if (hMatch) {
        const level = hMatch[1].length;
        html.push(`<h${level} class="md-h md-h${level}" dir="auto">${renderInline(hMatch[2])}</h${level}>`);
        i++;
        continue;
      }

      // Horizontal rule
      if (/^(?:---|\*\*\*|___)\s*$/.test(line.trim())) {
        html.push('<hr class="md-hr">');
        i++;
        continue;
      }

      // Markdown table
      if (i + 1 < lines.length && line.includes("|") && isTableSeparator(lines[i + 1])) {
        const headers = splitTableRow(line);
        const aligns = getTableAlignments(lines[i + 1]);
        i += 2;
        const rows = [];
        while (i < lines.length && lines[i].trim() && lines[i].includes("|") && !/^\u0000BLOCK\d+\u0000$/.test(lines[i].trim())) {
          rows.push(splitTableRow(lines[i]));
          i++;
        }
        const ths = headers.map((h, col) => {
          const align = aligns[col] ? ` style="text-align:${aligns[col]}"` : "";
          return `<th dir="auto"${align}>${renderInline(h, { allowBr: true })}</th>`;
        }).join("");
        const trs = rows.map(r => {
          const tds = headers.map((_, col) => {
            const align = aligns[col] ? ` style="text-align:${aligns[col]}"` : "";
            return `<td dir="auto"${align}>${renderInline(r[col] ?? "", { allowBr: true })}</td>`;
          }).join("");
          return `<tr>${tds}</tr>`;
        }).join("");
        html.push(
          `<div class="md-table-wrap"><table class="md-table"><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table></div>`
        );
        continue;
      }

      // Blockquote
      if (/^>\s?/.test(line)) {
        const quoteLines = [];
        while (i < lines.length && /^>\s?/.test(lines[i])) {
          quoteLines.push(lines[i].replace(/^>\s?/, ""));
          i++;
        }
        html.push(`<blockquote class="md-quote" dir="auto">${quoteLines.map(renderInline).join("<br>")}</blockquote>`);
        continue;
      }

      // Unordered list
      if (/^\s*[-*+]\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^\s*[-*+]\s+/.test(lines[i])) {
          items.push(lines[i].replace(/^\s*[-*+]\s+/, ""));
          i++;
        }
        html.push(`<ul class="md-list">${items.map(it => `<li dir="auto">${renderInline(it)}</li>`).join("")}</ul>`);
        continue;
      }

      // Ordered list
      if (/^\s*\d+[.)]\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^\s*\d+[.)]\s+/.test(lines[i])) {
          items.push(lines[i].replace(/^\s*\d+[.)]\s+/, ""));
          i++;
        }
        html.push(`<ol class="md-list">${items.map(it => `<li dir="auto">${renderInline(it)}</li>`).join("")}</ol>`);
        continue;
      }

      // Paragraph (preserve internal line breaks)
      const paraLines = [];
      while (i < lines.length && !isBlockStart(lines, i)) {
        paraLines.push(lines[i]);
        i++;
      }
      if (!paraLines.length) {
        paraLines.push(lines[i]);
        i++;
      }
      html.push(`<p class="md-p" dir="auto">${paraLines.map(renderInline).join("<br>")}</p>`);
    }

    return html.join("") || `<p class="md-p" dir="auto">${renderInline(src)}</p>`;
  }

  const exported = { renderMarkdown, highlightCode, escapeHtml };
  if (typeof module !== "undefined" && module.exports) {
    module.exports = exported;
  } else {
    global.cgMarkdown = exported;
  }
})(typeof window !== "undefined" ? window : globalThis);
