(() => {
  const STORAGE_KEY = "adops_ads_library_recent";
  const MAX_RECENT = 12;

  const form = document.getElementById("adsLibraryForm");
  const queryEl = document.getElementById("adsLibQuery");
  const countryEl = document.getElementById("adsLibCountry");
  const adTypeEl = document.getElementById("adsLibAdType");
  const statusEl = document.getElementById("adsLibStatus");
  const recentEl = document.getElementById("adsLibRecent");
  const clearBtn = document.getElementById("adsLibClearRecent");

  function readRecent() {
    try {
      const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
      return Array.isArray(raw) ? raw : [];
    } catch (_) {
      return [];
    }
  }

  function writeRecent(items) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(items.slice(0, MAX_RECENT)));
    } catch (_) {
      /* ignore */
    }
  }

  function buildUrl({ q, country, adType, status }) {
    const params = new URLSearchParams();
    params.set("active_status", status || "active");
    params.set("ad_type", adType || "all");
    params.set("country", country || "KR");
    params.set("media_type", "all");
    params.set("is_targeted_country", "false");
    if (q) {
      params.set("q", q);
      params.set("search_type", "keyword_unordered");
    }
    return `https://www.facebook.com/ads/library/?${params.toString()}`;
  }

  function currentValues(override = {}) {
    return {
      q: (override.q ?? queryEl?.value ?? "").trim(),
      country: override.country ?? countryEl?.value ?? "KR",
      adType: override.adType ?? adTypeEl?.value ?? "all",
      status: override.status ?? statusEl?.value ?? "active",
    };
  }

  function openSearch(values) {
    const payload = currentValues(values);
    if (!payload.q) {
      queryEl?.focus();
      return;
    }
    const url = buildUrl(payload);
    window.open(url, "_blank", "noopener");

    const next = readRecent().filter(
      (item) =>
        !(
          item.q === payload.q &&
          item.country === payload.country &&
          item.adType === payload.adType &&
          item.status === payload.status
        )
    );
    next.unshift({
      ...payload,
      at: Date.now(),
    });
    writeRecent(next);
    renderRecent();
  }

  function renderRecent() {
    if (!recentEl) return;
    const items = readRecent();
    if (clearBtn) clearBtn.hidden = !items.length;
    if (!items.length) {
      recentEl.innerHTML = `<li class="muted">아직 검색 기록이 없습니다.</li>`;
      return;
    }
    recentEl.innerHTML = items
      .map((item) => {
        const label = `${item.q} · ${item.country}`;
        return `<li>
          <button type="button" class="ads-lib-recent__btn" data-q="${escapeAttr(item.q)}" data-country="${escapeAttr(item.country)}" data-ad-type="${escapeAttr(item.adType || "all")}" data-status="${escapeAttr(item.status || "active")}">${escapeHtml(label)}</button>
        </li>`;
      })
      .join("");
    recentEl.querySelectorAll(".ads-lib-recent__btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (queryEl) queryEl.value = btn.dataset.q || "";
        if (countryEl) countryEl.value = btn.dataset.country || "KR";
        if (adTypeEl) adTypeEl.value = btn.dataset.adType || "all";
        if (statusEl) statusEl.value = btn.dataset.status || "active";
        openSearch({
          q: btn.dataset.q,
          country: btn.dataset.country,
          adType: btn.dataset.adType,
          status: btn.dataset.status,
        });
      });
    });
  }

  function escapeHtml(value) {
    return String(value)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function escapeAttr(value) {
    return escapeHtml(value).replaceAll("'", "&#39;");
  }

  form?.addEventListener("submit", (event) => {
    event.preventDefault();
    openSearch();
  });

  clearBtn?.addEventListener("click", () => {
    writeRecent([]);
    renderRecent();
  });

  document.getElementById("adsLibChips")?.querySelectorAll("[data-q]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (queryEl) queryEl.value = btn.dataset.q || "";
      openSearch({ q: btn.dataset.q });
    });
  });

  renderRecent();
})();
