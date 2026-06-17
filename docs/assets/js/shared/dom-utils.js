// author: Anastasiya Olshanskaya (c) 2026
"use strict";

(function () {
  const shared = window.SFG.shared;

  function escapeHtml(value) {
    return String(value).replace(/[&<>"]/g, (ch) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      "\"": "&quot;"
    }[ch]));
  }

  function formatTemplate(template, args) {
    return String(template).replace(/\{(\w+)}/g, (_, key) => String(args?.[key] ?? ""));
  }

  function moonIcon() {
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8z"></path></svg>';
  }

  function sunIcon() {
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"></circle><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"></path></svg>';
  }

  function yieldToBrowser() {
    return new Promise((resolve) => setTimeout(resolve, 0));
  }

  function extensionOf(fileName) {
    const match = String(fileName || "").match(/\.([^.\/]+)$/);
    return match ? match[1].toLowerCase() : "";
  }

  Object.assign(shared, {
    escapeHtml,
    formatTemplate,
    moonIcon,
    sunIcon,
    yieldToBrowser,
    extensionOf
  });
})();
