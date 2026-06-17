// author: Anastasiya Olshanskaya (c) 2026
"use strict";

window.SFG.application.generator = {
  async generateFixedSizeFile({type, size, emit, signal, options = {}}) {
    const engine = window.SFG.domain.fileGenerationEngine;
    const normalizedType = engine.normalizeType(type);
    return engine.generate(normalizedType, size, emit, signal, options);
  },

  resolveType(type) {
    return window.SFG.domain.fileGenerationEngine.normalizeType(type);
  },

  minimumSize(type, options = {}) {
    const engine = window.SFG.domain.fileGenerationEngine;
    const normalizedType = engine.normalizeType(type);
    const minSizeResolver = engine.MIN_SIZE[normalizedType];
    if (typeof minSizeResolver !== "function") {
      throw engine.makeError("error.unsupported", {format: normalizedType});
    }
    return minSizeResolver(options);
  }
};
