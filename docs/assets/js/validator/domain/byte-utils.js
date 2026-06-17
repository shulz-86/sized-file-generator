// author: Anastasiya Olshanskaya (c) 2026
"use strict";

(function () {
  const domain = window.SFG.domain.validator = window.SFG.domain.validator || {};

  function bytesToLatin(bytes, limit = bytes.length) {
    const max = Math.min(bytes.length, limit);
    let value = "";
    const chunk = 8192;
    for (let i = 0; i < max; i += chunk) {
      value += String.fromCharCode(...bytes.subarray(i, Math.min(i + chunk, max)));
    }
    return value;
  }

  function bytesToUtf8(bytes) {
    return new TextDecoder("utf-8", {fatal: false}).decode(bytes);
  }

  function startsWith(bytes, sig) {
    if (bytes.length < sig.length) return false;
    return sig.every((value, index) => bytes[index] === value);
  }

  function endsWith(bytes, sig) {
    if (bytes.length < sig.length) return false;
    const offset = bytes.length - sig.length;
    return sig.every((value, index) => bytes[offset + index] === value);
  }

  function containsBytes(bytes, needle) {
    outer: for (let i = 0; i <= bytes.length - needle.length; i++) {
      for (let j = 0; j < needle.length; j++) {
        if (bytes[i + j] !== needle[j]) continue outer;
      }
      return true;
    }
    return false;
  }

  function readU16LE(bytes, offset) {
    return (bytes[offset] | (bytes[offset + 1] << 8)) >>> 0;
  }

  function readU32LE(bytes, offset) {
    return (bytes[offset] | (bytes[offset + 1] << 8) | (bytes[offset + 2] << 16) | (bytes[offset + 3] << 24)) >>> 0;
  }

  function utf16leNeedle(text) {
    const bytes = new Uint8Array(text.length * 2);
    for (let i = 0; i < text.length; i++) {
      bytes[i * 2] = text.charCodeAt(i) & 0xff;
      bytes[i * 2 + 1] = text.charCodeAt(i) >> 8;
    }
    return bytes;
  }

  function isOle(bytes) {
    return startsWith(bytes, [0xd0, 0xcf, 0x11, 0xe0, 0xa1, 0xb1, 0x1a, 0xe1]);
  }

  function isZip(bytes) {
    return startsWith(bytes, [0x50, 0x4b, 0x03, 0x04])
      || startsWith(bytes, [0x50, 0x4b, 0x05, 0x06])
      || startsWith(bytes, [0x50, 0x4b, 0x07, 0x08]);
  }

  function hasMp3FrameSync(bytes) {
    for (let i = 0; i < Math.min(bytes.length - 1, 4096); i++) {
      if (bytes[i] === 0xff && (bytes[i + 1] & 0xe0) === 0xe0) return true;
    }
    return false;
  }

  Object.assign(domain, {
    bytesToLatin,
    bytesToUtf8,
    startsWith,
    endsWith,
    containsBytes,
    readU16LE,
    readU32LE,
    utf16leNeedle,
    isOle,
    isZip,
    hasMp3FrameSync
  });
})();
