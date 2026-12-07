(() => {
  const features = document.querySelectorAll(".lp-feature-list li");
  if (features.length && "IntersectionObserver" in window) {
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-in");
            io.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.25 }
    );
    features.forEach((el, i) => {
      el.style.transitionDelay = `${i * 90}ms`;
      io.observe(el);
    });
  } else {
    features.forEach((el) => el.classList.add("is-in"));
  }

  const ai = document.querySelector("[data-typing]");
  if (!ai) return;
  const full = ai.textContent.trim();
  ai.textContent = "";
  ai.classList.add("is-typing");
  let i = 0;
  const tick = () => {
    i += 1;
    ai.textContent = full.slice(0, i);
    if (i < full.length) {
      window.setTimeout(tick, 18 + Math.random() * 22);
    } else {
      ai.classList.remove("is-typing");
    }
  };
  window.setTimeout(tick, 700);
})();
