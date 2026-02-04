# PST to PDF Converter

A Windows-friendly desktop app for converting large Outlook PST archives into readable PDFs.

## Features
- Browse and select a PST file and output folder.
- Split PDFs by PST folder structure or export into combined PDFs.
- Control how many emails go into each PDF.
- Include a simple list of attachment names.
- Runs locally for privacy.

## Requirements
- Windows 10/11
- Python 3.11+

## Setup
```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

## Run the app
```bash
python main.py
```

## Build a Windows installer (optional)
You can package a standalone executable using PyInstaller. This repo does not
include a prebuilt `.exe` because binaries are large and platform-specific, but
the commands below will generate one on your Windows machine.
```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name pst-pdf-converter main.py
```
The executable will be in `dist/pst-pdf-converter.exe`.

For convenience, you can also run:
- `build.ps1` (PowerShell)
- `build.bat` (Command Prompt)

## Notes
- `pypff` is used to read PST files. If you run into install issues, install the
  [libpff prerequisites](https://github.com/libyal/libpff/wiki) for your platform.
- The PDFs are generated with `reportlab` and include a simple text rendering for
  predictable output on large archives.
