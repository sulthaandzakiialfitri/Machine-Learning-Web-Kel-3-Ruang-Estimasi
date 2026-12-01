(() => {
  const root = document.documentElement;
  const toggle = document.getElementById("theme-toggle");
  const toggleLabel = document.getElementById("theme-toggle-label");
  const themeMeta = document.querySelector('meta[name="theme-color"]');
  const system = window.matchMedia("(prefers-color-scheme: dark)");
  const storageKey = "ruang-estimasi-theme";

  function storedTheme() {
    try {
      const value = localStorage.getItem(storageKey);
      return value === "dark" || value === "light" ? value : null;
    } catch (_) {
      return null;
    }
  }

  function setTheme(theme) {
    root.dataset.theme = theme;
    if (toggle) toggle.setAttribute("aria-label", theme === "dark" ? "Aktifkan mode terang" : "Aktifkan mode gelap");
    if (toggleLabel) toggleLabel.textContent = theme === "dark" ? "Mode terang" : "Mode gelap";
    if (themeMeta) themeMeta.setAttribute("content", theme === "dark" ? "#101d25" : "#f3f7f8");
    window.dispatchEvent(new CustomEvent("themechange", { detail: { theme } }));
  }

  setTheme(storedTheme() || (system.matches ? "dark" : "light"));
  if (toggle) {
    toggle.addEventListener("click", () => {
      const next = root.dataset.theme === "dark" ? "light" : "dark";
      try { localStorage.setItem(storageKey, next); } catch (_) {}
      setTheme(next);
    });
  }
  system.addEventListener("change", event => {
    if (!storedTheme()) setTheme(event.matches ? "dark" : "light");
  });
})();
