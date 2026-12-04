(() => {
  "use strict";

  const MAX_CHARS = 4000;
  const MAX_TITLE_CHARS = 40;
  const CHAT_TIMEOUT_MS = 55000;
  const THEME_STORAGE_KEY = "gootwork_theme";

  const AGENT_CONFIG = {
    people: {
      id: "people",
      shortLabel: "People",
      name: "GootWork People",
      area: "Recursos Humanos",
      slogan: "Tu bienestar laboral, nuestra prioridad",
      description: "Asistente especializado en consultas laborales y administrativas.",
      suggestions: [
        "¿Cómo puedo solicitar mis vacaciones?",
        "¿Qué beneficios laborales ofrece GootWork?",
        "¿Qué debo hacer si llego tarde al trabajo?",
        "¿Cómo puedo solicitar un permiso personal?",
      ],
    },
    support: {
      id: "support",
      shortLabel: "Support",
      name: "GootWork Support",
      area: "Soporte Técnico y Atención al Cliente",
      slogan: "Soluciones inteligentes, soporte eficiente",
      description:
        "Asistente especializado en incidencias y servicios tecnológicos (con consultas de tickets en tiempo real).",
      suggestions: [
        "¿Cuál es el estado del ticket TK-001?",
        "¿Qué incidencias están pendientes?",
        "¿Cuántos tickets críticos existen?",
        "¿Cómo puedo registrar una incidencia técnica?",
      ],
    },
  };

  function getOrCreateTabSessionId() {
    try {
      const existing = window.sessionStorage.getItem("gootwork_tab_sid");
      if (existing) {
        return existing;
      }
      const created = generateId("tab");
      window.sessionStorage.setItem("gootwork_tab_sid", created);
      return created;
    } catch (_err) {
      return generateId("tab");
    }
  }

  /* Estado de sesión con recuperación de historial desde el backend */
  const state = {
    tabSessionId: getOrCreateTabSessionId(),
    activeAgent: "people",
    activeConversationId: null,
    conversations: [],
    isSending: false,
    pendingConversationId: null,
    activeRequestToken: null,
    openDropdownId: null,
  };

  const dom = {
    html: document.documentElement,
    newChatBtn: document.getElementById("new-chat-btn"),
    agentCards: Array.from(document.querySelectorAll(".agent-card")),
    historyEmpty: document.getElementById("history-empty"),
    historyList: document.getElementById("history-list"),
    historyFooterActions: document.getElementById("history-footer-actions"),
    clearHistoryBtn: document.getElementById("clear-history-btn"),
    activeAgentIcon: document.getElementById("active-agent-icon"),
    activeAgentName: document.getElementById("active-agent-name"),
    activeAgentSpecialty: document.getElementById("active-agent-specialty"),
    serverStatus: document.getElementById("server-status"),
    serverStatusText: document.getElementById("server-status-text"),
    themeToggleBtn: document.getElementById("theme-toggle-btn"),
    infoBtn: document.getElementById("info-btn"),
    infoDialog: document.getElementById("info-dialog"),
    infoCloseBtn: document.getElementById("info-close-btn"),
    infoVersion: document.getElementById("info-version"),
    prototypeVersion: document.getElementById("prototype-version"),
    chatScrollArea: document.getElementById("chat-scroll-area"),
    welcomeScreen: document.getElementById("welcome-screen"),
    welcomeIcon: document.getElementById("welcome-icon"),
    welcomeTitle: document.getElementById("welcome-title"),
    welcomeSpecialty: document.getElementById("welcome-specialty"),
    welcomeSlogan: document.getElementById("welcome-slogan"),
    welcomeDescription: document.getElementById("welcome-description"),
    suggestedGrid: document.getElementById("suggested-grid"),
    messagesList: document.getElementById("messages-list"),
    processingIndicator: document.getElementById("processing-indicator"),
    processingText: document.getElementById("processing-text"),
    composerForm: document.getElementById("composer-form"),
    messageInput: document.getElementById("message-input"),
    sendBtn: document.getElementById("send-btn"),
    charCounter: document.getElementById("char-counter"),
  };

  function generateId(prefix) {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return `${prefix}_${window.crypto.randomUUID()}`;
    }
    return `${prefix}_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
  }

  function formatTime(timestampMs) {
    return new Date(timestampMs).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function buildConversationTitle(firstMessage) {
    const normalized = String(firstMessage || "").replace(/\s+/g, " ").trim();
    if (normalized.length <= MAX_TITLE_CHARS) {
      return normalized;
    }
    return `${normalized.slice(0, MAX_TITLE_CHARS - 3).trimEnd()}...`;
  }

  function getConversationById(conversationId) {
    return state.conversations.find((conv) => conv.id === conversationId) || null;
  }

  function createAgentSvg(agentId, size) {
    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("width", String(size));
    svg.setAttribute("height", String(size));
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "2");
    svg.setAttribute("aria-hidden", "true");

    if (agentId === "people") {
      const p1 = document.createElementNS(svgNS, "path");
      p1.setAttribute("d", "M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2");
      const c1 = document.createElementNS(svgNS, "circle");
      c1.setAttribute("cx", "9");
      c1.setAttribute("cy", "7");
      c1.setAttribute("r", "4");
      const p2 = document.createElementNS(svgNS, "path");
      p2.setAttribute("d", "M23 21v-2a4 4 0 0 0-3-3.87");
      const p3 = document.createElementNS(svgNS, "path");
      p3.setAttribute("d", "M16 3.13a4 4 0 0 1 0 7.75");
      svg.append(p1, c1, p2, p3);
    } else {
      const p1 = document.createElementNS(svgNS, "path");
      p1.setAttribute("d", "M3 18v-6a9 9 0 0 1 18 0v6");
      const p2 = document.createElementNS(svgNS, "path");
      p2.setAttribute(
        "d",
        "M21 19a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3zM3 19a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2H3z"
      );
      svg.append(p1, p2);
    }
    return svg;
  }

  function renderSafeMarkdown(markdownText) {
    if (window.GootWorkMarkdown && typeof window.GootWorkMarkdown.renderSafeMarkdown === "function") {
      return window.GootWorkMarkdown.renderSafeMarkdown(markdownText);
    }
    const fallback = document.createElement("div");
    fallback.className = "markdown-body";
    fallback.textContent = String(markdownText || "");
    return fallback;
  }

  function createCopyIconSvg() {
    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("width", "14");
    svg.setAttribute("height", "14");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "2");
    svg.setAttribute("aria-hidden", "true");
    const rect = document.createElementNS(svgNS, "rect");
    rect.setAttribute("x", "9");
    rect.setAttribute("y", "9");
    rect.setAttribute("width", "13");
    rect.setAttribute("height", "13");
    rect.setAttribute("rx", "2");
    const path = document.createElementNS(svgNS, "path");
    path.setAttribute("d", "M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1");
    svg.append(rect, path);
    return svg;
  }

  function normalizeCssSlug(value) {
    return String(value || "")
      .trim()
      .toLowerCase()
      .replace(/\s+/g, "-");
  }

  function renderTicketCards(tickets) {
    const grid = document.createElement("div");
    grid.className = "tickets-grid";
    tickets.forEach((t) => {
      const card = document.createElement("article");
      card.className = "ticket-card";

      const top = document.createElement("div");
      top.className = "ticket-card-top";

      const idSpan = document.createElement("span");
      idSpan.className = "ticket-id";
      idSpan.textContent = t.ticket_id || "Ticket";

      const badges = document.createElement("div");
      badges.className = "ticket-badges";

      if (t.status) {
        const stBadge = document.createElement("span");
        stBadge.className = `ticket-badge status-${normalizeCssSlug(t.status)}`;
        stBadge.textContent = t.status;
        badges.appendChild(stBadge);
      }

      if (t.priority) {
        const prBadge = document.createElement("span");
        prBadge.className = `ticket-badge priority-${normalizeCssSlug(t.priority)}`;
        prBadge.textContent = t.priority;
        badges.appendChild(prBadge);
      }

      top.append(idSpan, badges);
      card.appendChild(top);

      if (t.subject) {
        const subj = document.createElement("h4");
        subj.className = "ticket-subject";
        subj.textContent = t.subject;
        card.appendChild(subj);
      }

      const metaGrid = document.createElement("div");
      metaGrid.className = "ticket-meta-grid";
      if (t.category) {
        const cat = document.createElement("span");
        cat.textContent = `Categoría: ${t.category}`;
        metaGrid.appendChild(cat);
      }
      if (t.assigned_to) {
        const tech = document.createElement("span");
        tech.textContent = `Responsable: ${t.assigned_to}`;
        metaGrid.appendChild(tech);
      }
      if (t.updated_at) {
        const upd = document.createElement("span");
        upd.textContent = `Actualizado: ${t.updated_at}`;
        metaGrid.appendChild(upd);
      }
      card.appendChild(metaGrid);
      grid.appendChild(card);
    });
    return grid;
  }

  /* Conservative explicit handoff detection */
  function detectRecommendedHandoff(currentAgentId, replyText) {
    const normalized = String(replyText || "");
    if (currentAgentId === "people") {
      const recommendsSupport =
        /(?:puedes|debes|te recomiendo|sugiero|invito a)\s+(?:seleccionar|consultar|acudir|dirigirte|contactar)\s+(?:a|con)\s+gootwork\s*support/i.test(
          normalized
        ) ||
        /selecciona(?:r)?\s+a\s+gootwork\s*support/i.test(normalized);
      return recommendsSupport ? "support" : null;
    }

    if (currentAgentId === "support") {
      const recommendsPeople =
        /(?:puedes|debes|te recomiendo|sugiero|invito a)\s+(?:seleccionar|consultar|acudir|dirigirte|contactar)\s+(?:a|con)\s+gootwork\s*people/i.test(
          normalized
        ) ||
        /selecciona(?:r)?\s+a\s+gootwork\s*people/i.test(normalized);
      return recommendsPeople ? "people" : null;
    }

    return null;
  }

  function applyTheme(theme) {
    dom.html.setAttribute("data-theme", theme);
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch (_err) {
      // Ignora si el almacenamiento está restringido
    }
  }

  function initTheme() {
    let saved = null;
    try {
      saved = window.localStorage.getItem(THEME_STORAGE_KEY);
    } catch (_err) {
      saved = null;
    }
    if (saved === "dark" || saved === "light") {
      applyTheme(saved);
      return;
    }
    const prefersDark =
      window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    applyTheme(prefersDark ? "dark" : "light");
  }

  function scrollToBottomIfNearBottom(force = false) {
    const el = dom.chatScrollArea;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    if (force || distanceFromBottom < 140) {
      el.scrollTop = el.scrollHeight;
    }
  }

  function updateComposerState() {
    const value = dom.messageInput.value;
    const trimmedLength = value.trim().length;
    const rawLength = value.length;

    dom.charCounter.textContent = `${rawLength} / ${MAX_CHARS}`;
    dom.charCounter.classList.toggle("is-limit", rawLength >= MAX_CHARS);

    dom.sendBtn.disabled = state.isSending || trimmedLength === 0 || rawLength > MAX_CHARS;

    dom.messageInput.style.height = "auto";
    dom.messageInput.style.height = `${Math.min(dom.messageInput.scrollHeight, 160)}px`;
  }

  function syncProcessingIndicator() {
    const shouldShow =
      state.isSending &&
      state.activeConversationId !== null &&
      state.pendingConversationId === state.activeConversationId;

    dom.processingIndicator.hidden = !shouldShow;
    if (shouldShow) {
      const agent = AGENT_CONFIG[state.activeAgent];
      dom.processingText.textContent = `${agent.name} está procesando tu consulta...`;
      scrollToBottomIfNearBottom(true);
    }
  }

  function renderAgentIdentity() {
    const agent = AGENT_CONFIG[state.activeAgent];
    dom.html.setAttribute("data-agent", agent.id);

    dom.agentCards.forEach((card) => {
      const isSelected = card.dataset.agentId === agent.id;
      card.classList.toggle("is-active", isSelected);
      card.setAttribute("aria-checked", String(isSelected));
    });

    dom.activeAgentIcon.replaceChildren(createAgentSvg(agent.id, 20));
    dom.activeAgentName.textContent = agent.name;
    dom.activeAgentSpecialty.textContent = agent.id === "support" ? "Asistencia sobre servicios tecnológicos, diagnóstico básico, accesos, incidencias y consulta dinámica de tickets." : "Orientación sobre vacaciones, permisos, horarios, beneficios, incorporación y normativa interna de GootWork S.A.C.";

    dom.welcomeIcon.replaceChildren(createAgentSvg(agent.id, 28));
    dom.welcomeTitle.textContent = "Bienvenido a " + agent.name;
    dom.welcomeSpecialty.textContent = agent.area;
    dom.welcomeSlogan.textContent = agent.slogan;
    dom.welcomeDescription.textContent = agent.description;

    dom.messageInput.placeholder = `Escribe tu consulta para ${agent.name}...`;

    const fragment = document.createDocumentFragment();
    agent.suggestions.forEach((question) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "suggested-btn";
      btn.textContent = question;
      btn.addEventListener("click", () => {
        if (!state.isSending) {
          sendMessage(question);
        }
      });
      fragment.appendChild(btn);
    });
    dom.suggestedGrid.replaceChildren(fragment);
  }

  function renderHistoryList() {
    const sorted = [...state.conversations].sort((a, b) => b.updatedAt - a.updatedAt);
    const hasConversations = sorted.length > 0;

    dom.historyEmpty.hidden = hasConversations;
    dom.historyList.hidden = !hasConversations;
    dom.historyFooterActions.hidden = !hasConversations;

    if (!hasConversations) {
      dom.historyList.replaceChildren();
      return;
    }

    const fragment = document.createDocumentFragment();
    sorted.forEach((conv) => {
      const agent = AGENT_CONFIG[conv.agentId] || AGENT_CONFIG.people;
      const item = document.createElement("div");
      item.className = "history-item";
      item.setAttribute("role", "listitem");
      if (conv.id === state.activeConversationId) {
        item.classList.add("is-active");
      }

      const selectBtn = document.createElement("button");
      selectBtn.type = "button";
      selectBtn.className = "history-item-btn";
      selectBtn.addEventListener("click", () => {
        state.openDropdownId = null;
        selectConversation(conv.id);
      });

      const iconWrap = document.createElement("span");
      iconWrap.className = `history-item-icon agent-icon-${agent.id}`;
      iconWrap.appendChild(createAgentSvg(agent.id, 14));

      const content = document.createElement("span");
      content.className = "history-item-content";

      const title = document.createElement("span");
      title.className = "history-item-title";
      title.textContent = conv.title;
      title.title = conv.title;

      const meta = document.createElement("span");
      meta.className = "history-item-meta";
      meta.textContent = `${agent.shortLabel} · ${formatTime(conv.updatedAt)}`;

      content.append(title, meta);
      selectBtn.append(iconWrap, content);

      const menuBtn = document.createElement("button");
      menuBtn.type = "button";
      menuBtn.className = "history-menu-btn";
      menuBtn.setAttribute("aria-label", `Opciones para ${conv.title}`);
      menuBtn.setAttribute("aria-expanded", String(state.openDropdownId === conv.id));
      const dotsSvg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      dotsSvg.setAttribute("viewBox", "0 0 24 24");
      dotsSvg.setAttribute("width", "15");
      dotsSvg.setAttribute("height", "15");
      dotsSvg.setAttribute("fill", "currentColor");
      dotsSvg.setAttribute("aria-hidden", "true");
      [5, 12, 19].forEach((cy) => {
        const c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
        c.setAttribute("cx", "12");
        c.setAttribute("cy", String(cy));
        c.setAttribute("r", "1.8");
        dotsSvg.appendChild(c);
      });
      menuBtn.appendChild(dotsSvg);
      menuBtn.addEventListener("click", (event) => {
        event.stopPropagation();
        state.openDropdownId = state.openDropdownId === conv.id ? null : conv.id;
        renderHistoryList();
      });

      item.append(selectBtn, menuBtn);

      if (state.openDropdownId === conv.id) {
        const dropdown = document.createElement("div");
        dropdown.className = "history-dropdown";
        dropdown.setAttribute("role", "menu");

        const renameBtn = document.createElement("button");
        renameBtn.type = "button";
        renameBtn.className = "history-dropdown-item";
        renameBtn.setAttribute("role", "menuitem");
        renameBtn.textContent = "Cambiar nombre";
        renameBtn.addEventListener("click", (event) => {
          event.stopPropagation();
          state.openDropdownId = null;
          renameConversation(conv.id);
        });

        const deleteBtn = document.createElement("button");
        deleteBtn.type = "button";
        deleteBtn.className = "history-dropdown-item is-danger";
        deleteBtn.setAttribute("role", "menuitem");
        deleteBtn.textContent = "Eliminar conversación";
        deleteBtn.addEventListener("click", (event) => {
          event.stopPropagation();
          state.openDropdownId = null;
          deleteConversation(conv.id);
        });

        dropdown.append(renameBtn, deleteBtn);
        item.appendChild(dropdown);
      }

      fragment.appendChild(item);
    });

    dom.historyList.replaceChildren(fragment);
  }

  function createUserMessageElement(msg) {
    const row = document.createElement("article");
    row.className = "message-row is-user";

    const bubble = document.createElement("div");
    bubble.className = "message-bubble";
    bubble.textContent = msg.content;

    const meta = document.createElement("div");
    meta.className = "message-meta";
    meta.textContent = msg.timestamp;

    row.append(bubble, meta);
    return row;
  }

  function createAssistantMessageElement(agentId, msg) {
    const agent = AGENT_CONFIG[agentId];
    const row = document.createElement("article");
    row.className = "message-row is-agent";

    const sender = document.createElement("div");
    sender.className = "message-sender";
    const senderIcon = document.createElement("span");
    senderIcon.className = "message-sender-icon";
    senderIcon.appendChild(createAgentSvg(agentId, 16));
    const senderName = document.createElement("span");
    senderName.textContent = agent.name;
    sender.append(senderIcon, senderName);

    const bubble = document.createElement("div");
    bubble.className = "message-bubble";
    bubble.appendChild(renderSafeMarkdown(msg.content));

    if (Array.isArray(msg.tickets) && msg.tickets.length > 0) {
      bubble.appendChild(renderTicketCards(msg.tickets));
    }

    const handoffTarget = detectRecommendedHandoff(agentId, msg.content);
    if (handoffTarget && AGENT_CONFIG[handoffTarget]) {
      const handoffWrap = document.createElement("div");
      handoffWrap.className = "handoff-container";
      const handoffBtn = document.createElement("button");
      handoffBtn.type = "button";
      handoffBtn.className = "handoff-btn";
      handoffBtn.textContent = `Ir a ${AGENT_CONFIG[handoffTarget].name}`;
      handoffBtn.addEventListener("click", () => {
        switchAgent(handoffTarget);
      });
      handoffWrap.appendChild(handoffBtn);
      bubble.appendChild(handoffWrap);
    }

    const meta = document.createElement("div");
    meta.className = "message-meta";

    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "copy-btn";
    const copyLabel = document.createElement("span");
    copyLabel.textContent = "Copiar";
    copyBtn.append(createCopyIconSvg(), copyLabel);
    copyBtn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(msg.content);
        copyLabel.textContent = "Copiado";
        window.setTimeout(() => {
          copyLabel.textContent = "Copiar";
        }, 1800);
      } catch (_err) {
        copyLabel.textContent = "No disponible";
      }
    });

    const timing = document.createElement("span");
    const ms = Number(msg.responseTimeMs || 0);
    timing.textContent = `Tiempo: ${(ms / 1000).toFixed(2)} s (${ms} ms)`;

    const timeSpan = document.createElement("span");
    timeSpan.textContent = msg.timestamp;

    meta.append(copyBtn, timing, timeSpan);
    if (msg.sourceType === "tickets_db") {
      const sourceBadge = document.createElement("span");
      sourceBadge.className = "source-badge";
      sourceBadge.textContent = "Fuente: Registro de incidencias GootWork";
      meta.appendChild(sourceBadge);
    }
    row.append(sender, bubble, meta);
    return row;
  }

  function createErrorMessageElement(agentId, msg) {
    const row = document.createElement("article");
    row.className = "message-row is-error";
    row.setAttribute("role", "alert");

    const bubble = document.createElement("div");
    bubble.className = "message-bubble";
    bubble.textContent = msg.content;

    const meta = document.createElement("div");
    meta.className = "message-meta";

    if (msg.retryText) {
      const retryBtn = document.createElement("button");
      retryBtn.type = "button";
      retryBtn.className = "retry-btn";
      retryBtn.textContent = "Reintentar";
      retryBtn.addEventListener("click", () => {
        if (!state.isSending && state.activeAgent === agentId) {
          sendMessage(msg.retryText, { skipUserEcho: true });
        }
      });
      meta.appendChild(retryBtn);
    }

    row.append(bubble, meta);
    return row;
  }

  function renderActiveConversation() {
    const conv = getConversationById(state.activeConversationId);
    if (!conv || conv.messages.length === 0) {
      dom.messagesList.replaceChildren();
      dom.messagesList.hidden = true;
      dom.welcomeScreen.hidden = false;
      syncProcessingIndicator();
      return;
    }

    dom.welcomeScreen.hidden = true;
    dom.messagesList.hidden = false;

    const fragment = document.createDocumentFragment();
    conv.messages.forEach((msg) => {
      if (msg.role === "user") {
        fragment.appendChild(createUserMessageElement(msg));
      } else if (msg.role === "assistant") {
        fragment.appendChild(createAssistantMessageElement(conv.agentId, msg));
      } else {
        fragment.appendChild(createErrorMessageElement(conv.agentId, msg));
      }
    });

    dom.messagesList.replaceChildren(fragment);
    syncProcessingIndicator();
    scrollToBottomIfNearBottom(true);
  }

  function startNewConversation() {
    state.activeConversationId = null;
    state.openDropdownId = null;
    dom.messageInput.value = "";
    updateComposerState();
    renderHistoryList();
    renderActiveConversation();
    dom.messageInput.focus();
  }

  function switchAgent(agentId) {
    if (!AGENT_CONFIG[agentId]) {
      return;
    }
    state.activeAgent = agentId;
    state.activeConversationId = null;
    state.openDropdownId = null;
    renderAgentIdentity();
    renderHistoryList();
    renderActiveConversation();
    updateComposerState();
    dom.messageInput.focus();
  }

  function selectConversation(conversationId) {
    const conv = getConversationById(conversationId);
    if (!conv) {
      return;
    }
    state.activeConversationId = conv.id;
    state.activeAgent = conv.agentId;
    renderAgentIdentity();
    renderHistoryList();
    renderActiveConversation();
    updateComposerState();
  }

  function renameConversation(conversationId) {
    const conv = getConversationById(conversationId);
    if (!conv) {
      return;
    }
    const nextTitle = window.prompt("Nuevo nombre para la conversación:", conv.title);
    if (nextTitle === null) {
      renderHistoryList();
      return;
    }
    const cleaned = nextTitle.replace(/\s+/g, " ").trim();
    if (!cleaned) {
      window.alert("El nombre de la conversación no puede estar vacío.");
      renderHistoryList();
      return;
    }
    if (cleaned.length > 80) {
      window.alert("El nombre no puede superar los 80 caracteres.");
      renderHistoryList();
      return;
    }
    conv.title = cleaned;
    if (conv.backendConversationId) {
      fetch(`/api/conversations/${encodeURIComponent(conv.backendConversationId)}`, {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          "X-Session-ID": state.tabSessionId,
        },
        body: JSON.stringify({ title: cleaned }),
      }).catch(() => {});
    }
    renderHistoryList();
  }

  function deleteConversation(conversationId) {
    const conv = getConversationById(conversationId);
    if (!conv) {
      return;
    }
    const confirmed = window.confirm(
      `¿Eliminar la conversación "${conv.title}" del historial de sesión?`
    );
    if (!confirmed) {
      renderHistoryList();
      return;
    }
    if (conv.backendConversationId) {
      fetch(`/api/conversations/${encodeURIComponent(conv.backendConversationId)}`, {
        method: "DELETE",
        headers: { "X-Session-ID": state.tabSessionId },
      }).catch(() => {});
    }
    state.conversations = state.conversations.filter((item) => item.id !== conversationId);
    if (state.activeConversationId === conversationId) {
      state.activeConversationId = null;
      renderActiveConversation();
    }
    renderHistoryList();
  }

  function clearAllHistory() {
    if (state.conversations.length === 0) {
      return;
    }
    const confirmed = window.confirm(
      "¿Limpiar todo el historial de conversaciones de esta sesión?"
    );
    if (!confirmed) {
      return;
    }
    fetch("/api/conversations", {
      method: "DELETE",
      headers: { "X-Session-ID": state.tabSessionId },
    }).catch(() => {});
    state.conversations = [];
    state.activeConversationId = null;
    state.openDropdownId = null;
    renderHistoryList();
    renderActiveConversation();
  }

  function mapErrorMessage(status, apiError) {
    const code = apiError?.code;
    if (code === "AUTH_UNAVAILABLE" || code === "AUTHORIZATION_ERROR") {
      return "La autenticación o autorización con Microsoft Foundry no está disponible en este momento.";
    }
    if (status === 429 || code === "RATE_LIMIT_EXCEEDED") {
      return "Se alcanzó el límite de solicitudes del servicio. Espera unos segundos e intenta nuevamente.";
    }
    if (status === 504 || code === "GATEWAY_TIMEOUT") {
      return "El agente tardó demasiado en responder y se agotó el tiempo de espera.";
    }
    if (status === 502 || code === "FOUNDRY_CONNECTION_ERROR" || code === "FOUNDRY_BAD_GATEWAY") {
      return "Error de comunicación con Microsoft Foundry. Intenta nuevamente.";
    }
    if (status === 400 && apiError?.message) {
      return apiError.message;
    }
    return apiError?.message || "Ocurrió un error inesperado al procesar tu consulta.";
  }

  async function sendMessage(rawText, options = {}) {
    const cleaned = String(rawText || "").trim();
    if (!cleaned || cleaned.length > MAX_CHARS || state.isSending) {
      return;
    }

    const now = Date.now();
    let targetConv = getConversationById(state.activeConversationId);

    if (!targetConv || targetConv.agentId !== state.activeAgent) {
      targetConv = {
        id: generateId("conv"),
        backendConversationId: null,
        agentId: state.activeAgent,
        title: buildConversationTitle(cleaned),
        createdAt: now,
        updatedAt: now,
        messages: [],
      };
      state.conversations.push(targetConv);
      state.activeConversationId = targetConv.id;
    }

    if (!options.skipUserEcho) {
      targetConv.messages.push({
        id: generateId("msg"),
        role: "user",
        content: cleaned,
        timestamp: formatTime(now),
        responseTimeMs: null,
        retryText: null,
      });
      targetConv.updatedAt = now;
      dom.messageInput.value = "";
    }

    const requestToken = generateId("req");
    const requestConvId = targetConv.id;
    const requestAgent = targetConv.agentId;

    state.isSending = true;
    state.pendingConversationId = requestConvId;
    state.activeRequestToken = requestToken;

    renderHistoryList();
    renderActiveConversation();
    updateComposerState();

    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => controller.abort(), CHAT_TIMEOUT_MS);

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Session-ID": state.tabSessionId,
        },
        body: JSON.stringify({
          agent: requestAgent,
          message: cleaned,
          conversation_id: targetConv.backendConversationId || null,
        }),
        signal: controller.signal,
      });

      let payload = null;
      try {
        payload = await response.json();
      } catch (_err) {
        payload = null;
      }

      /* Si el usuario eliminó la conversación mientras esperaba, no recrearla */
      const originConv = getConversationById(requestConvId);
      if (!originConv) {
        return;
      }

      if (payload?.conversation_id) {
        originConv.backendConversationId = payload.conversation_id;
      }

      const replyTime = Date.now();
      if (!response.ok || !payload?.success) {
        originConv.messages.push({
          id: generateId("msg"),
          role: "error",
          content: mapErrorMessage(response.status, payload?.error),
          timestamp: formatTime(replyTime),
          responseTimeMs: null,
          retryText: cleaned,
        });
      } else {
        originConv.messages.push({
          id: generateId("msg"),
          role: "assistant",
          content: payload.reply,
          timestamp: formatTime(replyTime),
          responseTimeMs: payload.response_time_ms,
          sourceType: payload.source_type || null,
          tickets: Array.isArray(payload.tickets) ? payload.tickets : null,
          retryText: null,
        });
      }
      originConv.updatedAt = replyTime;
      renderHistoryList();

      if (state.activeConversationId === requestConvId) {
        renderActiveConversation();
      }
    } catch (err) {
      const originConv = getConversationById(requestConvId);
      if (!originConv) {
        return;
      }
      const errTime = Date.now();
      const errMessage =
        err && err.name === "AbortError"
          ? "Tiempo de espera agotado en la solicitud al servidor local."
          : "No se pudo conectar con el servidor local Flask. Verifica que app.py esté activo.";

      originConv.messages.push({
        id: generateId("msg"),
        role: "error",
        content: errMessage,
        timestamp: formatTime(errTime),
        responseTimeMs: null,
        retryText: cleaned,
      });
      originConv.updatedAt = errTime;
      renderHistoryList();

      if (state.activeConversationId === requestConvId) {
        renderActiveConversation();
      }
    } finally {
      window.clearTimeout(timeoutId);
      if (state.activeRequestToken === requestToken) {
        state.isSending = false;
        state.pendingConversationId = null;
        state.activeRequestToken = null;
        syncProcessingIndicator();
        updateComposerState();
      }
    }
  }

  async function checkServerHealth() {
    try {
      const response = await fetch("/api/health", { cache: "no-store" });
      if (!response.ok) {
        throw new Error("health_error");
      }
      const data = await response.json();
      dom.serverStatus.classList.remove("is-offline");
      dom.serverStatus.classList.add("is-online");
      dom.serverStatusText.textContent = "Servidor local: Conectado";
      if (data?.version) {
        dom.prototypeVersion.textContent = "● Backend activo";
        dom.infoVersion.textContent = `v${data.version}`;
      }
    } catch (_err) {
      dom.serverStatus.classList.remove("is-online");
      dom.serverStatus.classList.add("is-offline");
      dom.serverStatusText.textContent = "Servidor local: No disponible";
    }
  }

  async function loadAgentsCatalog() {
    try {
      const response = await fetch("/api/agents", { cache: "no-store" });
      if (!response.ok) {
        return;
      }
      const data = await response.json();
      for (const item of data?.agents || []) {
        if (item?.id && AGENT_CONFIG[item.id]) {
          AGENT_CONFIG[item.id].name = item.name || AGENT_CONFIG[item.id].name;
          AGENT_CONFIG[item.id].area = item.area || AGENT_CONFIG[item.id].area;
          AGENT_CONFIG[item.id].slogan = item.slogan || AGENT_CONFIG[item.id].slogan;
          AGENT_CONFIG[item.id].description =
            item.description || AGENT_CONFIG[item.id].description;
        }
      }
      renderAgentIdentity();
    } catch (_err) {
      // Mantiene configuración base local si el catálogo no responde
    }
  }

  function bindEvents() {
    dom.agentCards.forEach((card) => {
      card.addEventListener("click", () => {
        switchAgent(card.dataset.agentId);
      });
    });

    dom.newChatBtn.addEventListener("click", startNewConversation);
    dom.clearHistoryBtn.addEventListener("click", clearAllHistory);

    document.addEventListener("click", () => {
      if (state.openDropdownId !== null) {
        state.openDropdownId = null;
        renderHistoryList();
      }
    });

    dom.themeToggleBtn.addEventListener("click", () => {
      const current = dom.html.getAttribute("data-theme") === "dark" ? "dark" : "light";
      applyTheme(current === "dark" ? "light" : "dark");
    });

    dom.infoBtn.addEventListener("click", () => {
      if (typeof dom.infoDialog.showModal === "function") {
        dom.infoDialog.showModal();
      }
    });

    dom.infoCloseBtn.addEventListener("click", () => {
      dom.infoDialog.close();
    });

    dom.infoDialog.addEventListener("click", (event) => {
      if (event.target === dom.infoDialog) {
        dom.infoDialog.close();
      }
    });

    dom.messageInput.addEventListener("input", updateComposerState);

    dom.messageInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        if (!dom.sendBtn.disabled) {
          sendMessage(dom.messageInput.value);
        }
      }
    });

    dom.composerForm.addEventListener("submit", (event) => {
      event.preventDefault();
      sendMessage(dom.messageInput.value);
    });
  }

  async function ensureDemoAccess() {
    try {
      const stResp = await fetch("/api/auth/status");
      if (!stResp.ok) {
        return true;
      }
      const stData = await stResp.json();
      if (!stData.demo_auth_required || stData.authenticated) {
        return true;
      }
      const code = window.prompt("Ingrese el código de acceso de demostración:");
      if (!code) {
        return false;
      }
      const authResp = await fetch("/api/auth/demo", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code: code.trim() }),
      });
      if (!authResp.ok) {
        window.alert("Código de acceso inválido.");
        return false;
      }
      return true;
    } catch (_err) {
      return true;
    }
  }

  async function loadPersistedConversations() {
    try {
      const ok = await ensureDemoAccess();
      if (!ok) {
        return;
      }
      const resp = await fetch("/api/conversations", {
        headers: { "X-Session-ID": state.tabSessionId },
      });
      if (!resp.ok) {
        return;
      }
      const data = await resp.json();
      if (!data.success || !Array.isArray(data.conversations) || data.conversations.length === 0) {
        return;
      }
      state.conversations = data.conversations.map((c) => ({
        id: c.id,
        backendConversationId: c.id,
        agentId: c.agentId,
        title: c.title || "Nueva conversación",
        createdAt: c.createdAt || Date.now(),
        updatedAt: c.updatedAt || Date.now(),
        messages: Array.isArray(c.messages) ? c.messages : [],
      }));
      const first = state.conversations[0];
      if (first) {
        state.activeConversationId = first.id;
        state.activeAgent = first.agentId || "people";
      }
      renderAgentIdentity();
      renderHistoryList();
      renderActiveConversation();
    } catch (_err) {
      // Silencioso si el servidor no está disponible aún
    }
  }

  function init() {
    initTheme();
    renderAgentIdentity();
    renderHistoryList();
    renderActiveConversation();
    syncProcessingIndicator();
    updateComposerState();
    bindEvents();
    checkServerHealth();
    loadAgentsCatalog();
    loadPersistedConversations();
  }

  init();
})();
