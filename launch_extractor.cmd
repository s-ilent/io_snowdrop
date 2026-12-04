@echo off
setlocal
cd /d "%~dp0"
if not exist ".extractor-venv\Scripts\python.exe" (
    py -3 -m venv .extractor-venv
    if errorlevel 1 goto failed
)
".extractor-venv\Scripts\python.exe" -c "import PySide6, zstandard, PIL" >nul 2>&1
if errorlevel 1 (
    ".extractor-venv\Scripts\python.exe" -m pip install -r requirements-extractor.txt
    if errorlevel 1 goto failed
)
".extractor-venv\Scripts\python.exe" sdf_browser.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Extractor setup or launch failed. Python 3.10+ and internet access for first-time dependencies are required.
pause
exit /b 1
