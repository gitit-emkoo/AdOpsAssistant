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

  async function apiFetch(url, options = {}) {
    const headers = new Headers(options.headers || {});
    const csrf = readCookie("adops_csrf");
    if (csrf && !headers.has("X-CSRF-Token")) headers.set("X-CSRF-Token", csrf);
    return fetch(url, { ...options, headers, credentials: "same-origin" });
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

  function stickyNoteHtml(note) {
    const color = STICKY_COLORS.includes(note.color) ? note.color : "yellow";
    const body = escapeHtml(note.body || "");
    return `<article class="sticky-note is-${color}" data-sticky-id="${note.id}">
      <div class="sticky-note__body" contenteditable="true" spellcheck="false" data-sticky-body="${note.id}" data-original="${body}" data-placeholder="여기에 메모를 입력하세요" role="textbox">${body}</div>
      <div class="sticky-note__bar">
        <button type="button" data-sticky-color="${note.id}" title="색 변경">색</button>
        <button type="button" data-sticky-delete="${note.id}" title="삭제">×</button>
      </div>
    </article>`;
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

  if (stickyRailList || stickyDrawerList) {
    bindStickyRoot(stickyRailList);
    bindStickyRoot(stickyDrawerList);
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

  /* ---- Rail block order (memo / today) ---- */
  const railReorder = document.getElementById("railReorder");
  const ORDER_KEY = "adpulse.rail.blockOrder";
  const KNOWN_BLOCKS = ["memo", "today"];

  function readBlockOrder() {
    try {
      const parsed = JSON.parse(localStorage.getItem(ORDER_KEY) || "null");
      if (!Array.isArray(parsed)) return KNOWN_BLOCKS.slice();
      const cleaned = parsed.filter((k) => KNOWN_BLOCKS.includes(k));
      KNOWN_BLOCKS.forEach((k) => {
        if (!cleaned.includes(k)) cleaned.push(k);
      });
      return cleaned;
    } catch {
      return KNOWN_BLOCKS.slice();
    }
  }

  function saveBlockOrder() {
    if (!railReorder) return;
    const order = Array.from(railReorder.querySelectorAll("[data-rail-block]"))
      .map((el) => el.dataset.railBlock)
      .filter((k) => KNOWN_BLOCKS.includes(k));
    try {
      localStorage.setItem(ORDER_KEY, JSON.stringify(order));
    } catch {
      /* ignore */
    }
  }

  function applyBlockOrder(order) {
    if (!railReorder) return;
    (order || readBlockOrder()).forEach((key) => {
      const el = railReorder.querySelector(`[data-rail-block="${key}"]`);
      if (el) railReorder.appendChild(el);
    });
  }

  function initRailReorderDnD() {
    if (!railReorder) return;
    applyBlockOrder(readBlockOrder());

    const dropLine = document.createElement("div");
    dropLine.className = "rail-drop-line";
    dropLine.hidden = true;
    railReorder.appendChild(dropLine);

    let dragKey = null;
    let dropBeforeKey = null;

    function clearDragUi() {
      railReorder.querySelectorAll(".is-dragging").forEach((el) => el.classList.remove("is-dragging"));
      dropLine.hidden = true;
      dragKey = null;
      dropBeforeKey = null;
    }

    function placeDropLine(beforeKey) {
      const blocks = Array.from(railReorder.querySelectorAll("[data-rail-block]"));
      if (!blocks.length) {
        dropLine.hidden = true;
        return;
      }
      let y;
      if (beforeKey) {
        const target = blocks.find((b) => b.dataset.railBlock === beforeKey);
        if (!target) {
          dropLine.hidden = true;
          return;
        }
        y = target.offsetTop - 4;
      } else {
        const last = blocks[blocks.length - 1];
        y = last.offsetTop + last.offsetHeight + 2;
      }
      dropLine.style.top = `${Math.max(0, y)}px`;
      dropLine.hidden = false;
    }

    railReorder.querySelectorAll(".rail-drag-handle").forEach((handle) => {
      handle.addEventListener("dragstart", (ev) => {
        const block = handle.closest("[data-rail-block]");
        if (!block) return;
        dragKey = block.dataset.railBlock;
        block.classList.add("is-dragging");
        ev.dataTransfer.effectAllowed = "move";
        try {
          ev.dataTransfer.setData("text/plain", dragKey);
        } catch {
          /* ignore */
        }
      });
      handle.addEventListener("dragend", () => clearDragUi());
    });

    railReorder.addEventListener("dragover", (ev) => {
      if (!dragKey) return;
      ev.preventDefault();
      ev.dataTransfer.dropEffect = "move";
      const blocks = Array.from(railReorder.querySelectorAll("[data-rail-block]")).filter(
        (b) => b.dataset.railBlock !== dragKey
      );
      if (!blocks.length) return;
      let beforeKey = null;
      for (const block of blocks) {
        const rect = block.getBoundingClientRect();
        const mid = rect.top + rect.height / 2;
        if (ev.clientY < mid) {
          beforeKey = block.dataset.railBlock;
          break;
        }
      }
      dropBeforeKey = beforeKey;
      placeDropLine(beforeKey);
    });

    railReorder.addEventListener("drop", (ev) => {
      if (!dragKey) return;
      ev.preventDefault();
      const dragged = railReorder.querySelector(`[data-rail-block="${dragKey}"]`);
      if (!dragged) {
        clearDragUi();
        return;
      }
      if (dropBeforeKey) {
        const beforeEl = railReorder.querySelector(`[data-rail-block="${dropBeforeKey}"]`);
        if (beforeEl && beforeEl !== dragged) {
          railReorder.insertBefore(dragged, beforeEl);
        }
      } else {
        railReorder.appendChild(dragged);
      }
      // keep drop line last so it doesn't become a flex sibling of blocks
      railReorder.appendChild(dropLine);
      saveBlockOrder();
      clearDragUi();
    });
  }

  initRailReorderDnD();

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
    return `<label class="today-rail__item ${done ? "is-done" : ""}">
      <input type="checkbox" data-today-toggle="${task.id}" data-occurrence="${occ}" ${done ? "checked" : ""} />
      <span class="today-rail__title">${escapeHtml(task.title || "")}</span>
    </label>`;
  }

  function renderTodayRail() {
    if (!todayRailList) return;
    if (!todayTasks.length) {
      todayRailList.innerHTML = `<div class="today-rail__empty">오늘 할 일이 없습니다</div>`;
      return;
    }
    todayRailList.innerHTML = todayTasks.map(todayTaskHtml).join("");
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
