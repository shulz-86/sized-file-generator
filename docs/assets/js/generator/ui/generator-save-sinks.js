// author: Anastasiya Olshanskaya (c) 2026
"use strict";

(function () {
  const ui = window.SFG.generator.ui;
  const {yieldToBrowser} = window.SFG.shared;

  function createFileSink(writable) {
    let initialized = false;
    async function initialize() {
      if (initialized) return;
      initialized = true;
      if (typeof writable.truncate === "function") {
        await writable.truncate(0);
      }
    }
    return {
      async write(chunk) {
        await initialize();
        await writable.write(chunk);
      },
      async close(targetSize) {
        await initialize();
        if (typeof writable.truncate === "function") {
          await writable.truncate(targetSize);
        }
        await writable.close();
      }
    };
  }

  function createBlobSink(mimeType) {
    const chunks = [];
    return {
      write(chunk) { chunks.push(chunk); },
      close() {},
      toBlob() { return new Blob(chunks, {type: mimeType}); }
    };
  }

  function createProgressWriter(sink, targetSize, signal, onProgress) {
    let written = 0;
    return {
      get written() { return written; },
      async write(chunk) {
        if (signal.aborted) throw new DOMException("aborted", "AbortError");
        if (written >= targetSize) {
          return;
        }
        const available = targetSize - written;
        const bytesToWrite = chunk.length > available ? chunk.subarray(0, available) : chunk;
        await sink.write(bytesToWrite);
        written += bytesToWrite.length;
        onProgress(5 + (written / Math.max(1, targetSize)) * 94, "progress.generating");
        await yieldToBrowser();
      },
      async close() {
        if (written < targetSize) {
          const padding = new Uint8Array(Math.min(1024 * 1024, targetSize - written));
          while (written < targetSize) {
            if (signal.aborted) throw new DOMException("aborted", "AbortError");
            const n = Math.min(padding.length, targetSize - written);
            await sink.write(padding.subarray(0, n));
            written += n;
            onProgress(5 + (written / Math.max(1, targetSize)) * 94, "progress.generating");
            await yieldToBrowser();
          }
        }
        onProgress(99, "progress.saving");
        await sink.close?.(targetSize);
      }
    };
  }

  Object.assign(ui, {createFileSink, createBlobSink, createProgressWriter});
})();
