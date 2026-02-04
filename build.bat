@echo off
setlocal
python -m venv .venv
call .\.venv\Scripts\activate.bat
pip install -r requirements.txt
pip install pyinstaller
pyinstaller --onefile --windowed --name pst-pdf-converter main.py
if %errorlevel% neq 0 exit /b %errorlevel%
echo Build complete. Find the executable in dist\pst-pdf-converter.exe
endlocal
