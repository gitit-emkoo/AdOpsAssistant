(() => {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* —— Preloader (pulse logo draw) —— */
  const preload = document.getElementById("lpPreload");
  const finishPreload = () => {
    if (!preload || preload.classList.contains("is-done")) return;
    preload.classList.add("is-done");
    window.setTimeout(() => preload.remove(), 420);
  };
  const pulsePath = document.getElementById("lpPreloadPulse");
  if (pulsePath && !reduceMotion) {
    try {
      const len = Math.ceil(pulsePath.getTotalLength());
      preload?.style.setProperty("--lp-draw-len", String(len));
    } catch {
      /* keep CSS fallback */
    }
  }
  window.setTimeout(finishPreload, reduceMotion ? 80 : 1280);

  /* —— Theme —— */
  const root = document.documentElement;
  const themeBtn = document.getElementById("lpThemeToggle");
  function setTheme(mode) {
    root.setAttribute("data-theme", mode);
    try {
      localStorage.setItem("adpulse_theme", mode);
    } catch {
      /* ignore */
    }
  }
  themeBtn?.addEventListener("click", () => {
    const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    setTheme(next);
  });

  /* —— Gradient rings (AI pill + ghost buttons): idle spin + scroll —— */
  const ringTargets = Array.prototype.slice.call(
    document.querySelectorAll(".lp-logo__pill, .lp-btn--ghost")
  );
  if (ringTargets.length && !reduceMotion) {
    let baseAngle = 0;
    let lastTs = performance.now();
    const spinDegPerSec = 360 / 2.6;
    const tickPill = (now) => {
      const dt = Math.min(0.05, (now - lastTs) / 1000);
      lastTs = now;
      baseAngle = (baseAngle + spinDegPerSec * dt) % 360;
      const scrollBoost = (window.scrollY || 0) * 0.45;
      const angle = `${(baseAngle + scrollBoost) % 360}deg`;
      ringTargets.forEach((el) => el.style.setProperty("--lp-pill-angle", angle));
      requestAnimationFrame(tickPill);
    };
    requestAnimationFrame(tickPill);
  }

  /* —— Desktop-only background atmosphere parallax (thin) —— */
  const atmosphere = document.getElementById("lpAtmosphere");
  const desktopParallax = window.matchMedia(
    "(min-width: 901px) and (hover: hover) and (pointer: fine)"
  );
  if (atmosphere && !reduceMotion && desktopParallax.matches) {
    const glows = Array.prototype.slice.call(
      atmosphere.querySelectorAll(".lp-atmosphere__glow")
    );
    const target = { mx: 0, my: 0, sy: 0 };
    const current = { mx: 0, my: 0, sy: 0 };
    let rafAtm = 0;

    const onMove = (e) => {
      const nx = (e.clientX / window.innerWidth) * 2 - 1;
      const ny = (e.clientY / window.innerHeight) * 2 - 1;
      target.mx = nx;
      target.my = ny;
    };
    const onScroll = () => {
      target.sy = window.scrollY || 0;
    };
    const tickAtm = () => {
      current.mx += (target.mx - current.mx) * 0.06;
      current.my += (target.my - current.my) * 0.06;
      current.sy += (target.sy - current.sy) * 0.08;
      glows.forEach((el) => {
        const depth = parseFloat(el.getAttribute("data-depth") || "0.03");
        const ax = current.mx * 28 * (depth / 0.04) - current.sy * depth;
        const ay = current.my * 18 * (depth / 0.04) + current.sy * depth * 0.55;
        el.style.setProperty("--ax", ax.toFixed(2) + "px");
        el.style.setProperty("--ay", ay.toFixed(2) + "px");
      });
      rafAtm = requestAnimationFrame(tickAtm);
    };

    window.addEventListener("pointermove", onMove, { passive: true });
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    rafAtm = requestAnimationFrame(tickAtm);

    desktopParallax.addEventListener?.("change", (ev) => {
      if (!ev.matches) {
        cancelAnimationFrame(rafAtm);
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("scroll", onScroll);
        glows.forEach((el) => {
          el.style.setProperty("--ax", "0px");
          el.style.setProperty("--ay", "0px");
        });
      }
    });
  }

  const endWave = document.getElementById("endWave");
  if (endWave) {
    endWave.setAttribute(
      "d",
      "M0 20 H40 L48 12 L56 20 H70 L76 28 L84 4 L92 36 L98 20 H140 L148 14 L158 20 H220 L228 12 L236 20 H250 L256 28 L264 4 L272 36 L278 20 H340 L348 14 L358 20 H420"
    );
  }

  /* —— Mini pain waves (color + draw-on-view via WAAPI) —— */
  const mini = {
    wobble: "M2 18 H20 L26 10 L32 26 L38 18 H58 L64 8 L70 28 L76 18 H100 L106 12 L112 24 L118 18 H158",
    "split-a": "M2 18 H40 L46 8 L52 28 L58 18 H78",
    "split-x": "M82 10 L90 18 L98 10 M82 26 L90 18 L98 26",
    "split-b": "M102 18 H158",
    flat: "M2 18 H50 L56 14 L62 22 L68 18 H90 L110 18 H130 L136 16 L142 20 L148 18 H158",
  };
  document.querySelectorAll("[data-mini-wave]").forEach((path) => {
    const key = path.getAttribute("data-mini-wave");
    if (mini[key]) path.setAttribute("d", mini[key]);
  });

  const waveSvgs = Array.prototype.slice.call(document.querySelectorAll("[data-wave-draw]"));
  const wavePaths = [];
  waveSvgs.forEach((svg, svgIndex) => {
    Array.prototype.slice.call(svg.querySelectorAll(".pain__wave-path")).forEach((path, pathIndex) => {
      let len = 200;
      try {
        len = Math.max(1, Math.ceil(path.getTotalLength()));
      } catch {
        /* fallback */
      }
      path.style.strokeDasharray = String(len);
      path.style.strokeDashoffset = reduceMotion ? "0" : String(len);
      wavePaths.push({ path, len, delay: svgIndex * 160 + pathIndex * 220 });
    });
  });

  const WAVE_DRAW_MS = 1100;
  const WAVE_HOLD_MS = 700;
  const WAVE_GAP_MS = 450;
  let waveAnims = [];
  let waveLoopTimer = 0;
  let wavesVisible = false;

  function stopPainWaves() {
    window.clearTimeout(waveLoopTimer);
    waveAnims.forEach((anim) => {
      try {
        anim.cancel();
      } catch {
        /* ignore */
      }
    });
    waveAnims = [];
  }

  function playPainWavesOnce() {
    if (reduceMotion || !wavesVisible) return;
    stopPainWaves();
    let maxEnd = 0;
    wavePaths.forEach(({ path, len, delay }) => {
      path.style.strokeDashoffset = String(len);
      maxEnd = Math.max(maxEnd, delay + WAVE_DRAW_MS);
      if (typeof path.animate === "function") {
        const anim = path.animate(
          [
            { strokeDashoffset: len, offset: 0 },
            { strokeDashoffset: 0, offset: 1 },
          ],
          {
            duration: WAVE_DRAW_MS,
            delay,
            easing: "cubic-bezier(0.4, 0, 0.2, 1)",
            fill: "forwards",
          }
        );
        waveAnims.push(anim);
      } else {
        window.setTimeout(() => {
          if (!wavesVisible) return;
          path.style.transition = `stroke-dashoffset ${WAVE_DRAW_MS}ms cubic-bezier(0.4, 0, 0.2, 1)`;
          path.style.strokeDashoffset = "0";
        }, delay);
      }
    });
    waveLoopTimer = window.setTimeout(() => {
      if (!wavesVisible) return;
      wavePaths.forEach(({ path, len }) => {
        path.style.strokeDashoffset = String(len);
      });
      waveLoopTimer = window.setTimeout(playPainWavesOnce, WAVE_GAP_MS);
    }, maxEnd + WAVE_HOLD_MS);
  }

  if (!reduceMotion && wavePaths.length) {
    const painRoot = document.querySelector(".pain") || waveSvgs[0];
    if (painRoot && "IntersectionObserver" in window) {
      const io = new IntersectionObserver(
        (entries) => {
          const on = entries.some((e) => e.isIntersecting);
          if (on && !wavesVisible) {
            wavesVisible = true;
            playPainWavesOnce();
          } else if (!on && wavesVisible) {
            wavesVisible = false;
            stopPainWaves();
            wavePaths.forEach(({ path, len }) => {
              path.style.strokeDashoffset = String(len);
            });
          }
        },
        { threshold: 0.15 }
      );
      io.observe(painRoot);
    } else {
      wavesVisible = true;
      playPainWavesOnce();
    }
  }

  /* —— Shared metric board: chips light up; active strip shows why —— */
  const METRICS = {
    "쇼핑몰": [
      ["광고비", "오늘 얼마 쓰고 있는지"],
      ["ROAS", "쓴 돈 대비 매출"],
      ["구매 전환수", "실제 주문으로 이어진 수"],
      ["구매당 비용", "주문 1건에 든 광고비"],
      ["장바구니 이탈", "구매 직전 이탈 신호"],
      ["평균 주문액", "주문 1건당 평균 매출"],
    ],
    "예약·문의": [
      ["광고비", "오늘 얼마 쓰고 있는지"],
      ["문의 수", "전화·폼·메시지 문의 합계"],
      ["문의당 비용", "문의 1건에 든 광고비"],
      ["클릭률", "소재 반응도"],
      ["전환율", "클릭 후 문의로 이어진 비율"],
      ["노출수", "광고가 몇 번 보였는지"],
    ],
    "앱 설치": [
      ["광고비", "오늘 얼마 쓰고 있는지"],
      ["설치 수", "광고로 늘어난 설치"],
      ["설치당 비용", "설치 1건에 든 광고비"],
      ["클릭률", "소재 반응도"],
      ["노출당 비용", "같은 예산으로 얼마나 노출되는지"],
      ["인앱 이벤트", "설치 후 핵심 행동으로 이어진 수"],
    ],
  };

  const tabs = document.getElementById("metricTabs");
  const panel = document.getElementById("metricPanel");
  const chipList = document.getElementById("metricChipList");
  const activeList = document.getElementById("metricActiveList");
  if (tabs && panel && chipList && activeList) {
    const catalog = [];
    const seen = new Map();
    Object.keys(METRICS).forEach((biz) => {
      METRICS[biz].forEach(([name, why], order) => {
        if (!seen.has(name)) {
          seen.set(name, catalog.length);
          catalog.push({ name, byBiz: {} });
        }
        catalog[seen.get(name)].byBiz[biz] = { why, order };
      });
    });

    chipList.innerHTML = catalog
      .map(
        (m) =>
          '<li><span class="metric-board__chip" data-metric="' +
          m.name +
          '"><span class="metric-board__chip-rank" aria-hidden="true"></span>' +
          m.name +
          "</span></li>"
      )
      .join("");

    const chips = Array.prototype.slice.call(chipList.querySelectorAll(".metric-board__chip"));

    function renderActive(key) {
      const rows = METRICS[key] || [];
      activeList.innerHTML = rows
        .map(
          (row, i) =>
            "<li>" +
            '<span class="metric-board__active-rank" aria-hidden="true">' +
            String(i + 1).padStart(2, "0") +
            "</span>" +
            '<p class="metric-board__active-name">' +
            row[0] +
            "</p>" +
            '<p class="metric-board__active-why">' +
            row[1] +
            "</p>" +
            "</li>"
        )
        .join("");
    }

    function show(key) {
      Array.prototype.forEach.call(tabs.children, (btn) => {
        const on = btn.textContent === key;
        btn.setAttribute("aria-selected", on ? "true" : "false");
        btn.tabIndex = on ? 0 : -1;
      });
      panel.setAttribute("aria-label", key + "에서 켜지는 지표");

      chips.forEach((el) => {
        const name = el.getAttribute("data-metric");
        const hit = catalog[seen.get(name)].byBiz[key];
        const rankEl = el.querySelector(".metric-board__chip-rank");
        if (hit) {
          el.classList.add("is-on");
          el.classList.remove("is-primary");
          rankEl.textContent = String(hit.order + 1);
        } else {
          el.classList.remove("is-on", "is-primary");
          rankEl.textContent = "";
        }
      });

      if (reduceMotion) {
        renderActive(key);
        return;
      }
      activeList.classList.add("is-swap");
      window.setTimeout(() => {
        renderActive(key);
        activeList.classList.remove("is-swap");
      }, 140);
    }

    Object.keys(METRICS).forEach((key, i) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.setAttribute("role", "tab");
      btn.id = "metricTab-" + i;
      btn.textContent = key;
      btn.addEventListener("click", () => show(key));
      tabs.appendChild(btn);
    });
    show("쇼핑몰");
  }

  /* —— Diagnosis action deck (Triple Whale–style mock) —— */
  const deck = document.querySelector("[data-action-deck]");
  if (deck) {
    const ACTIONS = [
      {
        title: "Meta 리타겟 소재 2개를 교체하세요",
        metric: "+38%",
        sub: "문의당 비용 · ₩12,400 → ₩17,100",
        why: "Google 브랜드 검색은 안정적인데 Meta 리타겟만 올랐습니다. 비용 상승 전에 클릭률이 먼저 떨어졌으므로 소재 피로 가능성이 높습니다.",
      },
      {
        title: "리타겟 일예산을 20% 낮춰 보세요",
        metric: "₩84,000",
        sub: "오늘 예상 소진 · 점검 캠페인",
        why: "문의당 비용이 목표 범위를 넘긴 채 예산만 빠르게 소진되고 있습니다. 소재 교체 전까지 노출을 줄이면 낭비를 막을 수 있습니다.",
      },
      {
        title: "Google 브랜드 검색 예산을 유지하세요",
        metric: "정상",
        sub: "전환율 · 7일 평균 대비 −2%",
        why: "브랜드 검색은 정상 범위입니다. 리타겟 이상이 안정될 때까지 예산을 옮기지 않는 편이 낫습니다.",
      },
    ];
    let idx = 0;
    const titleEl = deck.querySelector("[data-action-title]");
    const metricEl = deck.querySelector("[data-action-metric]");
    const subEl = deck.querySelector("[data-action-sub]");
    const whyEl = deck.querySelector("[data-action-why]");
    const pageEl = deck.querySelector("[data-action-page]");
    const toastEl = deck.querySelector("[data-action-toast]");
    const whyDetails = deck.querySelector(".dx-action__why");

    function renderAction(i) {
      const card = ACTIONS[i];
      if (!card) return;
      titleEl.textContent = card.title;
      metricEl.textContent = card.metric;
      subEl.textContent = card.sub;
      whyEl.textContent = card.why;
      pageEl.textContent = i + 1 + " / " + ACTIONS.length;
      if (whyDetails) whyDetails.open = false;
      if (toastEl) {
        toastEl.hidden = true;
        toastEl.textContent = "";
      }
    }

    deck.querySelector("[data-action-prev]")?.addEventListener("click", () => {
      idx = (idx - 1 + ACTIONS.length) % ACTIONS.length;
      renderAction(idx);
    });
    deck.querySelector("[data-action-next]")?.addEventListener("click", () => {
      idx = (idx + 1) % ACTIONS.length;
      renderAction(idx);
    });

    const toastMap = {
      approve: "승인으로 표시했습니다. (예시)",
      reject: "오늘은 보류로 표시했습니다. (예시)",
      ask: "AI 채팅으로 이어질 자리입니다. (예시)",
    };
    deck.querySelectorAll("[data-action-demo]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.getAttribute("data-action-demo");
        if (!toastEl || !toastMap[key]) return;
        toastEl.hidden = false;
        toastEl.textContent = toastMap[key];
      });
    });

    renderAction(0);
  }
})();
