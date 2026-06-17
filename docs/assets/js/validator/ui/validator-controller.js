// author: Anastasiya Olshanskaya (c) 2026
"use strict";

(function () {
  const ui = window.SFG.validator.ui;
  const readerAdapter = window.SFG.adapters.browserFileReader;
  const {preferences} = window.SFG.shared;
  const validateFile = (file, expectedId, schemaText) => window.SFG.application.validator.validateFile({file, expectedId, schemaText, readerAdapter});

  function createValidatorController() {
    const currentPreferences = preferences.getPreferences();
    const state = {
      lang: currentPreferences.language,
      theme: currentPreferences.theme,
      lastResultPlain: ""
    };
    const elements = ui.resolveValidatorElements();
    const translate = (key) => ui.I18N[state.lang][key] || ui.I18N.ru[key] || key;
    const view = ui.createValidatorView(elements, state, translate);
    const resultRenderer = ui.createValidatorResultRenderer(elements, state, translate);

    function init() {
      view.renderOptions("auto");
      view.renderSupportedFormats();
      view.applyLanguage();
      view.applyTheme();
      ui.wireDragAndDrop(elements.dropZone, elements.fileInput);
      wireEvents();
      window.addEventListener("sfg:preferences-changed", syncPreferences);
      window.addEventListener("sfg:route-changed", handleRouteChange);
    }

    function syncPreferences(event) {
      state.lang = event.detail.language;
      state.theme = event.detail.theme;
      view.applyLanguage();
      view.applyTheme();
    }

    function handleRouteChange(event) {
      if (event.detail && event.detail.route === "validator") {
        view.applyLastGeneratedFormatOrAuto();
      }
    }

    function wireEvents() {
      elements.validateBtn.addEventListener("click", validateSelectedFile);
      elements.copyResultBtn.addEventListener("click", copyResult);
      elements.fileInput.addEventListener("change", view.updateFileName);
      elements.expectedFormat.addEventListener("change", () => {
        view.updateSchemaPanel();
      });
      elements.loadDefaultXmlSchemaBtn?.addEventListener("click", () => {
        elements.schemaText.value = window.SFG.shared.DEFAULT_XML_XSD;
        elements.schemaText.dataset.schemaType = "xml";
      });
      elements.loadDefaultJsonSchemaBtn?.addEventListener("click", () => {
        elements.schemaText.value = window.SFG.shared.DEFAULT_JSON_SCHEMA;
        elements.schemaText.dataset.schemaType = "json";
      });
    }

    async function validateSelectedFile() {
      const file = elements.fileInput.files && elements.fileInput.files[0];
      if (!file) {
        resultRenderer.renderMessage(translate("noFile"));
        return;
      }

      const expectedId = elements.expectedFormat.value;
      const schemaText = collectSchemaText(expectedId);
      const validation = await validateFile(file, expectedId, schemaText);
      resultRenderer.renderResult(file, expectedId, validation);
    }

    function collectSchemaText(expectedId) {
      if (expectedId === "xml" || expectedId === "json") {
        return elements.schemaText?.value || "";
      }
      return "";
    }

    async function copyResult() {
      if (!state.lastResultPlain) return;
      try {
        await navigator.clipboard.writeText(state.lastResultPlain);
        updateCopyButton("copied", 1400);
      } catch (_) {
        copyWithTextAreaFallback();
        updateCopyButton("copiedFallback", 1800);
      }
    }

    function copyWithTextAreaFallback() {
      const temp = document.createElement("textarea");
      temp.value = state.lastResultPlain;
      temp.style.position = "fixed";
      temp.style.left = "-9999px";
      document.body.appendChild(temp);
      temp.focus();
      temp.select();
      document.execCommand("copy");
      temp.remove();
    }

    function updateCopyButton(key, timeoutMs) {
      elements.copyResultBtn.textContent = translate(key);
      setTimeout(() => {
        elements.copyResultBtn.textContent = translate("copyResult");
      }, timeoutMs);
    }

    return {init};
  }

  ui.createValidatorController = createValidatorController;
})();
