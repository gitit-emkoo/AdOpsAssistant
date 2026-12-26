const chatForm = document.getElementById("chatForm");
const chatLog = document.getElementById("chatLog");
const questionEl = document.getElementById("question");
const refreshMetricsEl = document.getElementById("refreshMetrics");
const refreshBtn = document.getElementById("refreshBtn");
const metricDateEl = document.getElementById("metricDate");
const metricStartEl = document.getElementById("metricStart");
const metricEndEl = document.getElementById("metricEnd");
const loadDateBtn = document.getElementById("loadDateBtn");
const loadRangeBtn = document.getElementById("loadRangeBtn");
const metricsDayRow = document.getElementById("metricsDayRow");
const metricsRangeRow = document.getElementById("metricsRangeRow");
const metricsHint = document.getElementById("metricsHint");
const metricsModeState = { mode: "recent" };
const tokenModal = document.getElementById("tokenModal");
const shortTokenInput = document.getElementById("shortTokenInput");
const extendTokenBtn = document.getElementById("extendTokenBtn");
const extendResult = document.getElementById("extendResult");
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

function ensureCsrfForms() {
  const token = readCookie("adops_csrf");
  if (!token) return;
  document.querySelectorAll('form[method="post"], form[method="POST"]').forEach((form) => {
    if (form.querySelector('input[name="csrf_token"]')) return;
    const input = document.createElement("input");
    input.type = "hidden";
    input.name = "csrf_token";
    input.value = token;
    form.appendChild(input);
  });
}

async function apiFetch(url, options) {
  const opts = options ? { ...options } : {};
  const headers = new Headers(opts.headers || {});
  const csrf = readCookie("adops_csrf");
  if (csrf && !headers.has("X-CSRF-Token")) {
    headers.set("X-CSRF-Token", csrf);
  }
  opts.headers = headers;
  if (window.adpulseLoading) window.adpulseLoading.start();
  try {
    const res = await fetch(url, opts);
    if (res.status === 401) {
      window.location.href = "/login";
      throw new Error("login required");
    }
    return res;
  } catch (err) {
    if (err && err.message === "login required") throw err;
    if (typeof window.showNetworkError === "function") {
      window.showNetworkError({
        reason: navigator.onLine === false ? "offline" : "fetch",
      });
    }
    throw err;
  } finally {
    if (window.adpulseLoading) window.adpulseLoading.stop();
  }
}

function notify(message, level = "info", title) {
  if (typeof window.showNotify === "function") {
    window.showNotify({ message, level, title });
    return;
  }
  window.alert(message);
}

function notifyError(message) {
  notify(message, "danger", "오류");
}

function notifyOk(message) {
  notify(message, "ok", "완료");
}

function confirmAsk(message, options = {}) {
  if (typeof window.showConfirm === "function") {
    return window.showConfirm({
      message,
      title: options.title || "확인",
      level: options.level || "warn",
      confirmLabel: options.confirmLabel || "확인",
      cancelLabel: options.cancelLabel || "취소",
      danger: options.danger !== false,
      primary: options.primary,
    });
  }
  return Promise.resolve(window.confirm(message));
}

document.addEventListener("DOMContentLoaded", ensureCsrfForms);

function formatCollectErrors(errors) {
  if (!errors || !errors.length) return "";
  const hints = [];
  for (const note of errors) {
    const text = String(note || "");
    const lower = text.toLowerCase();
    if (
      text.includes("Session has expired") ||
      lower.includes("access token") ||
      lower.includes("oauthexception")
    ) {
      hints.push("Meta 로그인이 끊겼습니다. 계정 연동에서 Meta를 다시 연결하세요.");
    } else if (lower.includes("google")) {
      hints.push(`Google 수집 실패: ${text.slice(0, 160)}`);
    } else if (lower.includes("meta")) {
      hints.push(`Meta 수집 실패: ${text.slice(0, 160)}`);
    } else {
      hints.push(text.slice(0, 180));
    }
  }
  return [...new Set(hints)].join(" · ");
}

function setMetricsHint(message, { isError = false } = {}) {
  if (!metricsHint) return;
  metricsHint.textContent = message;
  metricsHint.classList.toggle("hint-error", Boolean(isError));
}

function platformBadge(platform) {
  const key = String(platform || "").toLowerCase();
  if (key === "google_ads" || key === "google") {
    return '<span class="platform-badge google">Google</span>';
  }
  if (key === "meta" || key === "facebook") {
    return '<span class="platform-badge meta">Meta</span>';
  }
  if (key === "x_ads" || key === "x" || key === "twitter") {
    return '<span class="platform-badge x">X</span>';
  }
  if (key === "tiktok_ads" || key === "tiktok") {
    return '<span class="platform-badge tiktok">TikTok</span>';
  }
  return `<span class="platform-badge">${platform || "—"}</span>`;
}

function updateMetricsKpis(items) {
  let spend = 0;
  let clicks = 0;
  let installs = 0;
  for (const m of items || []) {
    spend += Number(m.spend || 0);
    clicks += Number(m.clicks || 0);
    installs += Number(m.installs || 0);
  }
  const setText = (id, value) => {
    const el = document.getElementById(id);
    if (el) el.textContent = value;
  };
  setText("kpiSpend", Math.round(spend).toLocaleString());
  setText("kpiClicks", Math.round(clicks).toLocaleString());
  setText("kpiInstalls", Math.round(installs).toLocaleString());
  setText(
    "kpiCpi",
    installs ? Math.round(spend / installs).toLocaleString() : "—"
  );
}

function renderMetrics(items, meta = {}) {
  const body = document.getElementById("metricsBody");
  if (!body) return;
  updateMetricsKpis(items);
  if (!items || !items.length) {
    body.innerHTML =
      '<tr><td colspan="8" class="empty-row">해당 기간 데이터가 없습니다. API 새로고침으로 수집해 보세요.</td></tr>';
  } else {
    body.innerHTML = items
      .map((m) => {
        const installs = Number(m.installs || 0);
        const clicks = Number(m.clicks || 0);
        const spend = Number(m.spend || 0);
        const name = m.entity_name || m.entity_id || "—";
        const installRate =
          m.install_rate != null
            ? Number(m.install_rate).toFixed(1)
            : clicks
              ? ((installs / clicks) * 100).toFixed(1)
              : null;
        const cpi =
          m.cpi != null && Number(m.cpi) > 0
            ? Math.round(Number(m.cpi)).toLocaleString()
            : installs
              ? Math.round(spend / installs).toLocaleString()
              : "—";
        return `<tr>
          <td>${platformBadge(m.platform)}</td>
          <td>${escapeHtml(String(name))}</td>
          <td class="date-cell">${m.metric_date}</td>
          <td class="num">${Math.round(spend).toLocaleString()}</td>
          <td class="num">${clicks}</td>
          <td class="num">${Math.round(installs).toLocaleString()}</td>
          <td class="num">${installRate == null ? "—" : `${installRate}%`}</td>
          <td class="num">${cpi}</td>
        </tr>`;
      })
      .join("");
  }
  const source = meta.source === "live" ? "실시간" : "저장 데이터";
  const dateLabel = meta.metric_date || metricDateEl?.value || "";
  const errorText = formatCollectErrors(meta.errors);
  if (errorText) {
    const base = items?.length
      ? `${dateLabel} · 일부만 갱신됨`
      : `${dateLabel} · 수집 실패`;
    setMetricsHint(`${base} — ${errorText}`, { isError: true });
  } else {
    setMetricsHint(`${dateLabel} · ${source}`, { isError: false });
  }
}

function setMetricsMode(mode) {
  metricsModeState.mode = mode;
  document.querySelectorAll("#metricsModes .mode-btn").forEach((btn) => {
    const active = btn.dataset.mode === mode;
    btn.classList.toggle("is-active", active);
    btn.setAttribute("aria-selected", active ? "true" : "false");
  });
  if (metricsDayRow) metricsDayRow.hidden = mode !== "day";
  if (metricsRangeRow) metricsRangeRow.hidden = mode !== "range";
}

function currentMetricsQuery({ refresh = false } = {}) {
  const mode = metricsModeState.mode || "recent";
  if (mode === "day") {
    const dateValue = metricDateEl?.value;
    if (!dateValue) throw new Error("조회 날짜를 선택하세요.");
    const q = `date=${encodeURIComponent(dateValue)}`;
    return {
      url: refresh ? `/api/metrics/refresh?${q}` : `/api/metrics?${q}`,
      method: refresh ? "POST" : "GET",
      label: dateValue,
    };
  }
  if (mode === "range") {
    const start = metricStartEl?.value;
    const end = metricEndEl?.value;
    if (!start || !end) throw new Error("시작일과 끝일을 선택하세요.");
    const q = `start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}`;
    return {
      url: refresh ? `/api/metrics/refresh?${q}` : `/api/metrics?${q}`,
      method: refresh ? "POST" : "GET",
      label: `${start} ~ ${end}`,
    };
  }
  return {
    url: refresh
      ? `/api/metrics/refresh?start=${encodeURIComponent(metricStartEl?.value || "")}&end=${encodeURIComponent(metricEndEl?.value || metricDateEl?.value || "")}`
      : "/api/metrics?days=3",
    method: refresh ? "POST" : "GET",
    label: "최근 3일",
  };
}

async function loadMetricsByDate({ refresh = false } = {}) {
  const query = currentMetricsQuery({ refresh });
  // 최근 3일 새로고침은 start/end 비면 기본 최근 3일로
  let url = query.url;
  if (
    refresh &&
    metricsModeState.mode === "recent" &&
    (!metricStartEl?.value || !metricEndEl?.value)
  ) {
    const end = metricDateEl?.value;
    if (end) {
      const endDate = new Date(`${end}T00:00:00`);
      const startDate = new Date(endDate);
      startDate.setDate(endDate.getDate() - 2);
      const start = startDate.toISOString().slice(0, 10);
      url = `/api/metrics/refresh?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}`;
    } else {
      url = "/api/metrics?days=3";
      refresh = false;
    }
  }
  const res = await apiFetch(url, { method: refresh ? "POST" : query.method });
  const raw = await res.text();
  let data = null;
  try {
    data = raw ? JSON.parse(raw) : null;
  } catch {
    throw new Error(
      res.ok
        ? "서버 응답을 읽지 못했습니다."
        : `서버 오류 (${res.status}). Meta 토큰 만료나 수집 실패일 수 있습니다.`
    );
  }
  if (!res.ok) {
    const detail = data?.detail || data?.message || data?.errors?.join?.(" / ");
    throw new Error(detail || `조회 실패 (${res.status})`);
  }
  // 일별이고 캐시 없으면 자동 수집
  if (
    !refresh &&
    metricsModeState.mode === "day" &&
    (!data.items || data.items.length === 0)
  ) {
    return loadMetricsByDate({ refresh: true });
  }
  renderMetrics(data.items || [], {
    metric_date: data.metric_date || query.label,
    source: data.source || (refresh ? "live" : "cache"),
    errors: data.errors || [],
  });
  if (refresh && data.errors?.length && !(data.items || []).length) {
    throw new Error(formatCollectErrors(data.errors) || "수집 실패");
  }
}

function appendBubble(role, content) {
  const div = document.createElement("div");
  div.className = `bubble ${role}`;
  div.innerHTML = `<div class="meta">${role}</div><div class="content"></div>`;
  div.querySelector(".content").textContent = content;
  chatLog.appendChild(div);
  chatLog.scrollTop = chatLog.scrollHeight;
}

function openTokenModal(focus) {
  if (!tokenModal) return;
  tokenModal.hidden = false;
  const targetId =
    focus === "google" ? "guide-google" : focus === "meta" ? "guide-meta" : null;
  if (targetId) {
    requestAnimationFrame(() => {
      tokenModal.querySelector(`#${targetId}`)?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    });
  }
}

function closeTokenModal() {
  if (!tokenModal) return;
  tokenModal.hidden = true;
}

document.getElementById("openTokenGuide")?.addEventListener("click", () =>
  openTokenModal()
);
document.getElementById("closeTokenModal")?.addEventListener("click", closeTokenModal);
document.querySelectorAll(".open-guide").forEach((btn) => {
  btn.addEventListener("click", () => openTokenModal(btn.dataset.focus));
});

document.querySelectorAll("[data-dismiss-alert]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const alertEl = btn.closest(".alert");
    const key = alertEl?.dataset?.alertKey;
    if (key) sessionStorage.setItem(`dismissed-alert:${key}`, "1");
    alertEl?.remove();
    if (!document.querySelector(".alerts .alert")) {
      document.querySelector(".alerts")?.remove();
    }
  });
});

document.querySelectorAll(".alert[data-alert-key]").forEach((alertEl) => {
  const key = alertEl.dataset.alertKey;
  if (key && sessionStorage.getItem(`dismissed-alert:${key}`) === "1") {
    alertEl.remove();
  }
});
if (!document.querySelector(".alerts .alert")) {
  document.querySelector(".alerts")?.remove();
}

tokenModal?.addEventListener("click", (event) => {
  if (event.target === tokenModal) closeTokenModal();
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeTokenModal();
});

chatForm?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = questionEl.value.trim();
  if (!question) return;

  appendBubble("user", question);
  questionEl.value = "";
  appendBubble("assistant", "생각 중...");

  try {
    const res = await apiFetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        refresh_metrics: Boolean(refreshMetricsEl?.checked),
      }),
    });
    const raw = await res.text();
    let data = null;
    try {
      data = raw ? JSON.parse(raw) : null;
    } catch {
      throw new Error(
        res.ok
          ? "서버 응답을 읽지 못했습니다."
          : `서버 오류 (${res.status}). Meta 토큰 만료나 수집 실패일 수 있습니다.`
      );
    }
    if (!res.ok) {
      throw new Error(data?.detail || data?.message || `요청 실패 (${res.status})`);
    }
    const bubbles = chatLog.querySelectorAll(".bubble.assistant");
    const last = bubbles[bubbles.length - 1];
    if (last) last.querySelector(".content").textContent = data.answer || "응답 없음";
  } catch (err) {
    const bubbles = chatLog.querySelectorAll(".bubble.assistant");
    const last = bubbles[bubbles.length - 1];
    if (last) last.querySelector(".content").textContent = `오류: ${err.message || err}`;
  }
});

document.querySelectorAll("#metricsModes .mode-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    setMetricsMode(btn.dataset.mode || "recent");
    try {
      await loadMetricsByDate({ refresh: false });
    } catch (err) {
      setMetricsHint(`오류: ${err.message || err}`, { isError: true });
    }
  });
});
setMetricsMode("recent");

refreshBtn?.addEventListener("click", async () => {
  refreshBtn.disabled = true;
  refreshBtn.textContent = "수집 중...";
  setMetricsHint("API에서 수집 중...", { isError: false });
  try {
    await loadMetricsByDate({ refresh: true });
  } catch (err) {
    setMetricsHint(`오류: ${err.message || err}`, { isError: true });
  } finally {
    refreshBtn.disabled = false;
    refreshBtn.textContent = "API 새로고침";
  }
});

loadDateBtn?.addEventListener("click", async () => {
  loadDateBtn.disabled = true;
  try {
    setMetricsMode("day");
    await loadMetricsByDate({ refresh: false });
  } catch (err) {
    setMetricsHint(`오류: ${err.message || err}`, { isError: true });
  } finally {
    loadDateBtn.disabled = false;
  }
});

loadRangeBtn?.addEventListener("click", async () => {
  loadRangeBtn.disabled = true;
  try {
    setMetricsMode("range");
    await loadMetricsByDate({ refresh: false });
  } catch (err) {
    setMetricsHint(`오류: ${err.message || err}`, { isError: true });
  } finally {
    loadRangeBtn.disabled = false;
  }
});

metricDateEl?.addEventListener("change", async () => {
  if (metricsModeState.mode !== "day") return;
  try {
    await loadMetricsByDate({ refresh: false });
  } catch (err) {
    setMetricsHint(`오류: ${err.message || err}`, { isError: true });
  }
});

extendTokenBtn?.addEventListener("click", async () => {
  extendTokenBtn.disabled = true;
  extendResult.textContent = "교환 중...";
  try {
    const shortToken = shortTokenInput?.value.trim() || null;
    const res = await apiFetch("/api/integrations/meta/extend", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ short_token: shortToken }),
    });
    const data = await res.json();
    if (!data.ok) {
      extendResult.textContent = `실패: ${data.error || "알 수 없는 오류"}`;
      return;
    }
    const days = data.expires_in_days != null ? `${data.expires_in_days}일` : "확인됨";
    extendResult.textContent = `${data.message} (유효기간: ${days})`;
    if (shortTokenInput) shortTokenInput.value = "";
  } catch (err) {
    extendResult.textContent = `오류: ${err}`;
  } finally {
    extendTokenBtn.disabled = false;
  }
});

// 모달은 자동으로 열지 않음. 상단 알림/토큰 안내 버튼에서만 연다.

const RECURRENCE_BADGES = {
  none: "하루",
  monthly: "매달",
  weekly: "매주",
  daily: "매일",
};

const WEEKDAY_LABELS = ["월", "화", "수", "목", "금", "토", "일"];

let taskCategories = [];
try {
  const catBoot = document.getElementById("categoriesBootstrap");
  taskCategories = catBoot ? JSON.parse(catBoot.textContent || "[]") : [];
  if (!Array.isArray(taskCategories)) taskCategories = [];
} catch {
  taskCategories = [];
}

function categoryBySlug(slug) {
  const key = (slug || "schedule").toLowerCase();
  return taskCategories.find((c) => String(c.slug).toLowerCase() === key) || null;
}

function categoryLabel(category) {
  const found = categoryBySlug(category);
  if (found) return found.label;
  return category || "일정";
}

function categoryClass(category) {
  const found = categoryBySlug(category);
  const colorKey = (found?.color_key || category || "schedule").toLowerCase();
  if (found) return `cat-${colorKey}`;
  // 알 수 없는 slug도 색 클래스 시도 (구 maptotable 등)
  return `cat-${(category || "schedule").toLowerCase()}`;
}

function fillCategorySelect(selected) {
  if (!taskCategory) return;
  const current = selected || taskCategory.value || "schedule";
  taskCategory.innerHTML = taskCategories
    .map(
      (c) =>
        `<option value="${escapeHtml(c.slug)}" ${
          c.slug === current ? "selected" : ""
        }>${escapeHtml(c.label)}</option>`
    )
    .join("");
  if (![...taskCategory.options].some((o) => o.value === current) && current) {
    const opt = document.createElement("option");
    opt.value = current;
    opt.textContent = categoryLabel(current);
    opt.selected = true;
    taskCategory.appendChild(opt);
  }
}

function renderCategoryManageList() {
  const list = document.getElementById("categoryManageList");
  if (!list) return;
  list.innerHTML = taskCategories
    .map((c) => {
      const locked = c.slug === "schedule";
      return `<div class="category-manage__row" data-cat-id="${c.id}">
        <input type="text" maxlength="40" value="${escapeHtml(c.label)}" data-cat-label="${c.id}" aria-label="카테고리 이름" />
        <button type="button" data-cat-delete="${c.id}" ${locked ? "disabled title=\"일정은 삭제 불가\"" : ""}>×</button>
      </div>`;
    })
    .join("");
}

async function reloadCategories({ keepSelected } = {}) {
  const selected = keepSelected || taskCategory?.value || "schedule";
  const res = await apiFetch("/api/categories");
  const data = await res.json().catch(() => null);
  if (!res.ok || data?.ok === false) return;
  taskCategories = data.items || [];
  fillCategorySelect(selected);
  renderCategoryManageList();
}

function recurrenceBadge(ev) {
  const key = (ev.recurrence || (ev.is_recurring ? "monthly" : "none")).toLowerCase();
  return RECURRENCE_BADGES[key] || "하루";
}

function parseWeekdays(task) {
  if (Array.isArray(task?.recur_weekdays)) {
    return task.recur_weekdays.map(Number).filter((n) => n >= 0 && n <= 6);
  }
  if (typeof task?.recur_weekdays === "string" && task.recur_weekdays.trim()) {
    return task.recur_weekdays
      .split(",")
      .map((p) => Number(p.trim()))
      .filter((n) => Number.isInteger(n) && n >= 0 && n <= 6);
  }
  if (task?.recur_weekday != null && task.recur_weekday !== "") {
    const n = Number(task.recur_weekday);
    return Number.isInteger(n) && n >= 0 && n <= 6 ? [n] : [];
  }
  return [];
}

function weekdaySummary(task) {
  const days = parseWeekdays(task);
  if (!days.length) return "";
  return days.map((d) => WEEKDAY_LABELS[d]).join("");
}

function periodSummary(task) {
  const from = task?.active_from || "";
  const until = task?.active_until || "";
  if (!from && !until) return "";
  return `${from || "시작 없음"} ~ ${until || "종료 없음"}`;
}

const taskCalendar = document.getElementById("taskCalendar");
const calGrid = document.getElementById("calGrid");
const calLabel = document.getElementById("calLabel");
const calPrev = document.getElementById("calPrev");
const calNext = document.getElementById("calNext");
const calPopover = document.getElementById("calPopover");
const calPopoverTitle = document.getElementById("calPopoverTitle");
const calPopoverSub = document.getElementById("calPopoverSub");
const calPopoverList = document.getElementById("calPopoverList");
const calPopoverClose = document.getElementById("calPopoverClose");
const calPopoverAdd = document.getElementById("calPopoverAdd");
const calPopoverAddForm = document.getElementById("calPopoverAddForm");
const calPopoverAddInput = document.getElementById("calPopoverAddInput");
const calPopoverAddOptions = document.getElementById("calPopoverAddOptions");
const oneTimeFields = document.getElementById("oneTimeFields");
const monthlyFields = document.getElementById("monthlyFields");
const weeklyFields = document.getElementById("weeklyFields");
const taskRecurrence = document.getElementById("taskRecurrence");
const taskDueDate = document.getElementById("taskDueDate");
const taskRecurDay = document.getElementById("taskRecurDay");
const taskWeekdayPicks = document.getElementById("taskWeekdayPicks");
const taskActiveFrom = document.getElementById("taskActiveFrom");
const taskActiveUntil = document.getElementById("taskActiveUntil");

function selectedWeekdays() {
  if (!taskWeekdayPicks) return [];
  return [...taskWeekdayPicks.querySelectorAll("input[type=checkbox]:checked")].map((el) =>
    Number(el.value)
  );
}

function setSelectedWeekdays(days) {
  if (!taskWeekdayPicks) return;
  const set = new Set((days || []).map(Number));
  taskWeekdayPicks.querySelectorAll("input[type=checkbox]").forEach((el) => {
    el.checked = set.has(Number(el.value));
  });
}
const taskForm = document.getElementById("taskForm");
const taskEditId = document.getElementById("taskEditId");
const taskTitle = document.getElementById("taskTitle");
const taskCategory = document.getElementById("taskCategory");
const taskSubmitBtn = document.getElementById("taskSubmitBtn");
const taskCancelEdit = document.getElementById("taskCancelEdit");
const taskDetailHeading = document.getElementById("taskDetailHeading");
const categoryManageBtn = document.getElementById("categoryManageBtn");
const categoryManage = document.getElementById("categoryManage");
const categoryAddBtn = document.getElementById("categoryAddBtn");
const categoryNewLabel = document.getElementById("categoryNewLabel");
const categoryManageList = document.getElementById("categoryManageList");

fillCategorySelect("schedule");
renderCategoryManageList();

categoryManageBtn?.addEventListener("click", () => {
  if (!categoryManage) return;
  categoryManage.hidden = !categoryManage.hidden;
  if (!categoryManage.hidden) renderCategoryManageList();
});

categoryAddBtn?.addEventListener("click", async () => {
  const label = (categoryNewLabel?.value || "").trim();
  if (!label) {
    notifyError("카테고리 이름을 입력하세요.");
    return;
  }
  const res = await apiFetch("/api/categories", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ label }),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok || data?.ok === false) {
    notifyError(data?.error || "카테고리 추가에 실패했습니다.");
    return;
  }
  if (categoryNewLabel) categoryNewLabel.value = "";
  taskCategories.push(data.item);
  fillCategorySelect(data.item.slug);
  renderCategoryManageList();
});

categoryManageList?.addEventListener("focusout", async (event) => {
  const input = event.target.closest?.("[data-cat-label]");
  if (!input) return;
  const id = input.dataset.catLabel;
  const next = (input.value || "").trim();
  const prev = taskCategories.find((c) => String(c.id) === String(id));
  if (!prev || !next || next === prev.label) {
    if (prev && !next) input.value = prev.label;
    return;
  }
  const res = await apiFetch(`/api/categories/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ label: next }),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok || data?.ok === false) {
    input.value = prev.label;
    notifyError(data?.error || "이름 수정에 실패했습니다.");
    return;
  }
  const idx = taskCategories.findIndex((c) => String(c.id) === String(id));
  if (idx >= 0) taskCategories[idx] = data.item;
  fillCategorySelect(taskCategory?.value);
  renderCategoryManageList();
  if (calendarState.data) renderCalendar(calendarState.data);
});

categoryManageList?.addEventListener("click", async (event) => {
  const btn = event.target.closest("[data-cat-delete]");
  if (!btn || btn.disabled) return;
  const id = btn.dataset.catDelete;
  const okCat = await confirmAsk(
    "이 카테고리를 삭제할까요? 해당 할 일은 일반으로 바뀝니다.",
    { title: "카테고리 삭제", confirmLabel: "삭제" }
  );
  if (!okCat) return;
  const res = await apiFetch(`/api/categories/${id}`, { method: "DELETE" });
  const data = await res.json().catch(() => null);
  if (!res.ok || data?.ok === false) {
    notifyError(data?.error || "삭제에 실패했습니다.");
    return;
  }
  taskCategories = taskCategories.filter((c) => String(c.id) !== String(id));
  fillCategorySelect("schedule");
  renderCategoryManageList();
  await loadCalendar(calendarState.year, calendarState.month);
});

let calendarState = {
  year: Number(taskCalendar?.dataset.year || new Date().getFullYear()),
  month: Number(taskCalendar?.dataset.month || new Date().getMonth() + 1),
  selectedDate: null,
  popoverOpen: true,
  data: null,
};

function localTodayIso() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function eventsForDate(dateStr) {
  return (calendarState.data?.events || [])
    .filter((e) => e.occurrence_date === dateStr)
    .slice()
    .sort((a, b) => {
      const ao = Number(a.sort_order || 0);
      const bo = Number(b.sort_order || 0);
      if (ao !== bo) return ao - bo;
      return Number(a.id || 0) - Number(b.id || 0);
    });
}

function ensureSelectedDate(cells) {
  const dates = new Set(cells.filter((c) => c.date).map((c) => c.date));
  if (calendarState.selectedDate && dates.has(calendarState.selectedDate)) return;
  const today = cells.find((c) => c.is_today && c.date);
  calendarState.selectedDate = today?.date || cells.find((c) => c.date)?.date || null;
}

function renderPopoverEvents(dateStr) {
  const events = eventsForDate(dateStr);
  if (!events.length) {
    return '<div class="cal-day-pop__empty">이 날짜 할 일이 없습니다.</div>';
  }
  return events
    .map((ev) => {
      const badge = recurrenceBadge(ev);
      const weekText = (ev.recurrence || "") === "weekly" ? weekdaySummary(ev) : "";
      const periodText = periodSummary(ev);
      const isTeam = (ev.visibility || "personal") === "team";
      const metaBits = [
        categoryLabel(ev.category),
        badge,
        weekText ? `요일 ${weekText}` : "",
        periodText,
        isTeam ? "팀 공유" : "",
        isTeam && ev.owner_label ? ev.owner_label : "",
      ]
        .filter(Boolean)
        .join(" · ");
      const checked = ev.completed ? "checked" : "";
      return `<div class="cal-day-pop__item ${ev.completed ? "is-done" : ""} ${isTeam ? "is-team" : ""}" data-task-id="${ev.id}">
        <button type="button" class="item-drag-handle" draggable="true" title="드래그하여 순서 변경" aria-label="할 일 순서 변경">
          <svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true" fill="currentColor">
            <circle cx="5" cy="4" r="1.2"></circle><circle cx="11" cy="4" r="1.2"></circle>
            <circle cx="5" cy="8" r="1.2"></circle><circle cx="11" cy="8" r="1.2"></circle>
            <circle cx="5" cy="12" r="1.2"></circle><circle cx="11" cy="12" r="1.2"></circle>
          </svg>
        </button>
        <label class="cal-day-pop__check">
          <input type="checkbox" data-toggle-id="${ev.id}" data-occurrence="${ev.occurrence_date || dateStr}" ${checked} />
          <span class="cal-day-pop__box" aria-hidden="true"></span>
        </label>
        <div class="cal-day-pop__main">
          <div
            class="cal-day-pop__item-title"
            contenteditable="true"
            spellcheck="false"
            data-title-id="${ev.id}"
            data-original="${escapeHtml(ev.title)}"
            role="textbox"
            aria-label="할 일 제목"
          >${escapeHtml(ev.title)}</div>
          ${metaBits ? `<div class="cal-day-pop__item-meta">${escapeHtml(metaBits)}</div>` : ""}
        </div>
        <div class="cal-day-pop__ops">
          <button type="button" class="cal-day-pop__delete" data-delete-id="${ev.id}" title="삭제" aria-label="삭제">×</button>
          <button type="button" class="cal-day-pop__more" data-edit-id="${ev.id}" title="상세 수정" aria-label="상세 수정">⋯</button>
        </div>
      </div>`;
    })
    .join("");
}

function bindCalPopoverReorder() {
  if (!calPopoverList || calPopoverList.dataset.listReorderBound === "1") return;
  calPopoverList.dataset.listReorderBound = "1";
  const dropLine = document.createElement("div");
  dropLine.className = "list-drop-line";
  dropLine.hidden = true;
  let dragEl = null;
  let beforeEl = null;

  function clearDragUi() {
    calPopoverList.querySelectorAll(".is-dragging").forEach((el) => el.classList.remove("is-dragging"));
    dropLine.hidden = true;
    if (dropLine.parentElement) dropLine.remove();
    dragEl = null;
    beforeEl = null;
  }

  function items() {
    return Array.from(calPopoverList.querySelectorAll(".cal-day-pop__item[data-task-id]"));
  }

  calPopoverList.addEventListener("dragstart", (ev) => {
    const handle = ev.target.closest(".item-drag-handle");
    if (!handle || !calPopoverList.contains(handle)) return;
    const item = handle.closest(".cal-day-pop__item[data-task-id]");
    if (!item) return;
    dragEl = item;
    item.classList.add("is-dragging");
    ev.dataTransfer.effectAllowed = "move";
    try {
      ev.dataTransfer.setData("text/plain", item.dataset.taskId || "");
    } catch {
      /* ignore */
    }
  });

  calPopoverList.addEventListener("dragend", () => clearDragUi());

  calPopoverList.addEventListener("dragover", (ev) => {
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
    if (beforeEl) calPopoverList.insertBefore(dropLine, beforeEl);
    else calPopoverList.appendChild(dropLine);
    dropLine.hidden = false;
  });

  calPopoverList.addEventListener("drop", async (ev) => {
    if (!dragEl) return;
    ev.preventDefault();
    if (beforeEl) calPopoverList.insertBefore(dragEl, beforeEl);
    else calPopoverList.appendChild(dragEl);
    clearDragUi();
    const orderedIds = items()
      .map((el) => Number(el.dataset.taskId))
      .filter((n) => Number.isFinite(n));
    const res = await apiFetch("/api/tasks/reorder", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ordered_ids: orderedIds }),
    });
    const data = await res.json().catch(() => null);
    if (!res.ok || data?.ok === false) {
      notifyError(data?.error || "할 일 순서 저장에 실패했습니다.");
      await loadCalendar(calendarState.year, calendarState.month);
      return;
    }
    if (calendarState.data?.events) {
      const orderMap = new Map(orderedIds.map((id, idx) => [String(id), idx]));
      calendarState.data.events.forEach((ev) => {
        const idx = orderMap.get(String(ev.id));
        if (idx != null) ev.sort_order = idx;
      });
    }
    window.dispatchEvent(new CustomEvent("tasks:changed", { detail: { source: "calendar" } }));
  });
}

async function saveTaskTitle(id, titleEl) {
  const next = (titleEl.textContent || "").replace(/\s+/g, " ").trim();
  const prev = (titleEl.dataset.original || "").trim();
  if (!next) {
    titleEl.textContent = prev;
    return;
  }
  if (next === prev) return;
  const res = await apiFetch(`/api/tasks/${id}/title`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title: next }),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok || data?.ok === false) {
    titleEl.textContent = prev;
    notifyError(data?.error || "제목 저장에 실패했습니다.");
    return;
  }
  titleEl.dataset.original = next;
  await loadCalendar(calendarState.year, calendarState.month);
}

function hideCalQuickAdd() {
  if (!calPopoverAddForm) return;
  calPopoverAddForm.hidden = true;
  if (calPopoverAddInput) calPopoverAddInput.value = "";
}

function showCalQuickAdd() {
  if (!calPopoverAddForm || !calPopoverAddInput) return;
  hideTaskDetail();
  calPopoverAddForm.hidden = false;
  calPopoverAddInput.value = "";
  requestAnimationFrame(() => {
    calPopoverAddInput.focus();
    placeCalPopoverOnCell(calendarState.selectedDate);
  });
}

function isTaskDetailOpen() {
  return Boolean(taskForm && !taskForm.hidden);
}

function setTaskDetailOpen(open) {
  if (!taskForm) return;
  taskForm.hidden = !open;
  if (!open && categoryManage) categoryManage.hidden = true;
  requestAnimationFrame(() => placeCalPopoverOnCell(calendarState.selectedDate));
}

function hideTaskDetail() {
  setTaskDetailOpen(false);
}

function closeCalPopover() {
  calendarState.popoverOpen = false;
  hideCalQuickAdd();
  resetTaskForm();
  if (!calPopover) return;
  calPopover.classList.add("is-hidden");
  calPopover.style.display = "none";
}

function placeCalPopoverOnCell(dateStr) {
  if (!calPopover || !calGrid || !taskCalendar) return;
  const cell = calGrid.querySelector(`.cal-cell[data-date="${dateStr}"]`);
  if (!cell) return;

  if (calPopover.parentElement !== taskCalendar) {
    taskCalendar.appendChild(calPopover);
  }

  const calRect = taskCalendar.getBoundingClientRect();
  const cellRect = cell.getBoundingClientRect();
  const gap = 1;
  // 가로는 ~4칸, 세로는 할 일 수만큼 아래로 늘어남 (내부 스크롤 없음)
  const maxW = Math.max(calRect.width - 16, cellRect.width);
  const width = Math.min(cellRect.width * 4 + gap * 3, maxW);
  let left = cellRect.left - calRect.left;
  let top = cellRect.top - calRect.top;

  if (left + width > calRect.width) {
    left = Math.max(0, calRect.width - width);
  }
  left = Math.max(0, left);
  top = Math.max(0, top);

  // Inline styles so cached CSS cannot break positioning again.
  Object.assign(calPopover.style, {
    position: "absolute",
    zIndex: "9999",
    display: "flex",
    flexDirection: "column",
    boxSizing: "border-box",
    left: `${Math.round(left)}px`,
    top: `${Math.round(top)}px`,
    width: `${Math.round(width)}px`,
    height: "auto",
    minHeight: `${Math.round(cellRect.height * 2 + gap)}px`,
    maxHeight: "none",
    background: "#ffffff",
    border: "2px solid #1e3a5f",
    borderRadius: "10px",
    boxShadow: "0 14px 36px rgba(15, 23, 42, 0.28)",
    overflow: "visible",
    margin: "0",
    padding: "0.7rem 0.75rem",
  });

  // 화면 아래로 넘치면 위로 살짝 올려 한 화면에 다 보이게
  const popRect = calPopover.getBoundingClientRect();
  const pad = 16;
  if (popRect.bottom > window.innerHeight - pad) {
    const shift = popRect.bottom - (window.innerHeight - pad);
    top = Math.max(0, top - shift);
    calPopover.style.top = `${Math.round(top)}px`;
  }
}

function openCalPopover(dateStr) {
  if (!calPopover || !dateStr) return;
  const dateChanged = calendarState.selectedDate !== dateStr;
  calendarState.popoverOpen = true;
  calendarState.selectedDate = dateStr;
  if (dateChanged) {
    hideCalQuickAdd();
    resetTaskForm();
  }
  if (calPopoverTitle) {
    const day = String(Number(dateStr.slice(-2)));
    calPopoverTitle.textContent = `${dateStr} (${day}일)`;
  }
  if (calPopoverSub) {
    const n = eventsForDate(dateStr).length;
    calPopoverSub.textContent = n ? `할 일 ${n}건` : "할 일 없음";
  }
  if (calPopoverList) calPopoverList.innerHTML = renderPopoverEvents(dateStr);

  calPopover.classList.remove("is-hidden");
  calPopover.style.display = "flex";
  // Place immediately, then once more after layout settles.
  placeCalPopoverOnCell(dateStr);
  requestAnimationFrame(() => placeCalPopoverOnCell(dateStr));
}

function renderCalendar(data) {
  calendarState.data = data;
  calendarState.year = data.year;
  calendarState.month = data.month;
  if (calLabel) calLabel.textContent = data.label;
  if (!calGrid) return;

  const cells = data.cells || [];
  ensureSelectedDate(cells);

  calGrid.innerHTML = cells
    .map((cell) => {
      if (!cell.date) return '<div class="cal-cell empty"></div>';
      const selected = calendarState.selectedDate === cell.date ? "is-selected" : "";
      const chips = (cell.events || [])
        .slice(0, 2)
        .map((ev) => {
          const cls = [
            "cal-chip",
            categoryClass(ev.category),
            ev.completed ? "done" : "",
            ev.is_recurring ? "recur" : "",
            (ev.visibility || "personal") === "team" ? "is-team" : "",
          ]
            .filter(Boolean)
            .join(" ");
          return `<span class="${cls}">${escapeHtml(ev.title)}</span>`;
        })
        .join("");
      const more =
        (cell.events || []).length > 2
          ? `<span class="cal-more">+${cell.events.length - 2}</span>`
          : "";
      return `<div class="cal-cell ${cell.is_today ? "today" : ""} ${
        cell.events?.length ? "has-events" : ""
      } ${selected}" data-date="${cell.date}" role="button" tabindex="0">
        <span class="cal-day">${cell.day}</span>
        ${chips}${more}
      </div>`;
    })
    .join("");

  if (calendarState.popoverOpen && calendarState.selectedDate) {
    openCalPopover(calendarState.selectedDate);
  } else {
    closeCalPopover();
  }
}

function selectCalendarDate(dateStr) {
  if (!dateStr) return;
  calendarState.selectedDate = dateStr;
  calendarState.popoverOpen = true;
  if (calendarState.data) renderCalendar(calendarState.data);
}

async function loadCalendar(year, month, { preferToday = false } = {}) {
  const res = await apiFetch(`/api/tasks/calendar?year=${year}&month=${month}`);
  const data = await res.json();
  if (!data || !Array.isArray(data.cells)) {
    console.error("calendar load failed", data);
    return;
  }
  const prevSelected = calendarState.selectedDate;
  const dates = new Set((data.cells || []).filter((c) => c.date).map((c) => c.date));
  const todayIso = localTodayIso();
  if (preferToday && dates.has(todayIso)) {
    calendarState.selectedDate = todayIso;
  } else if (prevSelected && dates.has(prevSelected)) {
    calendarState.selectedDate = prevSelected;
  } else if (dates.has(todayIso)) {
    calendarState.selectedDate = todayIso;
  } else {
    const todayCell = (data.cells || []).find((c) => c.is_today && c.date);
    calendarState.selectedDate =
      todayCell?.date || dates.values().next().value || null;
  }
  calendarState.popoverOpen = Boolean(calendarState.selectedDate);
  renderCalendar(data);
  window.dispatchEvent(new CustomEvent("tasks:changed", { detail: { source: "calendar" } }));
}

calPrev?.addEventListener("click", () => {
  const prev = calendarState.data?.prev;
  if (!prev) return;
  calendarState.selectedDate = null;
  loadCalendar(prev.year, prev.month, { preferToday: true });
});

calNext?.addEventListener("click", () => {
  const next = calendarState.data?.next;
  if (!next) return;
  calendarState.selectedDate = null;
  loadCalendar(next.year, next.month, { preferToday: true });
});

calPopoverClose?.addEventListener("click", (event) => {
  event.preventDefault();
  closeCalPopover();
  calGrid?.querySelectorAll(".cal-cell.is-selected").forEach((el) => {
    el.classList.remove("is-selected");
  });
});

calPopoverAdd?.addEventListener("click", (event) => {
  event.preventDefault();
  event.stopPropagation();
  if (isTaskDetailOpen()) {
    resetTaskForm();
    placeCalPopoverOnCell(calendarState.selectedDate);
    return;
  }
  if (calPopoverAddForm && !calPopoverAddForm.hidden) {
    hideCalQuickAdd();
    placeCalPopoverOnCell(calendarState.selectedDate);
    return;
  }
  showCalQuickAdd();
});

async function createQuickTask(title) {
  const dueDate = calendarState.selectedDate;
  if (!dueDate) {
    notifyError("날짜를 선택하세요.");
    return false;
  }
  const res = await apiFetch("/api/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title,
      category: "schedule",
      due_date: dueDate,
      recurrence: "none",
      visibility: "personal",
    }),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok || data?.ok === false || data?.error) {
    notifyError(data?.error || "할 일 추가에 실패했습니다.");
    return false;
  }
  return true;
}

calPopoverAddForm?.addEventListener("submit", async (event) => {
  event.preventDefault();
  event.stopPropagation();
  const title = (calPopoverAddInput?.value || "").trim();
  if (!title) {
    calPopoverAddInput?.focus();
    return;
  }
  const ok = await createQuickTask(title);
  if (!ok) return;
  hideCalQuickAdd();
  await loadCalendar(calendarState.year, calendarState.month);
});

calPopoverAddOptions?.addEventListener("click", (event) => {
  event.preventDefault();
  event.stopPropagation();
  const title = (calPopoverAddInput?.value || "").trim();
  openTaskDetailCreate(title);
});

calPopoverAddInput?.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    event.preventDefault();
    hideCalQuickAdd();
    placeCalPopoverOnCell(calendarState.selectedDate);
  }
});

calPopover?.addEventListener("click", async (event) => {
  const editBtn = event.target.closest("[data-edit-id]");
  if (editBtn) {
    event.stopPropagation();
    await fillTaskForm(editBtn.dataset.editId);
    return;
  }

  const deleteBtn = event.target.closest("[data-delete-id]");
  if (deleteBtn) {
    event.stopPropagation();
    const id = deleteBtn.dataset.deleteId;
    const okDelete = await confirmAsk(
      "이 할 일을 삭제할까요? (반복 일정이면 앞으로 일정도 함께 삭제됩니다)",
      { title: "할 일 삭제", confirmLabel: "삭제" }
    );
    if (!okDelete) return;
    await apiFetch(`/api/tasks/${id}`, { method: "DELETE" });
    if (taskEditId?.value === String(id)) resetTaskForm();
    await loadCalendar(calendarState.year, calendarState.month);
  }
});

calPopover?.addEventListener("change", async (event) => {
  const toggle = event.target.closest("[data-toggle-id]");
  if (!toggle) return;
  event.stopPropagation();
  const id = toggle.dataset.toggleId;
  const occurrence = toggle.dataset.occurrence;
  const done = Boolean(toggle.checked);
  const row = toggle.closest(".cal-day-pop__item");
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
    notifyError(data?.error || "완료 상태 변경에 실패했습니다.");
    return;
  }
  await loadCalendar(calendarState.year, calendarState.month);
});

calPopover?.addEventListener("keydown", async (event) => {
  const titleEl = event.target.closest("[data-title-id]");
  if (!titleEl) return;
  if (event.key === "Enter") {
    event.preventDefault();
    titleEl.blur();
    return;
  }
  if (event.key === "Escape") {
    event.preventDefault();
    titleEl.textContent = titleEl.dataset.original || "";
    titleEl.blur();
  }
});

calPopover?.addEventListener("focusout", async (event) => {
  const titleEl = event.target.closest?.("[data-title-id]");
  if (!titleEl) return;
  // relatedTarget may still be inside same editable when clicking format UI; save on leave
  if (titleEl.contains(event.relatedTarget)) return;
  await saveTaskTitle(titleEl.dataset.titleId, titleEl);
});

calGrid?.addEventListener("click", (event) => {
  const cell = event.target.closest(".cal-cell[data-date]");
  if (!cell) return;
  selectCalendarDate(cell.dataset.date);
});

calGrid?.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" && event.key !== " ") return;
  const cell = event.target.closest(".cal-cell[data-date]");
  if (!cell) return;
  event.preventDefault();
  selectCalendarDate(cell.dataset.date);
});

document.addEventListener("pointerdown", (event) => {
  if (!calendarState.popoverOpen) return;
  if (event.target.closest("#calPopover")) return;
  if (event.target.closest("#calGrid .cal-cell[data-date]")) return;
  closeCalPopover();
});

window.addEventListener("resize", () => {
  if (calendarState.popoverOpen && calendarState.selectedDate) {
    placeCalPopoverOnCell(calendarState.selectedDate);
  }
});

window.addEventListener("scroll", () => {
  if (calendarState.popoverOpen && calendarState.selectedDate) {
    placeCalPopoverOnCell(calendarState.selectedDate);
  }
}, true);

function weekdayIndexFromDate(dateStr) {
  if (!dateStr || !/^\d{4}-\d{2}-\d{2}$/.test(dateStr)) return null;
  const dt = new Date(`${dateStr}T12:00:00`);
  if (Number.isNaN(dt.getTime())) return null;
  // JS: 0=Sun..6=Sat → app: 0=Mon..6=Sun
  return (dt.getDay() + 6) % 7;
}

function setRecurrenceMode(recurrence) {
  const mode = (recurrence || "none").toLowerCase();
  if (taskRecurrence) taskRecurrence.value = mode;
  if (oneTimeFields) oneTimeFields.hidden = mode !== "none";
  if (monthlyFields) monthlyFields.hidden = mode !== "monthly";
  if (weeklyFields) {
    weeklyFields.hidden = false;
    weeklyFields.classList.toggle("is-active", mode === "weekly");
  }
}

function defaultShareChecked() {
  const shareEl = document.getElementById("taskShareTeam");
  const shareRow = document.getElementById("taskShareRow");
  if (!shareEl || !shareRow || shareRow.hidden) return;
  shareEl.checked = true;
}

function resetTaskForm() {
  if (taskEditId) taskEditId.value = "";
  if (taskTitle) taskTitle.value = "";
  fillCategorySelect("schedule");
  if (taskDueDate) taskDueDate.value = "";
  if (taskRecurDay) taskRecurDay.value = "";
  setSelectedWeekdays([]);
  if (taskActiveFrom) taskActiveFrom.value = "";
  if (taskActiveUntil) taskActiveUntil.value = "";
  setRecurrenceMode("none");
  if (taskSubmitBtn) taskSubmitBtn.textContent = "저장";
  if (taskDetailHeading) taskDetailHeading.textContent = "할 일 옵션";
  defaultShareChecked();
  hideTaskDetail();
}

function openTaskDetailCreate(title = "") {
  hideCalQuickAdd();
  if (taskEditId) taskEditId.value = "";
  if (taskTitle) taskTitle.value = title || "";
  fillCategorySelect("schedule");
  setRecurrenceMode("none");
  if (taskDueDate) taskDueDate.value = calendarState.selectedDate || "";
  if (taskRecurDay) taskRecurDay.value = "";
  setSelectedWeekdays([]);
  if (taskActiveFrom) taskActiveFrom.value = "";
  if (taskActiveUntil) taskActiveUntil.value = "";
  defaultShareChecked();
  if (taskSubmitBtn) taskSubmitBtn.textContent = "추가";
  if (taskDetailHeading) taskDetailHeading.textContent = "새 할 일";
  setTaskDetailOpen(true);
  taskTitle?.focus();
}

async function fillTaskForm(taskId) {
  const res = await apiFetch(`/api/tasks/${taskId}`);
  const data = await res.json();
  if (!data.ok || !data.item) {
    notifyError(data.error || "할 일을 불러오지 못했습니다.");
    return;
  }
  const task = data.item;
  hideCalQuickAdd();
  if (taskEditId) taskEditId.value = String(task.id);
  if (taskTitle) taskTitle.value = task.title || "";
  fillCategorySelect(task.category || "schedule");
  const recurrence = (task.recurrence || "none").toLowerCase();
  setRecurrenceMode(recurrence);
  if (taskDueDate) taskDueDate.value = recurrence === "none" ? task.due_date || "" : "";
  if (taskRecurDay) taskRecurDay.value = recurrence === "monthly" ? task.recur_day || "" : "";
  setSelectedWeekdays(recurrence === "weekly" ? parseWeekdays(task) : []);
  if (taskActiveFrom) taskActiveFrom.value = task.active_from || "";
  if (taskActiveUntil) taskActiveUntil.value = task.active_until || "";
  const shareEl = document.getElementById("taskShareTeam");
  const shareRow = document.getElementById("taskShareRow");
  if (shareEl && shareRow && !shareRow.hidden) {
    shareEl.checked = (task.visibility || "personal") === "team";
  }
  if (taskSubmitBtn) taskSubmitBtn.textContent = "수정 저장";
  if (taskDetailHeading) taskDetailHeading.textContent = "할 일 수정";
  setTaskDetailOpen(true);
  taskTitle?.focus();
}

taskRecurrence?.addEventListener("change", () => {
  setRecurrenceMode(taskRecurrence.value);
  if (taskRecurrence.value !== "none" && taskDueDate) taskDueDate.value = "";
  if (taskRecurrence.value === "none" && taskDueDate && !taskDueDate.value) {
    taskDueDate.value = calendarState.selectedDate || "";
  }
  if (taskRecurrence.value !== "monthly" && taskRecurDay) taskRecurDay.value = "";
  if (taskRecurrence.value === "weekly" && !selectedWeekdays().length) {
    const idx = weekdayIndexFromDate(calendarState.selectedDate);
    if (idx != null) setSelectedWeekdays([idx]);
  }
  placeCalPopoverOnCell(calendarState.selectedDate);
});

taskWeekdayPicks?.addEventListener("change", () => {
  if (!selectedWeekdays().length) return;
  if ((taskRecurrence?.value || "none") !== "weekly") {
    setRecurrenceMode("weekly");
    if (taskDueDate) taskDueDate.value = "";
    placeCalPopoverOnCell(calendarState.selectedDate);
  }
});

taskCancelEdit?.addEventListener("click", () => {
  resetTaskForm();
  placeCalPopoverOnCell(calendarState.selectedDate);
});

taskForm?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const title = taskTitle?.value.trim();
  if (!title) return;
  const recurrence = (taskRecurrence?.value || "none").toLowerCase();
  const weekdays = selectedWeekdays();
  const shareEl = document.getElementById("taskShareTeam");
  const shareRow = document.getElementById("taskShareRow");
  const payload = {
    title,
    category: taskCategory?.value || "schedule",
    recurrence,
    due_date:
      recurrence === "none"
        ? taskDueDate?.value || calendarState.selectedDate || null
        : null,
    recur_day: recurrence === "monthly" ? Number(taskRecurDay?.value || 0) || null : null,
    recur_weekday: recurrence === "weekly" && weekdays.length ? weekdays[0] : null,
    recur_weekdays: recurrence === "weekly" ? weekdays : null,
    active_from: taskActiveFrom?.value || null,
    active_until: taskActiveUntil?.value || null,
    visibility:
      shareEl && shareRow && !shareRow.hidden && shareEl.checked ? "team" : "personal",
  };
  if (recurrence === "monthly" && !payload.recur_day) {
    notifyError("매달 반복이면 날짜(1-31)를 입력하세요.");
    return;
  }
  if (recurrence === "weekly" && !weekdays.length) {
    notifyError("매주 반복이면 요일을 하나 이상 선택하세요.");
    return;
  }

  const editId = taskEditId?.value;
  const res = await apiFetch(editId ? `/api/tasks/${editId}` : "/api/tasks", {
    method: editId ? "PUT" : "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || data.ok === false) {
    notifyError(data.error || "저장에 실패했습니다.");
    return;
  }
  resetTaskForm();
  await loadCalendar(calendarState.year, calendarState.month);
});

if (taskForm) hideTaskDetail();

if (taskCalendar) {
  bindCalPopoverReorder();
  loadCalendar(calendarState.year, calendarState.month, { preferToday: true });
  window.addEventListener("tasks:changed", (event) => {
    if (event.detail?.source !== "rail") return;
    loadCalendar(calendarState.year, calendarState.month);
  });
}

function classifyAdsError(note) {
  const text = String(note || "");
  const lower = text.toLowerCase();
  if (
    lower.includes("google") ||
    lower.includes("oauth2.googleapis.com") ||
    lower.includes("invalid_grant")
  ) {
    return {
      provider: "google",
      message:
        "Google 로그인 토큰이 만료·폐기되었습니다. 광고 연동에서 해제하지 말고 같은 계정으로 다시 연결해 주세요.",
    };
  }
  if (
    text.includes("Session has expired") ||
    lower.includes("access token") ||
    lower.includes("oauthexception") ||
    lower.includes("invalidated") ||
    lower.includes("meta")
  ) {
    return {
      provider: "meta",
      message:
        "Meta 로그인이 만료되었거나 세션이 끊겼습니다. 계정 연동에서 Meta를 다시 연결해 주세요.",
    };
  }
  return { provider: "other", message: text.slice(0, 180) };
}

function renderActiveAdsErrors(errors, board) {
  let errorsWrap = document.getElementById("activeAdsErrors");
  if (!errors?.length) {
    errorsWrap?.remove();
    return;
  }
  const classified = [];
  const seen = new Set();
  let hasMeta = false;
  let hasGoogle = false;
  for (const note of errors) {
    const item = classifyAdsError(note);
    if (item.provider === "meta") hasMeta = true;
    if (item.provider === "google") hasGoogle = true;
    if (!seen.has(item.message)) {
      seen.add(item.message);
      classified.push(item);
    }
  }
  if (!errorsWrap) {
    errorsWrap = document.createElement("div");
    errorsWrap.id = "activeAdsErrors";
    errorsWrap.className = "active-ads-error";
    board?.appendChild(errorsWrap);
  }
  const messages = classified
    .map((item) => `<p class="hint-error">${item.message}</p>`)
    .join("");
  const actions = [
    hasMeta
      ? `<a class="btn-link-primary btn-sm" href="/connections?tab=meta">Meta 다시 연결</a>`
      : "",
    hasGoogle
      ? `<a class="ghost btn-sm" href="/connections?tab=google">Google 다시 연결</a>`
      : "",
  ]
    .filter(Boolean)
    .join("");
  errorsWrap.innerHTML = `${messages}<div class="active-ads-error-actions">${actions}</div>`;
}

function activeMetricKeys() {
  const board = document.getElementById("activeAdsBoard");
  const raw = board?.dataset?.metricCols || "";
  try {
    const parsed = JSON.parse(raw);
    if (Array.isArray(parsed) && parsed.length) return parsed;
  } catch (_) {
    /* ignore */
  }
  return ["spend", "clicks", "installs", "install_rate", "cpi"];
}

function formatActiveMetric(ad, key) {
  const num = (v) => Number(v || 0);
  if (key === "spend") return Math.round(num(ad.spend)).toLocaleString();
  if (key === "impressions") return Math.round(num(ad.impressions)).toLocaleString();
  if (key === "clicks") return String(Math.round(num(ad.clicks)));
  if (key === "conversions") {
    const v = num(ad.conversions);
    return v ? Math.round(v).toLocaleString() : "—";
  }
  if (key === "installs") {
    const v = num(ad.installs);
    return v ? Math.round(v).toLocaleString() : "—";
  }
  if (key === "ctr" || key === "cvr" || key === "install_rate") {
    const v = num(ad[key]);
    return v ? `${v.toFixed(1)}%` : "—";
  }
  if (key === "cpa" || key === "cpi" || key === "cpc") {
    let v = num(ad[key]);
    if (key === "cpc" && !v) {
      const clicks = num(ad.clicks);
      v = clicks ? num(ad.spend) / clicks : 0;
    }
    return v ? Math.round(v).toLocaleString() : "—";
  }
  if (key === "roas") {
    const v = num(ad.roas);
    return v ? v.toFixed(2) : "—";
  }
  return "—";
}

const ACTIVE_METRIC_LABELS = {
  spend: "쓴 광고비",
  impressions: "본 횟수",
  clicks: "누른 횟수",
  ctr: "보고 누른 비율",
  cpc: "클릭 1번당 비용",
  conversions: "결과 수",
  cpa: "결과 1건당 비용",
  cvr: "결과 비율",
  roas: "광고비 대비 매출",
  installs: "앱 설치 수",
  install_rate: "설치율",
  cpi: "설치 1건당 비용",
};

function renderActiveAds(data) {
  const list = document.getElementById("activeAdsList");
  const hint = document.getElementById("activeAdsHint");
  const board = document.getElementById("activeAdsBoard");
  if (!list) return;
  const items = data.items || [];
  const metricDate = data.metric_date || "";
  const metricKeys = activeMetricKeys();
  if (hint) {
    const src =
      data.source === "cache"
        ? " · 캐시"
        : data.source === "stale_cache"
          ? " · 이전 캐시"
          : "";
    hint.textContent = metricDate
      ? `기준일 ${metricDate}${src} · 내 목표 지표 · 줄을 누르면 하위 광고 묶음이 펼쳐집니다 · 표는 옆으로 밀어 볼 수 있습니다`
      : "진행 중 캠페인";
  }
  if (board) board.dataset.metricDate = metricDate;

  renderActiveAdsErrors(data.errors, board);

  if (!items.length) {
    list.innerHTML =
      '<p class="muted">진행 중 광고가 없거나, 연동/토큰을 확인해 주세요.</p>';
    return;
  }

  const escapeHtml = (value) =>
    String(value || "-")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;");

  const headMetrics = metricKeys
    .map((key) => `<th class="num">${ACTIVE_METRIC_LABELS[key] || key}</th>`)
    .join("");

  const rows = items
    .map((ad) => {
      const account = escapeHtml(ad.account_name || ad.account_id || "-");
      const period = `${ad.start_date || "?"} ~ ${ad.end_date || "진행중"}`;
      const name = escapeHtml(ad.name || "-");
      const cells = metricKeys
        .map((key) => `<td class="num">${formatActiveMetric(ad, key)}</td>`)
        .join("");
      return `<tr class="campaign-row"
        data-platform="${escapeHtml(ad.platform || "")}"
        data-campaign-id="${escapeHtml(ad.campaign_id || "")}"
        data-account-id="${escapeHtml(ad.account_id || "")}"
        tabindex="0" role="button" title="클릭하면 광고세트 보기">
        <td>${platformBadge(ad.platform)}</td>
        <td class="account-cell">${account}</td>
        <td class="name-cell"><span class="expand-caret">▸</span> ${name}</td>
        <td class="period-cell">${period}</td>
        ${cells}
      </tr>`;
    })
    .join("");

  list.innerHTML = `<table class="active-ads-table">
    <thead>
      <tr>
        <th>채널</th><th>계정</th><th>광고 이름</th><th>광고기간</th>
        ${headMetrics}
      </tr>
    </thead>
    <tbody>${rows}</tbody>
  </table>`;
  bindCampaignRowExpanders(list);
}

function metricCells(ad) {
  return activeMetricKeys()
    .map((key) => `<td class="num">${formatActiveMetric(ad, key)}</td>`)
    .join("");
}

function activeAdsColspan() {
  return 4 + activeMetricKeys().length;
}

async function toggleCampaignAdsets(row) {
  if (!row) return;
  const table = row.closest("table");
  const tbody = row.parentElement;
  if (!table || !tbody) return;

  const campaignId = row.dataset.campaignId || "";
  const platform = row.dataset.platform || "";
  const accountId = row.dataset.accountId || "";
  const key = `${platform}:${accountId}:${campaignId}`;

  // 이미 열려 있으면 닫기
  if (row.classList.contains("is-open")) {
    row.classList.remove("is-open");
    [...tbody.querySelectorAll(`tr[data-parent="${CSS.escape(key)}"]`)].forEach((el) =>
      el.remove()
    );
    return;
  }

  row.classList.add("is-open");
  const loading = document.createElement("tr");
  loading.className = "adset-loading";
  loading.dataset.parent = key;
  const colspan = activeAdsColspan();
  loading.innerHTML =
    `<td colspan="${colspan}"><div class="skeleton-row" aria-hidden="true"></div></td>`;
  row.after(loading);

  try {
    const board = document.getElementById("activeAdsBoard");
    const metricDate = board?.dataset?.metricDate || "";
    const params = new URLSearchParams({
      platform,
      campaign_id: campaignId,
    });
    if (accountId) params.set("account_id", accountId);
    if (metricDate) params.set("date", metricDate);
    const res = await apiFetch(`/api/active-ads/adsets?${params.toString()}`);
    const data = await res.json();
    loading.remove();
    if (!res.ok || data.ok === false) {
      const err = document.createElement("tr");
      err.className = "adset-error";
      err.dataset.parent = key;
      err.innerHTML = `<td colspan="${colspan}">오류: ${data.error || res.status}</td>`;
      row.after(err);
      return;
    }
    const items = data.items || [];
    if (!items.length) {
      const empty = document.createElement("tr");
      empty.className = "adset-empty";
      empty.dataset.parent = key;
      empty.innerHTML = `<td colspan="${colspan}">광고세트가 없습니다.</td>`;
      row.after(empty);
      return;
    }
    let anchor = row;
    items.forEach((ad) => {
      const tr = document.createElement("tr");
      tr.className = "adset-row";
      tr.dataset.parent = key;
      const name = String(ad.name || "-")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;");
      tr.innerHTML = `
        <td></td>
        <td class="account-cell">광고세트</td>
        <td class="name-cell">↳ ${name}</td>
        <td class="period-cell">${ad.start_date || "?"} ~ ${ad.end_date || "진행중"}</td>
        ${metricCells(ad)}`;
      anchor.after(tr);
      anchor = tr;
    });
  } catch (err) {
    loading.remove();
    const fail = document.createElement("tr");
    fail.className = "adset-error";
    fail.dataset.parent = key;
    fail.innerHTML = `<td colspan="${colspan}">오류: ${err.message || err}</td>`;
    row.after(fail);
  }
}

function bindCampaignRowExpanders(root) {
  const scope = root || document;
  scope.querySelectorAll(".campaign-row").forEach((row) => {
    if (row.dataset.boundExpand === "1") return;
    row.dataset.boundExpand = "1";
    row.addEventListener("click", () => toggleCampaignAdsets(row));
    row.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        toggleCampaignAdsets(row);
      }
    });
  });
}

bindCampaignRowExpanders(document.getElementById("activeAdsList"));

document.getElementById("activeAdsRefresh")?.addEventListener("click", async () => {
  const btn = document.getElementById("activeAdsRefresh");
  const hint = document.getElementById("activeAdsHint");
  if (btn) {
    btn.disabled = true;
    btn.textContent = "불러오는 중...";
  }
  if (hint) hint.textContent = "진행 중 캠페인 새로고침 중...";
  try {
    const res = await apiFetch("/api/active-ads?refresh=true");
    const raw = await res.text();
    let data = null;
    try {
      data = raw ? JSON.parse(raw) : null;
    } catch {
      throw new Error(`서버 오류 (${res.status})`);
    }
    if (!res.ok) throw new Error(data?.detail || `요청 실패 (${res.status})`);
    renderActiveAds(data || { items: [], errors: [] });
  } catch (err) {
    if (hint) hint.textContent = `오류: ${err.message || err}`;
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "새로고침";
    }
  }
});
/* ---- Sticky notes (drawer only when shell.js owns the rail) ---- */
const STICKY_COLORS = ["yellow", "pink", "blue"];
const stickyRailList = window.__adpulseShellReady
  ? null
  : document.getElementById("stickyRailList");
const stickyDrawerList = document.getElementById("stickyDrawerList");
const stickyDrawer = document.getElementById("stickyDrawer");
const stickyFab = document.getElementById("stickyFab");
const stickyDrawerClose = document.getElementById("stickyDrawerClose");
const stickyAddRail = window.__adpulseShellReady
  ? null
  : document.getElementById("stickyAddRail");
const stickyAddDrawer = document.getElementById("stickyAddDrawer");

let stickyNotes = [];
try {
  const boot = document.getElementById("stickiesBootstrap");
  stickyNotes = boot ? JSON.parse(boot.textContent || "[]") : [];
  if (!Array.isArray(stickyNotes)) stickyNotes = [];
} catch {
  stickyNotes = [];
}

function stickyNoteHtml(note) {
  const color = STICKY_COLORS.includes(note.color) ? note.color : "yellow";
  const body = escapeHtml(note.body || "");
  return `<article class="sticky-note is-${color}" data-sticky-id="${note.id}">
    <button type="button" class="item-drag-handle" draggable="true" title="드래그하여 순서 변경" aria-label="메모 순서 변경">
      <svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true" fill="currentColor">
        <circle cx="5" cy="4" r="1.2"></circle><circle cx="11" cy="4" r="1.2"></circle>
        <circle cx="5" cy="8" r="1.2"></circle><circle cx="11" cy="8" r="1.2"></circle>
        <circle cx="5" cy="12" r="1.2"></circle><circle cx="11" cy="12" r="1.2"></circle>
      </svg>
    </button>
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

async function createStickyNote(color = "yellow") {
  const res = await apiFetch("/api/stickies", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ body: "", color }),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok || data?.ok === false) {
    notifyError(data?.error || "메모 추가에 실패했습니다.");
    return;
  }
  stickyNotes.push(data.item);
  renderStickyLists();
  const el = document.querySelector(`[data-sticky-body="${data.item.id}"]`);
  if (el) el.focus();
}

async function saveStickyBody(id, bodyEl) {
  const next = (bodyEl.textContent || "").replace(/\s+/g, " ").trim();
  const prev = (bodyEl.dataset.original || "").trim();
  if (next === prev) return;
  // contenteditable이 빈 줄만 남기면 placeholder가 안 보이므로 정리
  if (!next) bodyEl.textContent = "";
  const res = await apiFetch(`/api/stickies/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ body: next }),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok || data?.ok === false) {
    bodyEl.textContent = prev;
    notifyError(data?.error || "메모 저장에 실패했습니다.");
    return;
  }
  bodyEl.dataset.original = next;
  const idx = stickyNotes.findIndex((n) => String(n.id) === String(id));
  if (idx >= 0) stickyNotes[idx] = data.item;
}

async function cycleStickyColor(id) {
  const note = stickyNotes.find((n) => String(n.id) === String(id));
  if (!note) return;
  const cur = STICKY_COLORS.indexOf(note.color);
  const next = STICKY_COLORS[(cur + 1) % STICKY_COLORS.length];
  const res = await apiFetch(`/api/stickies/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ color: next }),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok || data?.ok === false) {
    notifyError(data?.error || "색 변경에 실패했습니다.");
    return;
  }
  const idx = stickyNotes.findIndex((n) => String(n.id) === String(id));
  if (idx >= 0) stickyNotes[idx] = data.item;
  renderStickyLists();
}

async function deleteStickyNote(id) {
  const okSticky = await confirmAsk("이 메모를 삭제할까요?", {
    title: "메모 삭제",
    confirmLabel: "삭제",
  });
  if (!okSticky) return;
  const res = await apiFetch(`/api/stickies/${id}`, { method: "DELETE" });
  const data = await res.json().catch(() => null);
  if (!res.ok || data?.ok === false) {
    notifyError(data?.error || "삭제에 실패했습니다.");
    return;
  }
  stickyNotes = stickyNotes.filter((n) => String(n.id) !== String(id));
  renderStickyLists();
}

function bindStickyRoot(root) {
  if (!root || root.dataset.stickyBound === "1") return;
  root.dataset.stickyBound = "1";
  root.addEventListener("click", async (event) => {
    const del = event.target.closest("[data-sticky-delete]");
    if (del) {
      event.preventDefault();
      await deleteStickyNote(del.dataset.stickyDelete);
      return;
    }
    const colorBtn = event.target.closest("[data-sticky-color]");
    if (colorBtn) {
      event.preventDefault();
      await cycleStickyColor(colorBtn.dataset.stickyColor);
    }
  });
  root.addEventListener("keydown", (event) => {
    const bodyEl = event.target.closest("[data-sticky-body]");
    if (!bodyEl) return;
    if (event.key === "Escape") {
      bodyEl.textContent = bodyEl.dataset.original || "";
      bodyEl.blur();
    }
  });
  root.addEventListener("focusout", async (event) => {
    const bodyEl = event.target.closest?.("[data-sticky-body]");
    if (!bodyEl) return;
    if (bodyEl.contains(event.relatedTarget)) return;
    await saveStickyBody(bodyEl.dataset.stickyBody, bodyEl);
  });
}

if (!window.__adpulseShellReady) {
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
  renderStickyLists();
}

/* ---- Team sharing (skip if shell.js already bound) ---- */
if (window.__adpulseShellReady) {
  // shell.js owns team UI on every page
} else {
let teamState = { has_team: false, active: null, members: [] };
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
const teamCreateBtn = document.getElementById("teamCreateBtn");
const teamJoinBtn = document.getElementById("teamJoinBtn");
const teamLeaveBtn = document.getElementById("teamLeaveBtn");
const taskShareRow = document.getElementById("taskShareRow");
const taskShareTeam = document.getElementById("taskShareTeam");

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
  if (taskShareRow) {
    taskShareRow.hidden = !has;
    if (taskShareTeam && has) taskShareTeam.checked = true;
    if (taskShareTeam && !has) taskShareTeam.checked = false;
  }
  const bar = document.getElementById("teamBar");
  if (bar) bar.dataset.hasTeam = has ? "1" : "0";
}

const teamModal = document.getElementById("teamModal");
const teamModalTitle = document.getElementById("teamModalTitle");
const teamModalCreatePane = document.getElementById("teamModalCreatePane");
const teamModalJoinPane = document.getElementById("teamModalJoinPane");
const teamModalStatus = document.getElementById("teamModalStatus");
const teamModalName = document.getElementById("teamModalName");
const teamModalCode = document.getElementById("teamModalCode");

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

teamCreateBtn?.addEventListener("click", () => openTeamModal("create"));
teamJoinBtn?.addEventListener("click", () => openTeamModal("join"));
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
  await loadCalendar(calendarState.year, calendarState.month);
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
} // end else (!window.__adpulseShellReady)

document.getElementById("onboardDismiss")?.addEventListener("click", async () => {
  try {
    await apiFetch("/api/onboarding/dismiss", { method: "POST" });
  } catch (_) {
    /* ignore */
  }
  document.getElementById("onboardCard")?.remove();
});

document.getElementById("resendVerifyBtn")?.addEventListener("click", async () => {
  const btn = document.getElementById("resendVerifyBtn");
  if (btn) btn.disabled = true;
  try {
    const res = await apiFetch("/api/verify-email/resend", { method: "POST" });
    const data = await res.json().catch(() => null);
    if (data?.already) {
      document.getElementById("verifyBanner")?.remove();
      return;
    }
    if (btn) btn.textContent = data?.ok ? "보냈습니다" : "다시 시도";
  } catch (_) {
    if (btn) btn.textContent = "다시 시도";
  } finally {
    if (btn) btn.disabled = false;
  }
});
