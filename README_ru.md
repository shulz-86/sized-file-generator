<!-- author: Anastasiya Olshanskaya (c) 2026 -->
[EN](README.md) | RU

# Генератор файлов заданного размера

Статический SPA и CLI-скрипты для генерации и проверки тестовых файлов точного размера.

## Web UI

- [Генератор](https://shulz-86.github.io/sized-file-generator/)
- [Проверка форматов](https://shulz-86.github.io/sized-file-generator/#validator)

Для `xml` и `json` вставьте схему в поле схемы:

- XML генерируется по XSD-схеме.
- JSON генерируется по JSON Schema.
- Можно выбрать свой файл-шаблон: он будет дополнен или обрезан до указанного размера.
- В браузере XML/JSON проверяются до 100 MB; CLI-проверка читает полный файл без этого браузерного ограничения.

Примеры query API:

В Web UI и CLI `KB`, `MB`, `GB` считаются бинарно: `1KB = 1 024` байта, `1MB = 1 048 576` байт.


```text
?type=json&size=10KB
?type=xml&size=10KB
?type=zip&size=10MB
?type=pdf-e-1&size=1MB&lang=ru&theme=dark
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

## Поддерживаемые форматы

`APK`, `AVI`, `BIN`, `BMP`, `CER`, `DLL`, `DOC`, `DOCX`, `EXE`, `GIF`, `ICO`, `JPEG`, `JPG`, `JSON`, `MP3`, `MPEG`, `MSI`, `OSX`, `PDF`, `PDF/A-1`, `PDF/A-2`, `PDF/A-3`, `PDF/E-1`, `PDF/X-1a`, `PDF/X-3`, `PDF/X-4`, `PKG`, `PNG`, `RAR`, `RTF`, `SIG`, `SVG`, `TGZ`, `TIFF`, `TXT`, `WAV`, `WEBP`, `XLS`, `XLSX`, `XML`, `ZIP`.