// author: Anastasiya Olshanskaya (c) 2026
"use strict";

(function () {
  const domain = window.SFG.domain.validator = window.SFG.domain.validator || {};
  const {
    FORMATS,
    formatById,
    bytesToLatin,
    startsWith,
    endsWith,
    containsBytes,
    readU16LE,
    readU32LE,
    utf16leNeedle,
    isOle,
    isZip,
    hasMp3FrameSync
  } = domain;
  const {validateXmlByXsd, validateJsonBySchema} = window.SFG.shared;

  function pass(label) {
    return {ok: true, label};
  }

  function fail(label) {
    return {ok: false, label};
  }

  function validateBytes(bytes, expectedId, options = {}) {
    if (expectedId === "auto") {
      return autoDetect(bytes, options);
    }

    const checks = [];
    const text = bytesToInspectableLatin(bytes);
    const check = (condition, label) => checks.push(condition ? pass(label) : fail(label));

    runRules(expectedId, bytes, text, check, options);

    const ok = checks.length > 0 && checks.every((item) => item.ok);
    return {
      id: expectedId,
      label: formatById(expectedId)?.label || expectedId,
      ok,
      checks,
      detectedId: ok ? expectedId : null
    };
  }

  function autoDetect(bytes, options = {}) {
    const candidates = FORMATS
      .filter((format) => format.id !== "bin")
      .map((format) => validateBytes(bytes, format.id, options))
      .filter((result) => result.ok);

    if (!candidates.length) {
      return {
        id: null,
        label: "unknown",
        ok: false,
        detectedId: null,
        checks: [fail("No known signature/container matched")]
      };
    }

    const best = candidates.find((result) => result.id.startsWith("pdf-a-") || result.id.startsWith("pdf-x-") || result.id.startsWith("pdf-e-"))
      || candidates[0];

    return {
      ...best,
      detectedId: best.id,
      checks: [pass(`Detected: ${best.label}`), ...best.checks]
    };
  }

  function bytesToInspectableLatin(bytes) {
    const limit = 300000;
    if (bytes.length <= limit * 2) return bytesToLatin(bytes);
    const head = bytesToLatin(bytes.subarray(0, limit));
    const tail = bytesToLatin(bytes.subarray(bytes.length - limit));
    return `${head}
${tail}`;
  }

  function runRules(expectedId, bytes, text, check, options = {}) {
    switch (expectedId) {
      case "apk":
        check(isZip(bytes), "ZIP/APK container");
        check(text.includes("AndroidManifest.xml"), "AndroidManifest.xml entry");
        break;
      case "bin":
        check(bytes.length >= 0, "raw binary payload");
        break;
      case "txt":
        validateTxt(bytes, check);
        break;
      case "pdf":
      case "pdf-e-1":
      case "pdf-a-1":
      case "pdf-a-2":
      case "pdf-a-3":
      case "pdf-x-1a":
      case "pdf-x-3":
      case "pdf-x-4":
        validatePdf(expectedId, text, check);
        break;
      case "jpg":
      case "jpeg":
        check(startsWith(bytes, [0xff, 0xd8, 0xff]), "JPEG SOI marker");
        check(endsWith(bytes, [0xff, 0xd9]), "JPEG EOI marker");
        break;
      case "json":
        validateJson(bytes, check, options.schemaText);
        break;
      case "xml":
        validateXml(bytes, check, options.schemaText);
        break;
      case "tiff":
        check(startsWith(bytes, [0x49, 0x49, 0x2a, 0x00]) || startsWith(bytes, [0x4d, 0x4d, 0x00, 0x2a]), "TIFF byte-order and magic");
        break;
      case "ico":
        check(bytes.length >= 6 && bytes[0] === 0 && bytes[1] === 0 && bytes[2] === 1 && bytes[3] === 0 && (bytes[4] | bytes[5] << 8) > 0, "ICO header and image count");
        break;
      case "doc":
        check(isOle(bytes), "OLE Compound File header");
        check(containsBytes(bytes, utf16leNeedle("WordDocument")) || text.includes("WordDocument"), "WordDocument stream marker");
        break;
      case "xls":
        check(isOle(bytes), "OLE Compound File header");
        check(containsBytes(bytes, utf16leNeedle("Workbook")) || containsBytes(bytes, utf16leNeedle("Book")) || text.includes("Workbook"), "Workbook stream marker");
        break;
      case "docx":
        check(isZip(bytes), "ZIP/OOXML container");
        check(text.includes("[Content_Types].xml"), "OOXML content types");
        check(text.includes("word/document.xml"), "DOCX document part");
        break;
      case "xlsx":
        check(isZip(bytes), "ZIP/OOXML container");
        check(text.includes("[Content_Types].xml"), "OOXML content types");
        check(text.includes("xl/workbook.xml"), "XLSX workbook part");
        break;
      case "sig":
        check(bytes[0] === 0x30 || text.includes("BEGIN PKCS7") || text.includes("BEGIN CMS") || text.includes("BEGIN SIGNATURE"), "DER/PEM signature envelope");
        check(containsBytes(bytes, [0x06, 0x09, 0x2a, 0x86, 0x48, 0x86, 0xf7, 0x0d, 0x01, 0x07, 0x02]) || text.includes("BEGIN"), "PKCS#7/CMS signedData marker or PEM");
        break;
      case "cer":
        check((bytes[0] === 0x30 && bytes.length > 64) || text.includes("BEGIN CERTIFICATE"), "DER/PEM certificate envelope");
        check(containsBytes(bytes, [0x06, 0x09, 0x2a, 0x86, 0x48, 0x86, 0xf7, 0x0d, 0x01, 0x01]) || text.includes("CERTIFICATE"), "X.509 public-key/signature OID or PEM marker");
        break;
      case "dll":
        check(hasPeHeader(bytes), "PE/COFF header");
        check((peCharacteristics(bytes) & 0x2000) !== 0, "DLL characteristic flag");
        break;
      case "exe":
        check(hasPeHeader(bytes), "PE/COFF executable header");
        break;
      case "msi":
        check(isOle(bytes), "OLE Compound File header");
        check(containsBytes(bytes, utf16leNeedle("Windows Installer")) || text.includes("Windows Installer"), "Windows Installer marker");
        break;
      case "osx":
        check(startsWith(bytes, [0xcf, 0xfa, 0xed, 0xfe]) || startsWith(bytes, [0xfe, 0xed, 0xfa, 0xcf]) || startsWith(bytes, [0xca, 0xfe, 0xba, 0xbe]), "Mach-O/Fat binary magic");
        break;
      case "pkg":
        check(text.startsWith("xar!"), "XAR/PKG header");
        break;
      case "rar":
        check(startsWith(bytes, [0x52, 0x61, 0x72, 0x21, 0x1a, 0x07, 0x00]) || startsWith(bytes, [0x52, 0x61, 0x72, 0x21, 0x1a, 0x07, 0x01, 0x00]), "RAR signature");
        break;
      case "tgz":
        check(startsWith(bytes, [0x1f, 0x8b]), "GZIP header");
        check(bytes.length >= 10 && bytes[2] === 0x08, "deflate compression method");
        break;
      case "gif":
        check(text.startsWith("GIF87a") || text.startsWith("GIF89a"), "GIF header");
        break;
      case "bmp":
        check(startsWith(bytes, [0x42, 0x4d]), "BMP header BM");
        check(bytes.length >= 6 && readU32LE(bytes, 2) === (options.fileSize || bytes.length), "BMP file-size field matches");
        break;
      case "png":
        check(startsWith(bytes, [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), "PNG signature");
        check(text.includes("IHDR") && text.includes("IEND"), "PNG IHDR/IEND chunks");
        break;
      case "webp":
        check(text.startsWith("RIFF"), "RIFF header");
        check(text.slice(8, 12) === "WEBP", "WEBP form type");
        break;
      case "svg":
        check(text.includes("<svg") || text.includes("<svg:"), "SVG root element");
        check(text.includes("http://www.w3.org/2000/svg"), "SVG namespace");
        break;
      case "mpeg":
        check(startsWith(bytes, [0x00, 0x00, 0x01, 0xba]) || startsWith(bytes, [0x00, 0x00, 0x01, 0xb3]), "MPEG start code");
        break;
      case "zip":
        check(isZip(bytes), "ZIP container");
        check(text.includes("padding/pad.bin") || text.includes("PK"), "ZIP central directory or padding entry marker");
        break;
      case "rtf":
        check(text.startsWith("{\\rtf"), "RTF header");
        break;
      case "mp3":
        check(text.startsWith("ID3") || hasMp3FrameSync(bytes), "ID3 tag or MPEG frame sync");
        break;
      case "avi":
        check(text.startsWith("RIFF"), "RIFF header");
        check(text.slice(8, 12) === "AVI ", "AVI form type");
        break;
      case "wav":
        check(text.startsWith("RIFF"), "RIFF header");
        check(text.slice(8, 12) === "WAVE", "WAVE form type");
        check(text.includes("fmt ") && text.includes("data"), "fmt/data chunks");
        break;
      default:
        check(false, "unknown expected format");
    }
  }


  function peOffset(bytes) {
    if (!startsWith(bytes, [0x4d, 0x5a]) || bytes.length < 0x40) return -1;
    const offset = readU32LE(bytes, 0x3c);
    if (offset <= 0 || offset + 24 > bytes.length) return -1;
    return offset;
  }

  function hasPeHeader(bytes) {
    const offset = peOffset(bytes);
    return offset >= 0
      && bytes[offset] === 0x50
      && bytes[offset + 1] === 0x45
      && bytes[offset + 2] === 0x00
      && bytes[offset + 3] === 0x00;
  }

  function peCharacteristics(bytes) {
    const offset = peOffset(bytes);
    if (offset < 0 || offset + 24 > bytes.length) return 0;
    return readU16LE(bytes, offset + 22);
  }

  function bytesToUtf8(bytes, check) {
    try {
      const text = new TextDecoder("utf-8", {fatal: true}).decode(bytes);
      check(true, "valid UTF-8");
      return text;
    } catch (error) {
      check(false, `valid UTF-8: ${error.message}`);
      return null;
    }
  }

  function validateXml(bytes, check, schemaText) {
    const xmlText = bytesToUtf8(bytes, check);
    if (xmlText == null) return;
    const result = validateXmlByXsd(xmlText, schemaText || window.SFG.shared.DEFAULT_XML_XSD);
    result.checks.forEach((item) => check(item.ok, item.label));
  }

  function validateJson(bytes, check, schemaText) {
    const jsonText = bytesToUtf8(bytes, check);
    if (jsonText == null) return;
    const result = validateJsonBySchema(jsonText, schemaText || window.SFG.shared.DEFAULT_JSON_SCHEMA);
    result.checks.forEach((item) => check(item.ok, item.label));
  }

  function validateTxt(bytes, check) {
    let utfOk = true;
    try {
      new TextDecoder("utf-8", {fatal: true}).decode(bytes);
    } catch (_) {
      utfOk = false;
    }

    const controlCount = Array.from(bytes).filter((byte) => byte === 0 || byte < 9 || (byte > 13 && byte < 32)).length;
    check(utfOk, "valid UTF-8");
    check(controlCount / Math.max(bytes.length, 1) < 0.03, "low binary-control-byte ratio");
  }

  function validatePdf(expectedId, text, check) {
    check(text.startsWith("%PDF-"), "PDF header %PDF-");
    check(text.includes("xref") && text.includes("startxref"), "xref/startxref present");
    check(text.includes("%%EOF"), "EOF marker present");

    if (expectedId.startsWith("pdf-a-")) {
      const part = expectedId.split("-").pop();
      check(text.includes(`<pdfaid:part>${part}</pdfaid:part>`), `PDF/A part marker ${part}`);
      check(text.includes("<pdfaid:conformance>B</pdfaid:conformance>"), "PDF/A conformance marker");
      check(text.includes("/OutputIntent") || text.includes("/OutputIntents"), "OutputIntent present");
    }

    if (expectedId.startsWith("pdf-x-")) {
      const marker = {
        "pdf-x-1a": "PDF/X-1a:2001",
        "pdf-x-3": "PDF/X-3:2002",
        "pdf-x-4": "PDF/X-4"
      }[expectedId];
      check(text.includes(marker), `PDF/X marker ${marker}`);
      check(text.includes("/Trapped /False") || text.includes("/Trapped/False"), "Trapped flag present");
      check(text.includes("/OutputIntent") || text.includes("/OutputIntents"), "OutputIntent present");
    }

    if (expectedId === "pdf-e-1") {
      check(
        text.includes("PDF/E-1")
          || text.includes("PDFE-1")
          || text.includes("ISO_PDFEVersion")
          || text.includes("pdf/e/ns/id")
          || text.includes("pdfe:"),
        "PDF/E-1 identification marker"
      );
      check(text.includes("/OutputIntent") || text.includes("/OutputIntents"), "OutputIntent present");
      check(
        text.includes("/EmbeddedFiles")
          || text.includes("/AF")
          || text.includes("/3D")
          || text.includes("/PRC")
          || text.includes("/U3D"),
        "engineering attachment/3D marker present"
      );
    }
  }

  Object.assign(domain, {validateBytes, pass, fail});
})();
