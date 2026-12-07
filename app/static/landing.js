(() => {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* —— Preloader (short) —— */
  const preload = document.getElementById("lpPreload");
  const finishPreload = () => {
    if (!preload) return;
    preload.classList.add("is-done");
    window.setTimeout(() => preload.remove(), 400);
  };
  window.setTimeout(finishPreload, reduceMotion ? 120 : 700);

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

  /* —— Drag carousel —— */
  const carousel = document.querySelector("[data-carousel]");
  const track = document.querySelector("[data-carousel-track]");
  if (carousel && track) {
    let x = 0;
    let startX = 0;
    let startOffset = 0;
    let dragging = false;
    let moved = false;

    const maxX = () => Math.min(0, carousel.clientWidth - track.scrollWidth);

    function apply(nx, animate) {
      x = Math.max(maxX(), Math.min(0, nx));
      track.style.transition = animate ? "transform 0.35s cubic-bezier(0.22, 1, 0.36, 1)" : "none";
      track.style.transform = `translate3d(${x}px,0,0)`;
    }

    function onDown(clientX) {
      dragging = true;
      moved = false;
      startX = clientX;
      startOffset = x;
      carousel.classList.add("is-dragging");
      track.style.transition = "none";
    }
    function onMove(clientX) {
      if (!dragging) return;
      const dx = clientX - startX;
      if (Math.abs(dx) > 4) moved = true;
      apply(startOffset + dx, false);
    }
    function onUp() {
      if (!dragging) return;
      dragging = false;
      carousel.classList.remove("is-dragging");
      // soft snap to nearest slide
      const slide = track.querySelector(".lp-slide");
      const step = slide ? slide.getBoundingClientRect().width + 16 : 280;
      const snapped = Math.round(x / step) * step;
      apply(snapped, true);
    }

    carousel.addEventListener("pointerdown", (ev) => {
      if (ev.button != null && ev.button !== 0) return;
      carousel.setPointerCapture?.(ev.pointerId);
      onDown(ev.clientX);
    });
    carousel.addEventListener("pointermove", (ev) => onMove(ev.clientX));
    carousel.addEventListener("pointerup", onUp);
    carousel.addEventListener("pointercancel", onUp);
    carousel.addEventListener("pointerleave", () => {
      if (dragging) onUp();
    });
    // prevent accidental link clicks after drag
    carousel.addEventListener("click", (ev) => {
      if (moved) {
        ev.preventDefault();
        ev.stopPropagation();
      }
    }, true);

    window.addEventListener(
      "resize",
      () => {
        apply(x, false);
      },
      { passive: true }
    );
  }

  /* —— AI typing in mock —— */
  const ai = document.querySelector("[data-typing]");
  if (ai && !reduceMotion) {
    const full = ai.textContent.trim();
    ai.textContent = "";
    ai.classList.add("is-typing");
    let i = 0;
    const tick = () => {
      i += 1;
      ai.textContent = full.slice(0, i);
      if (i < full.length) {
        window.setTimeout(tick, 16 + Math.random() * 20);
      } else {
        ai.classList.remove("is-typing");
      }
    };
    window.setTimeout(tick, 900);
  }
})();
