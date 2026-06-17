// author: Anastasiya Olshanskaya (c) 2026
"use strict";

(function () {
  const ui = window.SFG.generator.ui;
  const engine = window.SFG.domain.fileGenerationEngine;
  const {escapeHtml, formatTemplate, preferences} = window.SFG.shared;

  const {
    MEMORY_GENERATION_LIMIT,
    MIME_TYPES,
    MIN_SIZE,
    normalizeType,
    pickerMimeType,
    outputExtension,
    defaultFileName,
    normalizeFileName,
    isTemplateFileNameCompatible,
    parseTargetSize,
    downloadBlob,
    formatBytes
  } = engine;

  function createGeneratorController() {
    const translations = ui.translations;
    const currentPreferences = preferences.getPreferences();
    const state = {
      language: currentPreferences.language,
      theme: currentPreferences.theme,
      progressKey: "progress.idle",
      abortController: null,
      progressHideTimer: null,
      queryFileName: null
    };

    const elements = ui.resolveGeneratorElements();
    const translate = (key) => translations[state.language][key] || translations.en[key] || key;
    const view = ui.createGeneratorView(elements, state, translate);
    const generate = (type, size, emit, signal, options) => window.SFG.application.generator.generateFixedSizeFile({type, size, emit, signal, options});

    function init() {
      ui.applyQueryParams(elements, state, translations);
      view.applyTheme();
      view.applyLanguage();

      elements.form.addEventListener("submit", (event) => {
        event.preventDefault();
        startGeneration(false);
      });
      elements.cancelBtn.addEventListener("click", () => state.abortController?.abort());
      elements.fileType.addEventListener("change", () => {
        state.queryFileName = null;
        view.updateDetails();
      });
      elements.templateInput?.addEventListener("change", () => {
        view.updateTemplateFileName();
      });
      elements.loadDefaultXmlSchemaBtn?.addEventListener("click", () => {
        elements.schemaText.value = window.SFG.shared.DEFAULT_XML_XSD;
        elements.schemaText.dataset.schemaType = "xml";
      });
      elements.loadDefaultJsonSchemaBtn?.addEventListener("click", () => {
        elements.schemaText.value = window.SFG.shared.DEFAULT_JSON_SCHEMA;
        elements.schemaText.dataset.schemaType = "json";
      });

      window.addEventListener("sfg:preferences-changed", syncPreferences);

      if (ui.hasAutoParams()) {
        setTimeout(() => startGeneration(true), 250);
      }
    }

    function syncPreferences(event) {
      state.language = event.detail.language;
      state.theme = event.detail.theme;
      view.applyTheme();
      view.applyLanguage();
    }

    async function startGeneration(autoMode) {
      const abortController = new AbortController();
      state.abortController = abortController;
      clearTimeout(state.progressHideTimer);
      view.setBusy(true);
      view.setProgress(0, "progress.preparing");
      view.showStatus("", "", true);

      try {
        const fileType = normalizeType(elements.fileType.value);
        const targetSize = parseTargetSize(elements.sizeValue.value, elements.sizeUnit.value);
        const generationOptions = collectGenerationOptions(fileType);
        const templateFile = generationOptions.templateFile;
        if (templateFile && !isTemplateFileNameCompatible(templateFile.name, fileType)) {
          throw makeError("error.templateType", {fileName: templateFile.name, format: fileType});
        }
        const fileName = state.queryFileName || (templateFile ? normalizeFileName(templateFile.name, fileType) : defaultFileName(fileType));
        const minSizeResolver = MIN_SIZE[fileType];
        if (typeof minSizeResolver !== "function") {
          throw makeError("error.unsupported", {format: fileType});
        }
        const minimum = templateFile ? 0 : minSizeResolver(generationOptions);
        let savedFileName = fileName;

        if (targetSize < minimum) {
          throw makeError("error.minSize", {format: fileType, minimum});
        }
        if (autoMode) {
          view.showStatus("info", translate("status.streamingUnsupported"));
        }

        const saveContext = await openSaveTarget(autoMode, fileType, fileName, targetSize);
        savedFileName = saveContext.fileName;

        const writer = ui.createProgressWriter(
          saveContext.sink,
          targetSize,
          abortController.signal,
          view.setProgress
        );

        await generate(fileType, targetSize, writer.write, abortController.signal, generationOptions);
        await writer.close();

        if (saveContext.downloadBlob) {
          let blob = saveContext.sink.toBlob();
          if (blob.size > targetSize) {
            blob = blob.slice(0, targetSize, MIME_TYPES[fileType]);
          } else if (blob.size < targetSize) {
            blob = new Blob([blob, new Uint8Array(targetSize - blob.size)], {type: MIME_TYPES[fileType]});
          }
          downloadBlob(blob, fileName);
        }

        view.setProgress(100, "progress.done");
        rememberGeneratedFormat(fileType);
        view.showStatusHtml("success", buildSuccessStatusHtml(savedFileName, targetSize, saveContext));
        state.progressHideTimer = setTimeout(view.hideProgress, 2000);
      } catch (error) {
        handleGenerationError(error);
      } finally {
        view.setBusy(false);
        state.abortController = null;
      }
    }


    function rememberGeneratedFormat(fileType) {
      const validatorFormat = toValidatorFormat(fileType);
      if (!validatorFormat) return;
      localStorage.setItem("sfg.lastGeneratedValidatorFormat", validatorFormat);
      localStorage.setItem("sfg.applyLastGeneratedOnValidator", "1");
    }

    function toValidatorFormat(fileType) {
      return {
        pdfa1: "pdf-a-1",
        pdfa2: "pdf-a-2",
        pdfa3: "pdf-a-3",
        pdfe: "pdf-e-1",
        pdfx1a: "pdf-x-1a",
        pdfx3: "pdf-x-3",
        pdfx4: "pdf-x-4"
      }[fileType] || fileType;
    }

    function buildSuccessStatusHtml(fileName, targetSize, saveContext) {
      const generatedText = formatTemplate(translate("status.generated"), {
        fileName: escapeHtml(fileName),
        size: formatBytes(targetSize)
      });
      
      return generatedText;
    }

    function collectGenerationOptions(fileType) {
      const templateFile = elements.templateInput?.files?.[0] || null;
      if (fileType === "xml" || fileType === "json") {
        return {schemaText: elements.schemaText.value, templateFile};
      }
      return {templateFile};
    }

    async function openSaveTarget(autoMode, fileType, fileName, targetSize) {
      const isLargeFile = targetSize > MEMORY_GENERATION_LIMIT;
      if (!isLargeFile) {
        return {
          fileName,
          downloadBlob: true,
          sink: ui.createBlobSink(MIME_TYPES[fileType])
        };
      }

      if (autoMode) {
        throw makeError("error.largeAutoDownload", {limit: formatBytes(MEMORY_GENERATION_LIMIT)});
      }
      if (!("showSaveFilePicker" in window)) {
        throw makeError("error.streamingRequired", {limit: formatBytes(MEMORY_GENERATION_LIMIT)});
      }

      const handle = await window.showSaveFilePicker({
        suggestedName: fileName,
        types: [{
          description: fileType.toUpperCase(),
          accept: {[pickerMimeType(fileType)]: [`.${outputExtension(fileType)}`]}
        }]
      });
      const writable = await handle.createWritable({keepExistingData: false});
      return {
        fileName: handle.name || fileName,
        downloadBlob: false,
        sink: ui.createFileSink(writable)
      };
    }

    function handleGenerationError(error) {
      if (error && (error.name === "AbortError" || error.message === "aborted")) {
        view.setProgress(0, "progress.cancelled");
        view.showStatus("warning", translate("status.cancelled"));
        return;
      }
      if (error && error.key) {
        view.showStatus("danger", formatTemplate(translate(error.key), error.args || {}));
        return;
      }
      view.showStatus("danger", formatTemplate(translate("error.generic"), {message: error?.message || String(error)}));
    }

    function makeError(key, args = {}) {
      const error = new Error(key);
      error.key = key;
      error.args = args;
      return error;
    }

    return {init};
  }

  ui.createGeneratorController = createGeneratorController;
})();
