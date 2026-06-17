// author: Anastasiya Olshanskaya (c) 2026
"use strict";

// Browser file reader adapter.
// Regular large files are validated by a head+tail sample so the UI does not freeze.
// XML/XSD and JSON Schema validation explicitly requests the full file and is limited in UI code.
window.SFG.adapters.browserFileReader = {
  SAMPLE_BYTES: 300_000,

  async readBytes(file, options = {}) {
    const sampleSize = this.SAMPLE_BYTES;
    if (!file || typeof file.arrayBuffer !== "function") {
      throw new Error("Unsupported browser file object");
    }
    if (options.full === true || file.size <= sampleSize * 2) {
      return new Uint8Array(await file.arrayBuffer());
    }

    const [headBuffer, tailBuffer] = await Promise.all([
      file.slice(0, sampleSize).arrayBuffer(),
      file.slice(file.size - sampleSize).arrayBuffer()
    ]);
    const head = new Uint8Array(headBuffer);
    const tail = new Uint8Array(tailBuffer);
    const bytes = new Uint8Array(head.length + tail.length);
    bytes.set(head, 0);
    bytes.set(tail, head.length);
    return bytes;
  }
};
