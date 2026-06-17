<!-- author: Anastasiya Olshanskaya (c) 2026 -->
EN | [RU](README_ru.md)

# Sized File Generator

Static SPA and CLI scripts for generating and validating test files with an exact target size.

## Web UI

- [Generator](https://shulz-86.github.io/sized-file-generator/)
- [Format validator](https://shulz-86.github.io/sized-file-generator/#validator)

For `xml` and `json`, paste a schema in the schema field:

- XML is generated from an XSD schema.
- JSON is generated from a JSON Schema.
- An optional template file can be selected and padded or trimmed to the requested size.
- Browser XML/JSON validation is available up to 100 MB; CLI validation reads the full file without this browser limit.

Query API examples:

`KB`, `MB`, `GB` are binary in the Web UI and CLI: `1KB = 1,024` bytes, `1MB = 1,048,576` bytes.


```text
?type=json&size=10KB
?type=xml&size=10KB
?type=zip&size=10MB
?type=pdf-e-1&size=1MB&lang=en&theme=dark
```

## CLI

Python 3.8+:

```bash
python3 file-generator.py output.json 10KB --schema schema.json --overwrite
python3 file-generator.py output.xml 10KB --schema schema.xsd --overwrite
python3 file-generator.py output.pdf 2MB --template source.pdf --overwrite
```

PowerShell 5.1+ / PowerShell 7+:

```powershell
.\file-generator.ps1 .\output.json 10KB -Type json -Schema .\schema.json -Overwrite
.\file-generator.ps1 .\output.xml 10KB -Type xml -Schema .\schema.xsd -Overwrite
.\file-generator.ps1 .\output.pdf 2MB -Template .\source.pdf -Overwrite
```

## Supported formats

`APK`, `AVI`, `BIN`, `BMP`, `CER`, `DLL`, `DOC`, `DOCX`, `EXE`, `GIF`, `ICO`, `JPEG`, `JPG`, `JSON`, `MP3`, `MPEG`, `MSI`, `OSX`, `PDF`, `PDF/A-1`, `PDF/A-2`, `PDF/A-3`, `PDF/E-1`, `PDF/X-1a`, `PDF/X-3`, `PDF/X-4`, `PKG`, `PNG`, `RAR`, `RTF`, `SIG`, `SVG`, `TGZ`, `TIFF`, `TXT`, `WAV`, `WEBP`, `XLS`, `XLSX`, `XML`, `ZIP`.