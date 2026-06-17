// author: Anastasiya Olshanskaya (c) 2026
"use strict";

window.SFG.adapters.browserFileSave = {
  supportsStreamingSave() {
    return Boolean(window.showSaveFilePicker);
  },

  defaultFileName(type) {
    return window.SFG.domain.fileGenerationEngine.defaultFileName(type);
  },

  pickerMimeType(type) {
    return window.SFG.domain.fileGenerationEngine.pickerMimeType(type);
  },

  outputExtension(type) {
    return window.SFG.domain.fileGenerationEngine.outputExtension(type);
  },

  downloadBlob(blob, fileName) {
    return window.SFG.domain.fileGenerationEngine.downloadBlob(blob, fileName);
  }
};
