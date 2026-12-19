@echo off
rem Opens the LAN Share window. Closing the window stops sharing.
rem pythonw.exe runs the app without a black console window.
if not exist "%~dp0.venv\Scripts\pythonw.exe" (
    echo LAN Share is not set up yet. Double-click setup.bat first, then try again.
    pause
    exit /b 1
)
start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0app\main.py"
