// author: Anastasiya Olshanskaya (c) 2026
"use strict";

(function () {
  const domain = window.SFG.domain.validator = window.SFG.domain.validator || {};

  const FORMATS = [
    { id: "apk", label: "APK", ext: "apk" },
    { id: "avi", label: "AVI", ext: "avi" },
    { id: "bin", label: "BIN", ext: "bin" },
    { id: "bmp", label: "BMP", ext: "bmp" },
    { id: "cer", label: "CER", ext: "cer" },
    { id: "dll", label: "DLL", ext: "dll" },
    { id: "doc", label: "DOC", ext: "doc" },
    { id: "docx", label: "DOCX", ext: "docx" },
    { id: "exe", label: "EXE", ext: "exe" },
    { id: "gif", label: "GIF", ext: "gif" },
    { id: "ico", label: "ICO", ext: "ico" },
    { id: "jpeg", label: "JPEG", ext: "jpeg" },
    { id: "jpg", label: "JPG", ext: "jpg" },
    { id: "json", label: "JSON", ext: "json" },
    { id: "mp3", label: "MP3", ext: "mp3" },
    { id: "mpeg", label: "MPEG", ext: "mpeg" },
    { id: "msi", label: "MSI", ext: "msi" },
    { id: "osx", label: "OSX", ext: "osx" },
    { id: "pdf", label: "PDF", ext: "pdf" },
    { id: "pdf-a-1", label: "PDF/A-1", ext: "pdf" },
    { id: "pdf-a-2", label: "PDF/A-2", ext: "pdf" },
    { id: "pdf-a-3", label: "PDF/A-3", ext: "pdf" },
    { id: "pdf-e-1", label: "PDF/E-1", ext: "pdf" },
    { id: "pdf-x-1a", label: "PDF/X-1a", ext: "pdf" },
    { id: "pdf-x-3", label: "PDF/X-3", ext: "pdf" },
    { id: "pdf-x-4", label: "PDF/X-4", ext: "pdf" },
    { id: "pkg", label: "PKG", ext: "pkg" },
    { id: "png", label: "PNG", ext: "png" },
    { id: "rar", label: "RAR", ext: "rar" },
    { id: "rtf", label: "RTF", ext: "rtf" },
    { id: "sig", label: "SIG", ext: "sig" },
    { id: "svg", label: "SVG", ext: "svg" },
    { id: "tgz", label: "TGZ", ext: "tgz" },
    { id: "tiff", label: "TIFF", ext: "tiff" },
    { id: "txt", label: "TXT", ext: "txt" },
    { id: "wav", label: "WAV", ext: "wav" },
    { id: "webp", label: "WEBP", ext: "webp" },
    { id: "xls", label: "XLS", ext: "xls" },
    { id: "xlsx", label: "XLSX", ext: "xlsx" },
    { id: "xml", label: "XML", ext: "xml" },
    { id: "zip", label: "ZIP", ext: "zip" }
  ];
  function formatById(id) {
    return FORMATS.find((format) => format.id === id) || null;
  }

  function formatLabel(id) {
    return formatById(id)?.label || id;
  }

  Object.assign(domain, {FORMATS, formatById, formatLabel});
})();
