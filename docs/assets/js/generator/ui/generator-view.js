// author: Anastasiya Olshanskaya (c) 2026
"use strict";

(function () {
  const ui = window.SFG.generator.ui;
  const {escapeHtml, moonIcon, sunIcon} = window.SFG.shared;

  const FORMAT_LABELS = {
    apk: "APK", avi: "AVI", bin: "BIN", bmp: "BMP", cer: "CER", dll: "DLL", doc: "DOC",
    docx: "DOCX", exe: "EXE", gif: "GIF", ico: "ICO", jpeg: "JPEG", jpg: "JPG",
    json: "JSON", mp3: "MP3", mpeg: "MPEG", msi: "MSI", osx: "OSX", pdf: "PDF",
    pdfa1: "PDF/A-1", pdfa2: "PDF/A-2", pdfa3: "PDF/A-3", pdfe: "PDF/E-1",
    pdfx1a: "PDF/X-1a", pdfx3: "PDF/X-3", pdfx4: "PDF/X-4", pkg: "PKG", png: "PNG",
    rar: "RAR", rtf: "RTF", sig: "SIG", svg: "SVG", tgz: "TGZ", tiff: "TIFF", txt: "TXT",
    wav: "WAV", webp: "WEBP", xls: "XLS", xlsx: "XLSX", xml: "XML", zip: "ZIP"
  };

  function resolveGeneratorElements() {
    const root = document.getElementById("generatorPanel") || document;
    return {
      root,
      form: document.getElementById("generatorForm"),
      fileType: document.getElementById("fileType"),
      sizeValue: document.getElementById("sizeValue"),
      sizeUnit: document.getElementById("sizeUnit"),
      generateBtn: document.getElementById("generateBtn"),
      cancelBtn: document.getElementById("cancelBtn"),
      progressArea: document.getElementById("progressArea"),
      progressText: document.getElementById("progressText"),
      progressPercent: document.getElementById("progressPercent"),
      progressBar: document.getElementById("progressBar"),
      status: document.getElementById("status"),
      formatDetails: document.getElementById("formatDetails"),
      schemaPanel: document.getElementById("generatorSchemaPanel"),
      schemaText: document.getElementById("generatorSchema"),
      loadDefaultXmlSchemaBtn: document.getElementById("loadDefaultXmlSchemaBtn"),
      loadDefaultJsonSchemaBtn: document.getElementById("loadDefaultJsonSchemaBtn"),
      templateInput: document.getElementById("generatorTemplate"),
      templateInputName: document.getElementById("generatorTemplateName"),
      themeToggle: document.getElementById("themeToggle"),
      langEnToggle: document.getElementById("langEnToggle"),
      langRuToggle: document.getElementById("langRuToggle")
    };
  }

  function createGeneratorView(elements, state, translate) {
    function applyLanguage() {
      document.documentElement.lang = state.language;
      elements.root.querySelectorAll("[data-i18n]").forEach((node) => {
        node.textContent = translate(node.dataset.i18n);
      });
      elements.root.querySelectorAll("[data-i18n-html]").forEach((node) => {
        node.innerHTML = translate(node.dataset.i18nHtml);
      });
      elements.langEnToggle.classList.toggle("active", state.language === "en");
      elements.langRuToggle.classList.toggle("active", state.language === "ru");
      elements.langEnToggle.setAttribute("aria-pressed", String(state.language === "en"));
      elements.langRuToggle.setAttribute("aria-pressed", String(state.language === "ru"));
      elements.progressText.textContent = translate(state.progressKey);
      updateTemplateFileName();
      updateDetails();
    }

    function applyTheme() {
      document.documentElement.dataset.bsTheme = state.theme;
      elements.themeToggle.innerHTML = state.theme === "dark" ? sunIcon() : moonIcon();
      elements.themeToggle.setAttribute("aria-label", state.theme === "dark" ? "Switch to light theme" : "Switch to dark theme");
    }

    function updateDetails() {
      const fileType = elements.fileType.value;
      elements.formatDetails.innerHTML = `<span class="mono">${escapeHtml(FORMAT_LABELS[fileType] || fileType.toUpperCase())}</span>: ${translate(`format.${fileType}`)}`;
      updateSchemaPanel();
    }

    function updateSchemaPanel() {
      const fileType = elements.fileType.value;
      const needsXmlSchema = fileType === "xml";
      const needsJsonSchema = fileType === "json";
      const needsSchema = needsXmlSchema || needsJsonSchema;
      elements.schemaPanel?.classList.toggle("d-none", !needsSchema);
      elements.loadDefaultXmlSchemaBtn?.classList.toggle("d-none", !needsXmlSchema);
      elements.loadDefaultJsonSchemaBtn?.classList.toggle("d-none", !needsJsonSchema);
      if (needsSchema && elements.schemaText) {
        const previousType = elements.schemaText.dataset.schemaType || "";
        if (!elements.schemaText.value.trim() || previousType !== fileType) {
          elements.schemaText.value = needsXmlSchema ? window.SFG.shared.DEFAULT_XML_XSD : window.SFG.shared.DEFAULT_JSON_SCHEMA;
          elements.schemaText.dataset.schemaType = fileType;
        }
      }
    }

    function updateTemplateFileName() {
      if (!elements.templateInputName) return;
      const file = elements.templateInput?.files?.[0];
      elements.templateInputName.textContent = file ? file.name : translate("form.templateNoFile");
    }

    function setBusy(busy) {
      elements.generateBtn.disabled = busy;
      elements.cancelBtn.classList.toggle("d-none", !busy);
    }

    function setProgress(percent, key) {
      const value = Math.max(0, Math.min(100, Math.round(percent)));
      state.progressKey = key;
      elements.progressArea.classList.add("active");
      elements.progressText.textContent = translate(key);
      elements.progressPercent.textContent = `${value}%`;
      elements.progressBar.style.width = `${value}%`;
      elements.progressBar.parentElement.setAttribute("aria-valuenow", String(value));
    }

    function hideProgress() {
      elements.progressArea.classList.remove("active");
    }

    function showStatus(kind, text, hide = false) {
      if (hide) {
        elements.status.className = "alert mt-4 d-none";
        elements.status.textContent = "";
        return;
      }
      elements.status.className = `alert alert-${kind} mt-4`;
      elements.status.textContent = text;
    }

    function showStatusHtml(kind, html, hide = false) {
      if (hide) {
        showStatus(kind, "", true);
        return;
      }
      elements.status.className = `alert alert-${kind} mt-4`;
      elements.status.innerHTML = html;
    }

    return {
      applyLanguage,
      applyTheme,
      updateDetails,
      setBusy,
      setProgress,
      hideProgress,
      showStatus,
      showStatusHtml,
      updateSchemaPanel,
      updateTemplateFileName
    };
  }

  Object.assign(ui, {resolveGeneratorElements, createGeneratorView});
})();
