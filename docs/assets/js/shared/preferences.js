// author: Anastasiya Olshanskaya (c) 2026
"use strict";

(function () {
  const shared = window.SFG.shared;
  const STORAGE_KEYS = {
    language: "sfg.language",
    theme: "sfg.theme"
  };

  function normalizeLanguage(language) {
    return language === "ru" ? "ru" : "en";
  }

  function normalizeTheme(theme) {
    return theme === "dark" ? "dark" : "light";
  }

  function getPreferences() {
    return {
      language: normalizeLanguage(localStorage.getItem(STORAGE_KEYS.language) || "en"),
      theme: normalizeTheme(localStorage.getItem(STORAGE_KEYS.theme) || "light")
    };
  }

  function savePreferences(next) {
    const preferences = {
      ...getPreferences(),
      ...next
    };
    preferences.language = normalizeLanguage(preferences.language);
    preferences.theme = normalizeTheme(preferences.theme);
    localStorage.setItem(STORAGE_KEYS.language, preferences.language);
    localStorage.setItem(STORAGE_KEYS.theme, preferences.theme);
    document.documentElement.lang = preferences.language;
    document.documentElement.dataset.bsTheme = preferences.theme;
    window.dispatchEvent(new CustomEvent("sfg:preferences-changed", {detail: preferences}));
    return preferences;
  }

  function setLanguage(language) {
    return savePreferences({language});
  }

  function setTheme(theme) {
    return savePreferences({theme});
  }

  shared.preferences = {
    getPreferences,
    savePreferences,
    setLanguage,
    setTheme
  };
})();
