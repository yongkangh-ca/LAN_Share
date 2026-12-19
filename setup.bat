@echo off
rem Installs Python and the packages into the .venv folder of this project.
rem Run this once before start.bat. Running it again is safe.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup.ps1"
if errorlevel 1 (
    echo.
    echo Setup did not finish. Read the messages above, then run setup.bat again.
)
pause
