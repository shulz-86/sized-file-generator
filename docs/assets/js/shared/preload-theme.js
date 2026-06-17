// author: Anastasiya Olshanskaya (c) 2026
(function () {
  "use strict";
  try {
    var theme = localStorage.getItem("sfg.theme") || "light";
    var language = localStorage.getItem("sfg.language") || "en";
    document.documentElement.setAttribute("data-bs-theme", theme);
    document.documentElement.setAttribute("lang", language);
  } catch (_) {
    document.documentElement.setAttribute("data-bs-theme", "light");
    document.documentElement.setAttribute("lang", "en");
  }
})();
