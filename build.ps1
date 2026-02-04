$ErrorActionPreference = "Stop"

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install pyinstaller
pyinstaller --onefile --windowed --name pst-pdf-converter main.py
Write-Host "Build complete. Find the executable in dist/pst-pdf-converter.exe" -ForegroundColor Green
