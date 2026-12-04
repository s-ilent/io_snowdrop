@echo off
setlocal
cd /d "%~dp0"
if not exist ".extractor-venv\Scripts\python.exe" (
    py -3 -m venv .extractor-venv
    if errorlevel 1 goto failed
)
".extractor-venv\Scripts\python.exe" extractor_setup.py
if errorlevel 1 goto failed
".extractor-venv\Scripts\python.exe" sdf_browser.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Extractor setup or launch failed. Python 3.10+ and compatible binary wheels are required. See the error above.
pause
exit /b 1
