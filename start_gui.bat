@echo off
rem Double-click to launch the Dokkan Bot interface.
rem The first launch installs the required libraries (internet needed).
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo Python was not found. Install it from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" during the installation.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo First launch: installing the required libraries, please wait...
    python -m venv .venv || goto :error
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :error
)

start "" ".venv\Scripts\pythonw.exe" gui.py
exit /b 0

:error
echo Installation failed. Check your internet connection and try again.
rmdir /s /q .venv 2>nul
pause
exit /b 1
