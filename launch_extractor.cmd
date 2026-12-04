@echo off
setlocal
cd /d "%~dp0"
rem Keep the environment outside the potentially protected Steam installation.
if not defined LOCALAPPDATA goto failed
set "VENV=%LOCALAPPDATA%\SnowdropTools\extractor-venv"
set "PYTHONHOME="
set "PYTHONPATH="
set "QT_PLUGIN_PATH="
set "QT_QPA_PLATFORM_PLUGIN_PATH="
if not exist "%VENV%\Scripts\python.exe" (
    py -3 -m venv "%VENV%"
    if errorlevel 1 goto failed
)
"%VENV%\Scripts\python.exe" -E -s extractor_setup.py %*
if errorlevel 1 goto failed
"%VENV%\Scripts\python.exe" -E -s sdf_browser.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Extractor setup or launch failed. See the diagnostic above.
echo Private environment: "%VENV%"
echo To retry a failed package repair: launch_extractor.cmd --repair
pause
exit /b 1
