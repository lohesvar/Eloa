(function () {
  const root = document.documentElement;
  const stored = localStorage.getItem("eloa-django-theme");
  const preferred = window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
  root.dataset.theme = stored || preferred;

  document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      const next =
        root.dataset.theme === "dark"
          ? "light"
          : "dark";
      root.dataset.theme = next;
      localStorage.setItem("eloa-django-theme", next);
    });
  });
})();
