@echo off
REM Start SysVision on Windows. Double-click this file.
REM First run creates a private Python environment and installs psutil.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First start: setting things up ^(one time only^)...
  py -3 -m venv .venv 2>nul || python -m venv .venv
  if not exist ".venv\Scripts\python.exe" (
    echo.
    echo Python was not found. Install it from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" during setup, then run this file again.
    pause
    exit /b 1
  )
  ".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
  ".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt
)
".venv\Scripts\python.exe" -m sysvision %*
pause
