(() => {
  "use strict";

  const STANDALONE_HEADING_PATTERNS = [
    { regex: /^(?:descripción\s+breve|descripción\s+del\s+problema|resumen\s+rápido|información\s+general)\s*:?$/i, variant: "info" },
    { regex: /^(?:requisitos(?:\s+y\s+pasos\s+principales)?|comprobaciones\s+iniciales(?:\s+que\s+realiza\s+la\s+mesa\s+de\s+ayuda)?)\s*:?$/i, variant: "requirements" },
    { regex: /^(?:pasos(?:\s+que\s+debes\s+seguir)?|procedimiento(?:\s+de\s+escalamiento)?)\s*:?$/i, variant: "procedure" },
    { regex: /^(?:recomendaciones(?:\s+adicionales)?)\s*:?$/i, variant: "recommendation" },
    { regex: /^(?:importante|advertencia|precaución)\s*:?$/i, variant: "warning" },
    { regex: /^(?:consideraciones(?:\s+importantes)?|nota\s+importante)\s*:?$/i, variant: "note" },
    { regex: /^(?:fuente\s+documental|referencia\s+documental|fuentes?)\s*:?$/i, variant: "source" },
    { regex: /^(?:conclusión|resultado\s+esperado)\s*:?$/i, variant: "info" },
  ];

  function unescapeMarkdownChars(text) {
    return String(text || "").replace(/\\([\\`*_{}[\]()#+\-.!~|])/g, "$1");
  }

  function formatReadableManualNames(text) {
    return String(text || "")
      .replace(/\bGootWork_Manual_Recursos_Humanos\.pdf\b/gi, "Manual de Recursos Humanos")
      .replace(/\bGootWork_Manual_Soporte_Tecnico\.pdf\b/gi, "Manual de Soporte Técnico");
  }

  function matchStandaloneHeading(line) {
    const trimmed = String(line || "").trim();
    if (!trimmed || trimmed.length > 72) {
      return null;
    }
    for (const entry of STANDALONE_HEADING_PATTERNS) {
      if (entry.regex.test(trimmed)) {
        return {
          title: trimmed.replace(/:$/, ""),
          variant: entry.variant,
        };
      }
    }
    return null;
  }

  function appendInlineMarkdown(parent, rawText) {
    const text = formatReadableManualNames(rawText);
    const tokenRegex =
      /(\\[\\`*_{}[\]()#+\-.!~|]|`[^`]+`|\*\*[^*]+\*\*|__[^_]+__|~~[^~]+~~|\*[^*\n]+\*|_[^_\n]+_|\[[^\]]+\]\([^)]+\))/g;
    let lastIndex = 0;
    let match;

    while ((match = tokenRegex.exec(text)) !== null) {
      if (match.index > lastIndex) {
        parent.appendChild(
          document.createTextNode(unescapeMarkdownChars(text.slice(lastIndex, match.index)))
        );
      }
      const token = match[0];

      if (token.startsWith("\\") && token.length === 2) {
        parent.appendChild(document.createTextNode(token[1]));
      } else if (token.startsWith("`") && token.endsWith("`")) {
        const code = document.createElement("code");
        code.textContent = token.slice(1, -1);
        parent.appendChild(code);
      } else if (
        (token.startsWith("**") && token.endsWith("**")) ||
        (token.startsWith("__") && token.endsWith("__"))
      ) {
        const strong = document.createElement("strong");
        appendInlineMarkdown(strong, token.slice(2, -2));
        parent.appendChild(strong);
      } else if (token.startsWith("~~") && token.endsWith("~~")) {
        const del = document.createElement("del");
        appendInlineMarkdown(del, token.slice(2, -2));
        parent.appendChild(del);
      } else if (
        (token.startsWith("*") && token.endsWith("*")) ||
        (token.startsWith("_") && token.endsWith("_"))
      ) {
        const em = document.createElement("em");
        appendInlineMarkdown(em, token.slice(1, -1));
        parent.appendChild(em);
      } else if (token.startsWith("[")) {
        const linkMatch = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(token);
        if (linkMatch) {
          const label = linkMatch[1];
          const rawUrl = linkMatch[2].trim();
          let safeHref = null;
          try {
            const parsed = new URL(rawUrl, window.location.origin);
            if (parsed.protocol === "https:" || parsed.protocol === "http:") {
              safeHref = parsed.href;
            }
          } catch (_err) {
            safeHref = null;
          }
          if (safeHref) {
            const a = document.createElement("a");
            a.href = safeHref;
            a.target = "_blank";
            a.rel = "noopener noreferrer";
            a.textContent = unescapeMarkdownChars(label);
            parent.appendChild(a);
          } else {
            parent.appendChild(document.createTextNode(unescapeMarkdownChars(label)));
          }
        } else {
          parent.appendChild(document.createTextNode(unescapeMarkdownChars(token)));
        }
      }
      lastIndex = tokenRegex.lastIndex;
    }

    if (lastIndex < text.length) {
      parent.appendChild(
        document.createTextNode(unescapeMarkdownChars(text.slice(lastIndex)))
      );
    }
  }

  function isTableRow(line) {
    const trimmed = line.trim();
    return trimmed.startsWith("|") && trimmed.endsWith("|") && trimmed.includes("|");
  }

  function isTableSeparator(line) {
    return /^\|(?:\s*:?-+:?\s*\|)+$/.test(line.trim());
  }

  function parseTableCells(line) {
    return line
      .trim()
      .slice(1, -1)
      .split("|")
      .map((cell) => cell.trim());
  }

  function isHorizontalRule(line) {
    return /^(?:---+|___+|\*\*\*+)$/.test(line.trim());
  }

  function parseListLine(line) {
    const taskMatch = /^(\s*)[-*]\s+\[([ xX])\]\s+(.+)$/.exec(line);
    if (taskMatch) {
      return {
        indent: taskMatch[1].length,
        ordered: false,
        isTask: true,
        checked: taskMatch[2].toLowerCase() === "x",
        text: taskMatch[3],
      };
    }
    const ulMatch = /^(\s*)[-*+]\s+(.+)$/.exec(line);
    if (ulMatch) {
      return {
        indent: ulMatch[1].length,
        ordered: false,
        isTask: false,
        text: ulMatch[2],
      };
    }
    const olMatch = /^(\s*)\d+[.)]\s+(.+)$/.exec(line);
    if (olMatch) {
      return {
        indent: olMatch[1].length,
        ordered: true,
        isTask: false,
        text: olMatch[2],
      };
    }
    return null;
  }

  function renderNestedList(lines, startIndex) {
    const rootStack = [];
    let i = startIndex;

    while (i < lines.length) {
      const parsed = parseListLine(lines[i]);
      if (!parsed) {
        break;
      }

      while (
        rootStack.length > 1 &&
        parsed.indent < rootStack[rootStack.length - 1].indent
      ) {
        rootStack.pop();
      }

      if (
        rootStack.length === 0 ||
        parsed.indent > rootStack[rootStack.length - 1].indent
      ) {
        const listEl = document.createElement(parsed.ordered ? "ol" : "ul");
        if (parsed.isTask) {
          listEl.classList.add("task-list");
        }
        if (rootStack.length > 0 && rootStack[rootStack.length - 1].lastLi) {
          rootStack[rootStack.length - 1].lastLi.appendChild(listEl);
        }
        rootStack.push({
          indent: parsed.indent,
          ordered: parsed.ordered,
          el: listEl,
          lastLi: null,
        });
      } else if (rootStack[rootStack.length - 1].ordered !== parsed.ordered) {
        const parentEntry = rootStack.length > 1 ? rootStack[rootStack.length - 2] : null;
        rootStack.pop();
        const listEl = document.createElement(parsed.ordered ? "ol" : "ul");
        if (parentEntry && parentEntry.lastLi) {
          parentEntry.lastLi.appendChild(listEl);
        }
        rootStack.push({
          indent: parsed.indent,
          ordered: parsed.ordered,
          el: listEl,
          lastLi: null,
        });
      }

      const current = rootStack[rootStack.length - 1];
      const li = document.createElement("li");
      if (parsed.isTask) {
        li.className = "task-list-item";
        const checkbox = document.createElement("input");
        checkbox.type = "checkbox";
        checkbox.disabled = true;
        checkbox.checked = Boolean(parsed.checked);
        checkbox.setAttribute("aria-label", parsed.checked ? "Completado" : "Pendiente");
        li.appendChild(checkbox);
        const span = document.createElement("span");
        appendInlineMarkdown(span, parsed.text);
        li.appendChild(span);
      } else {
        appendInlineMarkdown(li, parsed.text);
      }
      current.el.appendChild(li);
      current.lastLi = li;
      i += 1;
    }

    return {
      element: rootStack.length > 0 ? rootStack[0].el : document.createElement("ul"),
      nextIndex: i,
    };
  }

  function renderSafeMarkdown(markdownText) {
    const container = document.createElement("div");
    container.className = "markdown-body";

    const lines = String(markdownText || "").replace(/\r\n/g, "\n").split("\n");
    let i = 0;

    while (i < lines.length) {
      const line = lines[i];
      const trimmed = line.trim();

      if (!trimmed) {
        i += 1;
        continue;
      }

      if (trimmed.startsWith("```")) {
        const lang = trimmed.slice(3).trim();
        const codeLines = [];
        i += 1;
        while (i < lines.length && !lines[i].trim().startsWith("```")) {
          codeLines.push(lines[i]);
          i += 1;
        }
        i += 1;
        const pre = document.createElement("pre");
        if (lang) {
          pre.setAttribute("data-lang", lang);
        }
        const code = document.createElement("code");
        code.textContent = codeLines.join("\n");
        pre.appendChild(code);
        container.appendChild(pre);
        continue;
      }

      if (isHorizontalRule(trimmed)) {
        container.appendChild(document.createElement("hr"));
        i += 1;
        continue;
      }

      const headingMatch = /^(#{1,6})\s+(.+)$/.exec(trimmed);
      if (headingMatch) {
        const level = headingMatch[1].length;
        const h = document.createElement(`h${level}`);
        appendInlineMarkdown(h, headingMatch[2]);
        container.appendChild(h);
        i += 1;
        continue;
      }

      const standalone = matchStandaloneHeading(trimmed);
      if (standalone) {
        const h3 = document.createElement("h3");
        h3.className = `normalized-heading is-${standalone.variant}`;
        h3.textContent = standalone.title;
        container.appendChild(h3);
        i += 1;
        continue;
      }

      if (trimmed.startsWith(">")) {
        const quoteLines = [];
        while (i < lines.length && lines[i].trim().startsWith(">")) {
          quoteLines.push(lines[i].trim().replace(/^>\s?/, ""));
          i += 1;
        }
        const bq = document.createElement("blockquote");
        const p = document.createElement("p");
        quoteLines.forEach((ql, idx) => {
          if (idx > 0) {
            p.appendChild(document.createElement("br"));
          }
          appendInlineMarkdown(p, ql);
        });
        bq.appendChild(p);
        container.appendChild(bq);
        continue;
      }

      if (
        isTableRow(line) &&
        i + 1 < lines.length &&
        isTableSeparator(lines[i + 1])
      ) {
        const wrap = document.createElement("div");
        wrap.className = "table-wrap";
        const table = document.createElement("table");
        const thead = document.createElement("thead");
        const headerRow = document.createElement("tr");

        for (const cellText of parseTableCells(line)) {
          const th = document.createElement("th");
          appendInlineMarkdown(th, cellText);
          headerRow.appendChild(th);
        }
        thead.appendChild(headerRow);
        table.appendChild(thead);

        i += 2;
        const tbody = document.createElement("tbody");
        while (i < lines.length && isTableRow(lines[i])) {
          const tr = document.createElement("tr");
          for (const cellText of parseTableCells(lines[i])) {
            const td = document.createElement("td");
            appendInlineMarkdown(td, cellText);
            tr.appendChild(td);
          }
          tbody.appendChild(tr);
          i += 1;
        }
        table.appendChild(tbody);
        wrap.appendChild(table);
        container.appendChild(wrap);
        continue;
      }

      if (parseListLine(line)) {
        const { element, nextIndex } = renderNestedList(lines, i);
        container.appendChild(element);
        i = nextIndex;
        continue;
      }

      const paragraphLines = [];
      while (
        i < lines.length &&
        lines[i].trim() &&
        !lines[i].trim().startsWith("```") &&
        !isHorizontalRule(lines[i].trim()) &&
        !/^(#{1,6})\s+/.test(lines[i].trim()) &&
        !matchStandaloneHeading(lines[i].trim()) &&
        !lines[i].trim().startsWith(">") &&
        !parseListLine(lines[i]) &&
        !(isTableRow(lines[i]) && i + 1 < lines.length && isTableSeparator(lines[i + 1]))
      ) {
        paragraphLines.push(lines[i].trimEnd());
        i += 1;
      }

      const joined = paragraphLines.join("\n").trim();
      const isSourceLine = /^(?:fuente|referencia\s+documental)\s*:/i.test(joined);
      const isCalloutLine = /^(?:importante|nota|consideración|advertencia)\s*:/i.test(joined);

      const p = document.createElement("p");
      paragraphLines.forEach((pLine, idx) => {
        if (idx > 0) {
          p.appendChild(document.createElement("br"));
        }
        appendInlineMarkdown(p, pLine);
      });

      if (isSourceLine) {
        const box = document.createElement("div");
        box.className = "callout-block is-source";
        box.appendChild(p);
        container.appendChild(box);
      } else if (isCalloutLine) {
        const box = document.createElement("div");
        box.className = "callout-block is-note";
        box.appendChild(p);
        container.appendChild(box);
      } else {
        container.appendChild(p);
      }
    }

    return container;
  }

  window.GootWorkMarkdown = {
    renderSafeMarkdown,
    matchStandaloneHeading,
    formatReadableManualNames,
  };
})();

