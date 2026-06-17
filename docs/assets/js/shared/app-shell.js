// author: Anastasiya Olshanskaya (c) 2026
"use strict";

(function () {
  const {preferences, moonIcon, sunIcon} = window.SFG.shared;
  const generatorTranslations = window.SFG.generator.ui.translations;
  const validatorTranslations = window.SFG.validator.ui.I18N;

  const routeContent = {
    generator: {
      title: {en: generatorTranslations.en["app.heading"], ru: generatorTranslations.ru["app.heading"]},
      subtitle: {en: generatorTranslations.en["app.subtitle"], ru: generatorTranslations.ru["app.subtitle"]},
      linkText: {en: generatorTranslations.en["nav.validator"], ru: generatorTranslations.ru["nav.validator"]},
      linkHash: "#validator"
    },
    validator: {
      title: {en: validatorTranslations.en.title, ru: validatorTranslations.ru.title},
      subtitle: {en: validatorTranslations.en.subtitle, ru: validatorTranslations.ru.subtitle},
      linkText: {en: validatorTranslations.en.generatorLink, ru: validatorTranslations.ru.generatorLink},
      linkHash: "#generator"
    }
  };

  const elements = {
    heading: document.getElementById("appHeading"),
    subtitle: document.getElementById("appSubtitle"),
    routeToggleLink: document.getElementById("routeToggleLink"),
    generatorPanel: document.getElementById("generatorPanel"),
    validatorPanel: document.getElementById("validatorPanel"),
    themeToggle: document.getElementById("themeToggle"),
    langEn: document.getElementById("langEnToggle"),
    langRu: document.getElementById("langRuToggle")
  };

  function currentRoute() {
    if (window.location.hash === "#validator") return "validator";
    if (window.location.hash === "#generator") return "generator";
    const view = new URLSearchParams(window.location.search).get("view");
    return view === "validator" ? "validator" : "generator";
  }

  function render() {
    const route = currentRoute();
    const state = preferences.getPreferences();
    const content = routeContent[route];

    elements.generatorPanel.hidden = route !== "generator";
    elements.validatorPanel.hidden = route !== "validator";
    elements.heading.textContent = content.title[state.language];
    elements.subtitle.textContent = content.subtitle[state.language];
    elements.routeToggleLink.textContent = content.linkText[state.language];
    elements.routeToggleLink.setAttribute("href", content.linkHash);
    elements.langEn.classList.toggle("active", state.language === "en");
    elements.langRu.classList.toggle("active", state.language === "ru");
    elements.langEn.setAttribute("aria-pressed", String(state.language === "en"));
    elements.langRu.setAttribute("aria-pressed", String(state.language === "ru"));
    elements.themeToggle.innerHTML = state.theme === "dark" ? sunIcon() : moonIcon();
    elements.themeToggle.setAttribute("aria-label", state.theme === "dark" ? "Switch to light theme" : "Switch to dark theme");
    document.title = content.title[state.language];
    window.dispatchEvent(new CustomEvent("sfg:route-changed", {detail: {route}}));
  }

  function initAppShell() {
    render();
    elements.themeToggle.addEventListener("click", () => {
      const state = preferences.getPreferences();
      preferences.setTheme(state.theme === "dark" ? "light" : "dark");
    });
    elements.langEn.addEventListener("click", () => preferences.setLanguage("en"));
    elements.langRu.addEventListener("click", () => preferences.setLanguage("ru"));
    window.addEventListener("hashchange", render);
    window.addEventListener("sfg:preferences-changed", render);
  }

  window.SFG.shared.initAppShell = initAppShell;
  document.addEventListener("DOMContentLoaded", initAppShell);
})();
