// author: Anastasiya Olshanskaya (c) 2026
"use strict";

(function () {
  const ui = window.SFG.validator.ui;
  const domain = window.SFG.domain.validator;
  const {moonIcon, sunIcon} = window.SFG.shared;

  function resolveValidatorElements() {
    const root = document.getElementById("validatorPanel") || document;
    return {
      root,
      expectedFormat: document.getElementById("expectedFormat"),
      fileInput: document.getElementById("fileInput"),
      fileInputName: document.getElementById("fileInputName"),
      validateBtn: document.getElementById("validateBtn"),
      result: document.getElementById("result"),
      copyResultBtn: document.getElementById("copyResultBtn"),
      supportedFormats: document.getElementById("supportedFormats"),
      dropZone: document.getElementById("dropZone"),
      schemaPanel: document.getElementById("validatorSchemaPanel"),
      schemaText: document.getElementById("validatorSchema"),
      loadDefaultXmlSchemaBtn: document.getElementById("validatorLoadDefaultXmlSchemaBtn"),
      loadDefaultJsonSchemaBtn: document.getElementById("validatorLoadDefaultJsonSchemaBtn"),
      langEn: document.getElementById("langEn") || document.getElementById("langEnToggle"),
      langRu: document.getElementById("langRu") || document.getElementById("langRuToggle"),
      themeToggle: document.getElementById("themeToggle")
    };
  }

  function createValidatorView(elements, state, translate) {
    function applyLanguage() {
      document.documentElement.lang = state.lang;
      elements.root.querySelectorAll("[data-i18n]").forEach((node) => {
        node.textContent = translate(node.getAttribute("data-i18n"));
      });
      elements.langEn.classList.toggle("active", state.lang === "en");
      elements.langRu.classList.toggle("active", state.lang === "ru");
      renderOptions();
      renderSupportedFormats();
      applyTheme();
      if (state.lastResultPlain) elements.copyResultBtn.textContent = translate("copyResult");
      updateFileName();
      updateSchemaPanel();
    }

    function applyTheme() {
      document.documentElement.setAttribute("data-bs-theme", state.theme);
      elements.themeToggle.innerHTML = state.theme === "dark" ? sunIcon() : moonIcon();
      elements.themeToggle.setAttribute("aria-label", state.theme === "dark" ? translate("themeToLight") : translate("themeToDark"));
      elements.themeToggle.setAttribute("title", state.theme === "dark" ? translate("themeToLight") : translate("themeToDark"));
    }

    function renderOptions(preferredValue = null) {
      const currentValue = preferredValue || elements.expectedFormat.value || "auto";
      elements.expectedFormat.innerHTML = "";
      appendOption("auto", translate("auto"));
      domain.FORMATS.forEach((format) => appendOption(format.id, format.label));
      const knownIds = ["auto", ...domain.FORMATS.map((format) => format.id)];
      elements.expectedFormat.value = knownIds.includes(currentValue) ? currentValue : "auto";
    }

    function applyLastGeneratedFormatOrAuto() {
      const generated = localStorage.getItem("sfg.lastGeneratedValidatorFormat");
      const shouldUseGenerated = localStorage.getItem("sfg.applyLastGeneratedOnValidator") === "1";
      if (shouldUseGenerated && generated) {
        renderOptions(generated);
        localStorage.removeItem("sfg.applyLastGeneratedOnValidator");
      } else {
        renderOptions("auto");
      }
      updateSchemaPanel();
    }

    function updateSchemaPanel() {
      const expectedId = elements.expectedFormat?.value || "auto";
      const needsXmlSchema = expectedId === "xml";
      const needsJsonSchema = expectedId === "json";
      const needsSchema = needsXmlSchema || needsJsonSchema;
      elements.schemaPanel?.classList.toggle("d-none", !needsSchema);
      elements.loadDefaultXmlSchemaBtn?.classList.toggle("d-none", !needsXmlSchema);
      elements.loadDefaultJsonSchemaBtn?.classList.toggle("d-none", !needsJsonSchema);
      if (needsSchema && elements.schemaText) {
        const previousType = elements.schemaText.dataset.schemaType || "";
        if (!elements.schemaText.value.trim() || previousType !== expectedId) {
          elements.schemaText.value = needsXmlSchema ? window.SFG.shared.DEFAULT_XML_XSD : window.SFG.shared.DEFAULT_JSON_SCHEMA;
          elements.schemaText.dataset.schemaType = expectedId;
        }
      }
    }

    function renderSupportedFormats() {
      if (!elements.supportedFormats) return;
      elements.supportedFormats.innerHTML = "";
      for (const format of domain.FORMATS) {
        const badge = document.createElement("span");
        badge.className = "format-badge";
        badge.textContent = format.label;
        elements.supportedFormats.appendChild(badge);
      }
    }

    function updateFileName() {
      if (!elements.fileInputName) return;
      const file = elements.fileInput?.files && elements.fileInput.files[0];
      elements.fileInputName.textContent = file ? file.name : translate("fileInputNoFile");
      elements.fileInputName.title = elements.fileInputName.textContent;
    }

    function appendOption(value, label) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = label;
      elements.expectedFormat.appendChild(option);
    }

    function setLanguage(lang) {
      window.SFG.shared.preferences.setLanguage(lang);
    }

    function setTheme(theme) {
      window.SFG.shared.preferences.setTheme(theme);
    }

    return {
      applyLanguage,
      applyTheme,
      renderOptions,
      renderSupportedFormats,
      applyLastGeneratedFormatOrAuto,
      setLanguage,
      setTheme,
      updateSchemaPanel,
      updateFileName
    };
  }

  Object.assign(ui, {resolveValidatorElements, createValidatorView});
})();
