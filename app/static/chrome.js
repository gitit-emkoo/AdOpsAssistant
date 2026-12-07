(() => {
  const menus = Array.from(document.querySelectorAll("[data-icon-menu]"));

  function closeAll(except) {
    menus.forEach((menu) => {
      if (except && menu === except) return;
      const panel = menu.querySelector(".icon-menu__panel");
      const toggle = menu.querySelector("[data-icon-menu-toggle]");
      if (panel) panel.hidden = true;
      if (toggle) toggle.setAttribute("aria-expanded", "false");
    });
  }

  menus.forEach((menu) => {
    const toggle = menu.querySelector("[data-icon-menu-toggle]");
    const panel = menu.querySelector(".icon-menu__panel");
    if (!toggle || !panel) return;
    toggle.addEventListener("click", (ev) => {
      ev.stopPropagation();
      const open = panel.hidden;
      closeAll();
      panel.hidden = !open;
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    panel.addEventListener("click", (ev) => {
      // Keep menu open only for non-navigation buttons if needed; default close on item click.
      const t = ev.target;
      if (t && (t.closest("a") || t.closest("button") || t.closest("form"))) {
        // logout form submit should proceed; close others
        if (!t.closest("form")) closeAll();
      }
    });
  });

  document.addEventListener("click", () => closeAll());
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") closeAll();
  });
})();
