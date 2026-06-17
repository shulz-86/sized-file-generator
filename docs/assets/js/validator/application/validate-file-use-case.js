// author: Anastasiya Olshanskaya (c) 2026
"use strict";

(function () {
  const UI_SCHEMA_VALIDATION_LIMIT = 100 * 1024 * 1024;

  function disabledByUiSizeLimit(expectedId, fileSize) {
    const label = expectedId === "xml" ? "XML/XSD" : "JSON Schema";
    return {
      id: expectedId,
      label: expectedId.toUpperCase(),
      ok: false,
      checks: [{
        ok: false,
        label: `${label} browser validation is available only up to 100 MB; selected file is ${fileSize} bytes.`
      }],
      detectedId: null
    };
  }

  window.SFG.application.validator = {
    async validateFile({file, expectedId, readerAdapter, schemaText}) {
      const isSchemaValidation = expectedId === "xml" || expectedId === "json";
      if (isSchemaValidation && file.size > UI_SCHEMA_VALIDATION_LIMIT) {
        return disabledByUiSizeLimit(expectedId, file.size);
      }
      const bytes = await readerAdapter.readBytes(file, {full: isSchemaValidation});
      return window.SFG.domain.validator.validateBytes(bytes, expectedId, {schemaText, fileSize: file.size});
    }
  };
})();
