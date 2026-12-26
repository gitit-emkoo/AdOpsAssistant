(() => {
  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function readCookie(name) {
    const prefix = `${name}=`;
    const parts = document.cookie.split(";").map((p) => p.trim());
    for (const part of parts) {
      if (part.startsWith(prefix)) return decodeURIComponent(part.slice(prefix.length));
    }
    return "";
  }

  /* ---- Global loading bar (brand gradient) ---- */
  let loadingCount = 0;
  let loadingBar = null;
  function ensureLoadingBar() {
    if (loadingBar) return loadingBar;
    loadingBar = document.createElement("div");
    loadingBar.className = "global-loading-bar";
    loadingBar.setAttribute("aria-hidden", "true");
    document.body.appendChild(loadingBar);
    return loadingBar;
  }
  function loadingStart() {
    loadingCount += 1;
    ensureLoadingBar().classList.add("is-active");
  }
  function loadingStop() {
    loadingCount = Math.max(0, loadingCount - 1);
    if (loadingCount === 0 && loadingBar) loadingBar.classList.remove("is-active");
  }
  window.adpulseLoading = { start: loadingStart, stop: loadingStop };

  // Form posts (OAuth connect, report send, token issue, Slack, ...) can
  // take seconds with no visible change; show the bar and lock the button
  // so users do not click again.
  document.addEventListener("submit", (ev) => {
    const form = ev.target;
    if (!(form instanceof HTMLFormElement)) return;
    loadingStart();
    const btn = form.querySelector('button[type="submit"], button:not([type])');
    if (btn && !btn.disabled) {
      btn.disabled = true;
      btn.classList.add("is-loading");
      if (!btn.dataset.originalText) btn.dataset.originalText = btn.textContent;
      btn.textContent = "처리 중...";
    }
  });

  // Same-origin page navigation: show the bar until the next page paints.
  document.addEventListener("click", (ev) => {
    const link = ev.target.closest && ev.target.closest("a[href]");
    if (!link) return;
    const href = link.getAttribute("href") || "";
    if (!href.startsWith("/") || href.startsWith("//")) return;
    if (link.target === "_blank" || ev.metaKey || ev.ctrlKey) return;
    loadingStart();
  });
  window.addEventListener("pageshow", () => {
    loadingCount = 0;
    if (loadingBar) loadingBar.classList.remove("is-active");
    document.querySelectorAll("button.is-loading").forEach((btn) => {
      btn.disabled = false;
      btn.classList.remove("is-loading");
      if (btn.dataset.originalText) btn.textContent = btn.dataset.originalText;
    });
  });

  async function apiFetch(url, options = {}) {
    const headers = new Headers(options.headers || {});
    const csrf = readCookie("adops_csrf");
    if (csrf && !headers.has("X-CSRF-Token")) headers.set("X-CSRF-Token", csrf);
    loadingStart();
    try {
      return await fetch(url, { ...options, headers, credentials: "same-origin" });
    } catch (err) {
      if (typeof window.showNetworkError === "function") {
        window.showNetworkError({
          reason: navigator.onLine === false ? "offline" : "fetch",
        });
      }
      throw err;
    } finally {
      loadingStop();
    }
  }

  async function confirmAsk(message, opts = {}) {
    if (typeof window.showConfirm === "function") {
      return window.showConfirm(message, opts);
    }
    return window.confirm(message);
  }

  /* ---- Icon menus ---- */
  const menus = Array.from(document.querySelectorAll("[data-icon-menu]"));

  function clearPanelPos(panel) {
    if (!panel) return;
    const home = panel._railHome;
    if (home && panel.parentElement !== home) {
      home.appendChild(panel);
    }
    panel.style.position = "";
    panel.style.left = "";
    panel.style.right = "";
    panel.style.top = "";
    panel.style.bottom = "";
    panel.style.minWidth = "";
    panel.style.zIndex = "";
  }

  function placeRailPopPanel(toggle, panel) {
    // Portal to body + fixed — survives sticky rail / overflow clipping
    if (!panel._railHome) panel._railHome = panel.parentElement;
    if (panel.parentElement !== document.body) {
      document.body.appendChild(panel);
    }
    const r = toggle.getBoundingClientRect();
    const width = Math.max(216, panel.offsetWidth || 216);
    let left = r.right + 8;
    if (left + width > window.innerWidth - 8) {
      left = Math.max(8, r.left - width - 8);
    }
    const bottom = Math.max(8, window.innerHeight - r.bottom);
    panel.style.position = "fixed";
    panel.style.left = `${Math.round(left)}px`;
    panel.style.right = "auto";
    panel.style.top = "auto";
    panel.style.bottom = `${Math.round(bottom)}px`;
    panel.style.minWidth = `${width}px`;
    panel.style.zIndex = "4000";
  }

  function closeAll(except) {
    menus.forEach((menu) => {
      if (except && menu === except) return;
      const panel = menu._railPanel || menu.querySelector(".icon-menu__panel");
      const toggle = menu.querySelector("[data-icon-menu-toggle]");
      if (panel) {
        panel.hidden = true;
        clearPanelPos(panel);
      }
      if (toggle) toggle.setAttribute("aria-expanded", "false");
    });
  }
  menus.forEach((menu) => {
    const toggle = menu.querySelector("[data-icon-menu-toggle]");
    const panel = menu.querySelector(".icon-menu__panel");
    if (!toggle || !panel) return;
    menu._railPanel = panel;
    panel._railHome = menu;
    const isRailPop =
      panel.classList.contains("icon-menu__panel--rail-up") ||
      panel.classList.contains("icon-menu__panel--rail-out");
    toggle.addEventListener("click", (ev) => {
      ev.preventDefault();
      ev.stopPropagation();
      const open = panel.hidden;
      closeAll();
      panel.hidden = !open;
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      if (open && isRailPop) {
        requestAnimationFrame(() => placeRailPopPanel(toggle, panel));
      }
    });
    panel.addEventListener("click", (ev) => {
      ev.stopPropagation();
    });
  });
  document.addEventListener("click", () => closeAll());
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") closeAll();
  });
  window.addEventListener(
    "resize",
    () => {
      menus.forEach((menu) => {
        const panel = menu.querySelector(".icon-menu__panel");
        const toggle = menu.querySelector("[data-icon-menu-toggle]");
        if (!panel || !toggle || panel.hidden) return;
        if (
          panel.classList.contains("icon-menu__panel--rail-up") ||
          panel.classList.contains("icon-menu__panel--rail-out")
        ) {
          placeRailPopPanel(toggle, panel);
        }
      });
    },
    { passive: true }
  );

  /* ---- Collapse ---- */
  const rail = document.getElementById("appRail");
  const shell = document.querySelector(".shell");
  const collapseBtn = document.getElementById("railCollapseBtn");
  const COLLAPSE_KEY = "adpulse_rail_collapsed";

  function setCollapsed(on) {
    rail?.classList.toggle("is-collapsed", on);
    shell?.classList.toggle("is-rail-collapsed", on);
    if (collapseBtn) {
      collapseBtn.setAttribute("aria-expanded", on ? "false" : "true");
      collapseBtn.title = on ? "사이드바 펼치기" : "사이드바 접기";
    }
    try {
      localStorage.setItem(COLLAPSE_KEY, on ? "1" : "0");
    } catch {
      /* ignore */
    }
  }

  if (rail && collapseBtn) {
    let initial = false;
    try {
      initial = localStorage.getItem(COLLAPSE_KEY) === "1";
    } catch {
      initial = false;
    }
    setCollapsed(initial);
    collapseBtn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      setCollapsed(!rail.classList.contains("is-collapsed"));
    });
  }

  /* ---- Stickies ---- */
  const STICKY_COLORS = ["yellow", "pink", "blue"];
  const stickyRailList = document.getElementById("stickyRailList");
  const stickyDrawerList = document.getElementById("stickyDrawerList");
  const stickyDrawer = document.getElementById("stickyDrawer");
  const stickyFab = document.getElementById("stickyFab");
  const stickyDrawerClose = document.getElementById("stickyDrawerClose");
  const stickyAddRail = document.getElementById("stickyAddRail");
  const stickyAddDrawer = document.getElementById("stickyAddDrawer");
  let stickyNotes = [];

  const DRAG_GRIP_SVG =
    '<svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true" fill="currentColor">' +
    '<circle cx="5" cy="4" r="1.2"></circle><circle cx="11" cy="4" r="1.2"></circle>' +
    '<circle cx="5" cy="8" r="1.2"></circle><circle cx="11" cy="8" r="1.2"></circle>' +
    '<circle cx="5" cy="12" r="1.2"></circle><circle cx="11" cy="12" r="1.2"></circle>' +
    "</svg>";

  function stickyNoteHtml(note) {
    const color = STICKY_COLORS.includes(note.color) ? note.color : "yellow";
    const body = escapeHtml(note.body || "");
    return `<article class="sticky-note is-${color}" data-sticky-id="${note.id}">
      <button type="button" class="item-drag-handle" draggable="true" title="드래그하여 순서 변경" aria-label="메모 순서 변경">${DRAG_GRIP_SVG}</button>
      <div class="sticky-note__body" contenteditable="true" spellcheck="false" data-sticky-body="${note.id}" data-original="${body}" data-placeholder="여기에 메모를 입력하세요" role="textbox">${body}</div>
      <div class="sticky-note__bar">
        <button type="button" data-sticky-color="${note.id}" title="색 변경">색</button>
        <button type="button" data-sticky-delete="${note.id}" title="삭제">×</button>
      </div>
    </article>`;
  }

  function bindListReorder(root, { itemSelector, idAttr, onReorder }) {
    if (!root || root.dataset.listReorderBound === "1") return;
    root.dataset.listReorderBound = "1";
    const dropLine = document.createElement("div");
    dropLine.className = "list-drop-line";
    dropLine.hidden = true;
    let dragEl = null;
    let beforeEl = null;

    function clearDragUi() {
      root.querySelectorAll(".is-dragging").forEach((el) => el.classList.remove("is-dragging"));
      dropLine.hidden = true;
      if (dropLine.parentElement) dropLine.remove();
      dragEl = null;
      beforeEl = null;
    }

    function items() {
      return Array.from(root.querySelectorAll(itemSelector));
    }

    root.addEventListener("dragstart", (ev) => {
      const handle = ev.target.closest(".item-drag-handle");
      if (!handle || !root.contains(handle)) return;
      const item = handle.closest(itemSelector);
      if (!item) return;
      dragEl = item;
      item.classList.add("is-dragging");
      ev.dataTransfer.effectAllowed = "move";
      try {
        ev.dataTransfer.setData("text/plain", item.getAttribute(idAttr) || "");
      } catch {
        /* ignore */
      }
    });

    root.addEventListener("dragend", () => clearDragUi());

    root.addEventListener("dragover", (ev) => {
      if (!dragEl) return;
      ev.preventDefault();
      ev.dataTransfer.dropEffect = "move";
      const others = items().filter((el) => el !== dragEl);
      beforeEl = null;
      for (const el of others) {
        const rect = el.getBoundingClientRect();
        if (ev.clientY < rect.top + rect.height / 2) {
          beforeEl = el;
          break;
        }
      }
      if (beforeEl) root.insertBefore(dropLine, beforeEl);
      else root.appendChild(dropLine);
      dropLine.hidden = false;
    });

    root.addEventListener("drop", async (ev) => {
      if (!dragEl) return;
      ev.preventDefault();
      if (beforeEl) root.insertBefore(dragEl, beforeEl);
      else root.appendChild(dragEl);
      clearDragUi();
      const orderedIds = items()
        .map((el) => Number(el.getAttribute(idAttr)))
        .filter((n) => Number.isFinite(n));
      if (onReorder) await onReorder(orderedIds);
    });
  }

  function renderStickyLists() {
    const html = stickyNotes.map(stickyNoteHtml).join("");
    if (stickyRailList) stickyRailList.innerHTML = html;
    if (stickyDrawerList) stickyDrawerList.innerHTML = html;
  }

  async function loadStickies() {
    if (!stickyRailList && !stickyDrawerList) return;
    const res = await apiFetch("/api/stickies");
    const data = await res.json().catch(() => null);
    if (!res.ok) return;
    stickyNotes = Array.isArray(data?.items) ? data.items : Array.isArray(data) ? data : [];
    renderStickyLists();
  }

  async function createStickyNote(color = "yellow") {
    const res = await apiFetch("/api/stickies", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ body: "", color }),
    });
    const data = await res.json().catch(() => null);
    if (!res.ok || !data?.item) return;
    stickyNotes.unshift(data.item);
    renderStickyLists();
  }

  async function patchSticky(id, payload) {
    const res = await apiFetch(`/api/stickies/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => null);
    if (!res.ok || !data?.item) return;
    const idx = stickyNotes.findIndex((n) => String(n.id) === String(id));
    if (idx >= 0) stickyNotes[idx] = data.item;
    renderStickyLists();
  }

  function bindStickyRoot(root) {
    if (!root || root.dataset.shellStickyBound === "1") return;
    root.dataset.shellStickyBound = "1";
    root.addEventListener("click", async (event) => {
      const del = event.target.closest("[data-sticky-delete]");
      if (del) {
        const id = del.dataset.stickyDelete;
        const res = await apiFetch(`/api/stickies/${id}`, { method: "DELETE" });
        if (!res.ok) return;
        stickyNotes = stickyNotes.filter((n) => String(n.id) !== String(id));
        renderStickyLists();
        return;
      }
      const colorBtn = event.target.closest("[data-sticky-color]");
      if (colorBtn) {
        const id = colorBtn.dataset.stickyColor;
        const note = stickyNotes.find((n) => String(n.id) === String(id));
        const cur = note?.color || "yellow";
        const next = STICKY_COLORS[(STICKY_COLORS.indexOf(cur) + 1) % STICKY_COLORS.length];
        await patchSticky(id, { color: next });
      }
    });
    root.addEventListener("focusout", async (event) => {
      const bodyEl = event.target.closest("[data-sticky-body]");
      if (!bodyEl) return;
      const id = bodyEl.dataset.stickyBody;
      const next = bodyEl.textContent || "";
      if (next === (bodyEl.dataset.original || "")) return;
      await patchSticky(id, { body: next });
    });
  }

  async function persistStickyOrder(orderedIds) {
    const res = await apiFetch("/api/stickies/reorder", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ordered_ids: orderedIds }),
    });
    const data = await res.json().catch(() => null);
    if (!res.ok || data?.ok === false) return;
    if (Array.isArray(data?.items)) {
      stickyNotes = data.items;
    } else {
      const byId = new Map(stickyNotes.map((n) => [String(n.id), n]));
      stickyNotes = orderedIds.map((id) => byId.get(String(id))).filter(Boolean);
    }
  }

  if (stickyRailList || stickyDrawerList) {
    bindStickyRoot(stickyRailList);
    bindStickyRoot(stickyDrawerList);
    bindListReorder(stickyRailList, {
      itemSelector: ".sticky-note[data-sticky-id]",
      idAttr: "data-sticky-id",
      onReorder: persistStickyOrder,
    });
    bindListReorder(stickyDrawerList, {
      itemSelector: ".sticky-note[data-sticky-id]",
      idAttr: "data-sticky-id",
      onReorder: persistStickyOrder,
    });
    stickyAddRail?.addEventListener("click", () => createStickyNote());
    stickyAddDrawer?.addEventListener("click", () => createStickyNote());
    stickyFab?.addEventListener("click", () => {
      if (!stickyDrawer) return;
      const open = stickyDrawer.classList.contains("is-hidden");
      stickyDrawer.classList.toggle("is-hidden", !open);
      stickyFab.setAttribute("aria-expanded", open ? "true" : "false");
    });
    stickyDrawerClose?.addEventListener("click", () => {
      stickyDrawer?.classList.add("is-hidden");
      stickyFab?.setAttribute("aria-expanded", "false");
    });
    loadStickies();
  }

  /* ---- Today tasks rail ---- */
  const todayRailList = document.getElementById("todayRailList");
  const todayRailAddForm = document.getElementById("todayRailAddForm");
  const todayRailAddInput = document.getElementById("todayRailAddInput");
  let todayTasks = [];
  let todayIsoCache = null;

  function localTodayIso() {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  function todayTaskHtml(task) {
    const done = Boolean(task.completed);
    const occ = escapeHtml(task.occurrence_date || todayIsoCache || "");
    return `<div class="today-rail__item ${done ? "is-done" : ""}" data-task-id="${task.id}">
      <button type="button" class="item-drag-handle" draggable="true" title="드래그하여 순서 변경" aria-label="할 일 순서 변경">${DRAG_GRIP_SVG}</button>
      <label class="today-rail__check">
        <input type="checkbox" data-today-toggle="${task.id}" data-occurrence="${occ}" ${done ? "checked" : ""} />
        <span class="today-rail__title">${escapeHtml(task.title || "")}</span>
      </label>
    </div>`;
  }

  function renderTodayRail() {
    if (!todayRailList) return;
    if (!todayTasks.length) {
      todayRailList.innerHTML = `<div class="today-rail__empty">오늘 할 일이 없습니다</div>`;
      return;
    }
    todayRailList.innerHTML = todayTasks.map(todayTaskHtml).join("");
  }

  async function persistTaskOrder(orderedIds) {
    const res = await apiFetch("/api/tasks/reorder", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ordered_ids: orderedIds }),
    });
    const data = await res.json().catch(() => null);
    if (!res.ok || data?.ok === false) return false;
    const byId = new Map(todayTasks.map((t) => [String(t.id), t]));
    todayTasks = orderedIds.map((id) => byId.get(String(id))).filter(Boolean);
    return true;
  }

  function emitTasksChanged(source) {
    window.dispatchEvent(new CustomEvent("tasks:changed", { detail: { source } }));
  }

  async function loadTodayRail() {
    if (!todayRailList) return;
    const today = localTodayIso();
    todayIsoCache = today;
    const [y, m] = today.split("-").map((n) => Number(n));
    const res = await apiFetch(`/api/tasks/calendar?year=${y}&month=${m}`);
    const data = await res.json().catch(() => null);
    if (!res.ok || !data) return;
    todayTasks = (data.events || []).filter((e) => e.occurrence_date === today);
    renderTodayRail();
  }

  todayRailList?.addEventListener("change", async (event) => {
    const toggle = event.target.closest("[data-today-toggle]");
    if (!toggle) return;
    const id = toggle.dataset.todayToggle;
    const occurrence = toggle.dataset.occurrence || todayIsoCache;
    const done = Boolean(toggle.checked);
    const row = toggle.closest(".today-rail__item");
    row?.classList.toggle("is-done", done);
    const res = await apiFetch(`/api/tasks/${id}/toggle`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ occurrence_date: occurrence, done }),
    });
    const data = await res.json().catch(() => null);
    if (!res.ok || data?.ok === false) {
      toggle.checked = !done;
      row?.classList.toggle("is-done", !done);
      return;
    }
    const item = todayTasks.find((t) => String(t.id) === String(id));
    if (item) item.completed = done;
    emitTasksChanged("rail");
  });

  todayRailAddForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const title = (todayRailAddInput?.value || "").trim();
    if (!title) {
      todayRailAddInput?.focus();
      return;
    }
    const due = localTodayIso();
    const res = await apiFetch("/api/tasks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title,
        category: "schedule",
        due_date: due,
        recurrence: "none",
        visibility: "personal",
      }),
    });
    const data = await res.json().catch(() => null);
    if (!res.ok || data?.ok === false || data?.error) return;
    if (todayRailAddInput) todayRailAddInput.value = "";
    await loadTodayRail();
    emitTasksChanged("rail");
  });

  if (todayRailList) {
    bindListReorder(todayRailList, {
      itemSelector: ".today-rail__item[data-task-id]",
      idAttr: "data-task-id",
      onReorder: async (orderedIds) => {
        const ok = await persistTaskOrder(orderedIds);
        if (ok) emitTasksChanged("rail");
      },
    });
    loadTodayRail();
    window.addEventListener("tasks:changed", (event) => {
      if (event.detail?.source === "rail") return;
      loadTodayRail();
    });
  }

  /* ---- Team ---- */
  let teamState = { has_team: false, active: null, members: [], teams: [] };
  try {
    const boot = document.getElementById("teamBootstrap");
    const parsed = boot ? JSON.parse(boot.textContent || "{}") : {};
    teamState = {
      has_team: Boolean(parsed.has_team),
      active: parsed.active || null,
      members: parsed.members || [],
      teams: parsed.teams || [],
    };
  } catch {
    teamState = { has_team: false, active: null, members: [], teams: [] };
  }

  const teamStatus = document.getElementById("teamStatus");
  const teamLeaveBtn = document.getElementById("teamLeaveBtn");
  const teamModal = document.getElementById("teamModal");
  const teamModalTitle = document.getElementById("teamModalTitle");
  const teamModalCreatePane = document.getElementById("teamModalCreatePane");
  const teamModalJoinPane = document.getElementById("teamModalJoinPane");
  const teamModalStatus = document.getElementById("teamModalStatus");
  const teamModalName = document.getElementById("teamModalName");
  const teamModalCode = document.getElementById("teamModalCode");

  function applyTeamState(data) {
    teamState = {
      has_team: Boolean(data?.has_team),
      active: data?.active || null,
      members: data?.members || [],
      teams: data?.teams || [],
    };
    const has = teamState.has_team && teamState.active;
    if (teamStatus) {
      if (has) {
        const n = teamState.members.length || teamState.active.member_count || 1;
        teamStatus.innerHTML = `<strong>${escapeHtml(teamState.active.name)}</strong><br />코드 <code id="teamInviteCode">${escapeHtml(teamState.active.invite_code)}</code> · ${n}명`;
      } else {
        teamStatus.innerHTML = `팀 없음`;
      }
    }
    if (teamLeaveBtn) teamLeaveBtn.hidden = !has;
    const bar = document.getElementById("teamBar");
    if (bar) bar.dataset.hasTeam = has ? "1" : "0";
    const taskShareRow = document.getElementById("taskShareRow");
    const taskShareTeam = document.getElementById("taskShareTeam");
    if (taskShareRow) {
      taskShareRow.hidden = !has;
      if (taskShareTeam) taskShareTeam.checked = Boolean(has);
    }
  }

  function openTeamModal(mode) {
    if (!teamModal) return;
    teamModal.hidden = false;
    if (teamModalStatus) {
      teamModalStatus.hidden = true;
      teamModalStatus.textContent = "";
    }
    const create = mode === "create";
    if (teamModalTitle) teamModalTitle.textContent = create ? "팀 만들기" : "코드로 참가";
    if (teamModalCreatePane) teamModalCreatePane.hidden = !create;
    if (teamModalJoinPane) teamModalJoinPane.hidden = create;
    if (create) teamModalName?.focus();
    else teamModalCode?.focus();
  }

  function closeTeamModal() {
    if (teamModal) teamModal.hidden = true;
  }

  function showTeamModalStatus(text, isError) {
    if (!teamModalStatus) return;
    teamModalStatus.hidden = false;
    teamModalStatus.textContent = text;
    teamModalStatus.classList.toggle("hint-error", Boolean(isError));
  }

  document.getElementById("teamCreateBtn")?.addEventListener("click", () => openTeamModal("create"));
  document.getElementById("teamJoinBtn")?.addEventListener("click", () => openTeamModal("join"));
  document.getElementById("teamModalClose")?.addEventListener("click", closeTeamModal);
  teamModal?.addEventListener("click", (ev) => {
    if (ev.target === teamModal) closeTeamModal();
  });

  document.getElementById("teamModalCreateSubmit")?.addEventListener("click", async () => {
    const name = (teamModalName?.value || "").trim() || "우리 팀";
    const res = await apiFetch("/api/team", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    });
    const data = await res.json().catch(() => null);
    if (!res.ok || data?.ok === false) {
      showTeamModalStatus(data?.error || "팀 만들기에 실패했습니다.", true);
      return;
    }
    applyTeamState(data);
    const code = data.active?.invite_code || data.team?.invite_code || "";
    showTeamModalStatus(`팀이 만들어졌습니다. 초대 코드: ${code}`, false);
  });

  document.getElementById("teamModalJoinSubmit")?.addEventListener("click", async () => {
    const code = (teamModalCode?.value || "").trim();
    if (!code) {
      showTeamModalStatus("초대 코드를 입력하세요.", true);
      return;
    }
    const res = await apiFetch("/api/team/join", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ invite_code: code }),
    });
    const data = await res.json().catch(() => null);
    if (!res.ok || data?.ok === false) {
      showTeamModalStatus(data?.error || "팀 참가에 실패했습니다.", true);
      return;
    }
    applyTeamState(data);
    closeTeamModal();
    location.reload();
  });

  teamLeaveBtn?.addEventListener("click", async () => {
    const ok = await confirmAsk(
      "현재 팀에서 나갈까요? 내가 공유한 할 일은 개인으로 바뀝니다.",
      { title: "팀 나가기", confirmLabel: "나가기" }
    );
    if (!ok) return;
    const res = await apiFetch("/api/team/leave", { method: "POST" });
    const data = await res.json().catch(() => null);
    if (!res.ok || data?.ok === false) {
      showTeamModalStatus(data?.error || "팀 나가기에 실패했습니다.", true);
      openTeamModal("join");
      return;
    }
    applyTeamState(data);
    location.reload();
  });

  applyTeamState(teamState);

  // Prevent dashboard app.js from double-binding team/stickies when both load.
  window.__adpulseShellReady = true;
})();
