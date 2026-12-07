(() => {
  const LEVEL_TITLE = {
    ok: "완료",
    warn: "안내",
    danger: "오류",
    info: "알림",
  };

  let onCloseHandler = null;
  let closing = false;

  function ensureModal() {
    return document.getElementById("notifyModal");
  }

  function setLevel(level) {
    const modal = ensureModal();
    if (!modal) return "info";
    const panel = modal.querySelector(".notify-modal__panel");
    const dot = document.getElementById("notifyModalDot");
    const normalized = ["ok", "warn", "danger", "info"].includes(level) ? level : "info";
    if (panel) {
      panel.classList.remove("is-ok", "is-warn", "is-danger", "is-info");
      panel.classList.add(`is-${normalized}`);
    }
    if (dot) {
      dot.className = `notify-modal__dot is-${normalized}`;
    }
    return normalized;
  }

  function closeNotify() {
    const modal = ensureModal();
    if (!modal || modal.hidden || closing) return;
    closing = true;
    modal.hidden = true;
    const cb = onCloseHandler;
    onCloseHandler = null;
    closing = false;
    if (typeof cb === "function") {
      try {
        cb();
      } catch (_) {
        /* ignore */
      }
    }
  }

  function showNotify(options = {}) {
    const modal = ensureModal();
    if (!modal) return;
    const level = setLevel(options.level || "info");
    const titleEl = document.getElementById("notifyModalTitle");
    const messageEl = document.getElementById("notifyModalMessage");
    const actionsEl = document.getElementById("notifyModalActions");
    const footer = modal.querySelector(".notify-modal__footer");
    const okBtn = document.getElementById("notifyModalOk");

    onCloseHandler = typeof options.onClose === "function" ? options.onClose : null;

    if (titleEl) titleEl.textContent = options.title || LEVEL_TITLE[level] || "알림";
    if (messageEl) messageEl.textContent = options.message || "";

    if (actionsEl) {
      actionsEl.innerHTML = "";
      const actions = Array.isArray(options.actions) ? options.actions : [];
      if (actions.length) {
        actionsEl.hidden = false;
        for (const action of actions) {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = action.className || "ghost";
          btn.textContent = action.label || "확인";
          if (action.primary) btn.classList.remove("ghost");
          btn.addEventListener("click", () => {
            if (typeof action.onClick === "function") action.onClick();
            if (action.href) {
              window.location.href = action.href;
              return;
            }
            if (action.close !== false) closeNotify();
          });
          actionsEl.appendChild(btn);
        }
      } else {
        actionsEl.hidden = true;
      }
    }

    if (okBtn) {
      okBtn.textContent = options.okLabel || "확인";
    }
    if (footer) {
      footer.hidden = options.hideOk === true;
    }

    modal.hidden = false;
  }

  /** 브라우저 confirm 대신 쓰는 Promise 기반 확인 모달 */
  function showConfirm(options = {}) {
    return new Promise((resolve) => {
      let settled = false;
      const finish = (ok) => {
        if (settled) return;
        settled = true;
        onCloseHandler = null;
        closeNotify();
        resolve(Boolean(ok));
      };
      showNotify({
        level: options.level || "warn",
        title: options.title || "확인",
        message: options.message || "",
        hideOk: true,
        actions: [
          {
            label: options.cancelLabel || "취소",
            className: "ghost",
            close: false,
            onClick: () => finish(false),
          },
          {
            label: options.confirmLabel || "확인",
            className: options.danger ? "" : "ghost",
            primary: Boolean(options.danger || options.primary),
            close: false,
            onClick: () => finish(true),
          },
        ],
        onClose: () => finish(false),
      });
    });
  }

  function bindModalChrome() {
    const modal = ensureModal();
    if (!modal || modal.dataset.bound === "1") return;
    modal.dataset.bound = "1";
    document.getElementById("notifyModalClose")?.addEventListener("click", closeNotify);
    document.getElementById("notifyModalOk")?.addEventListener("click", closeNotify);
    modal.addEventListener("click", (ev) => {
      if (ev.target === modal) closeNotify();
    });
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && !modal.hidden) closeNotify();
    });
  }

  function bootServerFlash() {
    const node = document.getElementById("flashBootstrap");
    if (!node) return;
    let payload = null;
    try {
      payload = JSON.parse(node.textContent || "null");
    } catch (_) {
      payload = null;
    }
    if (!payload || !payload.message) return;
    const actions = [];
    if (payload.action && payload.action.href && payload.action.label) {
      actions.push({
        label: payload.action.label,
        href: payload.action.href,
        className: "ghost",
        close: false,
      });
    }
    showNotify({
      level: payload.level || "ok",
      title: payload.title || undefined,
      message: payload.message,
      actions,
    });
  }

  function readDismissed() {
    try {
      return JSON.parse(localStorage.getItem("adops_dismissed_alerts") || "[]");
    } catch (_) {
      return [];
    }
  }

  function writeDismissed(list) {
    try {
      localStorage.setItem("adops_dismissed_alerts", JSON.stringify(list));
    } catch (_) {
      /* ignore */
    }
  }

  function bootIntegrationAlerts() {
    const node = document.getElementById("integrationAlertsBootstrap");
    if (!node) return;
    let items = [];
    try {
      items = JSON.parse(node.textContent || "[]");
    } catch (_) {
      items = [];
    }
    if (!Array.isArray(items) || !items.length) return;

    const dismissed = readDismissed();
    const pending = items.filter((item) => {
      const key = `${item.provider || ""}-${item.status || ""}`;
      return !dismissed.includes(key);
    });
    if (!pending.length) return;

    let index = 0;
    const showNext = () => {
      if (index >= pending.length) return;
      const item = pending[index];
      const key = `${item.provider || ""}-${item.status || ""}`;
      const actions = [];
      if (item.provider) {
        actions.push({
          label: "해결 방법",
          className: "ghost",
          close: false,
          onClick: () => {
            const guideBtn = document.querySelector(
              `.open-guide[data-focus="${item.provider}"]`
            );
            if (guideBtn) guideBtn.click();
            else document.getElementById("openTokenGuide")?.click();
          },
        });
      }
      showNotify({
        level: item.level === "danger" ? "danger" : item.level === "warn" ? "warn" : "info",
        title: item.title || "연동 안내",
        message: item.message || "",
        actions,
        onClose: () => {
          const next = readDismissed();
          if (!next.includes(key)) {
            next.push(key);
            writeDismissed(next);
          }
          index += 1;
          if (index < pending.length) {
            setTimeout(showNext, 120);
          }
        },
      });
    };
    showNext();
  }

  document.addEventListener("DOMContentLoaded", () => {
    bindModalChrome();
    bootServerFlash();
    bootIntegrationAlerts();
  });

  window.showNotify = showNotify;
  window.showConfirm = showConfirm;
  window.closeNotify = closeNotify;
})();
