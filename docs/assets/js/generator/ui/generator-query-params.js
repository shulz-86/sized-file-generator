// author: Anastasiya Olshanskaya (c) 2026
"use strict";

(function () {
  const ui = window.SFG.generator.ui;
  const {extensionOf} = window.SFG.shared;
  const {MIN_SIZE, normalizeType, parseSizeParam} = window.SFG.domain.fileGenerationEngine;

  function hasAutoParams(search = location.search) {
    const params = new URLSearchParams(search);
    return params.has("size") && (
      params.has("type")
      || params.has("format")
      || params.has("file")
      || params.has("filename")
      || params.has("name")
    );
  }

  function applyQueryParams(elements, state, translations, search = location.search) {
    const params = new URLSearchParams(search);
    const language = params.get("lang") || params.get("language");
    const theme = params.get("theme");

    const preferencePatch = {};
    if (language && translations[language]) preferencePatch.language = language;
    if (theme === "dark" || theme === "light") preferencePatch.theme = theme;
    if (Object.keys(preferencePatch).length > 0) {
      const updated = window.SFG.shared.preferences.savePreferences(preferencePatch);
      state.language = updated.language;
      state.theme = updated.theme;
    }

    const fileName = params.get("file") || params.get("filename") || params.get("name");
    const type = normalizeType(params.get("type") || params.get("format") || extensionOf(fileName || ""));
    const size = params.get("size");
    const unit = params.get("unit");

    if (type && MIN_SIZE[type]) elements.fileType.value = type;
    state.queryFileName = fileName ? normalizeFileName(fileName, elements.fileType.value) : null;

    if (size) {
      const parsed = parseSizeParam(size, unit);
      elements.sizeValue.value = String(parsed.value);
      elements.sizeUnit.value = parsed.unit;
    }
  }

  function normalizeFileName(fileName, fileType) {
    const {outputExtension} = window.SFG.domain.fileGenerationEngine;
    const extension = outputExtension(fileType);
    const clean = String(fileName || `generated.${extension}`).replace(/[\\/:*?"<>|]/g, "_");
    return clean.replace(/\.[^.]+$/, "") + `.${extension}`;
  }

  Object.assign(ui, {hasAutoParams, applyQueryParams, normalizeFileName});
})();
