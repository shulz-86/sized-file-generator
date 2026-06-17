#!/usr/bin/env python3
# author: Anastasiya Olshanskaya (c) 2026
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import struct
import sys
import tempfile
import zlib
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import BinaryIO, Callable, Iterable, NamedTuple

CHUNK_SIZE = 1024 * 1024
MEMORY_GENERATION_LIMIT = 100 * 1024 * 1024
ZIP32_LIMIT = 0xFFFFFFFF
PNG_CHUNK_LIMIT = 0x7FFFFFFF

SIZE_RE = re.compile(r"^\s*(\d+)(?:\s*([a-zA-Z]+))?\s*$")
SIZE_UNITS = {
    "": 1,
    "b": 1,
    "byte": 1,
    "bytes": 1,
    "k": 1024,
    "kb": 1024,
    "m": 1024 ** 2,
    "mb": 1024 ** 2,
    "g": 1024 ** 3,
    "gb": 1024 ** 3,
    "kib": 1024,
    "ki": 1024,
    "mib": 1024 ** 2,
    "mi": 1024 ** 2,
    "gib": 1024 ** 3,
    "gi": 1024 ** 3,
}

MIME_TYPES = {
    "tgz": "application/gzip",
    "rar": "application/vnd.rar",
    "pkg": "application/octet-stream",
    "osx": "application/octet-stream",
    "msi": "application/x-msi",
    "exe": "application/vnd.microsoft.portable-executable",
    "dll": "application/octet-stream",
    "bin": "application/octet-stream",
    "apk": "application/vnd.android.package-archive",
    "txt": "text/plain",
    "pdf": "application/pdf",
    "pdfa1": "application/pdf",
    "pdfa2": "application/pdf",
    "pdfa3": "application/pdf",
    "pdfx1a": "application/pdf",
    "pdfx3": "application/pdf",
    "pdfx4": "application/pdf",
    "pdfe": "application/pdf",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "tif": "image/tiff",
    "tiff": "image/tiff",
    "ico": "image/x-icon",
    "doc": "application/msword",
    "xls": "application/vnd.ms-excel",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "sig": "application/octet-stream",
    "cer": "application/pkix-cert",
    "gif": "image/gif",
    "bmp": "image/bmp",
    "png": "image/png",
    "webp": "image/webp",
    "svg": "image/svg+xml",
    "mpeg": "video/mpeg",
    "zip": "application/zip",
    "xml": "application/xml",
    "json": "application/json",
    "rtf": "application/rtf",
    "mp3": "audio/mpeg",
    "avi": "video/x-msvideo",
    "wav": "audio/wav",
}

BASE_JPEG_1X1 = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////"
    "2wBDAf//////////////////////////////////////////////////////////////////////////////////////wAARCAABAAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAX/"
    "xAAUEAEAAAAAAAAAAAAAAAAAAAAA/9oADAMBAAIQAxAAAAGf/8QAFBEBAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABBQJ//8QAFBEBAAAAAAAAAAAAAAAAAAAAAP/aAAgBAwEBPwF//8QAFBEBAAAAAAAAAAAAAAAAAAAAAP/aAAgBAgEBPwF//8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQAGPwJ//8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPyF//9oADAMBAAIAAwAAABD/xAAUEQEAAAAAAAAAAAAAAAAAAAAA/9oACAEDAQE/EH//xAAUEQEAAAAAAAAAAAAAAAAAAAAA/9oACAECAQE/EH//xAAUEAEAAAAAAAAAAAAAAAAAAAAA/9oACAEBAAE/EH//2Q=="
)
BASE_GIF_1X1 = base64.b64decode("R0lGODlhAQABAPAAAP///wAAACH5BAAAAAAALAAAAAABAAEAAAICRAEAOw==")
SVG_PREFIX = b'<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"><desc>'
SVG_SUFFIX = b'</desc><rect width="1" height="1" fill="white"/></svg>'

PEM_CERT = b"""-----BEGIN CERTIFICATE-----
MIIBfzCCASagAwIBAgIUR0VuZXJhdGVkVGVzdENlcnQwCgYIKoZIzj0EAwIwGDEW
MBQGA1UEAwwNU2l6ZWQgRmlsZSBDQTAeFw0yNTAxMDEwMDAwMDBaFw0zNTAxMDEw
MDAwMDBaMBgxFjAUBgNVBAMMDVNpemVkIEZpbGUgQ0EwWTATBgcqhkjOPQIBBggq
hkjOPQMBBwNCAAQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAo1MwUTAdBgNVHQ4EFgQUAAAA
AAAAAAAAAAAAAAAAAAAAAAAAMB8GA1UdIwQYMBaAFAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAPBgNVHRMBAf8EBTADAQH/MAoGCCqGSM49BAMCA0gAMEUCIQD/////////
/////////////////////////////wIgAP//////////////////////////////
///////=
-----END CERTIFICATE-----
"""


SRGB_ICC = base64.b64decode(
    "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"
)
CMYK_ICC = base64.b64decode(
    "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//8AAE5QAAD//wAABxUAAIbk///+OgAAmOr//7b/AACq8P//b8MAALz1//8oiAAAzvv//wAAAACt+sHD//8AAL//v/+//wAA0gW+PHjEAADkC7x4MYkAAPYQurQAAAAA1Q9HIf//AADnFUVeyQAAAPkaQ5qBxQAA//9B1jqKAAD//0ATAAAAAPwkAAD//wAA//8AANIBAAD//wAAisUAAP//AABDigAA//8AAAAAAAD//wAA//8AAP//AADbAQAA//8AAJPGAAD//wAATIsAAP//AAAFUAAADcr///x0AAAf0P//tTkAADHV//9t/gAAQ9v//ybDAABV4P//AAAAADTf/in//wAARuX8Zb46AABY6vqhdv8AAGrw+N4vxAAAfPb3GgAAAABb9IOH//8AAG36gcPHOwAAgACAAH//AACSBX48OMQAAKQLfHgAAAAAgwoI5f//AACVDwci0DsAAKcVBV6JAAAAuRoDmkHFAADLIAHXAAAAAKofAAD//wAAvCUAANk8AADOKgAAkgEAAOAwAABKxgAA8jUAAAOLAAAAAP//+q8AAAAA//+zdAAAAAD//2w5AAAAAP//JP4AAAAA//8AAAAAAAD/////AAAAAP//vHUAAAAA//91OgAAAAD//y3+AAAD2///AAAAAAAAv+3//wAAAAC+KcV1AAAG5bxlfjoAABjruqI2/wAAKvC43gAAAAAJ70VL//8AABv1Q4fOdgAALfpBxIc7AABAAEAAQAAAAFIGPjwAAAAAMQQAAP//AABDCgAA13cAAFUQAACQPAAAZxUAAEkAAAB5GwAAAcUAAAAA///46gAAAAD//7GvAAAAAP//anQAAAAA//8jOAAAAAD//wAAAAAAAP////8AAAAA//+6rwAAAAD//3N0AAAAAP//LDkAAAAA//8AAAAAAAD8Uv//AAAAAPqPw7AAAAAA+Mt8dQAAAAD3BzU6AAAAAPVEAAAAAAAAgbH//wAAAAB/7cyxAAAAAH4phXYAAAAAfGY+OgAAAAB6ogAAAAAAAAcP//8AAAAABUvVsgAAAAADh452AAAAAAHERzsAAAAAAAAAAAAAAAD//wAA//8AAP//AAD//83Nzc3Nzc3N"
)


class GenerationError(RuntimeError):
    pass


class Generator(NamedTuple):
    name: str
    extensions: tuple[str, ...]
    min_size: Callable[[], int]
    write: Callable[[BinaryIO, int], None]


def parse_size(value: str) -> int:
    match = SIZE_RE.match(value)
    if not match:
        raise argparse.ArgumentTypeError(f"Invalid size: {value!r}. Examples: 1024, 10KB, 10MB, 1GiB")
    number = int(match.group(1))
    unit = (match.group(2) or "").lower()
    if unit not in SIZE_UNITS:
        raise argparse.ArgumentTypeError(f"Unknown size unit: {unit!r}")
    return number * SIZE_UNITS[unit]


def ascii_bytes(value: str) -> bytes:
    return value.encode("ascii")


def u16le(value: int) -> bytes:
    return struct.pack("<H", value)


def u32le(value: int) -> bytes:
    if value < 0 or value > 0xFFFFFFFF:
        raise GenerationError(f"Value does not fit uint32: {value}")
    return struct.pack("<I", value)


def u32be(value: int) -> bytes:
    if value < 0 or value > 0xFFFFFFFF:
        raise GenerationError(f"Value does not fit uint32: {value}")
    return struct.pack(">I", value)


def write_repeated(out: BinaryIO, byte: int, length: int, chunk_size: int = CHUNK_SIZE) -> None:
    if length < 0:
        raise GenerationError("Negative repeated length")
    if length == 0:
        return
    chunk = bytes([byte]) * min(chunk_size, length)
    left = length
    while left:
        n = min(left, len(chunk))
        out.write(chunk[:n])
        left -= n


def crc32_repeated(byte: int, length: int) -> int:
    crc = 0
    chunk = bytes([byte]) * min(CHUNK_SIZE, max(1, length))
    left = length
    while left:
        n = min(left, len(chunk))
        crc = zlib.crc32(chunk[:n], crc)
        left -= n
    return crc & 0xFFFFFFFF


def ensure_min(size: int, minimum: int, file_type: str) -> None:
    if size < minimum:
        raise GenerationError(f"Target size is too small for {file_type}: {size} bytes < minimum {minimum} bytes")


def write_txt(out: BinaryIO, size: int) -> None:
    write_repeated(out, ord("A"), size)


def pdf_parts() -> tuple[list[bytes], bytes]:
    parts: list[bytes] = [b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"]
    offsets = [0]
    current = len(parts[0])
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>\n",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>\n",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Contents 4 0 R >>\n",
        b"<< /Length 0 >>\nstream\n\nendstream\n",
    ]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(current)
        header = f"{idx} 0 obj\n".encode("ascii")
        footer = b"endobj\n"
        parts.extend([header, obj, footer])
        current += len(header) + len(obj) + len(footer)
    xref_offset = current
    xref = bytearray()
    xref += f"xref\n0 {len(objects) + 1}\n".encode("ascii")
    xref += b"0000000000 65535 f \n"
    for offset in offsets[1:]:
        xref += f"{offset:010d} 00000 n \n".encode("ascii")
    xref += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset:010d}\n%%EOF\n".encode("ascii")
    return parts, bytes(xref)


def min_pdf() -> int:
    parts, xref = pdf_parts()
    return sum(map(len, parts)) + len(xref)


def write_pdf(out: BinaryIO, size: int) -> None:
    minimum = min_pdf()
    ensure_min(size, minimum, "pdf")
    padding = size - minimum
    parts, xref = pdf_parts()
    for part in parts:
        out.write(part)
    out.write(xref)
    write_repeated(out, ord("\n"), padding)

PDF_PROFILE_DEFS = {
    "pdfa1": {"version": "1.4", "family": "pdfa", "part": "1", "conformance": "A", "title": "Generated PDF/A-1A test file"},
    "pdfa2": {"version": "1.7", "family": "pdfa", "part": "2", "conformance": "A", "title": "Generated PDF/A-2A test file"},
    "pdfa3": {"version": "1.7", "family": "pdfa", "part": "3", "conformance": "A", "title": "Generated PDF/A-3A test file"},
    "pdfx1a": {"version": "1.3", "family": "pdfx", "gts": "PDF/X-1a:2001", "title": "Generated PDF/X-1a:2001 test file"},
    "pdfx3": {"version": "1.4", "family": "pdfx", "gts": "PDF/X-3:2002", "title": "Generated PDF/X-3:2002 test file"},
    "pdfx4": {"version": "1.6", "family": "pdfx", "gts": "PDF/X-4", "title": "Generated PDF/X-4 test file"},
    "pdfe": {"version": "1.6", "family": "pdfe", "title": "Generated PDF/E-1 test file"},
}


def pdf_escape_text(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def xml_escape(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def pdf_stream_prefix(length: int, extra_dict: str = "") -> bytes:
    if length < 0 or length > 9_999_999_999:
        raise GenerationError("PDF stream length is outside the supported range")
    extra = f" {extra_dict}" if extra_dict else ""
    return f"<< /Length {length:010d}{extra} >>\nstream\n".encode("ascii")


def pdf_profile_xmp(profile: str) -> bytes:
    definition = PDF_PROFILE_DEFS[profile]
    family = definition["family"]
    title = definition["title"]
    if family == "pdfa":
        profile_description = (
            '<rdf:Description rdf:about="" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/">'
            f'<pdfaid:part>{definition["part"]}</pdfaid:part>'
            f'<pdfaid:conformance>B</pdfaid:conformance>'
            '</rdf:Description>'
        )
    elif family == "pdfx":
        profile_description = (
            '<rdf:Description rdf:about="" xmlns:pdfxid="http://www.npes.org/pdfx/ns/id/">'
            f'<pdfxid:GTS_PDFXVersion>{definition["gts"]}</pdfxid:GTS_PDFXVersion>'
            '</rdf:Description>'
        )
    else:
        profile_description = (
            '<rdf:Description rdf:about="" xmlns:pdfe="http://www.aiim.org/pdfe/ns/id/" '
            'pdfe:ISO_PDFEVersion="PDF/E-1"/>'
        )
    packet = f'''<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
{profile_description}
<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title><rdf:Alt><rdf:li xml:lang="x-default">{xml_escape(title)}</rdf:li></rdf:Alt></dc:title></rdf:Description>
<rdf:Description rdf:about="" xmlns:pdf="http://ns.adobe.com/pdf/1.3/" pdf:Producer="sized-file-generator" pdf:Trapped="False"/>
<rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmp:CreatorTool="sized-file-generator" xmp:CreateDate="2026-01-01T00:00:00Z" xmp:ModifyDate="2026-01-01T00:00:00Z"/>
</rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>
'''
    return packet.encode("utf-8")


def pdf_profile_config(profile: str) -> dict[str, object]:
    definition = PDF_PROFILE_DEFS[profile]
    family = definition["family"]
    if family == "pdfa":
        return {
            "version": definition["version"],
            "title": definition["title"],
            "icc": SRGB_ICC,
            "icc_components": 3,
            "output_intent_subtype": "/GTS_PDFA1",
            "output_condition": "sRGB IEC61966-2.1",
            "catalog_extra": "/MarkInfo << /Marked true >> /StructTreeRoot 8 0 R /Lang (en-US) /ViewerPreferences << /DisplayDocTitle true >>",
            "info_extra": "",
        }
    if family == "pdfx":
        return {
            "version": definition["version"],
            "title": definition["title"],
            "icc": CMYK_ICC,
            "icc_components": 4,
            "output_intent_subtype": "/GTS_PDFX",
            "output_condition": "CGATS TR 001",
            "catalog_extra": "/ViewerPreferences << /DisplayDocTitle true >>",
            "info_extra": f"/GTS_PDFXVersion ({pdf_escape_text(definition['gts'])}) /Trapped /False",
        }
    return {
        "version": definition["version"],
        "title": definition["title"],
        "icc": SRGB_ICC,
        "icc_components": 3,
        "output_intent_subtype": "/GTS_PDFA1",
        "output_condition": "sRGB IEC61966-2.1",
        "catalog_extra": "/ViewerPreferences << /DisplayDocTitle true >> /AF []",
        "info_extra": "",
    }


def pdf_profile_objects(profile: str, padding: int) -> list[list[bytes | None]]:
    cfg = pdf_profile_config(profile)
    xmp = pdf_profile_xmp(profile)
    icc = cfg["icc"]
    title = pdf_escape_text(str(cfg["title"]))
    output_condition = pdf_escape_text(str(cfg["output_condition"]))
    return [
        [f"<< /Type /Catalog /Pages 5 0 R /Metadata 2 0 R /OutputIntents [3 0 R] {cfg['catalog_extra']} >>\n".encode("ascii")],
        [pdf_stream_prefix(len(xmp), "/Type /Metadata /Subtype /XML"), xmp, b"\nendstream\n"],
        [f"<< /Type /OutputIntent /S {cfg['output_intent_subtype']} /OutputConditionIdentifier ({output_condition}) /Info ({output_condition}) /DestOutputProfile 4 0 R >>\n".encode("ascii")],
        [pdf_stream_prefix(len(icc), f"/N {cfg['icc_components']}"), icc, b"\nendstream\n"],
        [b"<< /Type /Pages /Kids [6 0 R] /Count 1 >>\n"],
        [b"<< /Type /Page /Parent 5 0 R /MediaBox [0 0 200 200] /TrimBox [0 0 200 200] /BleedBox [0 0 200 200] /Resources << >> /Contents 7 0 R /StructParents 0 >>\n"],
        [b"<< /Length 0000000000 >>\nstream\n\nendstream\n"],
        [b"<< /Type /StructTreeRoot /K [9 0 R] /ParentTree 10 0 R /ParentTreeNextKey 1 >>\n"],
        [b"<< /Type /StructElem /S /Document /P 8 0 R /K [] >>\n"],
        [b"<< /Nums [] >>\n"],
        [f"<< /Title ({title}) /Producer (sized-file-generator) /Creator (sized-file-generator) /CreationDate (D:20260101000000Z) /ModDate (D:20260101000000Z) {cfg['info_extra']} >>\n".encode("ascii")],
        [pdf_stream_prefix(padding), None, b"\nendstream\n"],
    ]


def pdf_profile_parts(profile: str, padding: int) -> tuple[list[bytes | None], bytes]:
    cfg = pdf_profile_config(profile)
    parts: list[bytes | None] = [f"%PDF-{cfg['version']}\n%".encode("ascii") + b"\xe2\xe3\xcf\xd3\n"]
    offsets = [0]
    current = len(parts[0])
    objects = pdf_profile_objects(profile, padding)
    for number, object_parts in enumerate(objects, start=1):
        offsets.append(current)
        header = f"{number} 0 obj\n".encode("ascii")
        footer = b"endobj\n"
        parts.append(header)
        current += len(header)
        for part in object_parts:
            parts.append(part)
            current += padding if part is None else len(part)
        parts.append(footer)
        current += len(footer)
    xref_offset = current
    if xref_offset > 9_999_999_999:
        raise GenerationError("PDF is too large for this xref writer")
    xref = bytearray()
    xref += f"xref\n0 {len(objects) + 1}\n".encode("ascii")
    xref += b"0000000000 65535 f \n"
    for offset in offsets[1:]:
        xref += f"{offset:010d} 00000 n \n".encode("ascii")
    file_id = "0123456789ABCDEF0123456789ABCDEF"
    xref += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info 11 0 R /ID [<{file_id}> <{file_id}>] >>\n"
        f"startxref\n{xref_offset:010d}\n%%EOF\n"
    ).encode("ascii")
    return parts, bytes(xref)


def min_pdf_profile(profile: str) -> int:
    parts, xref = pdf_profile_parts(profile, 0)
    return sum(0 if part is None else len(part) for part in parts) + len(xref)


def write_pdf_profile(out: BinaryIO, size: int, profile: str) -> None:
    if profile not in PDF_PROFILE_DEFS:
        raise GenerationError(f"Unsupported PDF profile: {profile}")
    minimum = min_pdf_profile(profile)
    ensure_min(size, minimum, profile)
    padding = size - minimum
    parts, xref = pdf_profile_parts(profile, padding)
    for part in parts:
        if part is None:
            write_repeated(out, ord("P"), padding)
        else:
            out.write(part)
    out.write(xref)


def min_jpg() -> int:
    return len(BASE_JPEG_1X1)


def write_jpg(out: BinaryIO, size: int) -> None:
    base = BASE_JPEG_1X1
    ensure_min(size, len(base), "jpg")
    padding = size - len(base)
    out.write(base[:2])
    while padding > 0:
        if padding == 1:
            out.write(b"\xff")
            padding -= 1
        elif padding < 4:
            out.write(b"\xff" * padding)
            padding = 0
        else:
            segment_total = min(padding, 65537)
            payload_length = segment_total - 4
            length_field = payload_length + 2
            out.write(b"\xff\xef" + struct.pack(">H", length_field))
            write_repeated(out, ord("A"), payload_length)
            padding -= segment_total
    out.write(base[2:])


class ZipEntry(NamedTuple):
    name: str
    size: int
    crc: int
    writer: Callable[[BinaryIO], None]


def zip_bytes_entry(name: str, data: bytes) -> ZipEntry:
    return ZipEntry(name, len(data), zlib.crc32(data) & 0xFFFFFFFF, lambda out: out.write(data))


def zip_repeat_entry(name: str, byte: int, size: int) -> ZipEntry:
    return ZipEntry(name, size, crc32_repeated(byte, size), lambda out: write_repeated(out, byte, size))


def write_zip(out: BinaryIO, entries: Iterable[ZipEntry]) -> None:
    central: list[bytes] = []
    offset = 0
    entries_list = list(entries)
    for entry in entries_list:
        name_bytes = ascii_bytes(entry.name)
        if len(name_bytes) > 0xFFFF or entry.size > ZIP32_LIMIT or offset > ZIP32_LIMIT:
            raise GenerationError("ZIP32 limit exceeded")
        local = struct.pack(
            "<IHHHHHIIIHH",
            0x04034B50,
            20,
            0,
            0,
            0,
            0,
            entry.crc,
            entry.size,
            entry.size,
            len(name_bytes),
            0,
        ) + name_bytes
        out.write(local)
        entry.writer(out)
        central.append(struct.pack(
            "<IHHHHHHIIIHHHHHII",
            0x02014B50,
            20,
            20,
            0,
            0,
            0,
            0,
            entry.crc,
            entry.size,
            entry.size,
            len(name_bytes),
            0,
            0,
            0,
            0,
            0,
            offset,
        ) + name_bytes)
        offset += len(local) + entry.size
    central_start = offset
    for c in central:
        out.write(c)
        offset += len(c)
    central_size = offset - central_start
    out.write(struct.pack(
        "<IHHHHIIH",
        0x06054B50,
        0,
        0,
        len(entries_list),
        len(entries_list),
        central_size,
        central_start,
        0,
    ))


def minimal_docx_entries(padding: int) -> list[ZipEntry]:
    files = {
        "[Content_Types].xml": b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="bin" ContentType="application/octet-stream"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>''',
        "_rels/.rels": b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>''',
        "word/document.xml": b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Generated document</w:t></w:r></w:p><w:sectPr/></w:body></w:document>''',
    }
    return [*(zip_bytes_entry(name, data) for name, data in files.items()), zip_repeat_entry("padding/pad.bin", ord("A"), padding)]


def minimal_xlsx_entries(padding: int) -> list[ZipEntry]:
    files = {
        "[Content_Types].xml": b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="bin" ContentType="application/octet-stream"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>''',
        "_rels/.rels": b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>''',
        "xl/workbook.xml": b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>''',
        "xl/_rels/workbook.xml.rels": b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>''',
        "xl/worksheets/sheet1.xml": b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>Generated workbook</t></is></c></row></sheetData></worksheet>''',
    }
    return [*(zip_bytes_entry(name, data) for name, data in files.items()), zip_repeat_entry("padding/pad.bin", ord("A"), padding)]


def minimal_zip_entries(padding: int) -> list[ZipEntry]:
    return [zip_repeat_entry("padding/pad.bin", ord("A"), padding)]


def minimal_apk_entries(padding: int) -> list[ZipEntry]:
    return [
        zip_bytes_entry("AndroidManifest.xml", b'<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="local.generated.fixture"/>'),
        zip_bytes_entry("classes.dex", b"dex\n035\0" + bytes(4)),
        zip_repeat_entry("padding/pad.bin", ord("A"), padding),
    ]


def zip_size(entries: Iterable[ZipEntry]) -> int:
    total = 22
    for entry in entries:
        name_len = len(ascii_bytes(entry.name))
        total += 30 + name_len + entry.size
        total += 46 + name_len
    return total


def min_docx() -> int:
    return zip_size(minimal_docx_entries(0))


def min_xlsx() -> int:
    return zip_size(minimal_xlsx_entries(0))


def write_docx(out: BinaryIO, size: int) -> None:
    minimum = min_docx()
    ensure_min(size, minimum, "docx")
    padding = size - minimum
    if size > ZIP32_LIMIT:
        raise GenerationError("DOCX uses ZIP32 in this generator and is limited to 4 GB")
    write_zip(out, minimal_docx_entries(padding))


def write_xlsx(out: BinaryIO, size: int) -> None:
    minimum = min_xlsx()
    ensure_min(size, minimum, "xlsx")
    padding = size - minimum
    if size > ZIP32_LIMIT:
        raise GenerationError("XLSX uses ZIP32 in this generator and is limited to 4 GB")
    write_zip(out, minimal_xlsx_entries(padding))


def min_sig() -> int:
    return len(b"-----BEGIN SIGNATURE-----\n\n-----END SIGNATURE-----\n")


def write_sig(out: BinaryIO, size: int) -> None:
    prefix = b"-----BEGIN SIGNATURE-----\n"
    suffix = b"\n-----END SIGNATURE-----\n"
    ensure_min(size, len(prefix) + len(suffix), "sig")
    out.write(prefix)
    write_repeated(out, ord("A"), size - len(prefix) - len(suffix))
    out.write(suffix)


def min_cer() -> int:
    return len(PEM_CERT)


def write_cer(out: BinaryIO, size: int) -> None:
    ensure_min(size, len(PEM_CERT), "cer")
    out.write(PEM_CERT)
    write_repeated(out, ord("\n"), size - len(PEM_CERT))


def min_gif() -> int:
    return len(BASE_GIF_1X1)


def write_gif_padding(out: BinaryIO, padding: int) -> None:
    # GIF comment extension size is 4..259 bytes: 21 FE <len> <payload> 00.
    while padding >= 4:
        if padding <= 259:
            segment_total = padding
        else:
            next_remainder = padding - 259
            segment_total = 259 - (4 - next_remainder) if 1 <= next_remainder <= 3 else 259
        payload = segment_total - 4
        out.write(bytes([0x21, 0xFE, payload]))
        write_repeated(out, ord("A"), payload)
        out.write(b"\x00")
        padding -= segment_total
    # Exact +1..+3 cannot be represented as a valid GIF extension. Most decoders ignore bytes after trailer.
    if padding:
        write_repeated(out, 0, padding)


def write_gif(out: BinaryIO, size: int) -> None:
    ensure_min(size, len(BASE_GIF_1X1), "gif")
    padding = size - len(BASE_GIF_1X1)
    out.write(BASE_GIF_1X1[:-1])
    if padding >= 4:
        write_gif_padding(out, padding)
        out.write(BASE_GIF_1X1[-1:])
    else:
        out.write(BASE_GIF_1X1[-1:])
        write_repeated(out, 0, padding)


def min_bmp() -> int:
    return 58


def write_bmp(out: BinaryIO, size: int) -> None:
    ensure_min(size, min_bmp(), "bmp")
    out.write(b"BM")
    out.write(u32le(size))
    out.write(b"\x00\x00\x00\x00")
    out.write(u32le(54))
    out.write(u32le(40))
    out.write(u32le(1))
    out.write(u32le(1))
    out.write(u16le(1))
    out.write(u16le(24))
    out.write(u32le(0))
    out.write(u32le(4))
    out.write(u32le(2835))
    out.write(u32le(2835))
    out.write(u32le(0))
    out.write(u32le(0))
    out.write(b"\xff\xff\xff\x00")
    write_repeated(out, 0, size - min_bmp())


def png_chunk_bytes(chunk_type: bytes, data: bytes) -> bytes:
    return u32be(len(data)) + chunk_type + data + u32be(zlib.crc32(chunk_type + data) & 0xFFFFFFFF)


def write_png_chunk_repeated(out: BinaryIO, chunk_type: bytes, byte: int, length: int) -> None:
    out.write(u32be(length))
    out.write(chunk_type)
    crc = zlib.crc32(chunk_type)
    chunk = bytes([byte]) * min(CHUNK_SIZE, max(1, length))
    left = length
    while left:
        n = min(left, len(chunk))
        data = chunk[:n]
        out.write(data)
        crc = zlib.crc32(data, crc)
        left -= n
    out.write(u32be(crc & 0xFFFFFFFF))


def png_base_without_iend() -> tuple[bytes, bytes]:
    signature = b"\x89PNG\r\n\x1a\n"
    ihdr_data = struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
    raw = b"\x00\xff\xff\xff\xff"
    idat_data = zlib.compress(raw)
    before_iend = signature + png_chunk_bytes(b"IHDR", ihdr_data) + png_chunk_bytes(b"IDAT", idat_data)
    iend = png_chunk_bytes(b"IEND", b"")
    return before_iend, iend


def min_png() -> int:
    before, iend = png_base_without_iend()
    return len(before) + len(iend)


def write_png(out: BinaryIO, size: int) -> None:
    minimum = min_png()
    ensure_min(size, minimum, "png")
    padding = size - minimum
    before, iend = png_base_without_iend()
    out.write(before)
    if padding >= 12:
        while padding >= 12:
            data_len = min(padding - 12, PNG_CHUNK_LIMIT)
            write_png_chunk_repeated(out, b"npAD", ord("A"), data_len)
            padding -= data_len + 12
    out.write(iend)
    if padding:
        # Exact +1..+11 cannot be represented as a PNG chunk. Trailing bytes are after IEND and do not break chunk CRC.
        write_repeated(out, 0, padding)


def min_rtf() -> int:
    return len(b"{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0 Arial;}}\\fs24 Generated file}")


def write_rtf(out: BinaryIO, size: int) -> None:
    prefix = b"{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0 Arial;}}\\fs24 Generated file"
    suffix = b"}"
    ensure_min(size, len(prefix) + len(suffix), "rtf")
    out.write(prefix)
    write_repeated(out, ord(" "), size - len(prefix) - len(suffix))
    out.write(suffix)


def synchsafe32(value: int) -> bytes:
    if value < 0 or value > 0x0FFFFFFF:
        raise GenerationError("MP3 ID3 padding is limited to 256 MB in this generator")
    return bytes([(value >> 21) & 0x7F, (value >> 14) & 0x7F, (value >> 7) & 0x7F, value & 0x7F])


def mp3_frame() -> bytes:
    return b"\xff\xfb\x90\x64" + b"\x00" * 413


def min_mp3() -> int:
    return 10 + len(mp3_frame())


def write_mp3(out: BinaryIO, size: int) -> None:
    frame = mp3_frame()
    ensure_min(size, 10 + len(frame), "mp3")
    payload = size - 10 - len(frame)
    out.write(b"ID3" + b"\x03\x00\x00" + synchsafe32(payload))
    write_repeated(out, 0, payload)
    out.write(frame)


def min_wav() -> int:
    return 44


def write_wav(out: BinaryIO, size: int) -> None:
    ensure_min(size, min_wav(), "wav")
    data_size = size - 44
    riff_size = size - 8
    out.write(b"RIFF")
    out.write(u32le(riff_size))
    out.write(b"WAVE")
    out.write(b"fmt ")
    out.write(u32le(16))
    out.write(u16le(1))
    out.write(u16le(1))
    out.write(u32le(8000))
    out.write(u32le(8000))
    out.write(u16le(1))
    out.write(u16le(8))
    out.write(b"data")
    out.write(u32le(data_size))
    write_repeated(out, 0x80, data_size)


def avi_bytes(extra_avih: int = 0, junk_size: int | None = None) -> bytes:
    avih = b"".join([
        u32le(33333), u32le(0), u32le(0), u32le(0x10), u32le(0), u32le(0), u32le(0),
        u32le(0), u32le(1), u32le(1), u32le(0), u32le(0), u32le(0), u32le(0), b"\x00" * extra_avih,
    ])
    hdrl_payload = b"hdrl" + b"avih" + u32le(len(avih)) + avih
    hdrl = b"LIST" + u32le(len(hdrl_payload)) + hdrl_payload
    movi = b"LIST" + u32le(4) + b"movi"
    junk = b"" if junk_size is None else b"JUNK" + u32le(junk_size) + (b"\x00" * junk_size)
    payload = b"AVI " + hdrl + movi + junk
    return b"RIFF" + u32le(len(payload)) + payload


def min_avi() -> int:
    return len(avi_bytes())


def write_avi(out: BinaryIO, size: int) -> None:
    base_size = min_avi()
    ensure_min(size, base_size, "avi")
    missing = size - base_size
    if missing == 0:
        out.write(avi_bytes())
    elif missing <= 1024:
        out.write(avi_bytes(extra_avih=missing))
    else:
        # Stream the JUNK payload instead of materializing it.
        avih = b"".join([u32le(33333), u32le(0), u32le(0), u32le(0x10), u32le(0), u32le(0), u32le(0), u32le(0), u32le(1), u32le(1), u32le(0), u32le(0), u32le(0), u32le(0)])
        hdrl_payload = b"hdrl" + b"avih" + u32le(len(avih)) + avih
        hdrl = b"LIST" + u32le(len(hdrl_payload)) + hdrl_payload
        movi = b"LIST" + u32le(4) + b"movi"
        junk_size = missing - 8
        payload_size = 4 + len(hdrl) + len(movi) + 8 + junk_size
        out.write(b"RIFF" + u32le(payload_size) + b"AVI " + hdrl + movi + b"JUNK" + u32le(junk_size))
        write_repeated(out, 0, junk_size)


def min_tiff() -> int:
    # Little-endian TIFF: header + 13-entry IFD + tiny RGB image + empty ImageDescription.
    return 196


def write_tiff_entry(out: BinaryIO, tag: int, field_type: int, count: int, value: int) -> None:
    out.write(u16le(tag))
    out.write(u16le(field_type))
    out.write(u32le(count))
    out.write(u32le(value))


def write_tiff(out: BinaryIO, size: int) -> None:
    minimum = min_tiff()
    ensure_min(size, minimum, "tiff")
    padding = size - minimum
    entry_count = 13
    data_offset = 8 + 2 + entry_count * 12 + 4
    bits_offset = data_offset
    xres_offset = bits_offset + 6
    yres_offset = xres_offset + 8
    strip_offset = yres_offset + 8
    description_offset = strip_offset + 3

    out.write(b"II")
    out.write(u16le(42))
    out.write(u32le(8))
    out.write(u16le(entry_count))

    write_tiff_entry(out, 256, 4, 1, 1)                      # ImageWidth
    write_tiff_entry(out, 257, 4, 1, 1)                      # ImageLength
    write_tiff_entry(out, 258, 3, 3, bits_offset)            # BitsPerSample
    write_tiff_entry(out, 259, 3, 1, 1)                      # Compression = none
    write_tiff_entry(out, 262, 3, 1, 2)                      # PhotometricInterpretation = RGB
    write_tiff_entry(out, 270, 2, padding + 1, description_offset)
    write_tiff_entry(out, 273, 4, 1, strip_offset)           # StripOffsets
    write_tiff_entry(out, 277, 3, 1, 3)                      # SamplesPerPixel
    write_tiff_entry(out, 278, 4, 1, 1)                      # RowsPerStrip
    write_tiff_entry(out, 279, 4, 1, 3)                      # StripByteCounts
    write_tiff_entry(out, 282, 5, 1, xres_offset)            # XResolution
    write_tiff_entry(out, 283, 5, 1, yres_offset)            # YResolution
    write_tiff_entry(out, 296, 3, 1, 2)                      # ResolutionUnit = inch

    out.write(u32le(0))                                      # next IFD
    out.write(u16le(8) + u16le(8) + u16le(8))                # bits per RGB channel
    out.write(u32le(72) + u32le(1))                          # x resolution
    out.write(u32le(72) + u32le(1))                          # y resolution
    out.write(b"\xff\xff\xff")                              # one white pixel
    write_repeated(out, ord("A"), padding)
    out.write(b"\x00")


def min_ico() -> int:
    return 22 + min_png()


def write_ico(out: BinaryIO, size: int) -> None:
    minimum = min_ico()
    ensure_min(size, minimum, "ico")
    image_size = size - 22
    if image_size > 0xFFFFFFFF:
        raise GenerationError("ICO image payload is limited to 4 GB")
    out.write(u16le(0))
    out.write(u16le(1))
    out.write(u16le(1))
    out.write(bytes([1, 1, 0, 0]))
    out.write(u16le(1))
    out.write(u16le(32))
    out.write(u32le(image_size))
    out.write(u32le(22))
    write_png(out, image_size)


def min_doc() -> int:
    return min_rtf()


def write_doc(out: BinaryIO, size: int) -> None:
    # Word-compatible .doc test file: RTF payload with .doc extension, not legacy binary CFB.
    write_rtf(out, size)


XLS_PREFIX = b"""<?xml version="1.0"?>\n<?mso-application progid="Excel.Sheet"?>\n<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet"><Worksheet ss:Name="Sheet1"><Table><Row><Cell><Data ss:Type="String">Generated workbook</Data></Cell></Row></Table><!--"""
XLS_SUFFIX = b"""--></Worksheet></Workbook>"""


def min_xls() -> int:
    return len(XLS_PREFIX) + len(XLS_SUFFIX)


def write_xls(out: BinaryIO, size: int) -> None:
    ensure_min(size, min_xls(), "xls")
    out.write(XLS_PREFIX)
    write_repeated(out, ord("A"), size - min_xls())
    out.write(XLS_SUFFIX)


# Fixtures are small files generated by the companion validator page and known to pass its structural checks.
PDF_PROFILE_FIXTURES = {
    "pdfa1": base64.b64decode("""JVBERi0xLjcKJcOiw6PDj8OTCjEgMCBvYmoKPDwgL1R5cGUgL0NhdGFsb2cgL1BhZ2VzIDIgMCBS
IC9NZXRhZGF0YSA3IDAgUiAvT3V0cHV0SW50ZW50cyBbNiAwIFJdID4+CmVuZG9iagoyIDAgb2Jq
Cjw8IC9UeXBlIC9QYWdlcyAvS2lkcyBbMyAwIFJdIC9Db3VudCAxID4+CmVuZG9iagozIDAgb2Jq
Cjw8IC9UeXBlIC9QYWdlIC9QYXJlbnQgMiAwIFIgL01lZGlhQm94IFswIDAgNTk1IDg0Ml0gL1Ry
aW1Cb3ggWzAgMCA1OTUgODQyXSAvQmxlZWRCb3ggWzAgMCA1OTUgODQyXSAvUmVzb3VyY2VzIDw8
IC9Qcm9jU2V0IFsvUERGXSA+PiAvQ29udGVudHMgNCAwIFIgPj4KZW5kb2JqCjQgMCBvYmoKPDwg
L0xlbmd0aCAzNyA+PgpzdHJlYW0KMC4xOCAwLjM4IDAuOTIgcmcKNzIgNjEwIDE4MCA4MCByZSBm
CgplbmRzdHJlYW0KZW5kb2JqCjUgMCBvYmoKPDwgL04gMyAvTGVuZ3RoIDI1NzYgPj4Kc3RyZWFt
CgAAChAAAAAAAhAAAG1udHJSR0IgWFlaIAAAAAAAAAAAAAAAAGFjc3BBUFBMAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAD21gABAAAAANMtAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAACmRlc2MAAAD8AAAAfGNwcnQAAAF4AAAAKHd0cHQAAAGgAAAAFGJr
cHQAAAG0AAAAFHJYWVoAAAHIAAAAFGdYWVoAAAHcAAAAFGJYWVoAAAHwAAAAFHJUUkMAAAIEAAAI
DGdUUkMAAAIEAAAIDGJUUkMAAAIEAAAIDGRlc2MAAAAAAAAAIkFydGlmZXggU29mdHdhcmUgc1JH
QiBJQ0MgUHJvZmlsZQAAAAAAAAAAAAAAIkFydGlmZXggU29mdHdhcmUgc1JHQiBJQ0MgUHJvZmls
ZQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAB0ZXh0AAAAAENvcHlyaWdodCBBcnRp
ZmV4IFNvZnR3YXJlIDIwMTEAWFlaIAAAAAAAAPNRAAEAAAABFsxYWVogAAAAAAAAAAAAAAAAAAAA
AFhZWiAAAAAAAABvogAAOPUAAAOQWFlaIAAAAAAAAGKZAAC3hQAAGNpYWVogAAAAAAAAJKAAAA+E
AAC2z2N1cnYAAAAAAAAEAAAAAAUACgAPABQAGQAeACMAKAAtADIANwA7AEAARQBKAE8AVABZAF4A
YwBoAG0AcgB3AHwAgQCGAIsAkACVAJoAnwCkAKkArgCyALcAvADBAMYAywDQANUA2wDgAOUA6wDw
APYA+wEBAQcBDQETARkBHwElASsBMgE4AT4BRQFMAVIBWQFgAWcBbgF1AXwBgwGLAZIBmgGhAakB
sQG5AcEByQHRAdkB4QHpAfIB+gIDAgwCFAIdAiYCLwI4AkECSwJUAl0CZwJxAnoChAKOApgCogKs
ArYCwQLLAtUC4ALrAvUDAAMLAxYDIQMtAzgDQwNPA1oDZgNyA34DigOWA6IDrgO6A8cD0wPgA+wD
+QQGBBMEIAQtBDsESARVBGMEcQR+BIwEmgSoBLYExATTBOEE8AT+BQ0FHAUrBToFSQVYBWcFdwWG
BZYFpgW1BcUF1QXlBfYGBgYWBicGNwZIBlkGagZ7BowGnQavBsAG0QbjBvUHBwcZBysHPQdPB2EH
dAeGB5kHrAe/B9IH5Qf4CAsIHwgyCEYIWghuCIIIlgiqCL4I0gjnCPsJEAklCToJTwlkCXkJjwmk
CboJzwnlCfsKEQonCj0KVApqCoEKmAquCsUK3ArzCwsLIgs5C1ELaQuAC5gLsAvIC+EL+QwSDCoM
QwxcDHUMjgynDMAM2QzzDQ0NJg1ADVoNdA2ODakNww3eDfgOEw4uDkkOZA5/DpsOtg7SDu4PCQ8l
D0EPXg96D5YPsw/PD+wQCRAmEEMQYRB+EJsQuRDXEPURExExEU8RbRGMEaoRyRHoEgcSJhJFEmQS
hBKjEsMS4xMDEyMTQxNjE4MTpBPFE+UUBhQnFEkUahSLFK0UzhTwFRIVNBVWFXgVmxW9FeAWAxYm
FkkWbBaPFrIW1hb6Fx0XQRdlF4kXrhfSF/cYGxhAGGUYihivGNUY+hkgGUUZaxmRGbcZ3RoEGioa
URp3Gp4axRrsGxQbOxtjG4obshvaHAIcKhxSHHscoxzMHPUdHh1HHXAdmR3DHeweFh5AHmoelB6+
HukfEx8+H2kflB+/H+ogFSBBIGwgmCDEIPAhHCFIIXUhoSHOIfsiJyJVIoIiryLdIwojOCNmI5Qj
wiPwJB8kTSR8JKsk2iUJJTglaCWXJccl9yYnJlcmhya3JugnGCdJJ3onqyfcKA0oPyhxKKIo1CkG
KTgpaymdKdAqAio1KmgqmyrPKwIrNitpK50r0SwFLDksbiyiLNctDC1BLXYtqy3hLhYuTC6CLrcu
7i8kL1ovkS/HL/4wNTBsMKQw2zESMUoxgjG6MfIyKjJjMpsy1DMNM0YzfzO4M/E0KzRlNJ402DUT
NU01hzXCNf02NzZyNq426TckN2A3nDfXOBQ4UDiMOMg5BTlCOX85vDn5OjY6dDqyOu87LTtrO6o7
6DwnPGU8pDzjPSI9YT2hPeA+ID5gPqA+4D8hP2E/oj/iQCNAZECmQOdBKUFqQaxB7kIwQnJCtUL3
QzpDfUPARANER0SKRM5FEkVVRZpF3kYiRmdGq0bwRzVHe0fASAVIS0iRSNdJHUljSalJ8Eo3Sn1K
xEsMS1NLmkviTCpMcky6TQJNSk2TTdxOJU5uTrdPAE9JT5NP3VAnUHFQu1EGUVBRm1HmUjFSfFLH
UxNTX1OqU/ZUQlSPVNtVKFV1VcJWD1ZcVqlW91dEV5JX4FgvWH1Yy1kaWWlZuFoHWlZaplr1W0Vb
lVvlXDVchlzWXSddeF3JXhpebF69Xw9fYV+zYAVgV2CqYPxhT2GiYfViSWKcYvBjQ2OXY+tkQGSU
ZOllPWWSZedmPWaSZuhnPWeTZ+loP2iWaOxpQ2maafFqSGqfavdrT2una/9sV2yvbQhtYG25bhJu
a27Ebx5veG/RcCtwhnDgcTpxlXHwcktypnMBc11zuHQUdHB0zHUodYV14XY+dpt2+HdWd7N4EXhu
eMx5KnmJeed6RnqlewR7Y3vCfCF8gXzhfUF9oX4BfmJ+wn8jf4R/5YBHgKiBCoFrgc2CMIKSgvSD
V4O6hB2EgITjhUeFq4YOhnKG14c7h5+IBIhpiM6JM4mZif6KZIrKizCLlov8jGOMyo0xjZiN/45m
js6PNo+ekAaQbpDWkT+RqJIRknqS45NNk7aUIJSKlPSVX5XJljSWn5cKl3WX4JhMmLiZJJmQmfya
aJrVm0Kbr5wcnImc951kndKeQJ6unx2fi5/6oGmg2KFHobaiJqKWowajdqPmpFakx6U4pammGqaL
pv2nbqfgqFKoxKk3qamqHKqPqwKrdavprFys0K1ErbiuLa6hrxavi7AAsHWw6rFgsdayS7LCsziz
rrQltJy1E7WKtgG2ebbwt2i34LhZuNG5SrnCuju6tbsuu6e8IbybvRW9j74KvoS+/796v/XAcMDs
wWfB48JfwtvDWMPUxFHEzsVLxcjGRsbDx0HHv8g9yLzJOsm5yjjKt8s2y7bMNcy1zTXNtc42zrbP
N8+40DnQutE80b7SP9LB00TTxtRJ1MvVTtXR1lXW2Ndc1+DYZNjo2WzZ8dp22vvbgNwF3IrdEN2W
3hzeot8p36/gNuC94UThzOJT4tvjY+Pr5HPk/OWE5g3mlucf56noMui86Ubp0Opb6uXrcOv77Ibt
Ee2c7ijutO9A78zwWPDl8XLx//KM8xnzp/Q09ML1UPXe9m32+/eK+Bn4qPk4+cf6V/rn+3f8B/yY
/Sn9uv5L/tz/bf//CmVuZHN0cmVhbQplbmRvYmoKNiAwIG9iago8PCAvVHlwZSAvT3V0cHV0SW50
ZW50IC9TIC9HVFNfUERGQTEgL091dHB1dENvbmRpdGlvbklkZW50aWZpZXIgKHNSR0IgSUVDNjE5
NjYtMi4xKSAvSW5mbyAoc1JHQiBJRUM2MTk2Ni0yLjEpIC9EZXN0T3V0cHV0UHJvZmlsZSA1IDAg
UiA+PgplbmRvYmoKNyAwIG9iago8PCAvVHlwZSAvTWV0YWRhdGEgL1N1YnR5cGUgL1hNTCAvTGVu
Z3RoIDcxNyA+PgpzdHJlYW0KPD94cGFja2V0IGJlZ2luPSLvu78iIGlkPSJXNU0wTXBDZWhpSHpy
ZVN6TlRjemtjOWQiPz4KPHg6eG1wbWV0YSB4bWxuczp4PSJhZG9iZTpuczptZXRhLyI+CiAgPHJk
ZjpSREYgeG1sbnM6cmRmPSJodHRwOi8vd3d3LnczLm9yZy8xOTk5LzAyLzIyLXJkZi1zeW50YXgt
bnMjIj4KICAgIDxyZGY6RGVzY3JpcHRpb24gcmRmOmFib3V0PSIiCiAgICAgIHhtbG5zOnBkZmFp
ZD0iaHR0cDovL3d3dy5haWltLm9yZy9wZGZhL25zL2lkLyIKICAgICAgeG1sbnM6cGRmeGlkPSJo
dHRwOi8vd3d3Lm5wZXMub3JnL3BkZngvbnMvaWQvIgogICAgICB4bWxuczpkYz0iaHR0cDovL3B1
cmwub3JnL2RjL2VsZW1lbnRzLzEuMS8iCiAgICAgIHhtbG5zOnhtcD0iaHR0cDovL25zLmFkb2Jl
LmNvbS94YXAvMS4wLyI+CiAgICAgIDxkYzp0aXRsZT48cmRmOkFsdD48cmRmOmxpIHhtbDpsYW5n
PSJ4LWRlZmF1bHQiPkZvcm1hdCB2YWxpZGF0b3Igc2FtcGxlPC9yZGY6bGk+PC9yZGY6QWx0Pjwv
ZGM6dGl0bGU+CiAgICAgIDx4bXA6Q3JlYXRvclRvb2w+QnJvd3NlciBKYXZhU2NyaXB0PC94bXA6
Q3JlYXRvclRvb2w+CiAgICAgIDxwZGZhaWQ6cGFydD4xPC9wZGZhaWQ6cGFydD48cGRmYWlkOmNv
bmZvcm1hbmNlPkI8L3BkZmFpZDpjb25mb3JtYW5jZT4KICAgICAgCiAgICA8L3JkZjpEZXNjcmlw
dGlvbj4KICA8L3JkZjpSREY+CjwveDp4bXBtZXRhPgo8P3hwYWNrZXQgZW5kPSJ3Ij8+CmVuZHN0
cmVhbQplbmRvYmoKOCAwIG9iago8PCAvVGl0bGUgKEZvcm1hdCB2YWxpZGF0b3Igc2FtcGxlKSAv
Q3JlYXRvciAoQnJvd3NlciBKYXZhU2NyaXB0KSAvUHJvZHVjZXIgKEJyb3dzZXIgSmF2YVNjcmlw
dCkgPj4KZW5kb2JqCnhyZWYKMCA5CjAwMDAwMDAwMDAgNjU1MzUgZiAKMDAwMDAwMDAxOSAwMDAw
MCBuIAowMDAwMDAwMTA3IDAwMDAwIG4gCjAwMDAwMDAxNjQgMDAwMDAgbiAKMDAwMDAwMDMzMSAw
MDAwMCBuIAowMDAwMDAwNDE4IDAwMDAwIG4gCjAwMDAwMDMwNTEgMDAwMDAgbiAKMDAwMDAwMzIw
NCAwMDAwMCBuIAowMDAwMDA0MDAyIDAwMDAwIG4gCnRyYWlsZXIKPDwgL1NpemUgOSAvUm9vdCAx
IDAgUiAvSW5mbyA4IDAgUiA+PgpzdGFydHhyZWYKNDExNwolJUVPRgo="""),
    "pdfa2": base64.b64decode("""JVBERi0xLjcKJcOiw6PDj8OTCjEgMCBvYmoKPDwgL1R5cGUgL0NhdGFsb2cgL1BhZ2VzIDIgMCBS
IC9NZXRhZGF0YSA3IDAgUiAvT3V0cHV0SW50ZW50cyBbNiAwIFJdID4+CmVuZG9iagoyIDAgb2Jq
Cjw8IC9UeXBlIC9QYWdlcyAvS2lkcyBbMyAwIFJdIC9Db3VudCAxID4+CmVuZG9iagozIDAgb2Jq
Cjw8IC9UeXBlIC9QYWdlIC9QYXJlbnQgMiAwIFIgL01lZGlhQm94IFswIDAgNTk1IDg0Ml0gL1Ry
aW1Cb3ggWzAgMCA1OTUgODQyXSAvQmxlZWRCb3ggWzAgMCA1OTUgODQyXSAvUmVzb3VyY2VzIDw8
IC9Qcm9jU2V0IFsvUERGXSA+PiAvQ29udGVudHMgNCAwIFIgPj4KZW5kb2JqCjQgMCBvYmoKPDwg
L0xlbmd0aCAzNyA+PgpzdHJlYW0KMC4xOCAwLjM4IDAuOTIgcmcKNzIgNjEwIDE4MCA4MCByZSBm
CgplbmRzdHJlYW0KZW5kb2JqCjUgMCBvYmoKPDwgL04gMyAvTGVuZ3RoIDI1NzYgPj4Kc3RyZWFt
CgAAChAAAAAAAhAAAG1udHJSR0IgWFlaIAAAAAAAAAAAAAAAAGFjc3BBUFBMAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAD21gABAAAAANMtAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAACmRlc2MAAAD8AAAAfGNwcnQAAAF4AAAAKHd0cHQAAAGgAAAAFGJr
cHQAAAG0AAAAFHJYWVoAAAHIAAAAFGdYWVoAAAHcAAAAFGJYWVoAAAHwAAAAFHJUUkMAAAIEAAAI
DGdUUkMAAAIEAAAIDGJUUkMAAAIEAAAIDGRlc2MAAAAAAAAAIkFydGlmZXggU29mdHdhcmUgc1JH
QiBJQ0MgUHJvZmlsZQAAAAAAAAAAAAAAIkFydGlmZXggU29mdHdhcmUgc1JHQiBJQ0MgUHJvZmls
ZQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAB0ZXh0AAAAAENvcHlyaWdodCBBcnRp
ZmV4IFNvZnR3YXJlIDIwMTEAWFlaIAAAAAAAAPNRAAEAAAABFsxYWVogAAAAAAAAAAAAAAAAAAAA
AFhZWiAAAAAAAABvogAAOPUAAAOQWFlaIAAAAAAAAGKZAAC3hQAAGNpYWVogAAAAAAAAJKAAAA+E
AAC2z2N1cnYAAAAAAAAEAAAAAAUACgAPABQAGQAeACMAKAAtADIANwA7AEAARQBKAE8AVABZAF4A
YwBoAG0AcgB3AHwAgQCGAIsAkACVAJoAnwCkAKkArgCyALcAvADBAMYAywDQANUA2wDgAOUA6wDw
APYA+wEBAQcBDQETARkBHwElASsBMgE4AT4BRQFMAVIBWQFgAWcBbgF1AXwBgwGLAZIBmgGhAakB
sQG5AcEByQHRAdkB4QHpAfIB+gIDAgwCFAIdAiYCLwI4AkECSwJUAl0CZwJxAnoChAKOApgCogKs
ArYCwQLLAtUC4ALrAvUDAAMLAxYDIQMtAzgDQwNPA1oDZgNyA34DigOWA6IDrgO6A8cD0wPgA+wD
+QQGBBMEIAQtBDsESARVBGMEcQR+BIwEmgSoBLYExATTBOEE8AT+BQ0FHAUrBToFSQVYBWcFdwWG
BZYFpgW1BcUF1QXlBfYGBgYWBicGNwZIBlkGagZ7BowGnQavBsAG0QbjBvUHBwcZBysHPQdPB2EH
dAeGB5kHrAe/B9IH5Qf4CAsIHwgyCEYIWghuCIIIlgiqCL4I0gjnCPsJEAklCToJTwlkCXkJjwmk
CboJzwnlCfsKEQonCj0KVApqCoEKmAquCsUK3ArzCwsLIgs5C1ELaQuAC5gLsAvIC+EL+QwSDCoM
QwxcDHUMjgynDMAM2QzzDQ0NJg1ADVoNdA2ODakNww3eDfgOEw4uDkkOZA5/DpsOtg7SDu4PCQ8l
D0EPXg96D5YPsw/PD+wQCRAmEEMQYRB+EJsQuRDXEPURExExEU8RbRGMEaoRyRHoEgcSJhJFEmQS
hBKjEsMS4xMDEyMTQxNjE4MTpBPFE+UUBhQnFEkUahSLFK0UzhTwFRIVNBVWFXgVmxW9FeAWAxYm
FkkWbBaPFrIW1hb6Fx0XQRdlF4kXrhfSF/cYGxhAGGUYihivGNUY+hkgGUUZaxmRGbcZ3RoEGioa
URp3Gp4axRrsGxQbOxtjG4obshvaHAIcKhxSHHscoxzMHPUdHh1HHXAdmR3DHeweFh5AHmoelB6+
HukfEx8+H2kflB+/H+ogFSBBIGwgmCDEIPAhHCFIIXUhoSHOIfsiJyJVIoIiryLdIwojOCNmI5Qj
wiPwJB8kTSR8JKsk2iUJJTglaCWXJccl9yYnJlcmhya3JugnGCdJJ3onqyfcKA0oPyhxKKIo1CkG
KTgpaymdKdAqAio1KmgqmyrPKwIrNitpK50r0SwFLDksbiyiLNctDC1BLXYtqy3hLhYuTC6CLrcu
7i8kL1ovkS/HL/4wNTBsMKQw2zESMUoxgjG6MfIyKjJjMpsy1DMNM0YzfzO4M/E0KzRlNJ402DUT
NU01hzXCNf02NzZyNq426TckN2A3nDfXOBQ4UDiMOMg5BTlCOX85vDn5OjY6dDqyOu87LTtrO6o7
6DwnPGU8pDzjPSI9YT2hPeA+ID5gPqA+4D8hP2E/oj/iQCNAZECmQOdBKUFqQaxB7kIwQnJCtUL3
QzpDfUPARANER0SKRM5FEkVVRZpF3kYiRmdGq0bwRzVHe0fASAVIS0iRSNdJHUljSalJ8Eo3Sn1K
xEsMS1NLmkviTCpMcky6TQJNSk2TTdxOJU5uTrdPAE9JT5NP3VAnUHFQu1EGUVBRm1HmUjFSfFLH
UxNTX1OqU/ZUQlSPVNtVKFV1VcJWD1ZcVqlW91dEV5JX4FgvWH1Yy1kaWWlZuFoHWlZaplr1W0Vb
lVvlXDVchlzWXSddeF3JXhpebF69Xw9fYV+zYAVgV2CqYPxhT2GiYfViSWKcYvBjQ2OXY+tkQGSU
ZOllPWWSZedmPWaSZuhnPWeTZ+loP2iWaOxpQ2maafFqSGqfavdrT2una/9sV2yvbQhtYG25bhJu
a27Ebx5veG/RcCtwhnDgcTpxlXHwcktypnMBc11zuHQUdHB0zHUodYV14XY+dpt2+HdWd7N4EXhu
eMx5KnmJeed6RnqlewR7Y3vCfCF8gXzhfUF9oX4BfmJ+wn8jf4R/5YBHgKiBCoFrgc2CMIKSgvSD
V4O6hB2EgITjhUeFq4YOhnKG14c7h5+IBIhpiM6JM4mZif6KZIrKizCLlov8jGOMyo0xjZiN/45m
js6PNo+ekAaQbpDWkT+RqJIRknqS45NNk7aUIJSKlPSVX5XJljSWn5cKl3WX4JhMmLiZJJmQmfya
aJrVm0Kbr5wcnImc951kndKeQJ6unx2fi5/6oGmg2KFHobaiJqKWowajdqPmpFakx6U4pammGqaL
pv2nbqfgqFKoxKk3qamqHKqPqwKrdavprFys0K1ErbiuLa6hrxavi7AAsHWw6rFgsdayS7LCsziz
rrQltJy1E7WKtgG2ebbwt2i34LhZuNG5SrnCuju6tbsuu6e8IbybvRW9j74KvoS+/796v/XAcMDs
wWfB48JfwtvDWMPUxFHEzsVLxcjGRsbDx0HHv8g9yLzJOsm5yjjKt8s2y7bMNcy1zTXNtc42zrbP
N8+40DnQutE80b7SP9LB00TTxtRJ1MvVTtXR1lXW2Ndc1+DYZNjo2WzZ8dp22vvbgNwF3IrdEN2W
3hzeot8p36/gNuC94UThzOJT4tvjY+Pr5HPk/OWE5g3mlucf56noMui86Ubp0Opb6uXrcOv77Ibt
Ee2c7ijutO9A78zwWPDl8XLx//KM8xnzp/Q09ML1UPXe9m32+/eK+Bn4qPk4+cf6V/rn+3f8B/yY
/Sn9uv5L/tz/bf//CmVuZHN0cmVhbQplbmRvYmoKNiAwIG9iago8PCAvVHlwZSAvT3V0cHV0SW50
ZW50IC9TIC9HVFNfUERGQTEgL091dHB1dENvbmRpdGlvbklkZW50aWZpZXIgKHNSR0IgSUVDNjE5
NjYtMi4xKSAvSW5mbyAoc1JHQiBJRUM2MTk2Ni0yLjEpIC9EZXN0T3V0cHV0UHJvZmlsZSA1IDAg
UiA+PgplbmRvYmoKNyAwIG9iago8PCAvVHlwZSAvTWV0YWRhdGEgL1N1YnR5cGUgL1hNTCAvTGVu
Z3RoIDcxNyA+PgpzdHJlYW0KPD94cGFja2V0IGJlZ2luPSLvu78iIGlkPSJXNU0wTXBDZWhpSHpy
ZVN6TlRjemtjOWQiPz4KPHg6eG1wbWV0YSB4bWxuczp4PSJhZG9iZTpuczptZXRhLyI+CiAgPHJk
ZjpSREYgeG1sbnM6cmRmPSJodHRwOi8vd3d3LnczLm9yZy8xOTk5LzAyLzIyLXJkZi1zeW50YXgt
bnMjIj4KICAgIDxyZGY6RGVzY3JpcHRpb24gcmRmOmFib3V0PSIiCiAgICAgIHhtbG5zOnBkZmFp
ZD0iaHR0cDovL3d3dy5haWltLm9yZy9wZGZhL25zL2lkLyIKICAgICAgeG1sbnM6cGRmeGlkPSJo
dHRwOi8vd3d3Lm5wZXMub3JnL3BkZngvbnMvaWQvIgogICAgICB4bWxuczpkYz0iaHR0cDovL3B1
cmwub3JnL2RjL2VsZW1lbnRzLzEuMS8iCiAgICAgIHhtbG5zOnhtcD0iaHR0cDovL25zLmFkb2Jl
LmNvbS94YXAvMS4wLyI+CiAgICAgIDxkYzp0aXRsZT48cmRmOkFsdD48cmRmOmxpIHhtbDpsYW5n
PSJ4LWRlZmF1bHQiPkZvcm1hdCB2YWxpZGF0b3Igc2FtcGxlPC9yZGY6bGk+PC9yZGY6QWx0Pjwv
ZGM6dGl0bGU+CiAgICAgIDx4bXA6Q3JlYXRvclRvb2w+QnJvd3NlciBKYXZhU2NyaXB0PC94bXA6
Q3JlYXRvclRvb2w+CiAgICAgIDxwZGZhaWQ6cGFydD4yPC9wZGZhaWQ6cGFydD48cGRmYWlkOmNv
bmZvcm1hbmNlPkI8L3BkZmFpZDpjb25mb3JtYW5jZT4KICAgICAgCiAgICA8L3JkZjpEZXNjcmlw
dGlvbj4KICA8L3JkZjpSREY+CjwveDp4bXBtZXRhPgo8P3hwYWNrZXQgZW5kPSJ3Ij8+CmVuZHN0
cmVhbQplbmRvYmoKOCAwIG9iago8PCAvVGl0bGUgKEZvcm1hdCB2YWxpZGF0b3Igc2FtcGxlKSAv
Q3JlYXRvciAoQnJvd3NlciBKYXZhU2NyaXB0KSAvUHJvZHVjZXIgKEJyb3dzZXIgSmF2YVNjcmlw
dCkgPj4KZW5kb2JqCnhyZWYKMCA5CjAwMDAwMDAwMDAgNjU1MzUgZiAKMDAwMDAwMDAxOSAwMDAw
MCBuIAowMDAwMDAwMTA3IDAwMDAwIG4gCjAwMDAwMDAxNjQgMDAwMDAgbiAKMDAwMDAwMDMzMSAw
MDAwMCBuIAowMDAwMDAwNDE4IDAwMDAwIG4gCjAwMDAwMDMwNTEgMDAwMDAgbiAKMDAwMDAwMzIw
NCAwMDAwMCBuIAowMDAwMDA0MDAyIDAwMDAwIG4gCnRyYWlsZXIKPDwgL1NpemUgOSAvUm9vdCAx
IDAgUiAvSW5mbyA4IDAgUiA+PgpzdGFydHhyZWYKNDExNwolJUVPRgo="""),
    "pdfa3": base64.b64decode("""JVBERi0xLjcKJcOiw6PDj8OTCjEgMCBvYmoKPDwgL1R5cGUgL0NhdGFsb2cgL1BhZ2VzIDIgMCBS
IC9NZXRhZGF0YSA3IDAgUiAvT3V0cHV0SW50ZW50cyBbNiAwIFJdID4+CmVuZG9iagoyIDAgb2Jq
Cjw8IC9UeXBlIC9QYWdlcyAvS2lkcyBbMyAwIFJdIC9Db3VudCAxID4+CmVuZG9iagozIDAgb2Jq
Cjw8IC9UeXBlIC9QYWdlIC9QYXJlbnQgMiAwIFIgL01lZGlhQm94IFswIDAgNTk1IDg0Ml0gL1Ry
aW1Cb3ggWzAgMCA1OTUgODQyXSAvQmxlZWRCb3ggWzAgMCA1OTUgODQyXSAvUmVzb3VyY2VzIDw8
IC9Qcm9jU2V0IFsvUERGXSA+PiAvQ29udGVudHMgNCAwIFIgPj4KZW5kb2JqCjQgMCBvYmoKPDwg
L0xlbmd0aCAzNyA+PgpzdHJlYW0KMC4xOCAwLjM4IDAuOTIgcmcKNzIgNjEwIDE4MCA4MCByZSBm
CgplbmRzdHJlYW0KZW5kb2JqCjUgMCBvYmoKPDwgL04gMyAvTGVuZ3RoIDI1NzYgPj4Kc3RyZWFt
CgAAChAAAAAAAhAAAG1udHJSR0IgWFlaIAAAAAAAAAAAAAAAAGFjc3BBUFBMAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAD21gABAAAAANMtAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAACmRlc2MAAAD8AAAAfGNwcnQAAAF4AAAAKHd0cHQAAAGgAAAAFGJr
cHQAAAG0AAAAFHJYWVoAAAHIAAAAFGdYWVoAAAHcAAAAFGJYWVoAAAHwAAAAFHJUUkMAAAIEAAAI
DGdUUkMAAAIEAAAIDGJUUkMAAAIEAAAIDGRlc2MAAAAAAAAAIkFydGlmZXggU29mdHdhcmUgc1JH
QiBJQ0MgUHJvZmlsZQAAAAAAAAAAAAAAIkFydGlmZXggU29mdHdhcmUgc1JHQiBJQ0MgUHJvZmls
ZQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAB0ZXh0AAAAAENvcHlyaWdodCBBcnRp
ZmV4IFNvZnR3YXJlIDIwMTEAWFlaIAAAAAAAAPNRAAEAAAABFsxYWVogAAAAAAAAAAAAAAAAAAAA
AFhZWiAAAAAAAABvogAAOPUAAAOQWFlaIAAAAAAAAGKZAAC3hQAAGNpYWVogAAAAAAAAJKAAAA+E
AAC2z2N1cnYAAAAAAAAEAAAAAAUACgAPABQAGQAeACMAKAAtADIANwA7AEAARQBKAE8AVABZAF4A
YwBoAG0AcgB3AHwAgQCGAIsAkACVAJoAnwCkAKkArgCyALcAvADBAMYAywDQANUA2wDgAOUA6wDw
APYA+wEBAQcBDQETARkBHwElASsBMgE4AT4BRQFMAVIBWQFgAWcBbgF1AXwBgwGLAZIBmgGhAakB
sQG5AcEByQHRAdkB4QHpAfIB+gIDAgwCFAIdAiYCLwI4AkECSwJUAl0CZwJxAnoChAKOApgCogKs
ArYCwQLLAtUC4ALrAvUDAAMLAxYDIQMtAzgDQwNPA1oDZgNyA34DigOWA6IDrgO6A8cD0wPgA+wD
+QQGBBMEIAQtBDsESARVBGMEcQR+BIwEmgSoBLYExATTBOEE8AT+BQ0FHAUrBToFSQVYBWcFdwWG
BZYFpgW1BcUF1QXlBfYGBgYWBicGNwZIBlkGagZ7BowGnQavBsAG0QbjBvUHBwcZBysHPQdPB2EH
dAeGB5kHrAe/B9IH5Qf4CAsIHwgyCEYIWghuCIIIlgiqCL4I0gjnCPsJEAklCToJTwlkCXkJjwmk
CboJzwnlCfsKEQonCj0KVApqCoEKmAquCsUK3ArzCwsLIgs5C1ELaQuAC5gLsAvIC+EL+QwSDCoM
QwxcDHUMjgynDMAM2QzzDQ0NJg1ADVoNdA2ODakNww3eDfgOEw4uDkkOZA5/DpsOtg7SDu4PCQ8l
D0EPXg96D5YPsw/PD+wQCRAmEEMQYRB+EJsQuRDXEPURExExEU8RbRGMEaoRyRHoEgcSJhJFEmQS
hBKjEsMS4xMDEyMTQxNjE4MTpBPFE+UUBhQnFEkUahSLFK0UzhTwFRIVNBVWFXgVmxW9FeAWAxYm
FkkWbBaPFrIW1hb6Fx0XQRdlF4kXrhfSF/cYGxhAGGUYihivGNUY+hkgGUUZaxmRGbcZ3RoEGioa
URp3Gp4axRrsGxQbOxtjG4obshvaHAIcKhxSHHscoxzMHPUdHh1HHXAdmR3DHeweFh5AHmoelB6+
HukfEx8+H2kflB+/H+ogFSBBIGwgmCDEIPAhHCFIIXUhoSHOIfsiJyJVIoIiryLdIwojOCNmI5Qj
wiPwJB8kTSR8JKsk2iUJJTglaCWXJccl9yYnJlcmhya3JugnGCdJJ3onqyfcKA0oPyhxKKIo1CkG
KTgpaymdKdAqAio1KmgqmyrPKwIrNitpK50r0SwFLDksbiyiLNctDC1BLXYtqy3hLhYuTC6CLrcu
7i8kL1ovkS/HL/4wNTBsMKQw2zESMUoxgjG6MfIyKjJjMpsy1DMNM0YzfzO4M/E0KzRlNJ402DUT
NU01hzXCNf02NzZyNq426TckN2A3nDfXOBQ4UDiMOMg5BTlCOX85vDn5OjY6dDqyOu87LTtrO6o7
6DwnPGU8pDzjPSI9YT2hPeA+ID5gPqA+4D8hP2E/oj/iQCNAZECmQOdBKUFqQaxB7kIwQnJCtUL3
QzpDfUPARANER0SKRM5FEkVVRZpF3kYiRmdGq0bwRzVHe0fASAVIS0iRSNdJHUljSalJ8Eo3Sn1K
xEsMS1NLmkviTCpMcky6TQJNSk2TTdxOJU5uTrdPAE9JT5NP3VAnUHFQu1EGUVBRm1HmUjFSfFLH
UxNTX1OqU/ZUQlSPVNtVKFV1VcJWD1ZcVqlW91dEV5JX4FgvWH1Yy1kaWWlZuFoHWlZaplr1W0Vb
lVvlXDVchlzWXSddeF3JXhpebF69Xw9fYV+zYAVgV2CqYPxhT2GiYfViSWKcYvBjQ2OXY+tkQGSU
ZOllPWWSZedmPWaSZuhnPWeTZ+loP2iWaOxpQ2maafFqSGqfavdrT2una/9sV2yvbQhtYG25bhJu
a27Ebx5veG/RcCtwhnDgcTpxlXHwcktypnMBc11zuHQUdHB0zHUodYV14XY+dpt2+HdWd7N4EXhu
eMx5KnmJeed6RnqlewR7Y3vCfCF8gXzhfUF9oX4BfmJ+wn8jf4R/5YBHgKiBCoFrgc2CMIKSgvSD
V4O6hB2EgITjhUeFq4YOhnKG14c7h5+IBIhpiM6JM4mZif6KZIrKizCLlov8jGOMyo0xjZiN/45m
js6PNo+ekAaQbpDWkT+RqJIRknqS45NNk7aUIJSKlPSVX5XJljSWn5cKl3WX4JhMmLiZJJmQmfya
aJrVm0Kbr5wcnImc951kndKeQJ6unx2fi5/6oGmg2KFHobaiJqKWowajdqPmpFakx6U4pammGqaL
pv2nbqfgqFKoxKk3qamqHKqPqwKrdavprFys0K1ErbiuLa6hrxavi7AAsHWw6rFgsdayS7LCsziz
rrQltJy1E7WKtgG2ebbwt2i34LhZuNG5SrnCuju6tbsuu6e8IbybvRW9j74KvoS+/796v/XAcMDs
wWfB48JfwtvDWMPUxFHEzsVLxcjGRsbDx0HHv8g9yLzJOsm5yjjKt8s2y7bMNcy1zTXNtc42zrbP
N8+40DnQutE80b7SP9LB00TTxtRJ1MvVTtXR1lXW2Ndc1+DYZNjo2WzZ8dp22vvbgNwF3IrdEN2W
3hzeot8p36/gNuC94UThzOJT4tvjY+Pr5HPk/OWE5g3mlucf56noMui86Ubp0Opb6uXrcOv77Ibt
Ee2c7ijutO9A78zwWPDl8XLx//KM8xnzp/Q09ML1UPXe9m32+/eK+Bn4qPk4+cf6V/rn+3f8B/yY
/Sn9uv5L/tz/bf//CmVuZHN0cmVhbQplbmRvYmoKNiAwIG9iago8PCAvVHlwZSAvT3V0cHV0SW50
ZW50IC9TIC9HVFNfUERGQTEgL091dHB1dENvbmRpdGlvbklkZW50aWZpZXIgKHNSR0IgSUVDNjE5
NjYtMi4xKSAvSW5mbyAoc1JHQiBJRUM2MTk2Ni0yLjEpIC9EZXN0T3V0cHV0UHJvZmlsZSA1IDAg
UiA+PgplbmRvYmoKNyAwIG9iago8PCAvVHlwZSAvTWV0YWRhdGEgL1N1YnR5cGUgL1hNTCAvTGVu
Z3RoIDcxNyA+PgpzdHJlYW0KPD94cGFja2V0IGJlZ2luPSLvu78iIGlkPSJXNU0wTXBDZWhpSHpy
ZVN6TlRjemtjOWQiPz4KPHg6eG1wbWV0YSB4bWxuczp4PSJhZG9iZTpuczptZXRhLyI+CiAgPHJk
ZjpSREYgeG1sbnM6cmRmPSJodHRwOi8vd3d3LnczLm9yZy8xOTk5LzAyLzIyLXJkZi1zeW50YXgt
bnMjIj4KICAgIDxyZGY6RGVzY3JpcHRpb24gcmRmOmFib3V0PSIiCiAgICAgIHhtbG5zOnBkZmFp
ZD0iaHR0cDovL3d3dy5haWltLm9yZy9wZGZhL25zL2lkLyIKICAgICAgeG1sbnM6cGRmeGlkPSJo
dHRwOi8vd3d3Lm5wZXMub3JnL3BkZngvbnMvaWQvIgogICAgICB4bWxuczpkYz0iaHR0cDovL3B1
cmwub3JnL2RjL2VsZW1lbnRzLzEuMS8iCiAgICAgIHhtbG5zOnhtcD0iaHR0cDovL25zLmFkb2Jl
LmNvbS94YXAvMS4wLyI+CiAgICAgIDxkYzp0aXRsZT48cmRmOkFsdD48cmRmOmxpIHhtbDpsYW5n
PSJ4LWRlZmF1bHQiPkZvcm1hdCB2YWxpZGF0b3Igc2FtcGxlPC9yZGY6bGk+PC9yZGY6QWx0Pjwv
ZGM6dGl0bGU+CiAgICAgIDx4bXA6Q3JlYXRvclRvb2w+QnJvd3NlciBKYXZhU2NyaXB0PC94bXA6
Q3JlYXRvclRvb2w+CiAgICAgIDxwZGZhaWQ6cGFydD4zPC9wZGZhaWQ6cGFydD48cGRmYWlkOmNv
bmZvcm1hbmNlPkI8L3BkZmFpZDpjb25mb3JtYW5jZT4KICAgICAgCiAgICA8L3JkZjpEZXNjcmlw
dGlvbj4KICA8L3JkZjpSREY+CjwveDp4bXBtZXRhPgo8P3hwYWNrZXQgZW5kPSJ3Ij8+CmVuZHN0
cmVhbQplbmRvYmoKOCAwIG9iago8PCAvVGl0bGUgKEZvcm1hdCB2YWxpZGF0b3Igc2FtcGxlKSAv
Q3JlYXRvciAoQnJvd3NlciBKYXZhU2NyaXB0KSAvUHJvZHVjZXIgKEJyb3dzZXIgSmF2YVNjcmlw
dCkgPj4KZW5kb2JqCnhyZWYKMCA5CjAwMDAwMDAwMDAgNjU1MzUgZiAKMDAwMDAwMDAxOSAwMDAw
MCBuIAowMDAwMDAwMTA3IDAwMDAwIG4gCjAwMDAwMDAxNjQgMDAwMDAgbiAKMDAwMDAwMDMzMSAw
MDAwMCBuIAowMDAwMDAwNDE4IDAwMDAwIG4gCjAwMDAwMDMwNTEgMDAwMDAgbiAKMDAwMDAwMzIw
NCAwMDAwMCBuIAowMDAwMDA0MDAyIDAwMDAwIG4gCnRyYWlsZXIKPDwgL1NpemUgOSAvUm9vdCAx
IDAgUiAvSW5mbyA4IDAgUiA+PgpzdGFydHhyZWYKNDExNwolJUVPRgo="""),
    "pdfx1a": base64.b64decode("""JVBERi0xLjQKJcOiw6PDj8OTCjEgMCBvYmoKPDwgL1R5cGUgL0NhdGFsb2cgL1BhZ2VzIDIgMCBS
IC9NZXRhZGF0YSA3IDAgUiAvT3V0cHV0SW50ZW50cyBbNiAwIFJdID4+CmVuZG9iagoyIDAgb2Jq
Cjw8IC9UeXBlIC9QYWdlcyAvS2lkcyBbMyAwIFJdIC9Db3VudCAxID4+CmVuZG9iagozIDAgb2Jq
Cjw8IC9UeXBlIC9QYWdlIC9QYXJlbnQgMiAwIFIgL01lZGlhQm94IFswIDAgNTk1IDg0Ml0gL1Ry
aW1Cb3ggWzAgMCA1OTUgODQyXSAvQmxlZWRCb3ggWzAgMCA1OTUgODQyXSAvUmVzb3VyY2VzIDw8
IC9Qcm9jU2V0IFsvUERGXSA+PiAvQ29udGVudHMgNCAwIFIgPj4KZW5kb2JqCjQgMCBvYmoKPDwg
L0xlbmd0aCA0MSA+PgpzdHJlYW0KMC4xMCAwLjA1IDAuMDAgMC4wMCBrCjcyIDYxMCAxODAgODAg
cmUgZgoKZW5kc3RyZWFtCmVuZG9iago1IDAgb2JqCjw8IC9OIDQgL0xlbmd0aCA1MzQwID4+CnN0
cmVhbQoAABTcAAAAAAQgAABwcnRyQ01ZS1hZWiAAAAAAAAAAAAAAAABhY3NwQVBQTAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAA9tYAAQAAAADTLQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAZkZXNjAAAAzAAAAExjcHJ0AAABGAAAAFx3dHB0AAABdAAA
ABRia3B0AAABiAAAABRBMkIwAAABnAAADwBCMkEwAAAQnAAABEBtbHVjAAAAAAAAAAEAAAAMZW5V
UwAAAC4AAAAcAEEAcgB0AGkAZgBlAHgAIABQAFMAIABDAE0AWQBLACAAUAByAG8AZgBpAGwAZc3N
bWx1YwAAAAAAAAABAAAADGVuVVMAAAA+AAAAHABDAG8AcAB5AHIAaQBnAGgAdAAgAEEAcgB0AGkA
ZgBlAHgAIABTAG8AZgB0AHcAYQByAGUAIAAyADAAMQAwzc1YWVogAAAAAAAA9tUAAQAAAADTLFhZ
WiAAAAAAAAAAAAAAAAAAAAAAbWZ0MgAAAAAEAwUAAAEAAAAAAAAAAAAAAAAAAAABAAAAAAAAAAAA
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
xgIFF9MAAAAAAAAOUgYRR3oJjAQLL6cExgIFF9MAAAAAAAAAAAAAAAAJjAQLL6cExgIFF9MAAAAA
AAAAAAAAAAAAAAAAAAAExgIFF9MAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAP//AAD//wAA///Nzc3Nzc3Nzc3NbWZ0MgAAAAADBAUAAAITAAAA
AAAAAAAAAAAAAAACAAIAAAAAAAAAAAAAAAAAAmytAAIAAgAA//8AAP//AAD//////////wAA///+
O7jEAAD///x4cYkAAP//+rQqTQAA///48AAAAAD//4Vd//8AAP//g5rBxQAA//+B1nqJAAD//4AS
M04AAP//fk8AAAAA//8KvP//AAD//wj4ysUAAP//BzSDigAA//8FcTxPAAD//wOtAAAAAP//AAD/
/wAA//8AANPGAAD//wAAjIsAAP//AABFUAAA//8AAAAAAAD//wAA//8AAP//AADcxwAA//8AAJWL
AAD//wAATlAAAP//AAAHFQAAhuT///46AACY6v//tv8AAKrw//9vwwAAvPX//yiIAADO+///AAAA
AK36wcP//wAAv/+//7//AADSBb48eMQAAOQLvHgxiQAA9hC6tAAAAADVD0ch//8AAOcVRV7JAAAA
+RpDmoHFAAD//0HWOooAAP//QBMAAAAA/CQAAP//AAD//wAA0gEAAP//AACKxQAA//8AAEOKAAD/
/wAAAAAAAP//AAD//wAA//8AANsBAAD//wAAk8YAAP//AABMiwAA//8AAAVQAAANyv///HQAAB/Q
//+1OQAAMdX//23+AABD2///JsMAAFXg//8AAAAANN/+Kf//AABG5fxlvjoAAFjq+qF2/wAAavD4
3i/EAAB89vcaAAAAAFv0g4f//wAAbfqBw8c7AACAAIAAf/8AAJIFfjw4xAAApAt8eAAAAACDCgjl
//8AAJUPByLQOwAApxUFXokAAAC5GgOaQcUAAMsgAdcAAAAAqh8AAP//AAC8JQAA2TwAAM4qAACS
AQAA4DAAAErGAADyNQAAA4sAAAAA///6rwAAAAD//7N0AAAAAP//bDkAAAAA//8k/gAAAAD//wAA
AAAAAP////8AAAAA//+8dQAAAAD//3U6AAAAAP//Lf4AAAPb//8AAAAAAAC/7f//AAAAAL4pxXUA
AAblvGV+OgAAGOu6ojb/AAAq8LjeAAAAAAnvRUv//wAAG/VDh852AAAt+kHEhzsAAEAAQABAAAAA
UgY+PAAAAAAxBAAA//8AAEMKAADXdwAAVRAAAJA8AABnFQAASQAAAHkbAAABxQAAAAD///jqAAAA
AP//sa8AAAAA//9qdAAAAAD//yM4AAAAAP//AAAAAAAA/////wAAAAD//7qvAAAAAP//c3QAAAAA
//8sOQAAAAD//wAAAAAAAPxS//8AAAAA+o/DsAAAAAD4y3x1AAAAAPcHNToAAAAA9UQAAAAAAACB
sf//AAAAAH/tzLEAAAAAfimFdgAAAAB8Zj46AAAAAHqiAAAAAAAABw///wAAAAAFS9WyAAAAAAOH
jnYAAAAAAcRHOwAAAAAAAAAAAAAAAP//AAD//wAA//8AAP//zc3Nzc3Nzc0KZW5kc3RyZWFtCmVu
ZG9iago2IDAgb2JqCjw8IC9UeXBlIC9PdXRwdXRJbnRlbnQgL1MgL0dUU19QREZYIC9PdXRwdXRD
b25kaXRpb25JZGVudGlmaWVyIChDR0FUUyBUUiAwMDEpIC9JbmZvIChDR0FUUyBUUiAwMDEpIC9E
ZXN0T3V0cHV0UHJvZmlsZSA1IDAgUiA+PgplbmRvYmoKNyAwIG9iago8PCAvVHlwZSAvTWV0YWRh
dGEgL1N1YnR5cGUgL1hNTCAvTGVuZ3RoIDcwOSA+PgpzdHJlYW0KPD94cGFja2V0IGJlZ2luPSLv
u78iIGlkPSJXNU0wTXBDZWhpSHpyZVN6TlRjemtjOWQiPz4KPHg6eG1wbWV0YSB4bWxuczp4PSJh
ZG9iZTpuczptZXRhLyI+CiAgPHJkZjpSREYgeG1sbnM6cmRmPSJodHRwOi8vd3d3LnczLm9yZy8x
OTk5LzAyLzIyLXJkZi1zeW50YXgtbnMjIj4KICAgIDxyZGY6RGVzY3JpcHRpb24gcmRmOmFib3V0
PSIiCiAgICAgIHhtbG5zOnBkZmFpZD0iaHR0cDovL3d3dy5haWltLm9yZy9wZGZhL25zL2lkLyIK
ICAgICAgeG1sbnM6cGRmeGlkPSJodHRwOi8vd3d3Lm5wZXMub3JnL3BkZngvbnMvaWQvIgogICAg
ICB4bWxuczpkYz0iaHR0cDovL3B1cmwub3JnL2RjL2VsZW1lbnRzLzEuMS8iCiAgICAgIHhtbG5z
OnhtcD0iaHR0cDovL25zLmFkb2JlLmNvbS94YXAvMS4wLyI+CiAgICAgIDxkYzp0aXRsZT48cmRm
OkFsdD48cmRmOmxpIHhtbDpsYW5nPSJ4LWRlZmF1bHQiPkZvcm1hdCB2YWxpZGF0b3Igc2FtcGxl
PC9yZGY6bGk+PC9yZGY6QWx0PjwvZGM6dGl0bGU+CiAgICAgIDx4bXA6Q3JlYXRvclRvb2w+QnJv
d3NlciBKYXZhU2NyaXB0PC94bXA6Q3JlYXRvclRvb2w+CiAgICAgIAogICAgICA8cGRmeGlkOkdU
U19QREZYVmVyc2lvbj5QREYvWC0xYToyMDAxPC9wZGZ4aWQ6R1RTX1BERlhWZXJzaW9uPgogICAg
PC9yZGY6RGVzY3JpcHRpb24+CiAgPC9yZGY6UkRGPgo8L3g6eG1wbWV0YT4KPD94cGFja2V0IGVu
ZD0idyI/PgplbmRzdHJlYW0KZW5kb2JqCjggMCBvYmoKPDwgL1RpdGxlIChGb3JtYXQgdmFsaWRh
dG9yIHNhbXBsZSkgL0NyZWF0b3IgKEJyb3dzZXIgSmF2YVNjcmlwdCkgL1Byb2R1Y2VyIChCcm93
c2VyIEphdmFTY3JpcHQpIC9HVFNfUERGWFZlcnNpb24gKFBERi9YLTFhOjIwMDEpIC9UcmFwcGVk
IC9GYWxzZSA+PgplbmRvYmoKeHJlZgowIDkKMDAwMDAwMDAwMCA2NTUzNSBmIAowMDAwMDAwMDE5
IDAwMDAwIG4gCjAwMDAwMDAxMDcgMDAwMDAgbiAKMDAwMDAwMDE2NCAwMDAwMCBuIAowMDAwMDAw
MzMxIDAwMDAwIG4gCjAwMDAwMDA0MjIgMDAwMDAgbiAKMDAwMDAwNTgxOSAwMDAwMCBuIAowMDAw
MDA1OTYxIDAwMDAwIG4gCjAwMDAwMDY3NTEgMDAwMDAgbiAKdHJhaWxlcgo8PCAvU2l6ZSA5IC9S
b290IDEgMCBSIC9JbmZvIDggMCBSID4+CnN0YXJ0eHJlZgo2OTE1CiUlRU9GCg=="""),
    "pdfx3": base64.b64decode("""JVBERi0xLjQKJcOiw6PDj8OTCjEgMCBvYmoKPDwgL1R5cGUgL0NhdGFsb2cgL1BhZ2VzIDIgMCBS
IC9NZXRhZGF0YSA3IDAgUiAvT3V0cHV0SW50ZW50cyBbNiAwIFJdID4+CmVuZG9iagoyIDAgb2Jq
Cjw8IC9UeXBlIC9QYWdlcyAvS2lkcyBbMyAwIFJdIC9Db3VudCAxID4+CmVuZG9iagozIDAgb2Jq
Cjw8IC9UeXBlIC9QYWdlIC9QYXJlbnQgMiAwIFIgL01lZGlhQm94IFswIDAgNTk1IDg0Ml0gL1Ry
aW1Cb3ggWzAgMCA1OTUgODQyXSAvQmxlZWRCb3ggWzAgMCA1OTUgODQyXSAvUmVzb3VyY2VzIDw8
IC9Qcm9jU2V0IFsvUERGXSA+PiAvQ29udGVudHMgNCAwIFIgPj4KZW5kb2JqCjQgMCBvYmoKPDwg
L0xlbmd0aCAzNyA+PgpzdHJlYW0KMC4xOCAwLjM4IDAuOTIgcmcKNzIgNjEwIDE4MCA4MCByZSBm
CgplbmRzdHJlYW0KZW5kb2JqCjUgMCBvYmoKPDwgL04gMyAvTGVuZ3RoIDI1NzYgPj4Kc3RyZWFt
CgAAChAAAAAAAhAAAG1udHJSR0IgWFlaIAAAAAAAAAAAAAAAAGFjc3BBUFBMAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAD21gABAAAAANMtAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAACmRlc2MAAAD8AAAAfGNwcnQAAAF4AAAAKHd0cHQAAAGgAAAAFGJr
cHQAAAG0AAAAFHJYWVoAAAHIAAAAFGdYWVoAAAHcAAAAFGJYWVoAAAHwAAAAFHJUUkMAAAIEAAAI
DGdUUkMAAAIEAAAIDGJUUkMAAAIEAAAIDGRlc2MAAAAAAAAAIkFydGlmZXggU29mdHdhcmUgc1JH
QiBJQ0MgUHJvZmlsZQAAAAAAAAAAAAAAIkFydGlmZXggU29mdHdhcmUgc1JHQiBJQ0MgUHJvZmls
ZQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAB0ZXh0AAAAAENvcHlyaWdodCBBcnRp
ZmV4IFNvZnR3YXJlIDIwMTEAWFlaIAAAAAAAAPNRAAEAAAABFsxYWVogAAAAAAAAAAAAAAAAAAAA
AFhZWiAAAAAAAABvogAAOPUAAAOQWFlaIAAAAAAAAGKZAAC3hQAAGNpYWVogAAAAAAAAJKAAAA+E
AAC2z2N1cnYAAAAAAAAEAAAAAAUACgAPABQAGQAeACMAKAAtADIANwA7AEAARQBKAE8AVABZAF4A
YwBoAG0AcgB3AHwAgQCGAIsAkACVAJoAnwCkAKkArgCyALcAvADBAMYAywDQANUA2wDgAOUA6wDw
APYA+wEBAQcBDQETARkBHwElASsBMgE4AT4BRQFMAVIBWQFgAWcBbgF1AXwBgwGLAZIBmgGhAakB
sQG5AcEByQHRAdkB4QHpAfIB+gIDAgwCFAIdAiYCLwI4AkECSwJUAl0CZwJxAnoChAKOApgCogKs
ArYCwQLLAtUC4ALrAvUDAAMLAxYDIQMtAzgDQwNPA1oDZgNyA34DigOWA6IDrgO6A8cD0wPgA+wD
+QQGBBMEIAQtBDsESARVBGMEcQR+BIwEmgSoBLYExATTBOEE8AT+BQ0FHAUrBToFSQVYBWcFdwWG
BZYFpgW1BcUF1QXlBfYGBgYWBicGNwZIBlkGagZ7BowGnQavBsAG0QbjBvUHBwcZBysHPQdPB2EH
dAeGB5kHrAe/B9IH5Qf4CAsIHwgyCEYIWghuCIIIlgiqCL4I0gjnCPsJEAklCToJTwlkCXkJjwmk
CboJzwnlCfsKEQonCj0KVApqCoEKmAquCsUK3ArzCwsLIgs5C1ELaQuAC5gLsAvIC+EL+QwSDCoM
QwxcDHUMjgynDMAM2QzzDQ0NJg1ADVoNdA2ODakNww3eDfgOEw4uDkkOZA5/DpsOtg7SDu4PCQ8l
D0EPXg96D5YPsw/PD+wQCRAmEEMQYRB+EJsQuRDXEPURExExEU8RbRGMEaoRyRHoEgcSJhJFEmQS
hBKjEsMS4xMDEyMTQxNjE4MTpBPFE+UUBhQnFEkUahSLFK0UzhTwFRIVNBVWFXgVmxW9FeAWAxYm
FkkWbBaPFrIW1hb6Fx0XQRdlF4kXrhfSF/cYGxhAGGUYihivGNUY+hkgGUUZaxmRGbcZ3RoEGioa
URp3Gp4axRrsGxQbOxtjG4obshvaHAIcKhxSHHscoxzMHPUdHh1HHXAdmR3DHeweFh5AHmoelB6+
HukfEx8+H2kflB+/H+ogFSBBIGwgmCDEIPAhHCFIIXUhoSHOIfsiJyJVIoIiryLdIwojOCNmI5Qj
wiPwJB8kTSR8JKsk2iUJJTglaCWXJccl9yYnJlcmhya3JugnGCdJJ3onqyfcKA0oPyhxKKIo1CkG
KTgpaymdKdAqAio1KmgqmyrPKwIrNitpK50r0SwFLDksbiyiLNctDC1BLXYtqy3hLhYuTC6CLrcu
7i8kL1ovkS/HL/4wNTBsMKQw2zESMUoxgjG6MfIyKjJjMpsy1DMNM0YzfzO4M/E0KzRlNJ402DUT
NU01hzXCNf02NzZyNq426TckN2A3nDfXOBQ4UDiMOMg5BTlCOX85vDn5OjY6dDqyOu87LTtrO6o7
6DwnPGU8pDzjPSI9YT2hPeA+ID5gPqA+4D8hP2E/oj/iQCNAZECmQOdBKUFqQaxB7kIwQnJCtUL3
QzpDfUPARANER0SKRM5FEkVVRZpF3kYiRmdGq0bwRzVHe0fASAVIS0iRSNdJHUljSalJ8Eo3Sn1K
xEsMS1NLmkviTCpMcky6TQJNSk2TTdxOJU5uTrdPAE9JT5NP3VAnUHFQu1EGUVBRm1HmUjFSfFLH
UxNTX1OqU/ZUQlSPVNtVKFV1VcJWD1ZcVqlW91dEV5JX4FgvWH1Yy1kaWWlZuFoHWlZaplr1W0Vb
lVvlXDVchlzWXSddeF3JXhpebF69Xw9fYV+zYAVgV2CqYPxhT2GiYfViSWKcYvBjQ2OXY+tkQGSU
ZOllPWWSZedmPWaSZuhnPWeTZ+loP2iWaOxpQ2maafFqSGqfavdrT2una/9sV2yvbQhtYG25bhJu
a27Ebx5veG/RcCtwhnDgcTpxlXHwcktypnMBc11zuHQUdHB0zHUodYV14XY+dpt2+HdWd7N4EXhu
eMx5KnmJeed6RnqlewR7Y3vCfCF8gXzhfUF9oX4BfmJ+wn8jf4R/5YBHgKiBCoFrgc2CMIKSgvSD
V4O6hB2EgITjhUeFq4YOhnKG14c7h5+IBIhpiM6JM4mZif6KZIrKizCLlov8jGOMyo0xjZiN/45m
js6PNo+ekAaQbpDWkT+RqJIRknqS45NNk7aUIJSKlPSVX5XJljSWn5cKl3WX4JhMmLiZJJmQmfya
aJrVm0Kbr5wcnImc951kndKeQJ6unx2fi5/6oGmg2KFHobaiJqKWowajdqPmpFakx6U4pammGqaL
pv2nbqfgqFKoxKk3qamqHKqPqwKrdavprFys0K1ErbiuLa6hrxavi7AAsHWw6rFgsdayS7LCsziz
rrQltJy1E7WKtgG2ebbwt2i34LhZuNG5SrnCuju6tbsuu6e8IbybvRW9j74KvoS+/796v/XAcMDs
wWfB48JfwtvDWMPUxFHEzsVLxcjGRsbDx0HHv8g9yLzJOsm5yjjKt8s2y7bMNcy1zTXNtc42zrbP
N8+40DnQutE80b7SP9LB00TTxtRJ1MvVTtXR1lXW2Ndc1+DYZNjo2WzZ8dp22vvbgNwF3IrdEN2W
3hzeot8p36/gNuC94UThzOJT4tvjY+Pr5HPk/OWE5g3mlucf56noMui86Ubp0Opb6uXrcOv77Ibt
Ee2c7ijutO9A78zwWPDl8XLx//KM8xnzp/Q09ML1UPXe9m32+/eK+Bn4qPk4+cf6V/rn+3f8B/yY
/Sn9uv5L/tz/bf//CmVuZHN0cmVhbQplbmRvYmoKNiAwIG9iago8PCAvVHlwZSAvT3V0cHV0SW50
ZW50IC9TIC9HVFNfUERGWCAvT3V0cHV0Q29uZGl0aW9uSWRlbnRpZmllciAoc1JHQiBJRUM2MTk2
Ni0yLjEpIC9JbmZvIChzUkdCIElFQzYxOTY2LTIuMSkgL0Rlc3RPdXRwdXRQcm9maWxlIDUgMCBS
ID4+CmVuZG9iago3IDAgb2JqCjw8IC9UeXBlIC9NZXRhZGF0YSAvU3VidHlwZSAvWE1MIC9MZW5n
dGggNzA4ID4+CnN0cmVhbQo8P3hwYWNrZXQgYmVnaW49Iu+7vyIgaWQ9Ilc1TTBNcENlaGlIenJl
U3pOVGN6a2M5ZCI/Pgo8eDp4bXBtZXRhIHhtbG5zOng9ImFkb2JlOm5zOm1ldGEvIj4KICA8cmRm
OlJERiB4bWxuczpyZGY9Imh0dHA6Ly93d3cudzMub3JnLzE5OTkvMDIvMjItcmRmLXN5bnRheC1u
cyMiPgogICAgPHJkZjpEZXNjcmlwdGlvbiByZGY6YWJvdXQ9IiIKICAgICAgeG1sbnM6cGRmYWlk
PSJodHRwOi8vd3d3LmFpaW0ub3JnL3BkZmEvbnMvaWQvIgogICAgICB4bWxuczpwZGZ4aWQ9Imh0
dHA6Ly93d3cubnBlcy5vcmcvcGRmeC9ucy9pZC8iCiAgICAgIHhtbG5zOmRjPSJodHRwOi8vcHVy
bC5vcmcvZGMvZWxlbWVudHMvMS4xLyIKICAgICAgeG1sbnM6eG1wPSJodHRwOi8vbnMuYWRvYmUu
Y29tL3hhcC8xLjAvIj4KICAgICAgPGRjOnRpdGxlPjxyZGY6QWx0PjxyZGY6bGkgeG1sOmxhbmc9
IngtZGVmYXVsdCI+Rm9ybWF0IHZhbGlkYXRvciBzYW1wbGU8L3JkZjpsaT48L3JkZjpBbHQ+PC9k
Yzp0aXRsZT4KICAgICAgPHhtcDpDcmVhdG9yVG9vbD5Ccm93c2VyIEphdmFTY3JpcHQ8L3htcDpD
cmVhdG9yVG9vbD4KICAgICAgCiAgICAgIDxwZGZ4aWQ6R1RTX1BERlhWZXJzaW9uPlBERi9YLTM6
MjAwMjwvcGRmeGlkOkdUU19QREZYVmVyc2lvbj4KICAgIDwvcmRmOkRlc2NyaXB0aW9uPgogIDwv
cmRmOlJERj4KPC94OnhtcG1ldGE+Cjw/eHBhY2tldCBlbmQ9InciPz4KZW5kc3RyZWFtCmVuZG9i
ago4IDAgb2JqCjw8IC9UaXRsZSAoRm9ybWF0IHZhbGlkYXRvciBzYW1wbGUpIC9DcmVhdG9yIChC
cm93c2VyIEphdmFTY3JpcHQpIC9Qcm9kdWNlciAoQnJvd3NlciBKYXZhU2NyaXB0KSAvR1RTX1BE
RlhWZXJzaW9uIChQREYvWC0zOjIwMDIpIC9UcmFwcGVkIC9GYWxzZSA+PgplbmRvYmoKeHJlZgow
IDkKMDAwMDAwMDAwMCA2NTUzNSBmIAowMDAwMDAwMDE5IDAwMDAwIG4gCjAwMDAwMDAxMDcgMDAw
MDAgbiAKMDAwMDAwMDE2NCAwMDAwMCBuIAowMDAwMDAwMzMxIDAwMDAwIG4gCjAwMDAwMDA0MTgg
MDAwMDAgbiAKMDAwMDAwMzA1MSAwMDAwMCBuIAowMDAwMDAzMjAzIDAwMDAwIG4gCjAwMDAwMDM5
OTIgMDAwMDAgbiAKdHJhaWxlcgo8PCAvU2l6ZSA5IC9Sb290IDEgMCBSIC9JbmZvIDggMCBSID4+
CnN0YXJ0eHJlZgo0MTU1CiUlRU9GCg=="""),
    "pdfx4": base64.b64decode("""JVBERi0xLjcKJcOiw6PDj8OTCjEgMCBvYmoKPDwgL1R5cGUgL0NhdGFsb2cgL1BhZ2VzIDIgMCBS
IC9NZXRhZGF0YSA3IDAgUiAvT3V0cHV0SW50ZW50cyBbNiAwIFJdID4+CmVuZG9iagoyIDAgb2Jq
Cjw8IC9UeXBlIC9QYWdlcyAvS2lkcyBbMyAwIFJdIC9Db3VudCAxID4+CmVuZG9iagozIDAgb2Jq
Cjw8IC9UeXBlIC9QYWdlIC9QYXJlbnQgMiAwIFIgL01lZGlhQm94IFswIDAgNTk1IDg0Ml0gL1Ry
aW1Cb3ggWzAgMCA1OTUgODQyXSAvQmxlZWRCb3ggWzAgMCA1OTUgODQyXSAvUmVzb3VyY2VzIDw8
IC9Qcm9jU2V0IFsvUERGXSA+PiAvQ29udGVudHMgNCAwIFIgPj4KZW5kb2JqCjQgMCBvYmoKPDwg
L0xlbmd0aCAzNyA+PgpzdHJlYW0KMC4xOCAwLjM4IDAuOTIgcmcKNzIgNjEwIDE4MCA4MCByZSBm
CgplbmRzdHJlYW0KZW5kb2JqCjUgMCBvYmoKPDwgL04gMyAvTGVuZ3RoIDI1NzYgPj4Kc3RyZWFt
CgAAChAAAAAAAhAAAG1udHJSR0IgWFlaIAAAAAAAAAAAAAAAAGFjc3BBUFBMAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAD21gABAAAAANMtAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAACmRlc2MAAAD8AAAAfGNwcnQAAAF4AAAAKHd0cHQAAAGgAAAAFGJr
cHQAAAG0AAAAFHJYWVoAAAHIAAAAFGdYWVoAAAHcAAAAFGJYWVoAAAHwAAAAFHJUUkMAAAIEAAAI
DGdUUkMAAAIEAAAIDGJUUkMAAAIEAAAIDGRlc2MAAAAAAAAAIkFydGlmZXggU29mdHdhcmUgc1JH
QiBJQ0MgUHJvZmlsZQAAAAAAAAAAAAAAIkFydGlmZXggU29mdHdhcmUgc1JHQiBJQ0MgUHJvZmls
ZQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAB0ZXh0AAAAAENvcHlyaWdodCBBcnRp
ZmV4IFNvZnR3YXJlIDIwMTEAWFlaIAAAAAAAAPNRAAEAAAABFsxYWVogAAAAAAAAAAAAAAAAAAAA
AFhZWiAAAAAAAABvogAAOPUAAAOQWFlaIAAAAAAAAGKZAAC3hQAAGNpYWVogAAAAAAAAJKAAAA+E
AAC2z2N1cnYAAAAAAAAEAAAAAAUACgAPABQAGQAeACMAKAAtADIANwA7AEAARQBKAE8AVABZAF4A
YwBoAG0AcgB3AHwAgQCGAIsAkACVAJoAnwCkAKkArgCyALcAvADBAMYAywDQANUA2wDgAOUA6wDw
APYA+wEBAQcBDQETARkBHwElASsBMgE4AT4BRQFMAVIBWQFgAWcBbgF1AXwBgwGLAZIBmgGhAakB
sQG5AcEByQHRAdkB4QHpAfIB+gIDAgwCFAIdAiYCLwI4AkECSwJUAl0CZwJxAnoChAKOApgCogKs
ArYCwQLLAtUC4ALrAvUDAAMLAxYDIQMtAzgDQwNPA1oDZgNyA34DigOWA6IDrgO6A8cD0wPgA+wD
+QQGBBMEIAQtBDsESARVBGMEcQR+BIwEmgSoBLYExATTBOEE8AT+BQ0FHAUrBToFSQVYBWcFdwWG
BZYFpgW1BcUF1QXlBfYGBgYWBicGNwZIBlkGagZ7BowGnQavBsAG0QbjBvUHBwcZBysHPQdPB2EH
dAeGB5kHrAe/B9IH5Qf4CAsIHwgyCEYIWghuCIIIlgiqCL4I0gjnCPsJEAklCToJTwlkCXkJjwmk
CboJzwnlCfsKEQonCj0KVApqCoEKmAquCsUK3ArzCwsLIgs5C1ELaQuAC5gLsAvIC+EL+QwSDCoM
QwxcDHUMjgynDMAM2QzzDQ0NJg1ADVoNdA2ODakNww3eDfgOEw4uDkkOZA5/DpsOtg7SDu4PCQ8l
D0EPXg96D5YPsw/PD+wQCRAmEEMQYRB+EJsQuRDXEPURExExEU8RbRGMEaoRyRHoEgcSJhJFEmQS
hBKjEsMS4xMDEyMTQxNjE4MTpBPFE+UUBhQnFEkUahSLFK0UzhTwFRIVNBVWFXgVmxW9FeAWAxYm
FkkWbBaPFrIW1hb6Fx0XQRdlF4kXrhfSF/cYGxhAGGUYihivGNUY+hkgGUUZaxmRGbcZ3RoEGioa
URp3Gp4axRrsGxQbOxtjG4obshvaHAIcKhxSHHscoxzMHPUdHh1HHXAdmR3DHeweFh5AHmoelB6+
HukfEx8+H2kflB+/H+ogFSBBIGwgmCDEIPAhHCFIIXUhoSHOIfsiJyJVIoIiryLdIwojOCNmI5Qj
wiPwJB8kTSR8JKsk2iUJJTglaCWXJccl9yYnJlcmhya3JugnGCdJJ3onqyfcKA0oPyhxKKIo1CkG
KTgpaymdKdAqAio1KmgqmyrPKwIrNitpK50r0SwFLDksbiyiLNctDC1BLXYtqy3hLhYuTC6CLrcu
7i8kL1ovkS/HL/4wNTBsMKQw2zESMUoxgjG6MfIyKjJjMpsy1DMNM0YzfzO4M/E0KzRlNJ402DUT
NU01hzXCNf02NzZyNq426TckN2A3nDfXOBQ4UDiMOMg5BTlCOX85vDn5OjY6dDqyOu87LTtrO6o7
6DwnPGU8pDzjPSI9YT2hPeA+ID5gPqA+4D8hP2E/oj/iQCNAZECmQOdBKUFqQaxB7kIwQnJCtUL3
QzpDfUPARANER0SKRM5FEkVVRZpF3kYiRmdGq0bwRzVHe0fASAVIS0iRSNdJHUljSalJ8Eo3Sn1K
xEsMS1NLmkviTCpMcky6TQJNSk2TTdxOJU5uTrdPAE9JT5NP3VAnUHFQu1EGUVBRm1HmUjFSfFLH
UxNTX1OqU/ZUQlSPVNtVKFV1VcJWD1ZcVqlW91dEV5JX4FgvWH1Yy1kaWWlZuFoHWlZaplr1W0Vb
lVvlXDVchlzWXSddeF3JXhpebF69Xw9fYV+zYAVgV2CqYPxhT2GiYfViSWKcYvBjQ2OXY+tkQGSU
ZOllPWWSZedmPWaSZuhnPWeTZ+loP2iWaOxpQ2maafFqSGqfavdrT2una/9sV2yvbQhtYG25bhJu
a27Ebx5veG/RcCtwhnDgcTpxlXHwcktypnMBc11zuHQUdHB0zHUodYV14XY+dpt2+HdWd7N4EXhu
eMx5KnmJeed6RnqlewR7Y3vCfCF8gXzhfUF9oX4BfmJ+wn8jf4R/5YBHgKiBCoFrgc2CMIKSgvSD
V4O6hB2EgITjhUeFq4YOhnKG14c7h5+IBIhpiM6JM4mZif6KZIrKizCLlov8jGOMyo0xjZiN/45m
js6PNo+ekAaQbpDWkT+RqJIRknqS45NNk7aUIJSKlPSVX5XJljSWn5cKl3WX4JhMmLiZJJmQmfya
aJrVm0Kbr5wcnImc951kndKeQJ6unx2fi5/6oGmg2KFHobaiJqKWowajdqPmpFakx6U4pammGqaL
pv2nbqfgqFKoxKk3qamqHKqPqwKrdavprFys0K1ErbiuLa6hrxavi7AAsHWw6rFgsdayS7LCsziz
rrQltJy1E7WKtgG2ebbwt2i34LhZuNG5SrnCuju6tbsuu6e8IbybvRW9j74KvoS+/796v/XAcMDs
wWfB48JfwtvDWMPUxFHEzsVLxcjGRsbDx0HHv8g9yLzJOsm5yjjKt8s2y7bMNcy1zTXNtc42zrbP
N8+40DnQutE80b7SP9LB00TTxtRJ1MvVTtXR1lXW2Ndc1+DYZNjo2WzZ8dp22vvbgNwF3IrdEN2W
3hzeot8p36/gNuC94UThzOJT4tvjY+Pr5HPk/OWE5g3mlucf56noMui86Ubp0Opb6uXrcOv77Ibt
Ee2c7ijutO9A78zwWPDl8XLx//KM8xnzp/Q09ML1UPXe9m32+/eK+Bn4qPk4+cf6V/rn+3f8B/yY
/Sn9uv5L/tz/bf//CmVuZHN0cmVhbQplbmRvYmoKNiAwIG9iago8PCAvVHlwZSAvT3V0cHV0SW50
ZW50IC9TIC9HVFNfUERGWCAvT3V0cHV0Q29uZGl0aW9uSWRlbnRpZmllciAoc1JHQiBJRUM2MTk2
Ni0yLjEpIC9JbmZvIChzUkdCIElFQzYxOTY2LTIuMSkgL0Rlc3RPdXRwdXRQcm9maWxlIDUgMCBS
ID4+CmVuZG9iago3IDAgb2JqCjw8IC9UeXBlIC9NZXRhZGF0YSAvU3VidHlwZSAvWE1MIC9MZW5n
dGggNzAzID4+CnN0cmVhbQo8P3hwYWNrZXQgYmVnaW49Iu+7vyIgaWQ9Ilc1TTBNcENlaGlIenJl
U3pOVGN6a2M5ZCI/Pgo8eDp4bXBtZXRhIHhtbG5zOng9ImFkb2JlOm5zOm1ldGEvIj4KICA8cmRm
OlJERiB4bWxuczpyZGY9Imh0dHA6Ly93d3cudzMub3JnLzE5OTkvMDIvMjItcmRmLXN5bnRheC1u
cyMiPgogICAgPHJkZjpEZXNjcmlwdGlvbiByZGY6YWJvdXQ9IiIKICAgICAgeG1sbnM6cGRmYWlk
PSJodHRwOi8vd3d3LmFpaW0ub3JnL3BkZmEvbnMvaWQvIgogICAgICB4bWxuczpwZGZ4aWQ9Imh0
dHA6Ly93d3cubnBlcy5vcmcvcGRmeC9ucy9pZC8iCiAgICAgIHhtbG5zOmRjPSJodHRwOi8vcHVy
bC5vcmcvZGMvZWxlbWVudHMvMS4xLyIKICAgICAgeG1sbnM6eG1wPSJodHRwOi8vbnMuYWRvYmUu
Y29tL3hhcC8xLjAvIj4KICAgICAgPGRjOnRpdGxlPjxyZGY6QWx0PjxyZGY6bGkgeG1sOmxhbmc9
IngtZGVmYXVsdCI+Rm9ybWF0IHZhbGlkYXRvciBzYW1wbGU8L3JkZjpsaT48L3JkZjpBbHQ+PC9k
Yzp0aXRsZT4KICAgICAgPHhtcDpDcmVhdG9yVG9vbD5Ccm93c2VyIEphdmFTY3JpcHQ8L3htcDpD
cmVhdG9yVG9vbD4KICAgICAgCiAgICAgIDxwZGZ4aWQ6R1RTX1BERlhWZXJzaW9uPlBERi9YLTQ8
L3BkZnhpZDpHVFNfUERGWFZlcnNpb24+CiAgICA8L3JkZjpEZXNjcmlwdGlvbj4KICA8L3JkZjpS
REY+CjwveDp4bXBtZXRhPgo8P3hwYWNrZXQgZW5kPSJ3Ij8+CmVuZHN0cmVhbQplbmRvYmoKOCAw
IG9iago8PCAvVGl0bGUgKEZvcm1hdCB2YWxpZGF0b3Igc2FtcGxlKSAvQ3JlYXRvciAoQnJvd3Nl
ciBKYXZhU2NyaXB0KSAvUHJvZHVjZXIgKEJyb3dzZXIgSmF2YVNjcmlwdCkgL0dUU19QREZYVmVy
c2lvbiAoUERGL1gtNCkgL1RyYXBwZWQgL0ZhbHNlID4+CmVuZG9iagp4cmVmCjAgOQowMDAwMDAw
MDAwIDY1NTM1IGYgCjAwMDAwMDAwMTkgMDAwMDAgbiAKMDAwMDAwMDEwNyAwMDAwMCBuIAowMDAw
MDAwMTY0IDAwMDAwIG4gCjAwMDAwMDAzMzEgMDAwMDAgbiAKMDAwMDAwMDQxOCAwMDAwMCBuIAow
MDAwMDAzMDUxIDAwMDAwIG4gCjAwMDAwMDMyMDMgMDAwMDAgbiAKMDAwMDAwMzk4NyAwMDAwMCBu
IAp0cmFpbGVyCjw8IC9TaXplIDkgL1Jvb3QgMSAwIFIgL0luZm8gOCAwIFIgPj4Kc3RhcnR4cmVm
CjQxNDUKJSVFT0YK"""),
}
DOC_OLE_BASE = base64.b64decode("""0M8R4KGxGuEAAAAAAAAAAAAAAAAAAAAAOwADAP7/CQAGAAAAAAAAAAAAAAABAAAADwAAAAAAAAAA
EAAAAgAAAAEAAAD+////AAAAAAAAAAD/////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
///////////////////////////////////////////////////////////////////////////9
//////////7///8EAAAABQAAAAYAAAAHAAAACAAAAAkAAAAKAAAACwAAAAwAAAANAAAADgAAAP7/
//8QAAAA/v//////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
/////////////////////////////////////////////////////////////////////////1IA
bwBvAHQAIABFAG4AdAByAHkAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAWAAUA////////////////AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
/v///wAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD///////////////8AAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAD+////AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP///////////////wAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP7///8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA////////
////////AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA/v///wAAAAAAAAAAAQAA
AP7////+////BAAAAAUAAAAGAAAABwAAAAgAAAAJAAAACgAAAAsAAAAMAAAADQAAAA4AAAAPAAAA
EAAAABEAAAASAAAAEwAAABQAAAAVAAAAFgAAABcAAAAYAAAAGQAAABoAAAAbAAAAHAAAAB0AAAAe
AAAAHwAAAP7///8hAAAAIgAAAP7///8kAAAAJQAAACYAAAAnAAAAKAAAACkAAAAqAAAAKwAAACwA
AAAtAAAALgAAAC8AAAAwAAAAMQAAADIAAAAzAAAANAAAADUAAAA2AAAANwAAADgAAAA5AAAAOgAA
ADsAAAA8AAAAPQAAAD4AAAA/AAAAQAAAAEEAAABCAAAAQwAAAEQAAABFAAAARgAAAEcAAABIAAAA
SQAAAEoAAABLAAAATAAAAE0AAABOAAAATwAAAFAAAABRAAAAUgAAAFMAAABUAAAAVQAAAFYAAABX
AAAAWAAAAFkAAABaAAAAWwAAAP7///9dAAAA/v//////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
//////////////////////////////////////////////////////////////////////8BAP7/
AwoAAP////8GCQIAAAAAAMAAAAAAAABGGAAAAE1pY3Jvc29mdCBXb3JkLURva3VtZW50AAoAAABN
U1dvcmREb2MAEAAAAFdvcmQuRG9jdW1lbnQuOAD0ObJxAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAEAAAIAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAASABQACgABAFsADwAAAAAAAAAAAF4AABDx/wIAXgAAAAYATgBvAHIA
bQBhAGwAAAALAAAAMSQAKiQBQSQAADMAQioAT0oDAFFKAwBDShgAbUgJBHNICQRLSAIAUEoFAG5I
BAh0SAQIXkoGAGFKGABfSDkEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABGAP4fAQACAUYA
AAAHAEgAZQBhAGQAaQBuAGcAAAANAA8AE6TwABSkeAAGJAEAGABPSgcAUUoHAENKHABQSggAXkoG
AGFKHAA0AEIQAQACATQAAAAJAEIAbwBkAHkAIABUAGUAeAB0AAAAEAAQABJkFAEBABOkAAAUpIwA
AAAgAC8QAQESASAAAAAEAEwAaQBzAHQAAAACABEABABeSgkAQAAiEAEAIgFAAAAABwBjAGEAcAB0
AGkAbwBuAAAADQASABOkeAAUpHgADCQBABIAQ0oYADYIAV5KCQBhShgAXQgBJgD+HwEAMgEmAAAA
BQBJAG4AZABlAHgAAAAFABMADCQBAAQAXkoJAAAAAAAdAAAABAAADgAAAAD/////AAgAADgIAAAF
AAAAAAgAADoIAAAGAAAAAAAAAB0AAAAAAAAAAhAAAAAAAAAAHQAAAFAAAAgAAAAACgAAAEcWkAEA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABUAGkAbQBlAHMAIABOAGUAdwAgAFIA
bwBtAGEAbgAAADUWkAECAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABTAHkAbQBi
AG8AbAAAADMmkAEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABBAHIAaQBhAGwA
AABpFpABABEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAATABpAGIAZQByAGEAdABp
AG8AbgAgAFMAZQByAGkAZgAAAFQAaQBtAGUAcwAgAE4AZQB3ACAAUgBvAG0AYQBuAAAAMxaQAQAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAEEAcgBpAGEAbAAAAEsGkAEAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABOAG8AdABvACAAUwBlAHIAaQBmACAAQwBKAEsA
IABTAEMAAABJBpABAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAATABvAGgAaQB0
ACAARABlAHYAYQBuAGEAZwBhAHIAaQAAAFMmkAEAEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAABMAGkAYgBlAHIAYQB0AGkAbwBuACAAUwBhAG4AcwAAAEEAcgBpAGEAbAAAAEkGkAEA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABOAG8AdABvACAAUwBhAG4AcwAgAEMA
SgBLACAAUwBDAAAASQSQAQEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAEwAbwBo
AGkAdAAgAEQAZQB2AGEAbgBhAGcAYQByAGkAAABCAAQAAQiNGAAA0AIAAGgBAAAAAAAAAAAAAAAA
AAAAAAEAAAAAAAQAAAAcAAAAAQABAAAABACDkAEAAAAEAAAAHAAAAAEAAQAAAAEAAAAAAAAAJwMA
IAAAAAAABAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABIwAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAIAAAAAAAAAAAAAAAAAACAAAAQEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
gAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP7/AAABAAIA
AAAAAAAAAAAAAAAAAAAAAAEAAADghZ/y+U9oEKuRCAArJ7PZMAAAAHwAAAAGAAAAAQAAADgAAAAJ
AAAAQAAAAAoAAABMAAAACwAAAFgAAAAMAAAAZAAAAA0AAABwAAAAAgAAAOn9AAAeAAAAAgAAADAA
AABAAAAAAAAAAAAAAABAAAAAAAAAAAAAAABAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAOylAQFNIAkEAADwEr8AAAAAAAAwAAAAAAAIAAA6CAAADgBDYW9sYW44MAAA
AAAAAAAAAAAAAAAAAAAAAAkEFgA9DgAAAAAAAAAAAAAdAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAP//DwAFAAAAAQAAAP//DwAGAAAAAQAAAP//DwAAAAAAAAAAAAAAAAAAAAAAiAAAAAAA
mgEAAAAAAACaAQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACaAQAAFAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACuAQAADAAAALoBAAAMAAAAAAAAAAAA
AADnAQAA0gIAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAADGAQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAALkEAABiAgAAAAAAAAAAAADSAQAAFQAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADG
AQAADAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAACANkAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAARgBvAHIAbQBhAHQAIAB2AGEAbABpAGQAYQB0AG8AcgAgAHMAYQBtAHAAbABlACAA
RABPAEMALgANAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAACAAAOAgAAPkAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAMQ0oYAE9K
BABRSgQAAQAIAAA6CAAA+QAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAYAAAMkAGEk
AEEkAAABOwA8MABAUAAAQlACAB+w0C8gsOA9IbCgBSKwoAUjkKAFJJCgBTJQAAAxkGQAMHAAAAAA
M1AAACgyAA4wAAAAAP7/AAABAAIAAAAAAAAAAAAAAAAAAAAAAAIAAAAC1c3VnC4bEJOXCAArLPmu
RAAAAAXVzdWcLhsQk5cIACss+a5cAAAAGAAAAAEAAAABAAAAEAAAAAIAAADp/QAAGAAAAAEAAAAB
AAAAEAAAAAIAAADp/QAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABSAG8AbwB0ACAARQBuAHQA
cgB5AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAFgAFAP//////
////AQAAAAYJAgAAAAAAwAAAAAAAAEYAAAAAAAAAAAAAAAAAAAAAAAAAAAMAAACAFwAAAAAAAAEA
QwBvAG0AcABPAGIAagAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAASAAIAAgAAAAQAAAD/////AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAGoAAAAAAAAAAQBPAGwAZQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAoAAgD/////AwAAAP////8AAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAACAAAAFAAAAAAAAAAxAFQAYQBiAGwAZQAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADgACAP///////////////wAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAMAAAAbBwAAAAAAAAUAUwB1AG0AbQBhAHIAeQBJ
AG4AZgBvAHIAbQBhAHQAaQBvAG4AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAoAAIABQAAAAYA
AAD/////AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAIAAAAKwAAAAAAAAAVwBv
AHIAZABEAG8AYwB1AG0AZQBuAHQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAABoAAgD///////////////8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAj
AAAAPQ4AAAAAAAAFAEQAbwBjAHUAbQBlAG4AdABTAHUAbQBtAGEAcgB5AEkAbgBmAG8AcgBtAGEA
dABpAG8AbgAAAAAAAAAAAAAAOAACAP///////////////wAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAFwAAAB0AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA////////////////AAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA/v///wAAAAAAAAAA""")
XLS_OLE_BASE = base64.b64decode("""0M8R4KGxGuEAAAAAAAAAAAAAAAAAAAAAOwADAP7/CQAGAAAAAAAAAAAAAAABAAAACAAAAAAAAAAA
EAAAAgAAAAEAAAD+////AAAAAAAAAAD/////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
///////////////////////////////////////////////////////////////////////////9
//////////7///8EAAAABQAAAAYAAAAHAAAA/v///wkAAAD+////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
/////////////////////////////////////////////////////////////////////////1IA
bwBvAHQAIABFAG4AdAByAHkAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAWAAUA////////////////AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
/v///wAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD///////////////8AAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAD+////AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP///////////////wAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP7///8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA////////
////////AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA/v///wAAAAAAAAAAAQAA
AAIAAAADAAAABAAAAAUAAAAGAAAABwAAAAgAAAAJAAAACgAAAAsAAAAMAAAADQAAAA4AAAAPAAAA
EAAAABEAAAASAAAAEwAAABQAAAAVAAAAFgAAABcAAAAYAAAAGQAAABoAAAAbAAAA/v///x0AAAD+
/////v///yAAAAAhAAAA/v///yMAAAD+////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
////////////////////////////////////////////////////////////////////////////
//////////////////////////////////////////////////////////////////////8JCBAA
AAYFALsNzAcAAAAABgAAAOEAAgCwBMEAAgAAAOIAAABcAHAABAAAQ2FsYyAgICAgICAgICAgICAg
ICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAg
ICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgIEIAAgCwBGEBAgAAAMABAAA9AQIAAQCc
AAIADgCvAQIAAAC8AQIAAAA9ABIAAAAAAABAACA4AAAAAAABAFgCQAACAAAAjQACAAAAIgACAAAA
DgACAAEAtwECAAAA2gACAAAAMQAaAMgAAAD/f5ABAAAAAgAABQFBAHIAaQBhAGwAMQAaAMgAAAD/
f5ABAAAAAAAABQFBAHIAaQBhAGwAMQAaAMgAAAD/f5ABAAAAAAAABQFBAHIAaQBhAGwAMQAaAMgA
AAD/f5ABAAAAAAAABQFBAHIAaQBhAGwAHgQMAKQABwAAR2VuZXJhbOAAFAAAAKQA9f8gAAAAAAAA
AAAAAADAIOAAFAABAAAA9f8gAAD0AAAAAAAAAADAIOAAFAABAAAA9f8gAAD0AAAAAAAAAADAIOAA
FAACAAAA9f8gAAD0AAAAAAAAAADAIOAAFAACAAAA9f8gAAD0AAAAAAAAAADAIOAAFAAAAAAA9f8g
AAD0AAAAAAAAAADAIOAAFAAAAAAA9f8gAAD0AAAAAAAAAADAIOAAFAAAAAAA9f8gAAD0AAAAAAAA
AADAIOAAFAAAAAAA9f8gAAD0AAAAAAAAAADAIOAAFAAAAAAA9f8gAAD0AAAAAAAAAADAIOAAFAAA
AAAA9f8gAAD0AAAAAAAAAADAIOAAFAAAAAAA9f8gAAD0AAAAAAAAAADAIOAAFAAAAAAA9f8gAAD0
AAAAAAAAAADAIOAAFAAAAAAA9f8gAAD0AAAAAAAAAADAIOAAFAAAAAAA9f8gAAD0AAAAAAAAAADA
IOAAFAAAAKQAAQAgAAAAAAAAAAAAAADAIOAAFAABACsA9f8gAADwAAAAAAAAAADAIOAAFAABACkA
9f8gAADwAAAAAAAAAADAIOAAFAABACwA9f8gAADwAAAAAAAAAADAIOAAFAABACoA9f8gAADwAAAA
AAAAAADAIOAAFAABAAkA9f8gAADwAAAAAAAAAADAIJMCBAAAgAD/kwIEABCAA/+TAgQAEYAG/5MC
BAASgAT/kwIEABOAB/+TAgQAFIAF/2ABAgAAAIUAEgCVBAAAAAAKAHNhbXBsZV94bHOMAAQAAQAB
AMEBCADBAQAAVI0BAOsAWgAPAADwUgAAAAAABvAYAAAAAAQAAAIAAAABAAAAAQAAAAEAAAABAAAA
MwAL8BIAAAC/AAgACACBAQkAAAjAAUAAAAhAAB7xEAAAAA0AAAgMAAAIFwAACPcAABD8AC4AAgAA
AAIAAAAFAAB2YWx1ZRsAAEZvcm1hdCB2YWxpZGF0b3Igc2FtcGxlIFhMU/8ACgAIAEQEAAAMAAAA
YwgVAGMIAAAAAAAAAAAAABUAAAAAAAAAAgoAAAAJCBAAAAYQALsNzAcAAAAABgAAAAwAAgBkAA8A
AgABABEAAgAAABAACAD8qfHSTWJQP18AAgABAIAACAAAAAAAAAAAACUCBAAAAAABgQACAMEEKgAC
AAAAKwACAAAAggACAAEAFAAkACEAACZDJiJUaW1lcyBOZXcgUm9tYW4sUmVndWxhciImMTImQRUA
KQAmAAAmQyYiVGltZXMgTmV3IFJvbWFuLFJlZ3VsYXIiJjEyUGFnZSAmUIMAAgAAAIQAAgAAACYA
CAAzMzMzMzPpPycACAAzMzMzMzPpPygACACDLdiCLdjwPykACACDLdiCLdjwP6EAIgAJAGQAAQAB
AAEAggAsASwBMzMzMzMz6T8zMzMzMzPpPwEAVQACAAgAfQAMAAAAAAAVGQ8AAAAAAH0ADAABAAAB
iQsPAAAAAAAAAg4AAAAAAAIAAAAAAAEAAAAIAhAAAAAAAAEAAAEAAAAAAAEPAAgCEAABAAAAAQAA
AQAAAAAAAQ8A/QAKAAAAAAAPAAAAAAD9AAoAAQAAAA8AAQAAAOwAUAAPAALwSAAAABAACPAIAAAA
AQAAAAAEAAAPAAPwMAAAAA8ABPAoAAAAAQAJ8BAAAAAAAAAAAAAAAAAAAAAAAAAAAgAK8AgAAAAA
BAAABQAAAD4CEgC2BgAAAABAAAAAPABkAAAAAAAdAA8AAwAAAAAAAAEAAAAAAAAAZwgXAGcIAAAA
AAAAAAAAAAIAAf////8AAAAACgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAQD+/wMKAAD/////EAgCAAAAAADAAAAAAAAARhsAAABNaWNy
b3NvZnQgRXhjZWwgOTctVGFiZWxsZQAGAAAAQmlmZjgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABAAACAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA/v8AAAEAAgAAAAAAAAAA
AAAAAAAAAAAAAQAAAOCFn/L5T2gQq5EIACsns9kwAAAAfAAAAAYAAAABAAAAOAAAAAkAAABAAAAA
CgAAAEwAAAALAAAAWAAAAAwAAABkAAAADQAAAHAAAAACAAAA6f0AAB4AAAACAAAAMAAAAEAAAAAA
AAAAAAAAAEAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAA/v8AAAEAAgAAAAAAAAAAAAAAAAAAAAAAAgAAAALVzdWcLhsQk5cIACss+a5EAAAABdXN
1ZwuGxCTlwgAKyz5rlwAAAAYAAAAAQAAAAEAAAAQAAAAAgAAAOn9AAAYAAAAAQAAAAEAAAAQAAAA
AgAAAOn9AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAUgBvAG8AdAAg
AEUAbgB0AHIAeQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABYA
BQD//////////wEAAAAQCAIAAAAAAMAAAAAAAABGAAAAAAAAAAAAAAAAAAAAAAAAAAADAAAAAAkA
AAAAAABXAG8AcgBrAGIAbwBvAGsAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAEgACAAIAAAAEAAAA/////wAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAADIBgAAAAAAAAEAQwBvAG0AcABPAGIAagAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAASAAIAAwAAAP//////////AAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAHAAAAEkAAAAAAAAAAQBPAGwAZQAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAoAAgD///////////////8A
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAeAAAAFAAAAAAAAAAFAFMAdQBtAG0A
YQByAHkASQBuAGYAbwByAG0AYQB0AGkAbwBuAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAKAAC
AP////8FAAAA/////wAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAB8AAACsAAAA
AAAAAAUARABvAGMAdQBtAGUAbgB0AFMAdQBtAG0AYQByAHkASQBuAGYAbwByAG0AYQB0AGkAbwBu
AAAAAAAAAAAAAAA4AAIA////////////////AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAIgAAAHQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD///////////////8AAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAD+////AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP///////////////wAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP7///8AAAAAAAAAAA==""")
PNG_VALIDATOR_BASE = base64.b64decode("""iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAIAAACQkWg2AAAAOUlEQVR4nGP8//+/UdpzBhg4N0sS
P5fRMPUZ8aqN0p4zkaSagYGBiSTVUA3Eq2ZgYGAc9fSop7FzAbbIoIKZXNIJAAAAAElFTkSuQmCC""")
WEBP_VALIDATOR_BASE = base64.b64decode("UklGRh4AAABXRUJQVlA4TBEAAAAvAAAAAAfQ//73v/+BiOh/AAA=")


def write_fixture_padded(out: BinaryIO, base: bytes, size: int, file_type: str) -> None:
    ensure_min(size, len(base), file_type)
    out.write(base)
    write_repeated(out, 0, size - len(base))


# Overrides for formats whose browser validator checks structural markers only near the beginning of the file.
def min_pdf_profile(profile: str) -> int:
    if profile in PDF_PROFILE_FIXTURES:
        return len(PDF_PROFILE_FIXTURES[profile])
    parts, xref = pdf_profile_parts(profile, 0)
    return sum(0 if part is None else len(part) for part in parts) + len(xref)


def write_pdf_profile(out: BinaryIO, size: int, profile: str) -> None:
    if profile in PDF_PROFILE_FIXTURES:
        write_fixture_padded(out, PDF_PROFILE_FIXTURES[profile], size, profile)
        return
    if profile not in PDF_PROFILE_DEFS:
        raise GenerationError(f"Unsupported PDF profile: {profile}")
    minimum = min_pdf_profile(profile)
    ensure_min(size, minimum, profile)
    padding = size - minimum
    parts, xref = pdf_profile_parts(profile, 0)
    for part in parts:
        if part is not None:
            out.write(part)
    out.write(xref)
    write_repeated(out, 0, padding)


def min_doc() -> int:
    return len(DOC_OLE_BASE)


def write_doc(out: BinaryIO, size: int) -> None:
    write_fixture_padded(out, DOC_OLE_BASE, size, "doc")


def min_xls() -> int:
    return len(XLS_OLE_BASE)


def write_xls(out: BinaryIO, size: int) -> None:
    write_fixture_padded(out, XLS_OLE_BASE, size, "xls")


def min_png() -> int:
    return len(PNG_VALIDATOR_BASE)


def write_png(out: BinaryIO, size: int) -> None:
    write_fixture_padded(out, PNG_VALIDATOR_BASE, size, "png")


def make_pe_base(is_dll: bool) -> bytes:
    pe_offset = 0x80
    image = bytearray(pe_offset + 4 + 20 + 96)
    image[0:2] = b"MZ"
    image[0x3C:0x40] = u32le(pe_offset)
    image[pe_offset:pe_offset + 4] = b"PE\0\0"
    characteristics = 0x2102 if is_dll else 0x0102
    coff = struct.pack(
        "<HHIIIHH",
        0x8664,
        1,
        0,
        0,
        0,
        96,
        characteristics,
    )
    image[pe_offset + 4:pe_offset + 24] = coff
    image[pe_offset + 24:pe_offset + 26] = u16le(0x20B)
    image[pe_offset + 26:pe_offset + 28] = bytes([0x0E, 0x00])
    return bytes(image)


def utf16le(value: str) -> bytes:
    return value.encode("utf-16le")


def make_msi_base() -> bytes:
    base = bytearray(512)
    base[0:8] = bytes([0xD0, 0xCF, 0x11, 0xE0, 0xA1, 0xB1, 0x1A, 0xE1])
    base[24:26] = u16le(0x003E)
    base[26:28] = u16le(0x0003)
    base[28:30] = u16le(0xFFFE)
    base[30:32] = u16le(0x0009)
    base[32:34] = u16le(0x0006)
    marker = utf16le("Windows Installer")
    base[64:64 + len(marker)] = marker
    name = utf16le("Root Entry") + b"\0\0"
    base[128:128 + len(name)] = name
    return bytes(base)


PE_EXE_BASE = make_pe_base(False)
PE_DLL_BASE = make_pe_base(True)
MSI_BASE = make_msi_base()
MACHO_BASE = bytes([0xCF, 0xFA, 0xED, 0xFE, 0x07, 0x00, 0x00, 0x01, 0x03, 0x00, 0x00, 0x00])
PKG_BASE = b"xar!" + bytes([0x00, 0x1C, 0x00, 0x01]) + bytes(20)
RAR_BASE = bytes([0x52, 0x61, 0x72, 0x21, 0x1A, 0x07, 0x01, 0x00])
TGZ_BASE = bytes([0x1F, 0x8B, 0x08, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xFF])


def min_webp() -> int:
    return len(WEBP_VALIDATOR_BASE)


def write_webp(out: BinaryIO, size: int) -> None:
    write_fixture_padded(out, WEBP_VALIDATOR_BASE, size, "webp")


def min_apk() -> int:
    return zip_size(minimal_apk_entries(0))


def write_apk(out: BinaryIO, size: int) -> None:
    ensure_min(size, min_apk(), "apk")
    write_zip(out, minimal_apk_entries(size - min_apk()))


def min_bin() -> int:
    return 0


def write_bin(out: BinaryIO, size: int) -> None:
    write_repeated(out, 0, size)


def min_exe() -> int:
    return len(PE_EXE_BASE)


def write_exe(out: BinaryIO, size: int) -> None:
    write_fixture_padded(out, PE_EXE_BASE, size, "exe")


def min_dll() -> int:
    return len(PE_DLL_BASE)


def write_dll(out: BinaryIO, size: int) -> None:
    write_fixture_padded(out, PE_DLL_BASE, size, "dll")


def min_msi() -> int:
    return len(MSI_BASE)


def write_msi(out: BinaryIO, size: int) -> None:
    write_fixture_padded(out, MSI_BASE, size, "msi")


def min_osx() -> int:
    return len(MACHO_BASE)


def write_osx(out: BinaryIO, size: int) -> None:
    write_fixture_padded(out, MACHO_BASE, size, "osx")


def min_pkg() -> int:
    return len(PKG_BASE)


def write_pkg(out: BinaryIO, size: int) -> None:
    write_fixture_padded(out, PKG_BASE, size, "pkg")


def min_rar() -> int:
    return len(RAR_BASE)


def write_rar(out: BinaryIO, size: int) -> None:
    write_fixture_padded(out, RAR_BASE, size, "rar")


def min_tgz() -> int:
    return len(TGZ_BASE)


def write_tgz(out: BinaryIO, size: int) -> None:
    write_fixture_padded(out, TGZ_BASE, size, "tgz")


def min_svg() -> int:
    return len(SVG_PREFIX) + len(SVG_SUFFIX)


def write_svg(out: BinaryIO, size: int) -> None:
    ensure_min(size, min_svg(), "svg")
    out.write(SVG_PREFIX)
    write_repeated(out, ord(" "), size - min_svg())
    out.write(SVG_SUFFIX)


def min_mpeg() -> int:
    return 12


def write_mpeg(out: BinaryIO, size: int) -> None:
    ensure_min(size, min_mpeg(), "mpeg")
    out.write(bytes([0x00, 0x00, 0x01, 0xBA, 0x21, 0x00, 0x01, 0x00, 0x01, 0x80, 0x01, 0x89]))
    write_repeated(out, 0, size - min_mpeg())


def min_zip() -> int:
    return zip_size(minimal_zip_entries(0))


def write_zip_file(out: BinaryIO, size: int) -> None:
    minimum = min_zip()
    ensure_min(size, minimum, "zip")
    if size > ZIP32_LIMIT:
        raise GenerationError("ZIP generation uses ZIP32 and is limited to 4 GB")
    write_zip(out, minimal_zip_entries(size - minimum))


DEFAULT_XML_XSD = """<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:element name="payload">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="id" type="xs:int"/>
        <xs:element name="data" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
"""

DEFAULT_JSON_SCHEMA = """{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["id", "data"],
  "properties": {
    "id": {"type": "integer"},
    "data": {"type": "string"}
  },
  "additionalProperties": false
}
"""


def _local_name(tag: str) -> str:
    return tag.rsplit('}', 1)[-1].split(':')[-1]


def _xsd_type(type_name: str | None) -> str:
    clean = (type_name or 'xs:string').split(':')[-1].lower()
    if clean in {'int', 'integer', 'long', 'short', 'byte'}:
        return 'integer'
    if clean in {'decimal', 'double', 'float'}:
        return 'number'
    if clean == 'boolean':
        return 'boolean'
    if clean in {'date', 'datetime'}:
        return clean
    return 'string'


def _children(node: ET.Element, name: str) -> list[ET.Element]:
    return [child for child in list(node) if _local_name(child.tag) == name]


def parse_xsd_schema(schema_text: str) -> dict:
    root = ET.fromstring(schema_text or DEFAULT_XML_XSD)
    global_types = {n.attrib.get('name'): n for n in _children(root, 'complexType') if n.attrib.get('name')}
    elements = _children(root, 'element')
    if not elements:
        raise GenerationError('XSD must contain a top-level xs:element')

    def parse_element(el: ET.Element) -> dict:
        name = el.attrib.get('name') or el.attrib.get('ref', '').split(':')[-1]
        if not name:
            raise GenerationError('XSD element without name/ref is not supported')
        type_name = el.attrib.get('type')
        complex_type = next(iter(_children(el, 'complexType')), None)
        if complex_type is None and type_name:
            complex_type = global_types.get(type_name.split(':')[-1])
        sequence = next(iter(_children(complex_type, 'sequence')), None) if complex_type is not None else None
        if sequence is not None:
            return {'name': name, 'type': 'object', 'children': [parse_element(child) for child in _children(sequence, 'element')]}
        return {'name': name, 'type': _xsd_type(type_name), 'children': []}

    return parse_element(elements[0])


def _xml_value(value_type: str, padding: int = 0) -> str:
    if padding and value_type == 'string':
        return 'A' * padding
    if value_type == 'string':
        return ''
    return {'integer': '1', 'number': '1.5', 'boolean': 'true', 'date': '2026-01-01', 'datetime': '2026-01-01T00:00:00Z'}.get(value_type, '')


def _find_xml_padding_path(node: dict, path: list[str] | None = None) -> list[str] | None:
    path = [*(path or []), node['name']]
    if node['type'] == 'string' and not node.get('children'):
        return path
    for child in node.get('children', []):
        found = _find_xml_padding_path(child, path)
        if found:
            return found
    return None


def _build_xml_node(node: dict, pad_path: list[str], padding: int, path: list[str] | None = None) -> str:
    path = [*(path or []), node['name']]
    if node.get('children'):
        body = ''.join(_build_xml_node(child, pad_path, padding, path) for child in node['children'])
    else:
        body = _xml_escape(_xml_value(node['type'], padding if path == pad_path else 0))
    return f"<{node['name']}>{body}</{node['name']}>"


def _xml_escape(value: str) -> str:
    return value.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;').replace("'", '&apos;')


def build_xml_from_xsd(schema_text: str, target_size: int) -> bytes:
    schema = parse_xsd_schema(schema_text)
    pad_path = _find_xml_padding_path(schema)
    if not pad_path:
        raise GenerationError('XSD must contain at least one string element to absorb size padding')
    prefix = '<?xml version="1.0" encoding="UTF-8"?>\n'
    base = prefix + _build_xml_node(schema, pad_path, 0)
    missing = target_size - len(base.encode('utf-8'))
    if missing < 0:
        raise GenerationError(f'Minimum XML size for this XSD is {len(base.encode("utf-8"))} bytes')
    return (prefix + _build_xml_node(schema, pad_path, missing)).encode('utf-8')


def write_xml_schema_file(out: BinaryIO, size: int, schema_text: str) -> None:
    if size <= MEMORY_GENERATION_LIMIT:
        out.write(build_xml_from_xsd(schema_text, size))
        return
    schema = parse_xsd_schema(schema_text)
    pad_path = _find_xml_padding_path(schema)
    if not pad_path:
        raise GenerationError('XSD must contain at least one string element to absorb size padding')
    prefix = '<?xml version="1.0" encoding="UTF-8"?>\n'
    base = prefix + _build_xml_node(schema, pad_path, 0)
    base_bytes = base.encode('utf-8')
    missing = size - len(base_bytes)
    if missing < 0:
        raise GenerationError(f'Minimum XML size for this XSD is {len(base_bytes)} bytes')
    marker = b'></'
    insert_at = base_bytes.find(marker)
    if insert_at < 0:
        raise GenerationError('XML streaming padding marker was not found')
    out.write(base_bytes[:insert_at + 1])
    write_repeated(out, ord('A'), missing)
    out.write(base_bytes[insert_at + 1:])


def _json_type(schema: dict) -> str:
    value = schema.get('type')
    if isinstance(value, list):
        value = value[0]
    if value:
        return value
    if 'properties' in schema:
        return 'object'
    if 'items' in schema:
        return 'array'
    return 'string'


def _build_json_value(schema: dict, pad_state: dict, path: list) -> object:
    t = _json_type(schema)
    if t == 'object':
        result = {}
        props = schema.get('properties', {})
        required = set(schema.get('required', props.keys()))
        for key, child in props.items():
            if key in required or len(props) <= 4:
                result[key] = _build_json_value(child, pad_state, [*path, key])
        if not pad_state.get('used') and schema.get('additionalProperties') is not False:
            result['_padding'] = ''
            pad_state.update({'used': True, 'path': [*path, '_padding']})
        return result
    if t == 'array':
        return [_build_json_value(schema.get('items', {'type': 'string'}), pad_state, [*path, 0])]
    if t == 'integer':
        return 1
    if t == 'number':
        return 1.5
    if t == 'boolean':
        return True
    if t == 'null':
        return None
    if not pad_state.get('used'):
        pad_state.update({'used': True, 'path': path})
        return ''
    return 'value'


def _set_json_path(value: object, path: list, replacement: str) -> None:
    cursor = value
    for item in path[:-1]:
        cursor = cursor[item]
    cursor[path[-1]] = replacement


def build_json_from_schema(schema_text: str, target_size: int) -> bytes:
    schema = json.loads(schema_text or DEFAULT_JSON_SCHEMA)
    pad_state: dict = {'used': False, 'path': None}
    doc = _build_json_value(schema, pad_state, [])
    if not pad_state.get('used'):
        raise GenerationError('JSON Schema must contain a string field, or allow additionalProperties, to absorb size padding')
    base = json.dumps(doc, ensure_ascii=False, indent=2)
    missing = target_size - len(base.encode('utf-8'))
    if missing < 0:
        raise GenerationError(f'Minimum JSON size for this schema is {len(base.encode("utf-8"))} bytes')
    _set_json_path(doc, pad_state['path'], 'A' * missing)
    return json.dumps(doc, ensure_ascii=False, indent=2).encode('utf-8')


def write_json_schema_file(out: BinaryIO, size: int, schema_text: str) -> None:
    if size <= MEMORY_GENERATION_LIMIT:
        out.write(build_json_from_schema(schema_text, size))
        return
    schema = json.loads(schema_text or DEFAULT_JSON_SCHEMA)
    pad_state: dict = {'used': False, 'path': None}
    doc = _build_json_value(schema, pad_state, [])
    if not pad_state.get('used'):
        raise GenerationError('JSON Schema must contain a string field, or allow additionalProperties, to absorb size padding')
    base = json.dumps(doc, ensure_ascii=False, indent=2).encode('utf-8')
    missing = size - len(base)
    if missing < 0:
        raise GenerationError(f'Minimum JSON size for this schema is {len(base)} bytes')
    marker = b'""'
    insert_at = base.find(marker)
    if insert_at < 0:
        raise GenerationError('JSON streaming padding marker was not found')
    out.write(base[:insert_at + 1])
    write_repeated(out, ord('A'), missing)
    out.write(base[insert_at + 1:])


def validate_json_schema_file(path: Path, schema_text: str) -> list[str]:
    schema = json.loads(schema_text or DEFAULT_JSON_SCHEMA)
    value = json.loads(path.read_text(encoding='utf-8'))
    errors: list[str] = []

    def validate(value, schema, path):
        t = _json_type(schema)
        if t == 'object':
            if not isinstance(value, dict):
                errors.append(f'{path}: expected object')
                return
            for key in schema.get('required', []):
                if key not in value:
                    errors.append(f'{path}.{key}: missing required property')
            for key, child in schema.get('properties', {}).items():
                if key in value:
                    validate(value[key], child, f'{path}.{key}')
            if schema.get('additionalProperties') is False:
                for key in value:
                    if key not in schema.get('properties', {}):
                        errors.append(f'{path}.{key}: additional property not allowed')
        elif t == 'array':
            if not isinstance(value, list): errors.append(f'{path}: expected array')
            else:
                for i, item in enumerate(value): validate(item, schema.get('items', {}), f'{path}[{i}]')
        elif t == 'integer':
            if not isinstance(value, int) or isinstance(value, bool): errors.append(f'{path}: expected integer')
        elif t == 'number':
            if not isinstance(value, (int, float)) or isinstance(value, bool): errors.append(f'{path}: expected number')
        elif t == 'boolean':
            if not isinstance(value, bool): errors.append(f'{path}: expected boolean')
        elif t == 'string':
            if not isinstance(value, str): errors.append(f'{path}: expected string')
    validate(value, schema, '$')
    return errors


def validate_xml_schema_file(path: Path, schema_text: str) -> list[str]:
    schema = parse_xsd_schema(schema_text or DEFAULT_XML_XSD)
    root = ET.fromstring(path.read_text(encoding='utf-8'))
    errors: list[str] = []
    def validate(node: ET.Element, rule: dict, path: str):
        if _local_name(node.tag) != rule['name']:
            errors.append(f'{path}: expected <{rule["name"]}>')
            return
        for child_rule in rule.get('children', []):
            matches = [child for child in list(node) if _local_name(child.tag) == child_rule['name']]
            if not matches:
                errors.append(f'{path}/{child_rule["name"]}: missing element')
            else:
                validate(matches[0], child_rule, f'{path}/{child_rule["name"]}')
    validate(root, schema, schema['name'])
    return errors


def validate_simple_format_file(path: Path, file_type: str) -> list[str]:
    data = path.read_bytes()[:512 * 1024]
    def starts(sig: bytes) -> bool:
        return data.startswith(sig)
    def has(needle: bytes) -> bool:
        return needle in data
    checks = {
        "apk": starts(b"PK\x03\x04") and has(b"AndroidManifest.xml"),
        "bin": True,
        "dll": starts(b"MZ") and (len(data) > 0x98 and data[0x80:0x84] == b"PE\0\0" and (int.from_bytes(data[0x96:0x98], "little") & 0x2000)),
        "exe": starts(b"MZ") and (len(data) > 0x84 and data[0x80:0x84] == b"PE\0\0"),
        "msi": starts(bytes.fromhex("d0cf11e0a1b11ae1")) and ("Windows Installer".encode("utf-16le") in data),
        "osx": starts(bytes([0xcf,0xfa,0xed,0xfe])) or starts(bytes([0xfe,0xed,0xfa,0xcf])) or starts(bytes([0xca,0xfe,0xba,0xbe])),
        "pkg": starts(b"xar!"),
        "rar": starts(bytes([0x52,0x61,0x72,0x21,0x1a,0x07,0x00])) or starts(bytes([0x52,0x61,0x72,0x21,0x1a,0x07,0x01,0x00])),
        "tgz": starts(bytes([0x1f,0x8b,0x08])),
    }
    if file_type not in checks:
        return [f"Validation is not implemented for {file_type}"]
    return [] if checks[file_type] else [f"{file_type} signature check failed"]


GENERATORS: dict[str, Generator] = {
    "apk": Generator("apk", (".apk",), min_apk, write_apk),
    "avi": Generator("avi", (".avi",), min_avi, write_avi),
    "bin": Generator("bin", (".bin",), min_bin, write_bin),
    "bmp": Generator("bmp", (".bmp",), min_bmp, write_bmp),
    "cer": Generator("cer", (".cer", ".crt"), min_cer, write_cer),
    "dll": Generator("dll", (".dll",), min_dll, write_dll),
    "doc": Generator("doc", (".doc",), min_doc, write_doc),
    "docx": Generator("docx", (".docx",), min_docx, write_docx),
    "exe": Generator("exe", (".exe",), min_exe, write_exe),
    "gif": Generator("gif", (".gif",), min_gif, write_gif),
    "ico": Generator("ico", (".ico",), min_ico, write_ico),
    "jpg": Generator("jpg", (".jpg", ".jpeg"), min_jpg, write_jpg),
    "jpeg": Generator("jpg", (".jpg", ".jpeg"), min_jpg, write_jpg),
    "json": Generator("json", (".json",), lambda: 0, lambda out, size: write_json_schema_file(out, size, DEFAULT_JSON_SCHEMA)),
    "mp3": Generator("mp3", (".mp3",), min_mp3, write_mp3),
    "mpeg": Generator("mpeg", (".mpeg", ".mpg"), min_mpeg, write_mpeg),
    "msi": Generator("msi", (".msi",), min_msi, write_msi),
    "osx": Generator("osx", (".osx",), min_osx, write_osx),
    "pdf": Generator("pdf", (".pdf",), min_pdf, write_pdf),
    "pdfa1": Generator("pdfa1", (".pdfa1",), lambda: min_pdf_profile("pdfa1"), lambda out, size: write_pdf_profile(out, size, "pdfa1")),
    "pdfa2": Generator("pdfa2", (".pdfa2",), lambda: min_pdf_profile("pdfa2"), lambda out, size: write_pdf_profile(out, size, "pdfa2")),
    "pdfa3": Generator("pdfa3", (".pdfa3",), lambda: min_pdf_profile("pdfa3"), lambda out, size: write_pdf_profile(out, size, "pdfa3")),
    "pdfe": Generator("pdfe", (".pdfe",), lambda: min_pdf_profile("pdfe"), lambda out, size: write_pdf_profile(out, size, "pdfe")),
    "pdfx1a": Generator("pdfx1a", (".pdfx1a",), lambda: min_pdf_profile("pdfx1a"), lambda out, size: write_pdf_profile(out, size, "pdfx1a")),
    "pdfx3": Generator("pdfx3", (".pdfx3",), lambda: min_pdf_profile("pdfx3"), lambda out, size: write_pdf_profile(out, size, "pdfx3")),
    "pdfx4": Generator("pdfx4", (".pdfx4",), lambda: min_pdf_profile("pdfx4"), lambda out, size: write_pdf_profile(out, size, "pdfx4")),
    "pkg": Generator("pkg", (".pkg",), min_pkg, write_pkg),
    "png": Generator("png", (".png",), min_png, write_png),
    "rar": Generator("rar", (".rar",), min_rar, write_rar),
    "rtf": Generator("rtf", (".rtf",), min_rtf, write_rtf),
    "sig": Generator("sig", (".sig",), min_sig, write_sig),
    "svg": Generator("svg", (".svg",), min_svg, write_svg),
    "tgz": Generator("tgz", (".tgz",), min_tgz, write_tgz),
    "tiff": Generator("tiff", (".tif", ".tiff"), min_tiff, write_tiff),
    "txt": Generator("txt", (".txt",), lambda: 0, write_txt),
    "wav": Generator("wav", (".wav",), min_wav, write_wav),
    "webp": Generator("webp", (".webp",), min_webp, write_webp),
    "xls": Generator("xls", (".xls",), min_xls, write_xls),
    "xlsx": Generator("xlsx", (".xlsx",), min_xlsx, write_xlsx),
    "xml": Generator("xml", (".xml",), lambda: 0, lambda out, size: write_xml_schema_file(out, size, DEFAULT_XML_XSD)),
    "zip": Generator("zip", (".zip",), min_zip, write_zip_file),
}
EXTENSION_TO_TYPE = {ext: key for key, gen in GENERATORS.items() for ext in gen.extensions if key != "jpeg"}

PDF_PROFILE_ALIASES = {
    "pdf/a": "pdfa1",
    "pdf/a*": "pdfa1",
    "pdf-a": "pdfa1",
    "pdf-a*": "pdfa1",
    "pdfa": "pdfa1",
    "pdfa*": "pdfa1",
    "pdf/a-1": "pdfa1",
    "pdf-a-1": "pdfa1",
    "pdfa-1": "pdfa1",
    "pdfa1": "pdfa1",
    "pdf/a-2": "pdfa2",
    "pdf-a-2": "pdfa2",
    "pdfa-2": "pdfa2",
    "pdfa2": "pdfa2",
    "pdf/a-3": "pdfa3",
    "pdf-a-3": "pdfa3",
    "pdfa-3": "pdfa3",
    "pdfa3": "pdfa3",
    "pdf/x": "pdfx4",
    "pdf/x*": "pdfx4",
    "pdf-x": "pdfx4",
    "pdf-x*": "pdfx4",
    "pdfx": "pdfx4",
    "pdfx*": "pdfx4",
    "pdf/x-1a": "pdfx1a",
    "pdf-x-1a": "pdfx1a",
    "pdfx-1a": "pdfx1a",
    "pdfx1a": "pdfx1a",
    "pdf/x-3": "pdfx3",
    "pdf-x-3": "pdfx3",
    "pdfx-3": "pdfx3",
    "pdfx3": "pdfx3",
    "pdf/x-4": "pdfx4",
    "pdf-x-4": "pdfx4",
    "pdfx-4": "pdfx4",
    "pdfx4": "pdfx4",
    "pdf/e": "pdfe",
    "pdf/e*": "pdfe",
    "pdf/e-1": "pdfe",
    "pdf/e-1*": "pdfe",
    "pdf-e": "pdfe",
    "pdf-e*": "pdfe",
    "pdf-e-1": "pdfe",
    "pdf-e-1*": "pdfe",
    "pdfe": "pdfe",
    "pdfe*": "pdfe",
    "pdfe1": "pdfe",
    "pdfe-1": "pdfe",
}


def resolve_type(path: Path, explicit_type: str | None) -> str:
    if explicit_type:
        normalized = explicit_type.lower().lstrip(".")
    else:
        normalized = EXTENSION_TO_TYPE.get(path.suffix.lower(), "")
    normalized = PDF_PROFILE_ALIASES.get(normalized, normalized)
    if normalized == "jpeg":
        normalized = "jpg"
    if normalized == "tif":
        normalized = "tiff"
    if normalized == "mpg":
        normalized = "mpeg"
    if normalized not in GENERATORS:
        supported = ", ".join(sorted(k for k in GENERATORS if k != "jpeg"))
        raise GenerationError(f"Unsupported file type: {normalized or path.suffix}. Supported: {supported}")
    return normalized


def copy_template_to_size(template_path: Path, out: BinaryIO, size: int) -> None:
    remaining = size
    with template_path.open("rb") as source:
        while remaining > 0:
            chunk = source.read(min(CHUNK_SIZE, remaining))
            if not chunk:
                break
            out.write(chunk)
            remaining -= len(chunk)
    if remaining > 0:
        write_repeated(out, 0x00, remaining)


def normalize_tmp_file_size(tmp_name: str, size: int) -> None:
    actual = Path(tmp_name).stat().st_size
    if actual > size:
        with open(tmp_name, "r+b") as out:
            out.truncate(size)
        return
    if actual < size:
        with open(tmp_name, "ab") as out:
            write_repeated(out, 0x00, size - actual)


def is_template_type_compatible(template_path: Path, file_type: str) -> bool:
    try:
        template_type = resolve_type(template_path, None)
    except GenerationError:
        return False
    if template_type == file_type:
        return True
    if file_type.startswith("pdf") and template_type == "pdf":
        return True
    if file_type in {"jpg", "jpeg"} and template_type in {"jpg", "jpeg"}:
        return True
    return False


def generate_file(
    path: Path,
    size: int,
    file_type: str,
    overwrite: bool,
    schema_path: Path | None = None,
    template_path: Path | None = None,
) -> None:
    generator = GENERATORS[file_type]
    schema_text = schema_path.read_text(encoding="utf-8") if schema_path else ""
    if template_path:
        if not template_path.exists() or not template_path.is_file():
            raise GenerationError(f"Template file does not exist: {template_path}")
        if not is_template_type_compatible(template_path, file_type):
            raise GenerationError(f"Template file extension does not match selected type: {template_path.name} -> {file_type}")
    else:
        minimum = generator.min_size()
        ensure_min(size, minimum, file_type)
    if path.exists() and not overwrite:
        raise GenerationError(f"File already exists: {path}. Use --overwrite to replace it.")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".part", dir=str(path.parent or Path(".")))
    try:
        with os.fdopen(fd, "wb") as out:
            if template_path:
                copy_template_to_size(template_path, out, size)
            elif file_type == "xml":
                write_xml_schema_file(out, size, schema_text or DEFAULT_XML_XSD)
            elif file_type == "json":
                write_json_schema_file(out, size, schema_text or DEFAULT_JSON_SCHEMA)
            else:
                generator.write(out, size)
        normalize_tmp_file_size(tmp_name, size)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def print_min_sizes() -> None:
    for key in sorted(k for k in GENERATORS if k != "jpeg"):
        print(f"{key}: {GENERATORS[key].min_size()} bytes")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate fixed-size test files using streaming writes.")
    parser.add_argument("path", nargs="?", type=Path, help="Output file path")
    parser.add_argument("size", nargs="?", type=parse_size, help="Target size: 1024, 10KB, 10MiB, 1GB. KB/MB/GB are binary: 1KB = 1024 bytes")
    parser.add_argument("--type", "-t", dest="file_type", help="Explicit file type")
    parser.add_argument("--overwrite", "-f", action="store_true", help="Overwrite existing file")
    parser.add_argument("--schema", type=Path, help="XSD path for XML or JSON Schema path for JSON")
    parser.add_argument("--template", type=Path, help="Source file template to copy and pad or trim to the target size")
    parser.add_argument("--validate", type=Path, help="Validate an existing file. XML and JSON are validated against --schema or the built-in default schema.")
    parser.add_argument("--min-sizes", action="store_true", help="Print minimum valid sizes and exit")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.min_sizes:
            print_min_sizes()
            return 0
        if args.validate:
            file_type = resolve_type(args.validate, args.file_type)
            schema_text = args.schema.read_text(encoding="utf-8") if args.schema else ""
            if file_type == "xml":
                errors = validate_xml_schema_file(args.validate, schema_text or DEFAULT_XML_XSD)
            elif file_type == "json":
                errors = validate_json_schema_file(args.validate, schema_text or DEFAULT_JSON_SCHEMA)
            else:
                errors = validate_simple_format_file(args.validate, file_type)
            if errors:
                print("Validation failed:")
                for item in errors:
                    print(f"- {item}")
                return 3
            print("Validation passed")
            return 0
        if args.path is None or args.size is None:
            parser.error("path and size are required unless --min-sizes or --validate is used")
        file_type = resolve_type(args.path, args.file_type)
        generate_file(args.path, args.size, file_type, args.overwrite, args.schema, args.template)
        print(f"Created {args.path} ({args.size} bytes, type={file_type})")
        return 0
    except GenerationError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
