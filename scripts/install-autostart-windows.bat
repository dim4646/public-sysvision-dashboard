@echo off
REM Make SysVision start by itself every time you sign in to Windows.
REM Double-click this file once. To undo, run uninstall-autostart-windows.bat
cd /d "%~dp0.."
set "APP=%CD%"
if not exist "%APP%\.venv\Scripts\python.exe" (
  echo Setting up Python ^(one time only^)...
  py -3 -m venv "%APP%\.venv" 2>nul || python -m venv "%APP%\.venv"
  if not exist "%APP%\.venv\Scripts\python.exe" (
    echo Python was not found. Install it from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH", then run this file again.
    pause
    exit /b 1
  )
  "%APP%\.venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
  "%APP%\.venv\Scripts\python.exe" -m pip install --quiet -r "%APP%\requirements.txt"
)
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
> "%STARTUP%\SysVision.cmd" (
  echo @echo off
  echo cd /d "%APP%"
  echo start "" "%APP%\.venv\Scripts\pythonw.exe" -m sysvision --no-browser
)
REM Desktop shortcut: one click opens the dashboard, and starts SysVision first if it is not running.
del "%USERPROFILE%\Desktop\SysVision.url" 2>nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d=[Environment]::GetFolderPath('Desktop'); Remove-Item -ErrorAction SilentlyContinue (Join-Path $d 'SysVision.url'); $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'SysVision.lnk')); $s.TargetPath='%APP%\.venv\Scripts\pythonw.exe'; $s.Arguments='-m sysvision'; $s.WorkingDirectory='%APP%'; $s.IconLocation='%SystemRoot%\System32\perfmon.exe,0'; $s.Description='Open the SysVision dashboard'; $s.Save()"
start "" "%APP%\.venv\Scripts\pythonw.exe" -m sysvision --no-browser
echo.
echo Done. SysVision now starts by itself every time you sign in.
echo Open it with the SysVision shortcut on your desktop, or at http://127.0.0.1:8765/
pause
